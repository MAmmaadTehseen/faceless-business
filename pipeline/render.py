"""Assemble narration + footage + burned captions + music into the final video with ffmpeg."""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .common import ASSETS_DIR, log
from .footage import Footage

FONT_DIR = ASSETS_DIR / "fonts"
OFL_FONT_DIR = ASSETS_DIR / "fonts" / "ofl"
FALLBACK_FONT = FONT_DIR / "DejaVuSans-Bold.ttf"

# Shot prefix -> segment type. Plain queries are footage; every other type comes
# from a "PREFIX: ..." shot (motion-graphics plan stage 2, 2026-11-25). Diagrams
# keep their sub-kind in seg["sub_kind"] so the engine can pick a composition.
PREFIX_TYPES: dict[str, str] = {
    "CARD": "text",
    "TEXT": "text",
    "CHART": "chart",
    "MAP": "map",
    "TIMELINE": "diagram",
    "SCALE": "diagram",
    "ORBIT": "diagram",
    "PRESENTER": "presenter",
}
DIAGRAM_KINDS = ("timeline", "scale", "orbit")


def shot_type(query: str) -> str:
    """Segment type for a shot query: footage unless it carries a known prefix."""
    head = (str(query) or "").split(":", 1)[0].strip().upper()
    return PREFIX_TYPES.get(head, "footage")


def _typed_seg(seg: dict, query: str) -> dict:
    """Copy of `seg` with type/sub_kind derived from the shot prefix.

    Old behaviour is kept: CARD/CHART/MAP keep filling seg["card"]/seg["graphic"]
    and a plain query stays a footage query, so resumed scripts render unchanged.
    """
    out = dict(seg)
    shot = str(query) or ""
    head, _, rest = shot.partition(":")
    head = head.strip().upper()
    rest = rest.strip()
    kind = PREFIX_TYPES.get(head)
    out["type"] = kind or "footage"
    if kind == "text":
        out["card"] = rest[:40] or str(seg.get("caption") or "")[:40]
    elif kind == "chart" and rest:
        out["graphic"] = ("chart", rest)
    elif kind == "map" and rest:
        out["graphic"] = ("map", rest)
    elif kind == "diagram" and rest:
        out["graphic"] = (head.lower(), rest)
        out["sub_kind"] = head.lower()
    elif kind == "presenter" and rest:
        out["presenter_text"] = rest
    return out


def _font() -> str | None:
    for p in sorted(FONT_DIR.glob("*.ttf")) + sorted(FONT_DIR.glob("*.otf")):
        return str(p)
    return None


def font_for(style: dict | None, role: str) -> Path:
    """Per-channel font file (channel.json style.fonts.<role>), DejaVu when unset or missing.

    role is 'caption' (burned narration subtitles) or 'headline' (hook cards, stat cards,
    charts and maps). Fonts live in assets/fonts/ofl/<file>; a missing file falls back to
    assets/fonts/DejaVuSans-Bold.ttf so a typo in channel.json can never fail a render.
    """
    fonts = (style or {}).get("fonts") or {}
    name = fonts.get(role)
    if name:
        p = OFL_FONT_DIR / str(name)
        if p.is_file():
            return p
    return FALLBACK_FONT


def _font_family(path: Path) -> str:
    """Name libass/fontconfig actually matches for this file, read from the TTF name table.

    Google's static weights (Black, ExtraBold) are non-RIBBI: fontconfig registers them under
    the full name ('Montserrat Black'), so the bare PIL family ('Montserrat') silently falls
    back to a system font. 'family style' matched every vendored file and the DejaVu fallback
    in the ffmpeg 8 fontselect probe (2026-11-25): Montserrat Black, Montserrat ExtraBold,
    Anton Regular, Bebas Neue Regular, Exo 2 Black, Oswald Bold, Poppins ExtraBold,
    DejaVu Sans Bold. Do not shorten this back to getname()[0].
    """
    try:
        from PIL import ImageFont
        family, style = ImageFont.truetype(str(path), 24).getname()
        return f"{family} {style}".strip() if style else family
    except Exception:
        return "DejaVu Sans"


def caption_fontsdir(style: dict | None) -> str:
    """:fontsdir= option for the subtitles filter: the caption font's own folder.

    libass's fontsdir scan is not recursive (assets/fonts does not see ofl/), and a
    multi-directory value silently disables app-font loading entirely, so the value must
    be exactly one directory: assets/fonts/ofl for a vendored channel font, assets/fonts
    for the DejaVu fallback. Glyphs the caption font lacks (non-Latin scripts) still fall
    back per-glyph through fontconfig's system fonts.
    """
    return f":fontsdir={font_for(style, 'caption').parent}"


HOOK_SECONDS = 2.5
HOOK_SIZE = 92
HOOK_GAP = 26
HOOK_TOP = 0.12
END_CARD_SECONDS = 1.5  # sprint 3 item 3: the follow/subscribe end card over the final beat
# Sprint 4 (A6): a fallback card never runs longer than this on one slot; a scripted CARD that
# would stay up longer is split into card (<= MAX_CARD_SECONDS) then footage.
MAX_CARD_SECONDS = 3.5
# Sprint 5 (item 4): the fail-closed floor. True seconds per FINAL kind, share =
# (video + photo) / total excluding the end card; the old 60% footage-slot share let a report
# claim 100% footage while verify had carded 3 of 11 slots.
MIN_FOOTAGE_SHARE = 0.75
# Sprint 5 (item 3): at most this fraction of the whole video's time may be cards + charts +
# maps + fallback cards. Two scripted cards back to back filled 8 s of a 36 s Short.
MAX_CARD_SHARE = 0.20
# Sprint 6 (item 3): per-video card budget is 12% on Shorts, 15% on longs (the long opening
# showed 4 cards), and a single card never runs longer than this on a Short.
SHORT_CARD_SHARE = 0.12
LONG_CARD_SHARE = 0.15
SHORT_MAX_CARD_SECONDS = 2.5
# Sprint 6 (item 3): a card never appears in the first CARD_FREE_START seconds of any video -
# the opening must carry a moving picture, not text.
CARD_FREE_START = 6.0
# Sprint 6 (item 2c): a verify-rejected segment is re-picked at least this many times (different
# sources, matching queries first then reserves) before it may be carded.
VERIFY_REPICKS = 4
# Sprint 6 (item 2c): a carded slot may extend a neighbouring accepted picture up to this long.
MAX_EXTEND_SECONDS = 6.0
# legacy module name kept for callers; reports are now per video: <stem>.render_report.json
REPORT_NAME = "render_report.json"


def hook_band_px(lines: int, frame_h: int, max_lines: int | None = None) -> int:
    """Bottom frame-pixel of the hook title box for `lines` wrapped lines (portrait).

    Sprint 1: a first-segment CARD/TEXT card on a hooked Short must start below this so the two
    never overlap. Mirrors _hook_filter: y = h*0.12 + i*(92+26), plus the box border."""
    count = min(max(int(lines), 1), max_lines) if max_lines else max(int(lines), 1)
    return int(frame_h * HOOK_TOP + count * (HOOK_SIZE + HOOK_GAP) + 22)


def hook_lines(text: str, max_chars: int = 18, max_lines: int = 3) -> list[str]:
    """Wrap a hook title into short bold lines a phone viewer can read in one glance.

    Sprint 4 (B): the full question must show, never truncated with '...'. Lines beyond
    max_lines are folded onto the last line (the fitted pass then shrinks the font until the
    longer last line still fits the frame margins)."""
    words = str(text or "").split()
    lines, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > max_chars:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines - 1] + [" ".join(words[len(" ".join(lines[:max_lines - 1]).split()):])]
    return lines


def hook_lines_fitted(text: str, style: dict | None = None, frame_w: int = 1080) -> list[str]:
    """Hook title lines for a portrait Short, width-fitted in the real headline font (item I).

    `hook_band_px(len(hook_lines_fitted(...)))` is exactly the band `_hook_filter` draws: both
    use the same line count and the fixed HOOK_SIZE/HOOK_GAP step."""
    lines = hook_lines(text, max_chars=15)
    if not lines:
        return []
    fitted = fit_card_lines(" ".join(lines), style, frame_w, max_lines=len(lines), start_size=HOOK_SIZE)
    return [l for l, _ in fitted] or lines


def _end_card_filter(text: str, work: Path, orientation: str, total: float,
                     style: dict | None = None, channel_name: str = "") -> str | None:
    """Sprint 4 (C): the last 1.5 s is a CLEAN FULL-FRAME end card - channel name on top, big
    FOLLOW OR SUBSCRIBE centred, solid channel background with an accent bar, nothing under or
    over it, and the burned captions hidden for that window (they sit behind the opaque card).

    Sprint 5 (item 6): it is ALWAYS drawn - the sprint 4 suppression over a final card let
    Escape Velocity's sample end with no card at all. The opaque background makes it safe over
    any final slot. The big text starts at 19% of the frame width and the channel name at 40%
    of that (the old 16%/30% left the name unreadably tiny on a phone)."""
    words = str(text or "").strip()
    if not words or total <= END_CARD_SECONDS + 0.3:
        return None
    w, h = _dims(orientation)
    accent = "".join(f"{max(0, min(255, int(c))):02x}" for c in (style or {}).get("accent", (251, 191, 36)))
    bg = "".join(f"{max(10, int(c)):02x}" for c in (style or {}).get("bg", (14, 18, 26)))
    fontfile = f"fontfile='{_font_path(font_for(style, 'headline'))}':"
    start = max(0.0, total - END_CARD_SECONDS)
    # big FOLLOW OR SUBSCRIBE: portrait wraps it onto two lines so each stays large
    big_lines = ["FOLLOW OR", "SUBSCRIBE"] if (orientation != "landscape" and w < h) \
        else ["FOLLOW OR SUBSCRIBE"]
    big = fit_card_lines(" ".join(big_lines), style, w, max_lines=len(big_lines),
                         start_size=int(w * 0.19))
    if not big:
        return None
    big_size = big[0][1]
    big_text = [l for l, _ in big]
    name_size = max(40, int(big_size * 0.40))
    name = " ".join(str(channel_name or "").split())[:24]
    parts = [
        # full-frame opaque card over everything (captions included) for the window
        f"drawbox=x=0:y=0:w=iw:h=ih:color=0x{bg}@1.0:t=fill:enable='gte(t,{start:.3f})'",
        f"drawbox=x=0:y=0:w=iw:h={max(10, h // 40)}:color=0x{accent}:t=fill:enable='gte(t,{start:.3f})'",
        f"drawbox=x=0:y=ih-{max(10, h // 40)}:w=iw:h={max(10, h // 40)}:color=0x{accent}:t=fill:enable='gte(t,{start:.3f})'",
    ]
    step = int(big_size * 1.08)
    block_h = step * len(big_text)
    y0 = (h - block_h) // 2
    for i, line in enumerate(big_text):
        tf = work / f"endcard_{i}.txt"
        tf.write_text(line, encoding="utf-8")
        path = str(tf.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        parts.append(f"drawtext={fontfile}textfile='{path}':fontsize={big_size}:fontcolor=0x{accent}:"
                     f"borderw={max(2, big_size // 26)}:bordercolor=black:x=(w-text_w)/2:"
                     f"y={y0 + i * step}:enable='gte(t,{start:.3f})'")
    if name:
        name_tf = work / "endcard_name.txt"
        name_tf.write_text(name, encoding="utf-8")
        name_path = str(name_tf.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        parts.append(f"drawtext={fontfile}textfile='{name_path}':fontsize={name_size}:fontcolor=white:"
                     f"borderw={max(2, name_size // 22)}:bordercolor=black:x=(w-text_w)/2:"
                     f"y={y0 - int(name_size * 2.4)}:enable='gte(t,{start:.3f})'")
    return ",".join(parts)


def _hook_filter(text: str, work: Path, orientation: str, style: dict | None = None) -> str | None:
    """drawtext filter showing the hook title for the first HOOK_SECONDS of a portrait Short.

    Growth log 2026-11-17: Shorts autoplay muted and faceless openers have no face to
    carry them; every source agrees the first frame must state the topic in text, and
    the same frame is Instagram's cover (thumb offset 2 s). Placed in the upper third,
    clear of the right-hand action rail and the burned captions at the bottom.
    """
    lines = hook_lines_fitted(text, style)
    if not lines or orientation != "portrait":
        return None
    fontfile = f"fontfile='{_font_path(font_for(style, 'headline'))}':"
    # 2026-11-24: the 68 px white-on-grey title was unreadable at phone size in contact sheets;
    # now 92 px black on the channel accent, the most legible pairing on any footage.
    # Sprint 2 item I: lines are Pillow-measured so the widest never passes an 8% margin.
    accent = "0x" + "".join(f"{int(c):02x}" for c in (style or {}).get("accent", (251, 191, 36)))
    size, gap = HOOK_SIZE, HOOK_GAP
    parts = []
    # One drawtext per line: ffmpeg 8 renders the newline itself as a missing glyph.
    for i, line in enumerate(lines):
        tf = work / f"hook_{i}.txt"
        tf.write_text(line, encoding="utf-8")
        path = str(tf.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        y = f"h*{HOOK_TOP}+{i * (size + gap)}"
        parts.append(f"drawtext={fontfile}textfile='{path}':fontsize={size}:fontcolor=black:"
                     f"box=1:boxcolor={accent}@0.96:boxborderw=22:"
                     f"x=(w-text_w)/2:y={y}:enable='lt(t,{HOOK_SECONDS})'")
    return ",".join(parts)


def add_hook_card(src: Path, dst: Path, title: str, style: dict | None = None) -> Path:
    """Burn the hook card onto an already rendered portrait Short (banked or queued media).

    Video is re-encoded once; audio is copied. Returns dst (or src when nothing to draw).
    """
    work = dst.parent / f"{dst.stem}_hookwork"
    work.mkdir(parents=True, exist_ok=True)
    try:
        vf = _hook_filter(title, work, "portrait", style)
        if not vf:
            return src
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", vf, "-c:v", "libx264", "-preset", "medium",
                        "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(dst)], check=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return dst


def _font_path(path: Path) -> str:
    """Absolute posix path for a fontfile= option (drawtext needs forward slashes)."""
    return str(Path(path).resolve()).replace(chr(92), "/")


CARD_SIDE_MARGIN = 0.08  # item I: every burned card line fits inside 8% side margins
CAPTION_BAND_PORTRAIT = 0.56  # top of the burned-caption zone as a fraction of frame height


def caption_band_top(orientation: str, frame_h: int) -> int:
    """Frame-pixel y where burned captions start (portrait only used for card placement).

    ASS Alignment=2 with MarginV = 110/288 of the frame puts the caption text block roughly in
    the bottom third; 0.56*h is a safe line for card text to stay clear of (sprint 2 item 0a:
    '2 BILLION LOGINS' touched the burned caption)."""
    if orientation == "landscape":
        return int(frame_h * 0.62)
    return int(frame_h * CAPTION_BAND_PORTRAIT)


def _wrap_words(words: list[str], font, avail: float) -> list[str]:
    """Greedy word wrap by measured width. Never splits inside a word: a word too wide for a
    whole line is left on its own line (the caller shrinks the font until it fits)."""
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if font.getlength(cand) <= avail or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_card_lines(text: str, style: dict | None, frame_w: int, *, max_lines: int = 4,
                   start_size: int | None = None, side_margin: float = CARD_SIDE_MARGIN,
                   zoom_factor: float = 1.0) -> list[tuple[str, int]]:
    """Wrap `text` into (line, font size) pairs that all fit inside the side margins.

    Sprint 2 item I: measured with Pillow in the real headline font (font_for(style,
    'headline')), not estimated from character counts - the sprint 1 fallback card printed the
    whole narration sentence, was cut off at both screen edges and duplicated the burned
    captions.

    Sprint 2 item 0a: words are NEVER split ('8,471 FOLDERS' rendered as 'FOL / DERS' at a size
    where the word did not fit). When a word cannot share a line, the font shrinks until every
    whole word fits; an unbreakable single word wider than the line is split hard only when the
    size floor is reached, rather than ever touching the margins. `zoom_factor` > 1 shrinks the
    usable width for text that rides a zoompan (drawn before the filter): a line fitted to 84%
    of the frame at zoom z renders inside the 8% margins of the final frame only when the fit
    width is <= 84%/z."""
    from PIL import ImageFont
    limit = int(frame_w * max(0.3, 1 - 2 * side_margin) / max(1.0, zoom_factor))
    fpath = font_for(style, "headline")
    words = str(text or "").split()
    if not words:
        return []
    size = start_size or max(24, frame_w // 14)
    min_size = max(20, int(frame_w * 0.028))  # never shrink card text below ~3% of the frame
    widest_word = max((len(w) for w in words), default=1)
    hard = False
    for _ in range(40):  # bounded: each pass shrinks at least ~8%
        try:
            font = ImageFont.truetype(str(fpath), size)
        except OSError:
            font = ImageFont.load_default()
        avail = max(10, limit)
        lines = _wrap_words(words, font, avail)
        if not lines:
            size = int(size * 0.92)
            continue
        # a word wider than a whole line only at the size floor gets split hard, never cropped
        over = [l for l in lines if font.getlength(l) > avail]
        if over and not hard:
            if size <= min_size or len(over[0]) <= 2 or max(font.getlength(w) for w in words) > avail \
                    and len(words) == 1:
                hard = True
            else:
                size = int(size * 0.92)
                continue
        split: list[str] = []
        for line in lines:
            while font.getlength(line) > avail and len(line) > 1 and hard:
                keep = max(1, len(line) // 2)
                while keep > 1 and font.getlength(line[:keep]) > avail:
                    keep -= 1
                split.append(line[:keep])
                line = line[keep:]
            split.append(line)
        lines = [l for l in split if l]
        widest = max(font.getlength(l) for l in lines)
        if len(lines) <= max_lines and widest <= avail:
            return [(l, size) for l in lines[:max_lines]]
        size = int(size * 0.92)
        if size <= min_size and hard:
            break
    # extremely long input: fall back to short measured lines at a small size
    try:
        font = ImageFont.truetype(str(fpath), max(min_size, size))
    except OSError:
        font = ImageFont.load_default()
    avail = max(10, limit)
    lines = _wrap_words(words, font, avail)
    split: list[str] = []
    for line in lines:
        while font.getlength(line) > avail and len(line) > 1:
            keep = max(1, len(line) // 2)
            while keep > 1 and font.getlength(line[:keep]) > avail:
                keep -= 1
            split.append(line[:keep])
            line = line[keep:]
        split.append(line)
    return [(l, max(min_size, size)) for l in split[:max_lines]]


def card_key_words(text: str, max_words: int = 4) -> str:
    """2-4 key words of a sentence for the fallback card (item I): numbers and names first,
    then the longest content words - the whole sentence is the burned caption's job, not the
    card's. Stopwords and sentence glue never make the cut."""
    from .footage_match import STOPWORDS
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9'’$%.,-]*", str(text or ""))
    cleaned = [w.strip(".,") for w in words]
    scored = []
    for i, w in enumerate(cleaned):
        low = w.lower().strip(".,")
        if low in STOPWORDS or low in ("the", "and", "was", "were", "this", "that", "then",
                                        "them", "there", "their"):
            continue
        if any(ch.isdigit() for ch in w):
            score = (0, -i)  # numbers first, in speaking order (any length)
        elif len(low) < 2:
            continue  # 1-2 letter scraps are not key words
        elif low.endswith("ly"):
            score = (3, -len(w), -i)  # adverbs are filler (even sentence-initial capitals)
        elif w[:1].isupper():
            score = (1, -i)  # names/initial caps next
        else:
            score = (2, -len(w), -i)  # then the longest words
        scored.append((score, w))
    if not scored:
        return str(text or "").strip()[:24]
    scored.sort()
    picked = [w for _, w in scored[:max_words]]
    order = {w: cleaned.index(w) for w in picked}  # restore speaking order
    picked.sort(key=lambda w: order[w])
    return " ".join(picked).upper()


def _music() -> Path | None:
    tracks = sorted((ASSETS_DIR / "music").glob("*.mp3"))
    return tracks[0] if tracks else None


def _card_background(orientation: str, style: dict | None, source: Path | None, out: Path) -> Path | None:
    """Sprint 4 (A6/A7): the last-resort card renders over a blurred, darkened on-topic picture
    from the same render, never an empty gradient with half the frame dead.

    `source` is one already-used footage file of this render (the strongest guarantee we have
    that the picture is on topic). Returns the processed background PNG, or None when no source
    exists or it yields no frame (the caller then keeps the plain branded gradient).

    Sprint 6 (item 3): the extraction runs ONCE per source+out pair (it ran twice - once via
    state.background_for in the caller and once inside _background_card - and the second pass
    hit a `.bg.png` STILL with `-ss 1.0`, so ffmpeg found no frame and every scripted card
    shipped flat grey with an empty lower half). A still image needs no seek; only a real
    video is seeked, and the processed PNG is cached beside `out` so the second call reads it."""
    from PIL import Image, ImageFilter, ImageEnhance, ImageDraw
    if source is None or not Path(source).is_file():
        return None
    w, h = _dims(orientation)
    bgimg = out.with_suffix(".bg.png")
    if bgimg.is_file():
        return bgimg  # already processed for this exact card: never extract twice
    frame = out.with_suffix(".cardbg_src.jpg")
    try:
        src = Path(source)
        if src.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".img"):
            # a still (the .bg.png of a previous card, a photo): no seek, ffmpeg reads frame 0
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src),
                            "-frames:v", "1", "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}",
                            "-q:v", "3", str(frame)], check=True, timeout=60)
        else:
            # a video: seek 1 s in so a black lead-in does not become the background
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1.0", "-i", str(src),
                            "-frames:v", "1", "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}",
                            "-q:v", "3", str(frame)], check=True, timeout=60)
        img = Image.open(frame).convert("RGB")
    except Exception as exc:  # noqa: BLE001 - a broken source falls back to the plain card
        log.warning("card background extraction failed (%s); using the plain card", exc)
        frame.unlink(missing_ok=True)
        return None
    frame.unlink(missing_ok=True)
    img = img.filter(ImageFilter.GaussianBlur(radius=max(10, w // 60)))
    img = ImageEnhance.Brightness(img).enhance(0.45)
    # an extra dark gradient under the caption band keeps burned captions readable
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    band = caption_band_top(orientation, h)
    for y in range(band, h):
        alpha = int(120 * (y - band) / max(1, h - band))
        draw.line([(0, y), (w, y)], fill=(0, 0, 0, alpha))
    Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB").save(bgimg)
    return bgimg


def _caption_style(orientation: str, style: dict | None = None) -> str:
    style = style or {}
    fontname = _font_family(font_for(style, "caption"))
    colour = style.get("caption_colour", "&H00FFFFFF"); outline = style.get("caption_outline", "&H80000000")
    if orientation == "landscape":
        return f"FontName={fontname},FontSize={style.get('font_size_long', 20)},Bold=1,PrimaryColour={colour},OutlineColour={outline},BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=48,MarginL=64,MarginR=64"
    return f"FontName={fontname},FontSize={style.get('font_size_short', 26)},Bold=1,PrimaryColour={colour},OutlineColour={outline},BorderStyle=1,Outline=3,Shadow=1,Alignment=2,MarginV=110,MarginL=48,MarginR=48"


def _dims(orientation: str) -> tuple[int, int]:
    return (1920, 1080) if orientation == "landscape" else (1080, 1920)


def font_size_portrait(style: dict | None = None) -> float:
    """ASS caption Fontsize for a portrait (1080x1920) frame: the legacy force_style 26 scaled
    by ffmpeg's 384x288 -> 1920 PlayRes factor, i.e. pixel-identical type to the old SRT burn."""
    return float((style or {}).get("font_size_short", 26)) * 1920 / 288


def font_size_landscape(style: dict | None = None) -> float:
    """ASS caption Fontsize for a landscape (1920x1080) frame: legacy force_style 20 scaled by 288 -> 1080."""
    return float((style or {}).get("font_size_long", 20)) * 1080 / 288


def _ass_ts(t: float) -> str:
    """Seconds -> ASS 'H:MM:SS.cc' (centiseconds, the resolution the Events format expects).

    Rounds to centiseconds first and formats from integer centiseconds so 0.999s is 0:00:01.00,
    never an invalid 'SS.100' field."""
    cs = int(round(max(float(t or 0.0), 0.0) * 100))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, cs = divmod(rem, 100)
    return f"{int(h)}:{int(m):02d}:{int(s):02d}.{int(cs):02d}"


def _ass_colour(rgb, default: str = "&H00FFFFFF") -> str:
    """Channel accent RGB (order R,G,B) or an existing ASS string -> ASS &H00BBGGRR& opaque."""
    s = str(rgb) if rgb is not None else ""
    if not s:
        return default
    if s.startswith("&H") or s.startswith("&h") or s.startswith("&"):
        return s
    try:
        r, g, b = (max(0, min(255, int(c))) for c in rgb)
    except (TypeError, ValueError):
        return default
    return f"&H00{b:02X}{g:02X}{r:02X}&"


def _ends_sentence(text: str) -> bool:
    """Sentence enders only, matching words_to_srt: a comma must not shatter a 2-3 word chunk."""
    return bool(re.search(r"[.!?…]\s*$", str(text or "")))


def _ass_word(text: str) -> str:
    """One word as safe ASS text: braces are override-tag syntax and newlines are line breaks."""
    return str(text or "").replace("{", "(").replace("}", ")").replace("\n", " ").strip()


# libass draws Fontsize as em = Fontsize * units_per_em / (usWinAscent + usWinDescent), so a PIL
# ImageFont at Fontsize overstates the rendered width by 1/that factor (measured 2026-11-25 with
# fontselect verified per font: Montserrat Black 0.63, Anton 0.56, Bebas 0.75, Poppins 0.55,
# Oswald 0.56, Exo 2 0.66, DejaVu 0.84, each within ~3% of its metric ratio). Measuring at the
# metric-corrected size therefore predicts the real libass width from slightly above, so the
# 88% rule splits early and letters are never cropped; a failed parse falls back to 1.0, the
# maximally early-splitting direction.
_em_factor_cache: dict[str, float] = {}


def _font_em_factor(path: Path) -> float:
    key = str(path)
    if key in _em_factor_cache:
        return _em_factor_cache[key]
    val = 1.0
    try:
        import struct
        data = Path(path).read_bytes()
        num_tables = struct.unpack(">H", data[4:6])[0]
        offsets = {}
        for i in range(num_tables):
            off = 12 + 16 * i
            offsets[data[off:off + 4].decode("latin-1")] = struct.unpack(">I", data[off + 8:off + 12])[0]
        head = offsets["head"]
        upm = struct.unpack(">H", data[head + 18:head + 20])[0]
        os2 = offsets["OS/2"]
        win_asc, win_desc = struct.unpack(">HH", data[os2 + 74:os2 + 78])
        if upm and win_asc + win_desc:
            val = upm / (win_asc + win_desc)
    except Exception:
        val = 1.0
    val = min(max(val, 0.25), 1.0)
    _em_factor_cache[key] = val
    return val


_caption_font_cache: dict[str, "object"] = {}


def _caption_font(style: dict | None, font_size: float):
    """PIL ImageFont of the caption font at the libass-equivalent measure size for ASS Fontsize."""
    path = font_for(style, "caption")
    size = max(6.0, float(font_size) * _font_em_factor(path))
    key = f"{path}@{size:.2f}"
    if key not in _caption_font_cache:
        from PIL import ImageFont
        try:
            _caption_font_cache[key] = ImageFont.truetype(str(path), size)
        except Exception:  # unloadable file -> PIL's default bitmap font still measures a width
            _caption_font_cache[key] = ImageFont.load_default()
    return _caption_font_cache[key]


def _split_wide_chunk(words: list[dict], style: dict | None, font_size: float, frame_w: int) -> list[list[dict]]:
    """Split a chunk until it fits 88% of the frame width; a single over-wide word comes back alone."""
    limit = frame_w * 0.88
    if _caption_font(style, font_size).getlength(" ".join(str(w["text"]) for w in words)) <= limit:
        return [words]
    if len(words) == 1:
        return [words]
    mid = len(words) // 2
    return (_split_wide_chunk(words[:mid], style, font_size, frame_w)
            + _split_wide_chunk(words[mid:], style, font_size, frame_w))


def caption_chunks(words: list[dict], style: dict | None, font_size: float, frame_w: int) -> list[list[dict]]:
    """Word-timed list -> chunks of 2-3 words, breaking at sentence punctuation, each narrow enough.

    Greedy 3-word chunks; a word ending a sentence closes its chunk early (the words_to_srt
    precedent). Timings are never altered, so tests can assert on the chunking directly."""
    chunks: list[list[dict]] = []
    for w in words:
        if not str(w.get("text") or "").strip():
            continue
        if chunks and len(chunks[-1]) < 3 and not _ends_sentence(chunks[-1][-1]["text"]):
            chunks[-1].append(w)
        else:
            chunks.append([w])
    fitted: list[list[dict]] = []
    for chunk in chunks:
        fitted.extend(_split_wide_chunk(chunk, style, font_size, frame_w))
    return fitted


def _ass_events(timings: list[dict], style: dict, font_size: float, frame_w: int) -> list[str]:
    """One Dialogue event per word time span: the whole chunk with that word in the accent colour.

    Word timings are used verbatim (each event is exactly its word's span). The active word is
    wrapped in a colour override that resets to white after it, so every event colours exactly
    one word; non-active words take the style's white PrimaryColour."""
    accent = _ass_colour(style.get("accent"), "&H0024BFFB&")
    white = "&H00FFFFFF&"
    font = _caption_font(style, font_size)
    events: list[str] = []
    for t in timings or []:
        words = [dict(x) for x in (t.get("words") or []) if str(x.get("text") or "").strip()]
        if not words:
            continue
        for chunk in caption_chunks(words, style, font_size, frame_w):
            for i, word in enumerate(chunk):
                text = ""
                size_override = ""
                if len(chunk) == 1:
                    width = font.getlength(str(word["text"]))
                    if width > frame_w * 0.88:
                        # single word still too wide: shrink just this event so letters are never cropped
                        shrink = max(6.0, font_size * frame_w * 0.88 / max(width, 1.0))
                        size_override = f"{{\\fs{int(round(shrink))}}}"
                for j, other in enumerate(chunk):
                    if j:
                        text += " "
                    word_text = _ass_word(other["text"])
                    if j == i:
                        text += f"{{\\c{accent}}}{word_text}{{\\c{white}}}"
                    else:
                        text += word_text
                start = max(float(word.get("start") or 0.0), 0.0)
                end = max(float(word.get("end") or 0.0), start + 0.01)
                events.append(f"Dialogue: 0,{_ass_ts(start)},{_ass_ts(end)},Cap,,0,0,0,,{size_override}{text}")
    return events


def write_ass(timings: list[dict], out_path: Path, orientation: str, style: dict | None = None) -> Path:
    """Word-highlight captions as an ASS file for the subtitles filter (see the caption pass notes).

    PlayResX/PlayResY are the frame size, so libass scales 1:1 and every value below is in frame
    pixels. Font size and MarginV keep today's burned captions pixel-identical: the legacy SRT
    path forces FontSize 26/20 at ffmpeg's default 384x288 PlayRes, which on a 1080x1920 frame
    equals 173/75 here (verified 2026-11-25 by comparing rendered extents). Outline 6 portrait /
    4 landscape with BorderStyle=1 and Shadow=0: thick black stroke, no box. Chunks of 2-3 words
    are split by the width rule (88% of frame, PIL-measured at the libass-equivalent size) and a
    single over-wide word gets a per-event font-size override."""
    style = style or {}
    w, h = _dims(orientation)
    portrait = orientation != "landscape"
    font_size = font_size_portrait(style) if portrait else font_size_landscape(style)
    outline = 6 if portrait else 4
    margin_v = int(round((110 if portrait else 48) * h / 288))
    family = _font_family(font_for(style, "caption"))
    events = _ass_events(timings, style, font_size, w)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {w}\n"
        f"PlayResY: {h}\n"
        "ScaledBorderAndShadow: yes\n"
        "\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour,"
        " Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow,"
        " Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Cap,{family},{font_size:.2f},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,"
        f"1,0,0,0,100,100,0,0,1,{outline},0,2,0,0,{margin_v},1\n"
        "\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        + "".join(f"{line}\n" for line in events),
        encoding="utf-8")
    return out_path


def _timings_beside(audio: Path | None) -> list | None:
    """tts.synthesize writes <name>_timings.json next to <name>.mp3; load it for the caption pass."""
    if not audio:
        return None
    p = Path(audio).with_name(f"{Path(audio).stem}_timings.json")
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, list) else None


def _caption_ass(timings: list | None, audio: Path, work: Path, orientation: str,
                 style: dict | None) -> Path | None:
    """The word-highlight ASS for this render, or None to keep the SRT caption path.

    None whenever there is nothing word-timed to show (timings absent, or retained timings
    without per-word detail) so a caption can never silently disappear behind an empty ASS."""
    tl = timings if timings is not None else _timings_beside(audio)
    if not tl:
        return None
    try:
        out = work / "captions.ass"
        write_ass(tl, out, orientation, style)
        if "Dialogue:" not in out.read_text(encoding="utf-8"):
            return None
        return out
    except Exception as exc:  # noqa: BLE001 - captions must never fail a render; SRT still burns
        log.warning("word-highlight captions unavailable, burning SRT captions: %s", exc)
        return None


def _letterbox_crop(path: Path, orientation: str, samples: int = 3) -> tuple[int, int, int, int] | None:
    """Sprint 6 (item 2d): detect letterbox bars on the CUT clip/photo (they were only cropped
    off previews before, so bars still rendered and the judge was fooled). Returns the crop
    box (top, bottom, left, right insets in pixels of the source) or None.

    A bar counts only when it is a STRAIGHT BAND OF UNIFORM COLOUR on opposite sides AND the
    content touching the bar edge is not itself dark - a naturally dark space image (a star
    field) must never be cropped. `samples` frames across the clip must AGREE, or the clip is
    left alone."""
    import numpy as np
    from .footage_match import ImageUnidentified
    from PIL import Image
    src = Path(path)
    frames: list[Path] = []
    try:
        with tempfile.TemporaryDirectory(dir=src.parent) as tmp:
            tmpdir = Path(tmp)
            if src.suffix.lower() in (".mp4", ".mov", ".webm", ".mkv"):
                from .qa import probe
                try:
                    duration = float(probe(src)["duration"])
                except Exception:  # noqa: BLE001 - an unprovable clip has no bars to crop
                    return None
                stamps = [duration * (k + 0.5) / samples for k in range(samples)]
                frames = []
                for n, at in enumerate(stamps):
                    f = tmpdir / f"lb{n}.jpg"
                    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{max(0.0, at):.3f}",
                                    "-i", str(src), "-frames:v", "1", "-q:v", "3", str(f)],
                                   check=True, timeout=60)
                    frames.append(f)
            else:
                frames.append(src)
            boxes = []
            for f in frames:
                try:
                    arr = np.asarray(Image.open(f).convert("L"), dtype=np.uint8)
                except (OSError, ValueError, ImageUnidentified):
                    continue
                h, w = arr.shape
                box = _bar_insets(arr, w, h)
                boxes.append(box)
            if not boxes or len(boxes) != len(frames):
                return None
            first = boxes[0]
            if any(b != first for b in boxes[1:]):
                return None  # sampled frames disagree: no crop (animated bars are rare and risky)
            top, bottom, left, right = first
            if top <= 0 and bottom <= 0 and left <= 0 and right <= 0:
                return None
            return (top, bottom, left, right)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        log.warning("render: letterbox probe failed for %s (%s); leaving the clip uncropped",
                    Path(path).name, exc)
        return None


def _bar_insets(arr, w: int, h: int, dark: int = 26, min_bar: float = 0.035) -> tuple[int, int, int, int]:
    """(top, bottom, left, right) bar insets of one greyscale frame. A side counts only when
    its band is uniform AND the content row/column NEXT TO THE BAR is not itself dark (a
    naturally dark space frame must never be cropped)."""
    import numpy as np

    def band_rows() -> tuple[int, int]:
        top = 0
        while top < int(h * 0.42):
            row = arr[top]
            if float(row.std()) > 14 or float(row.mean()) > dark:
                break
            top += 1
        bottom = 0
        while bottom < int(h * 0.42):
            row = arr[h - 1 - bottom]
            if float(row.std()) > 14 or float(row.mean()) > dark:
                break
            bottom += 1
        return top, bottom

    def band_cols() -> tuple[int, int]:
        left = 0
        while left < int(w * 0.42):
            col = arr[:, left]
            if float(col.std()) > 14 or float(col.mean()) > dark:
                break
            left += 1
        right = 0
        while right < int(w * 0.42):
            col = arr[:, w - 1 - right]
            if float(col.std()) > 14 or float(col.mean()) > dark:
                break
            right += 1
        return left, right

    top, bottom = band_rows()
    left, right = band_cols()
    # straight bars of uniform colour on OPPOSITE sides only: a single dark side is a shadow.
    # AND the content touching the bar edge must not be dark itself (a star field is content).
    def content_dark(edge) -> bool:
        return bool(np.asarray(edge).size) and float(np.asarray(edge).mean()) <= dark + 6

    if top >= max(2, int(h * min_bar)) and bottom >= max(2, int(h * min_bar)) \
            and not content_dark(arr[min(top + 2, h - 1)]):
        pass  # both vertical bars present and the content below the top bar is real
    else:
        top = bottom = 0
    if left >= max(2, int(w * min_bar)) and right >= max(2, int(w * min_bar)) \
            and not content_dark(arr[:, min(left + 2, w - 1)]):
        pass
    else:
        left = right = 0
    # a crop must leave a usable frame
    if h - top - bottom < h * 0.4 or w - left - right < w * 0.4:
        return (0, 0, 0, 0)
    return (top, bottom, left, right)


def _letterbox_filter(box: tuple[int, int, int, int], src_w: int, src_h: int,
                      out_w: int, out_h: int) -> str | None:
    """The crop+scale filter string for a detected bar box (insets in SOURCE pixels), scaled
    up to the target frame, or None when there is no crop."""
    top, bottom, left, right = box
    if top <= 0 and bottom <= 0 and left <= 0 and right <= 0:
        return None
    cw, ch = src_w - left - right, src_h - top - bottom
    if cw < 8 or ch < 8 or cw > src_w or ch > src_h:
        return None
    return (f"crop={cw}:{ch}:{left}:{top},"
            f"scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h}")


def _source_dims(path: Path) -> tuple[int, int]:
    """(width, height) of a clip/image (ffprobe for video, PIL for stills); (0, 0) on failure."""
    src = Path(path)
    if src.suffix.lower() not in (".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"):
        try:
            from PIL import Image
            with Image.open(src) as img:
                return img.size
        except Exception:  # noqa: BLE001
            return (0, 0)
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                              "-show_entries", "stream=width,height", "-of", "csv=p=0", str(src)],
                             capture_output=True, text=True, check=True, timeout=60).stdout.strip()
        w, h = out.split(",")[:2]
        return int(w), int(h)
    except (OSError, ValueError, subprocess.SubprocessError):
        return (0, 0)


def _fit_clip(src: Path, sec: float, orientation: str, out: Path) -> Path:
    """Strip black first, then loop usable footage; clone at most half a second.

    Sprint 6 (item 2d): letterbox bars detected ON THE CUT CLIP (3 sampled frames agreeing,
    straight uniform bands on opposite sides with non-dark content touching the bar edge) are
    cropped in the filter - the sprint 5 crop_borders only fixed previews, so bars still
    rendered and the judge was fooled by the pre-cropped thumbnail."""
    from .qa import probe
    w, h = _dims(orientation)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        clean = Path(temp) / "clean.mp4"
        letterbox = _letterbox_crop(Path(src), orientation)
        head = None
        if letterbox is not None:
            sw, sh = _source_dims(Path(src))
            head = _letterbox_filter(letterbox, sw, sh, w, h) if sw and sh else None
        vf = (f"{head},fps=30,format=yuv420p,setpts=N/(30*TB)" if head else None)
        vf_full = vf or (f"fps=30,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
                        "blackframe=amount=0:threshold=38,"
                        "metadata=mode=select:key=lavfi.blackframe.pblack:value=97:function=less,"
                        "setpts=N/(30*TB),format=yuv420p")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-t", f"{sec:.6f}",
                        "-i", str(src), "-vf", vf_full, "-an", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "20", str(clean)],
                       check=True, capture_output=True, timeout=max(60, sec*20))
        duration = probe(clean)["duration"]
        if duration <= 0:
            raise ValueError(f"source has no usable frames: {src}")
        if vf is not None:
            # the letterbox head already produced the right frame size; only strip remaining
            # black frames inside the picture window
            clean2 = Path(temp) / "clean2.mp4"
            subprocess.run(["ffmpeg", "-y", "-v", "error",
                            "-i", str(clean),
                            "-vf", "blackframe=amount=0:threshold=38,"
                                   "metadata=mode=select:key=lavfi.blackframe.pblack:value=97:function=less,"
                                   "setpts=N/(30*TB),format=yuv420p",
                            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(clean2)],
                           check=True, capture_output=True, timeout=max(60, sec*20))
            if probe(clean2)["duration"] > 0:
                clean = clean2
        loop = duration >= 2 and duration < sec - 1/30
        padding = min(max(0, sec - duration), 14/30) if sec - duration <= 0.5 else 0
        target = sec if loop else min(sec, duration + padding)
        if loop:
            log.info("render slot %s: looping %.3fs cleaned clip to %.3fs", out.name, duration, sec)
        cmd = ["ffmpeg", "-y", "-v", "error"]
        if loop:
            cmd += ["-stream_loop", "-1"]
        cmd += ["-i", str(clean), "-vf", f"tpad=stop_mode=clone:stop_duration={padding:.6f}",
                "-t", f"{target:.6f}", "-an", "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "20", str(out)]
        subprocess.run(cmd, check=True, capture_output=True, timeout=max(60, sec*20))
    return out


def _background_card(text: str, sec: float, orientation: str, out: Path,
                     style: dict | None = None, big: bool = False, top_px: int | None = None,
                     keywords: bool = False, background: Path | None = None) -> Path:
    """Encode a branded card in the same single command as a normal slot.

    big=True is the stat card a script asks for with a 'CARD: <words>' shot: a key number or name
    in huge accent-coloured type, a pattern interrupt that is always on topic (growth log 2026-11-24).

    top_px (sprint 1) starts the card text below the given frame-pixel line instead of the upper
    third, so a portrait hook title can never sit on top of a first-segment card ('2 BILLION
    LOGINS' drawn under the hook box, 2026-12-01).

    keywords=True (sprint 2 item I) is the fallback card for a shot with no matching footage:
    2-4 key words of the narration instead of the whole sentence (which duplicated the burned
    captions), every line Pillow-measured in the real headline font inside 8% side margins,
    drawn above the caption band over a subtle moving channel-coloured background.

    background (sprint 5 item 3): a blurred, darkened on-topic still from this render
    (_card_background). Scripted cards now render over a real picture too, not only the
    fallback card - the sprint 4 sample filled 8 s of a 36 s Short with two flat cards whose
    bottom half was empty.
    """
    style = style or {}
    w, h = _dims(orientation)
    portrait = h > w
    accent = "".join(f"{max(0, min(255, int(c))):02x}" for c in style.get("accent", (251, 191, 36)))
    fontfile = f"fontfile='{_font_path(font_for(style, 'headline'))}':"
    if keywords:
        return _fallback_card(card_key_words(text), sec, orientation, out, style, top_px)
    # Sprint 5 (item 3): a real on-topic picture behind the card beats the flat branded
    # background; the gradient stays only when the caller passed no usable background (the
    # render state supplies a blurred still of this render's own footage).
    bgimg = None
    if background is not None and Path(background).is_file():
        bgimg = _card_background(orientation, style, Path(background),
                                 out.with_suffix(".bgsrc.jpg")) or None
    # Keep the card visibly nonblack even with the channel's very dark background.
    bgcol = "0x" + "".join(f"{max(32, int(c)):02x}" for c in style.get("bg", (32, 32, 40)))
    # The slow zoom exists so freeze detectors never see a still; the original per-second rate
    # (0.025/30 per frame) is kept and z is clamped at 1.05: with d=1 `on` is a running counter,
    # so a 9 s card reached z=1.225, cropped the visible input to 1567px and physically cut
    # 'CARD: WHO PAYS' (1763px) at the frame edge; QA blocked the video (tradewinds bank run
    # 2026-12-01). Card text is now Pillow-measured to fit the 8% margins inside the 1.05 zoom
    # (fit_card_lines), so the widest line can never be cropped.
    z_max = 1.05
    band = caption_band_top(orientation, h)
    # Item 0a: the whole text block must end above the burned-caption band, also when a hook
    # title pushes it down (top_px). Shrink the font until it fits the room that is left.
    top_ref = int(top_px) if top_px is not None else int(h * 0.06)
    room = max(int(h * 0.10), band - top_ref - int(h * 0.03))
    if big:
        cap = min(start_size if (start_size := (w // 6 if w < h else h // 6)) else w // 6,
                  max(24, int(room / 1.18 / 3)))
        lines = fit_card_lines(str(text).upper(), style, w, max_lines=3, start_size=cap, zoom_factor=z_max)
        colour = "0x" + accent
        size = lines[0][1] if lines else cap
        lines = [l for l, _ in lines]
    else:
        cap = min(max(8, h // 24), max(24, int(room / 1.18 / 3)))
        lines = fit_card_lines(str(text), style, w, max_lines=3, start_size=cap, zoom_factor=z_max)
        size = lines[0][1] if lines else max(8, h // 24)
        colour = "white"
        lines = [l for l, _ in lines]
    # One drawtext per line (ffmpeg 8 draws a newline as a missing-glyph box). Stat cards sit in
    # the upper third so the burned narration captions in the middle never cover them; a portrait
    # card under a hook title starts below the hook band instead (top_px).
    step = int(size * 1.18)
    # Item 0a: block bottom stays above the caption band (center the block in the room left).
    block_h = step * max(1, len(lines))
    if top_px is not None:
        top = str(int(top_px))
    elif big and portrait:
        top = str(max(int(h * 0.06), (band - int(h * 0.03) - block_h) // 2))
    else:
        top = f"(h-{step * max(1, len(lines))})/2"
    if portrait and top_px is None and big and int(top) + block_h > band - int(h * 0.02):
        top = str(max(int(h * 0.06), band - int(h * 0.03) - block_h))
    draws = []
    for i, line in enumerate(lines):
        label = out.with_suffix(".txt" if i == 0 else f".{i}.txt")
        label.write_text(line, encoding="utf-8")
        label_path = str(label.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        draws.append(f"drawtext={fontfile}textfile='{label_path}':expansion=none:fontcolor={colour}:"
                     f"borderw={max(2, size // 25)}:bordercolor=black:fontsize={size}:x=(w-text_w)/2:y={top}+{i * step}")
    # Bounded breathing zoom (1.0..1.05, cards.py card_clip precedent): every frame moves a
    # pixel so the freeze detector never fires on the otherwise solid background, and z can
    # never exceed 1.05. The text is drawn first and rides the zoom: the widest fitted line
    # (<= 84% of the frame) stays inside the 95.2% the zoom keeps visible.
    # Sprint 5 (item 3): with a real background picture the input is that image (scaled,
    # cropped, slightly darkened so the accent text stays readable); otherwise the plain
    # branded colour source - identical legacy behaviour.
    if bgimg is not None:
        src_input = ["-loop", "1", "-i", str(bgimg)]
        pre = (f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
               f"eq=brightness=-0.28:saturation=0.9,")
    else:
        src_input = ["-f", "lavfi", "-i", f"color=c={bgcol}:s={w}x{h}:r=30"]
        pre = ""
    vf = (f"{pre}drawbox=x=0:y=0:w=iw:h={max(8, h//60)}:color=0x{accent}:t=fill,"
          + ",".join(draws) + ","
          f"zoompan=z='1.025+0.025*sin(on/19)':d=1:x='iw/2-iw/zoom/2':"
          f"y='ih/2-ih/zoom/2':s={w}x{h}:fps=30,format=yuv420p")
    subprocess.run(["ffmpeg", "-y", "-v", "error", *src_input, "-vf", vf,
                    "-frames:v", str(max(1, math.ceil(sec*30))), "-an", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "20", str(out)], check=True)
    # Sprint 6 (item 3): the extracted background PNG is CACHED (out.bg.png) and reused by a
    # later card of the same render - deleting it made the second extraction run and fail on
    # a still ('card background extraction failed', the sprint 5 sample's flat grey cards).
    return out


def _fallback_card(words: str, sec: float, orientation: str, out: Path,
                   style: dict | None, top_px: int | None,
                   background: Path | None = None) -> Path:
    """The no-matching-footage card (item I): 2-4 key words, Pillow-measured in the real
    headline font so every line fits inside 8% side margins, placed above the burned-caption
    band, over a subtle slowly-drifting channel-coloured gradient instead of flat dark.

    Sprint 4 (A6/A7): `background` is a blurred, darkened on-topic still from this render
    (_card_background); with one, the card sits over a real picture and the bottom half of the
    portrait frame is no longer empty gradient. Without one the plain gradient stays."""
    style = style or {}
    w, h = _dims(orientation)
    portrait = h > w
    accent = tuple(max(0, min(255, int(c))) for c in style.get("accent", (251, 191, 36)))
    bg = tuple(max(10, int(c)) for c in style.get("bg", (14, 18, 26)))
    lines = fit_card_lines(words, style, w, max_lines=2, start_size=max(28, w // 7))
    if not lines:  # no usable words at all: plain branded card, never a failure
        lines = [("...", max(28, w // 7))]
    size = max(24, lines[0][1])
    # Caption band: ASS MarginV is 110/288 of the frame plus the line stack; stay clearly above.
    band_top = caption_band_top(orientation, h)
    step = int(size * 1.15)
    block_h = step * len(lines)
    if top_px is not None:
        # Item 0a: under a hook title the card still ends above the caption band; shrink if not.
        while block_h > (band_top - int(top_px) - int(h * 0.04)) and size > 24:
            size = int(size * 0.92)
            lines = fit_card_lines(words, style, w, max_lines=2, start_size=size)
            if not lines:
                lines = [("...", size)]
            size = max(24, lines[0][1])
            step = int(size * 1.15)
            block_h = step * len(lines)
        top = int(top_px)
    else:
        top = max(int(h * 0.16), band_top - block_h - int(h * 0.04))
    # A subtle moving gradient: two accent-tinted radial glows drifting slowly, over the dark
    # channel bg. Built with Pillow (per-frame ffmpeg expressions for this are unwieldy) and
    # animated by the same bounded zoom as the stat cards. With a real on-topic background the
    # picture replaces the gradient (A6: a card over a picture, not an empty frame).
    from PIL import Image, ImageDraw
    if background is not None and Path(background).is_file():
        bgimg = Path(background)
    else:
        img = Image.new("RGB", (w, h), bg)
        d = ImageDraw.Draw(img)
        for k, (cx, cy, r) in enumerate([(int(w * 0.22), int(h * 0.30), int(h * 0.55)),
                                         (int(w * 0.85), int(h * 0.72), int(h * 0.6))]):
            tint = tuple(int(bg[i] + (accent[i] - bg[i]) * 0.30) for i in range(3))
            for rr in range(r, 0, -6):
                t = 1 - rr / max(1, r)
                col = tuple(int(bg[i] + (tint[i] - bg[i]) * (1 - t) * 0.8) for i in range(3))
                d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=col)
        d.rectangle((0, 0, w, max(8, h // 60)), fill=accent)
        bgimg = out.with_suffix(".bg.png")
        img.save(bgimg)
    fontfile = f"fontfile='{_font_path(font_for(style, 'headline'))}':"
    margin = int(w * CARD_SIDE_MARGIN)
    draws = []
    for i, (line, lsize) in enumerate(lines):
        label = out.with_suffix(".txt" if i == 0 else f".{i}.txt")
        label.write_text(line, encoding="utf-8")
        label_path = str(label.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        draws.append(f"drawtext={fontfile}textfile='{label_path}':expansion=none:"
                     f"fontcolor=0x{accent[0]:02x}{accent[1]:02x}{accent[2]:02x}:"
                     f"borderw={max(2, size // 18)}:bordercolor=black:fontsize={lsize}:"
                     f"x='(w-text_w)/2':y={top + i * step}")
    vf = (f"zoompan=z='1.02+0.02*sin(on/17)':d=1:x='iw/2-iw/zoom/2+{w//60}*sin(on/29)':"
          f"y='ih/2-ih/zoom/2+{h//80}*cos(on/23)':s={w}x{h}:fps=30,"
          + ",".join(draws) + ",format=yuv420p")
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(bgimg), "-vf", vf,
                        "-frames:v", str(max(1, math.ceil(sec * 30))), "-an", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "20", str(out)], check=True)
    finally:
        # Sprint 6 (item 3): only the self-made gradient is scratch. A `background` handed in
        # by the caller is the caller's (a cached .bg.png a later card can reuse); deleting it
        # here made every SECOND card of a render re-extract and fail on a still.
        if background is None:
            bgimg.unlink(missing_ok=True)
    return out


def _presenter_slot(seg: dict, sec: float, orientation: str, out: Path,
                    footage: Footage, style: dict | None = None, hook_band: int | None = None) -> Path:
    """A PRESENTER: shot. The text after the prefix renders as a text segment when
    present, otherwise the segment's footage query supplies the visual.

    This is the stub where the owner's voice/avatar clone (experiments/clone)
    plugs in later: a PRESENTER shot will render the clone delivering the line
    instead of a branded card or stock clip.
    """
    text = (seg.get("presenter_text") or "").strip()
    if text:
        return _background_card(text, sec, orientation, out, style, big=True, top_px=hook_band)
    return _fill_slot({k: v for k, v in seg.items() if k not in ("presenter_text", "type", "sub_kind")},
                      sec, orientation, out, footage, style, hook_band=hook_band)


def _brand(style: dict | None, accent=(251, 191, 36), bg=(14, 18, 26)) -> dict:
    """Remotion brand props: accent, background and the channel headline font (if vendored)."""
    style = style or {}
    brand = {"accent": list(style.get("accent") or accent), "bg": list(style.get("bg") or bg)}
    font = font_for(style, "headline")
    if font.parent == OFL_FONT_DIR:
        brand["font"] = "Brand " + font.stem
        brand["fontFile"] = font.name
    return brand


def _remotion_clip(kind: str, spec: str, sec: float, orientation: str, out: Path,
                   style: dict | None = None) -> Path | None:
    """One chart/map/diagram/text shot through the Remotion compositions.

    Spec parsing: CHART/SCALE use graphics.parse_chart ('title | label=value, ...'),
    MAP uses graphics.parse_map, TIMELINE is 'title | 1977=Launch, ...' and ORBIT is
    'Earth, Mars | label'. Returns the clip, or None (caller falls back to Pillow)
    when the spec does not parse or Remotion is unavailable/raises.
    """
    from . import remotion
    from .graphics import parse_chart, parse_map
    try:
        if kind == "chart":
            title, items = parse_chart(spec)
            props = {"title": title, "items": [{"label": l, "value": v, "shown": s} for l, v, s in items]}
        elif kind == "scale":
            title, items = parse_chart(spec)
            props = {"title": title, "items": [{"label": l, "value": v, "shown": s} for l, v, s in items]}
        elif kind == "map":
            names, label = parse_map(spec)
            props = {"countries": names, "label": label}
        elif kind == "timeline":
            title, _, body = spec.partition("|")
            events = []
            for part in body.split(","):
                if "=" not in part:
                    continue
                when, _, label = part.partition("=")
                if when.strip() and label.strip():
                    events.append({"when": when.strip()[:8], "label": label.strip()[:40]})
            if len(events) < 2:
                return None
            props = {"title": title.strip()[:60], "events": events[:6]}
        elif kind == "orbit":
            bodies, _, label = spec.partition("|")
            names = [b.strip().title() for b in bodies.split(",") if b.strip()]
            if not names:
                return None
            props = {"bodies": names, "label": label.strip()[:48]}
        elif kind == "text":
            props = {"text": " ".join(str(spec).split())[:120]}
        else:
            return None
        if not remotion.available():
            return None
        return remotion.render_segment(kind if kind != "text" else "text", props, sec, orientation, out,
                                       _brand(style), entry_point=remotion.bundled_entry_point())
    except Exception as exc:
        log.warning("remotion %s shot fell back to Pillow (%s): %s", kind, exc, str(spec)[:80])
        return None


def _uniform(path: Path) -> Path:
    """Re-encode a slot whose stream parameters differ from the footage slots.

    Slots are joined with the concat demuxer and `-c copy`, which needs identical timebase and
    pixel format. Remotion clips arrive as yuvj420p and image-loop graphics with a 1/90000
    timebase; mixing them with 1/15360 footage made the 2026-11-25 sample run 55 s of picture
    against 40.6 s of narration, with frozen frames and stuck captions.
    """
    try:
        info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                               "stream=time_base,pix_fmt,r_frame_rate", "-of", "csv=p=0", str(path)],
                              capture_output=True, text=True, check=True, timeout=60).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return path
    if info.replace(" ", "") in ("yuv420p,30/1,1/15360",):
        return path
    tmp = path.with_suffix(".uniform.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-vf", "fps=30,format=yuv420p,setpts=N/(30*TB)",
                    "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-video_track_timescale", "15360",
                    str(tmp)], check=True, capture_output=True, timeout=300)
    tmp.replace(path)
    return path


class _RenderState:
    """Sprint 4 (A6/A8) + sprint 5 (items 3/4): per-render bookkeeping threaded through the
    slot fillers.

    - `report`: one entry per slot (source, query, card/footage, seconds) for the
      <stem>.render_report.json written beside the video. Sprint 5: a scripted_card slot that
      verify carded is REPLACED by its final kind, so the report can never claim footage a
      card replaced;
    - `sources`: this render's used footage files, newest first, so a last-resort card can sit
      over a blurred, darkened on-topic picture instead of an empty gradient (A6/A7);
    - `last_was_card`: never two cards/charts in a row (sprint 5 item 3 widens this to
      graphics: a graphic slot after a card - or a card after a graphic - falls back to
      footage for that slot);
    - `card_seconds`: the card/chart/map time budget (MAX_CARD_SHARE of the video, item 3);
    - `card_phrase(i)`: the planned 2-5 word phrase for slot i (A6), when the footage_plan call
      produced one; the key-word extractor is only the fallback.
    """

    # kinds that are "cardish": they consume the 20% card budget (item 3) and are excluded
    # from the honest footage/photo share (item 4).
    CARD_KINDS = ("card", "scripted_card", "graphic")

    def __init__(self):
        self.report: list[dict] = []
        self.sources: list[Path] = []
        self.last_was_card = False
        self.last_was_graphic = False
        self.card_phrases: list[str] = []
        self.total_seconds = 0.0
        self.orientation = ""  # sprint 6 item 3: Shorts and longs have different card budgets
        self.slot_seconds: list[float] = []  # the planned seconds of each slot, in order

    def note_source(self, path: Path | None) -> None:
        if path is not None and Path(path).is_file():
            self.sources.insert(0, Path(path))

    def card_phrase(self, idx: int) -> str:
        if 0 <= idx < len(self.card_phrases):
            return str(self.card_phrases[idx] or "").strip()
        return ""

    def add(self, idx: int, kind: str, query: str, source: str, sec: float) -> None:
        # A re-picked or carded slot replaces its earlier entry, so the report stays true.
        # Sprint 5 (item 4): scripted_card and graphic entries are also replaceable - a
        # scripted card that verify carded must report as 'card', never keep its old kind.
        if kind in ("footage", "card", "photo", "scripted_card", "graphic"):
            self.report = [r for r in self.report if r["slot"] != idx]
        else:
            self.report = [r for r in self.report
                           if r["slot"] != idx or r["kind"] not in ("footage", "card", "photo")]
        self.report.append({"slot": idx, "kind": kind, "query": str(query or "")[:120],
                           "source": str(source or "")[:200], "seconds": round(float(sec), 3)})

    def add_split(self, idx: int, card_sec: float, rest_kind: str, rest_sec: float,
                  query: str) -> None:
        """Sprint 5 (item 4): a 'card + footage' slot reports BOTH parts: one scripted_card
        entry for the card seconds and one rest entry (usually footage) for the remainder -
        the slot's time can never read as 100% footage or 100% card."""
        self.report = [r for r in self.report if r["slot"] != idx]
        if card_sec > 0:
            self.report.append({"slot": idx, "kind": "scripted_card", "query": str(query or "")[:120],
                                "source": "card part", "seconds": round(float(card_sec), 3)})
        if rest_sec > 0:
            self.report.append({"slot": idx, "kind": rest_kind, "query": str(query or "")[:120],
                                "source": "split rest", "seconds": round(float(rest_sec), 3)})

    def background_for(self, orientation: str, style: dict | None, out: Path) -> Path | None:
        for src in self.sources[:3]:
            bg = _card_background(orientation, style, src, out)
            if bg is not None:
                return bg
        return None

    # ---------- sprint 5 item 4: the honest report ----------

    def seconds_by_kind(self) -> dict[str, float]:
        """True seconds per FINAL kind, after all replacement."""
        out: dict[str, float] = {}
        for r in self.report:
            out[r.get("kind", "")] = out.get(r.get("kind", ""), 0.0) + float(r.get("seconds", 0.0))
        return out

    def honest_share(self, total_excluding: float = 0.0) -> tuple[float, float]:
        """(total, share) where share = (video + photo seconds) / total excluding `total_excluding`
        seconds (the end card window). Scripted cards, charts, maps and fallback cards count in
        the denominator - they are screen time the viewer did not spend on a picture."""
        per_kind = self.seconds_by_kind()
        total = sum(per_kind.values())
        good = per_kind.get("footage", 0.0) + per_kind.get("photo", 0.0)
        denom = max(total - float(total_excluding), 0.001)
        return total, min(1.0, good / denom)

    def footage_share(self) -> float:
        """Legacy footage-slot share (sprint 4 A8), kept for old callers/tests: seconds of real
        footage over seconds of FOOTAGE-TYPE slots."""
        foot = sum(r["seconds"] for r in self.report if r.get("kind") == "footage")
        total = sum(r["seconds"] for r in self.report
                    if r.get("kind") in ("footage", "card", "photo"))
        return (foot / total) if total > 0 else 1.0

    # ---------- sprint 5 item 3: the card time budget ----------

    def card_seconds_used(self) -> float:
        return sum(r["seconds"] for r in self.report if r.get("kind") in self.CARD_KINDS)

    def card_share_limit(self) -> float:
        """Sprint 6 (item 3): 12% of the video on Shorts, 15% on longs (the long opening
        showed 4 cards). Falls back to the sprint 5 uniform share for callers that never set
        `orientation`."""
        if getattr(self, "orientation", "") == "landscape":
            return LONG_CARD_SHARE
        if self.orientation:
            return SHORT_CARD_SHARE
        return MAX_CARD_SHARE

    def card_budget_left(self, planned_total: float) -> float:
        """Seconds of card/chart/map time still allowed (the share limit of the whole video)."""
        allowance = max(0.0, float(planned_total) * self.card_share_limit())
        return max(0.0, allowance - self.card_seconds_used())

    def card_budget_exhausted(self, planned_total: float, sec: float = 0.0) -> bool:
        """True when one more cardish slot of `sec` seconds would exceed the card budget."""
        max_card = self.max_card_seconds()
        return self.card_budget_left(planned_total) < min(sec, max_card) * 0.5

    def max_card_seconds(self) -> float:
        """Sprint 6 (item 3): a single card runs at most 2.5 s on a Short, MAX_CARD_SECONDS on
        a long. Falls back to the sprint 5 cap for callers that never set `orientation`."""
        orient = getattr(self, "orientation", "")
        if orient == "landscape":
            return MAX_CARD_SECONDS
        if orient:
            return min(MAX_CARD_SECONDS, SHORT_MAX_CARD_SECONDS)
        return MAX_CARD_SECONDS

    def elapsed_before(self, idx: int) -> float:
        """Seconds of video before slot `idx` starts, from the report's per-slot seconds."""
        return sum(r["seconds"] for r in self.report if 0 <= r.get("slot", -1) < idx)

    def last_report_kind(self, idx: int) -> str:
        """The kind of the LAST report entry for slot `idx` ("" when the slot has none)."""
        rows = [r for r in self.report if r.get("slot") == idx]
        return str(rows[-1].get("kind", "")) if rows else ""

    def fail_closed(self, out_name: str, total_excluding: float = END_CARD_SECONDS,
                    raise_on_fail: bool = True) -> float:
        """Item 4: compute the honest share and raise when it is below MIN_FOOTAGE_SHARE.
        The error names the per-video report file so the operator can diagnose it."""
        total, share = self.honest_share(total_excluding=total_excluding)
        if raise_on_fail and share < MIN_FOOTAGE_SHARE and self.report:
            raise RuntimeError(
                f"render self-check: picture share {share:.0%} below {MIN_FOOTAGE_SHARE:.0%} "
                f"of {total - total_excluding:.1f}s (cards/charts filled the rest); "
                f"see {Path(out_name).stem}.render_report.json")
        return share


def _fill_slot(seg: dict, sec: float, orientation: str, out: Path,
               footage: Footage, style: dict | None = None, matcher=None, hook_band: int | None = None,
               state: "_RenderState | None" = None, slot_index: int = -1) -> Path:
    return _uniform(_fill_slot_raw(seg, sec, orientation, out, footage, style, matcher, hook_band,
                                    state, slot_index))


def _fill_slot_raw(seg: dict, sec: float, orientation: str, out: Path,
                   footage: Footage, style: dict | None = None, matcher=None, hook_band: int | None = None,
                   state: "_RenderState | None" = None, slot_index: int = -1) -> Path:
    from .qa import probe
    state = state or _RenderState()
    # Long-video shot lists use the same prefixes in `query` ("CARD: ...", "CHART: ...",
    # "MAP: ...", and now TIMELINE:/SCALE:/ORBIT:/TEXT:/PRESENTER:); the typed plan
    # derives seg["type"] and fills card/graphic exactly as apply_shots() does.
    if not seg.get("card") and not seg.get("graphic") and not seg.get("presenter_text"):
        typed = _typed_seg(seg, seg.get("query") or "")
        if typed["type"] != "footage" and (typed.get("card") or typed.get("graphic") or typed.get("presenter_text")):
            typed.setdefault("query", seg.get("caption") or "abstract background")
            seg = typed

    def _as_footage_seg(seg: dict) -> dict:
        """A cardish slot demoted to footage: the prefix query becomes a real search query."""
        seg = {k: v for k, v in seg.items() if k not in ("card", "graphic", "type", "sub_kind")}
        if str(seg.get("query") or "").split(":")[0].strip().upper() in PREFIX_TYPES:
            seg["query"] = seg.get("caption") or "topic related footage"
        return seg

    # Sprint 5 (item 3): the card budget - at most MAX_CARD_SHARE of the whole video may be
    # cards + charts + maps. When the budget is spent, a scripted card/chart slot shows
    # footage instead (the sample's two back-to-back cards filled 8 s of a 36 s Short). A
    # single-slot state (total unknown, one call) keeps at least one card: the budget is a
    # per-video cap, not a ban on the first card.
    planned_total = getattr(state, "total_seconds", 0.0) or sec
    budget_gone = state.card_budget_exhausted(planned_total, sec) if planned_total > sec else False
    motion = bool((style or {}).get("motion"))
    if motion and seg.get("type") in ("chart", "map", "diagram", "text") \
            and (seg.get("graphic") or seg.get("card")):
        from . import remotion
        if remotion.ensure_installed() and not budget_gone:
            kind = seg.get("sub_kind") or (seg.get("graphic") or (None, None))[0] \
                or ("text" if seg.get("card") else None)
            spec = seg["graphic"][1] if seg.get("graphic") else seg.get("card", "")
            clip = _remotion_clip(kind, spec, sec, orientation, out, style)
            if clip:
                state.add(slot_index, "graphic", seg.get("query") or spec, clip.name, sec)
                state.last_was_card = False
                state.last_was_graphic = True
                return clip
        # Remotion unavailable, failed, or the budget is gone: fall through to the Pillow
        # path below (which itself demotes a cardish slot over budget to footage).
    if seg.get("type") == "presenter":
        return _presenter_slot(seg, sec, orientation, out, footage, style, hook_band)
    if seg.get("graphic") and seg["graphic"][0] in ("timeline", "scale", "orbit"):
        # TIMELINE/SCALE/ORBIT outside Remotion: a text card of the title.
        if budget_gone or state.last_was_card or state.last_was_graphic:
            log.info("render slot %s: card/graphic in a row or over the card budget; showing footage",
                     out.name)
            state.last_was_card = state.last_was_graphic = False
            return _fill_slot_raw(_as_footage_seg(dict(seg)), sec, orientation, out, footage,
                                 style, matcher, hook_band, state, slot_index)
        state.add(slot_index, "graphic", seg["query"], "", sec)
        state.last_was_card = False
        state.last_was_graphic = True
        return _background_card(seg["graphic"][1].split("|")[0].strip()[:40] or seg.get("caption", ""),
                                sec, orientation, out, style, big=True, top_px=hook_band,
                                background=state.background_for(orientation, style, out))
    if seg.get("graphic"):
        if budget_gone or state.last_was_card or state.last_was_graphic:
            # Sprint 5 (item 3): a CHART/MAP never follows a card or another graphic, and the
            # card budget gates it too - footage for this slot instead.
            log.info("render slot %s: card/graphic in a row or over the card budget; showing footage",
                     out.name)
            state.last_was_card = state.last_was_graphic = False
            return _fill_slot_raw(_as_footage_seg(dict(seg)), sec, orientation, out, footage,
                                 style, matcher, hook_band, state, slot_index)
        clip = _graphic_clip(*seg["graphic"], sec, orientation, out, style)
        state.add(slot_index, "graphic", seg["query"], clip.name if clip else "", sec)
        state.last_was_card = clip is None
        state.last_was_graphic = True
        if clip:
            return clip
        # An undrawable spec (unknown country, no numbers) falls back to a stat card of its text.
        return _background_card(seg["graphic"][1].split("|")[-1].strip()[:40] or seg.get("caption", ""),
                                sec, orientation, out, style, big=True, top_px=hook_band,
                                background=state.background_for(orientation, style, out))
    if seg.get("card"):
        # Sprint 4 (A6): never two cards in a row, and never a card over the per-kind cap.
        # Sprint 5 (item 3): the card budget gates scripted cards too, and a scripted CARD
        # renders over a blurred, darkened on-topic picture from this render (only the
        # fallback card did before).
        # Sprint 6 (item 3): the split-slot path RESET last_was_card (both back-to-back
        # scripted cards of the sprint 5 sample came through it) - a split slot now leaves the
        # card flag set for the NEXT slot's check; a card never appears in the first
        # CARD_FREE_START seconds of a video; one card is at most SHORT_MAX_CARD_SECONDS on a
        # Short; and the verify pass may not push the total over the budget either.
        phrase = str(seg["card"])[:40]
        max_card = state.max_card_seconds()
        card_in_start = slot_index >= 0 and state.elapsed_before(slot_index) < CARD_FREE_START
        if state.last_was_card or state.last_was_graphic or budget_gone or card_in_start:
            log.info("render slot %s: two cards in a row, over the card budget, or inside the "
                     "first %.0fs; showing footage instead", out.name, CARD_FREE_START)
            state.last_was_card = state.last_was_graphic = False
            return _fill_slot_raw(_as_footage_seg(dict(seg)), sec, orientation, out, footage,
                                 style, matcher, hook_band, state, slot_index)
        bg = state.background_for(orientation, style, out)
        if sec > max_card:
            with tempfile.TemporaryDirectory(dir=out.parent) as temp:
                card_part = _background_card(phrase, max_card, orientation,
                                             Path(temp) / "card.mp4", style, big=True, top_px=hook_band,
                                             background=bg)
                rest = sec - max_card
                remainder_seg = _as_footage_seg(dict(seg))
                rest_part = _fill_slot(remainder_seg, rest, orientation, Path(temp) / "rest.mp4",
                                       footage, style, matcher, hook_band, state, slot_index)
                listing = Path(temp) / "parts.txt"
                listing.write_text("".join(f"file '{p.resolve()}'\n" for p in (card_part, rest_part)))
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                                "-i", str(listing), "-t", f"{sec:.3f}", "-c", "copy", str(out)],
                               check=True, timeout=max(60, sec * 10))
            # Sprint 5 (item 4): the split reports BOTH parts - the card seconds and whatever
            # the sub-fill produced (usually footage) for the remainder.
            sub = [r for r in state.report if r.get("slot") == slot_index
                   and r.get("kind") in ("footage", "card", "photo")]
            rest_kind = sub[-1]["kind"] if sub else "footage"
            state.add_split(slot_index, min(max_card, sec), rest_kind,
                            max(0.0, sec - max_card), phrase)
            # Sprint 6 (item 3): the sprint 5 sample ran two scripted cards back to back
            # (2 BILLION LOGINS 3.5 s + 0.24 s footage, then 8,471 FOLDERS 3.5 s + 0.36 s) -
            # a 0.24 s footage sliver is invisible, so the viewer saw two cards in a row,
            # because the split RESET last_was_card. The flag now stays set whenever the
            # card part dominates the slot (rest below half of it, or the rest is cardish).
            state.last_was_card = rest_kind not in ("footage", "photo") or rest < min(max_card, sec) * 0.5
            state.last_was_graphic = False
            return out
        else:
            state.add(slot_index, "scripted_card", seg["query"], phrase, sec)
            state.last_was_card = True
            state.last_was_graphic = False
            return _background_card(phrase, sec, orientation, out, style, big=True, top_px=hook_band,
                                    background=bg)
    # No truncated fallback ("large radio" for a Voyager script found wildflowers, 2026-11-24):
    # an off-topic clip is worse than the branded caption card below. Sprint 2 (2026-12-02):
    # with a matcher, the picture must match the words - the shot's PLANNED queries lead
    # (item B: the planner saw the words and named the best query first) with the script's own
    # queries as trailing fallbacks; everything rejected falls to the key-words fallback card
    # (item I). A freeze retry (_retry) rotates the order instead of repeating a query already
    # rejected with the same candidates (item F: the matcher also refuses to re-judge that pair).
    planned = [q for q in (seg.get("planned_queries") or []) if str(q or "").strip()]
    queries = list(dict.fromkeys([seg["query"], *(seg.get("candidate_queries") or [])]))
    if planned:
        queries = list(dict.fromkeys(planned + queries))
    if seg.get("_retry"):
        queries = queries[1:] + queries[:1]
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        parts = []
        remaining = sec
        picked_query = ""
        picked_source = ""
        for query in queries:
            try:
                src = None
                if matcher is not None:
                    try:
                        src = matcher.pick(query, seg, remaining, orientation,
                                           extra_queries=[q for q in queries if q != query])
                    except Exception as exc:  # noqa: BLE001 - a matcher bug must never ship an unchecked clip
                        log.error("footage_match failed for %r (%s: %s)", query,
                                  type(exc).__name__, str(exc)[:200])
                        src = None
                    if src is None:
                        continue  # rejected or capped: never an unchecked clip; next candidate or the card
                if src is None:
                    src = footage.clip(query, remaining, orientation, seg.get("mood", "calm"))
                if src is None:
                    continue
                log.info("render slot %s: query=%r source=%s", out.name, query, src)
                part = _fit_clip(Path(src), remaining, orientation, Path(temp) / f"part{len(parts)}.mp4")
                parts.append(part)
                state.note_source(Path(src))
                if not picked_query:
                    picked_query, picked_source = query, str(src)
                remaining -= probe(part)["duration"]
                if remaining <= 1/30:
                    break
                log.info("render slot %s: short source, concatenating next candidate (%.3fs left)", out.name, remaining)
            except Exception as exc:
                log.warning("render slot %s query %r failed: %s", out.name, query, exc)
        if remaining > 1/30:
            log.info("render slot %s: no matching footage; using key-words branded card", out.name)
            # A6/A7: the planned 2-5 word phrase first (grammatical, number/name first) over a
            # blurred, darkened on-topic picture from this render; the key-word extractor and
            # the plain gradient are only fallbacks.
            phrase = state.card_phrase(slot_index) if slot_index >= 0 else ""
            card_text = seg.get("caption") or seg.get("text") or seg["query"]
            bg = state.background_for(orientation, style, out)
            if phrase:
                card = _fallback_card(phrase, remaining, orientation, out, style, hook_band,
                                      background=bg)
            else:
                card = _fallback_card(card_key_words(card_text), remaining, orientation, out,
                                      style, hook_band, background=bg)
            saved = Path(temp) / "card.mp4"
            shutil.copyfile(card, saved)
            parts.append(saved)
            # Sprint 5 (item 4): a slot that ran FOOTAGE first and carded only its tail
            # reports BOTH parts - the footage seconds stay in the honest share.
            state.add_split(slot_index, 0.0, "card", remaining, picked_query or seg.get("query"))
            if sec - remaining > 1/30:
                state.report.append({"slot": slot_index, "kind": "footage",
                                     "query": str(picked_query or seg.get("query") or "")[:120],
                                     "source": "short-source part", "seconds": round(sec - remaining, 3)})
            state.last_was_card = True
            remaining = 0.0
        elif parts:
            state.add(slot_index, "footage", picked_query or seg.get("query"),
                      picked_source or Path(parts[0]).name, sec)
            state.last_was_card = False
        if len(parts) == 1:
            shutil.copyfile(parts[0], out)
        else:
            listing = Path(temp) / "parts.txt"
            listing.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                            "-i", str(listing), "-t", str(sec), "-c", "copy", str(out)],
                           check=True, timeout=max(60, sec*10))
    return out


def _check_black(video: Path) -> None:
    from .qa import black_segments
    try:
        for start, end in black_segments(video):
            log.warning("render self-check: black segment %.3f-%.3fs (%.3fs)", start, end, end-start)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        log.warning("render self-check unavailable: %s", exc)


def _is_stock_shot(seg: dict) -> bool:
    """True for a footage segment sourced from stock (cards/charts/maps/diagrams are known)."""
    if seg.get("card") or seg.get("graphic") or seg.get("presenter_text"):
        return False
    return shot_type(seg.get("query") or "") == "footage"


def _narration_for(seg: dict, segs: list[dict], idx: int) -> str:
    """The narration this segment covers (sprint 1: pictures must match the words).

    Segments built by segments_from_timings carry the exact spoken words in `caption`; older or
    synthetic segments fall back to the segment's own text, then its neighbours' words, so a
    matcher never gets an empty sentence."""
    for key in ("caption", "text"):
        value = str(seg.get(key) or "").strip()
        if value:
            return value
    neighbours = " ".join(" ".join(str(s.get(k) or "") for k in ("caption", "text")) for s in segs[max(0, idx-1):idx+2])
    return neighbours.strip() or str(seg.get("query") or "")


class _CardingMatcher:
    """Sprint 2 item H: a matcher that cannot start must card every footage shot, never
    re-enable the unchecked Footage.clip() path. Returned by _build_matcher on construction
    errors so one broken render still cannot ship an off-topic clip."""

    def __init__(self, reason: str = "unavailable"):
        self.reason = reason
        self.call_cap = 0
        self.calls = 0

    def pick(self, query, seg, min_sec, orientation="landscape", extra_queries=None):
        log.info("footage matching unavailable (%s): carding %r", self.reason, query)
        return None


def _blacklist_part(matcher, part: Path) -> None:
    """Sprint 4 (A4): after the post-cut verify rejects a segment, its source id is banned
    from every later pick of this render. The id is embedded in the matcher's source path
    (Footage downloads are named <id>.mp4), so the used-clip filename is mapped back to the
    candidate id it came from. Best-effort by design: an unrecognisable path is skipped."""
    if matcher is None or isinstance(matcher, _CardingMatcher):
        return
    try:
        blacklisted = getattr(matcher, "blacklisted", None)
        accepted = getattr(matcher, "_accepted", None)
        if blacklisted is None or not isinstance(accepted, dict) or not accepted:
            return
        name = Path(part).name
        import re as _re
        for cand_id in accepted:
            if _re.sub(r"[^A-Za-z0-9]+", "_", str(cand_id))[:60] in name or str(cand_id) in name:
                blacklisted.add(cand_id)
                log.info("footage_match: blacklisting rejected source %s", cand_id)
                return
    except Exception as exc:  # noqa: BLE001 - blacklisting is best-effort protection
        log.warning("footage_match: could not blacklist rejected source (%s)", exc)


def _is_cta_segment(seg: dict) -> bool:
    """Sprint 6 (item 2f): True when this segment's whole narration is the follow/subscribe
    appeal (the deterministic CTA the outro pass appends). Its words are never searchable and
    never carded; the render extends the previous picture over it."""
    from .outro import is_appeal
    caption = " ".join(str(seg.get("caption") or seg.get("text") or "").split())
    if not caption:
        return False
    sents = [s for s in re.split(r"(?<=[.!?])\s+", caption) if s.strip()]
    return bool(sents) and all(is_appeal(s) for s in sents)


def _extend_neighbour(idx: int, parts: list[Path], segments: list[dict], orientation: str,
                      style: dict | None, state: "_RenderState", hook_band: int | None,
                      work: Path) -> Path | None:
    """Sprint 6 (item 2c): a slot that would be carded and does NOT hold a scripted card may
    instead EXTEND the previous or next accepted picture, when that keeps the total slot time
    <= MAX_EXTEND_SECONDS. A longer on-topic picture beats a text card: the sprint 5 sample
    carded 4 of 7 slots (31% pictures) while good neighbours sat beside them.

    The neighbour is loop-padded (not stretched) to the slot's exact seconds through the
    same _fit_clip path a short source uses, so duration, fps and timebase stay uniform.
    Returns the new slot file, or None when no usable neighbour exists."""
    sec = max(segments[idx]["end"] - segments[idx]["start"], 1.0) if idx < len(segments) else 0.0
    if sec <= 0 or sec > MAX_EXTEND_SECONDS:
        return None
    import tempfile
    for j in (idx - 1, idx + 1):
        if not (0 <= j < len(parts)) or j == idx or not Path(parts[j]).is_file():
            continue
        if state.last_report_kind(j) not in ("footage", "photo"):
            continue  # only an accepted PICTURE may be extended, never a card/graphic
        out = work / f"seg_{idx:03d}_ext.mp4"
        try:
            with tempfile.TemporaryDirectory(dir=work) as temp:
                part = _fit_clip(Path(parts[j]), sec, orientation, Path(temp) / "ext.mp4")
                shutil.copyfile(part, out)
        except Exception as exc:  # noqa: BLE001 - a failed extension falls back to the card
            log.warning("render: neighbour extension for slot %d failed (%s)", idx, exc)
            out.unlink(missing_ok=True)
            continue
        log.info("render: slot %d extends neighbouring picture %d instead of a card", idx, j)
        return out
    return None


def _build_matcher(claude, footage: Footage, orientation: str, content_id: str | None = None,
                   call_cap: int | None = None) -> "FootageMatch | _CardingMatcher | None":
    """One matcher per render, or None when matching cannot or should not run.

    None for: no Claude client (dry runs), placeholder footage (no real picture to judge), or a
    Footage without the candidate interface (legacy mocks in old callers) - the render then
    keeps its previous behaviour exactly. The call cap is 250 for landscape long renders and
    40 for portrait Shorts. A construction error returns a _CardingMatcher (sprint 2 item H):
    returning None here would silently re-enable unchecked clips, so the broken-matcher render
    cards every footage shot instead."""
    from .footage_match import FootageMatch, LONG_MATCH_CALLS, SHORT_MATCH_CALLS
    if claude is None or getattr(footage, "placeholder", False) \
            or not callable(getattr(footage, "candidates", None)):
        return None
    cap = call_cap if call_cap is not None else (SHORT_MATCH_CALLS if orientation != "landscape" else LONG_MATCH_CALLS)
    try:
        return FootageMatch(claude, footage, content_id=content_id, call_cap=cap)
    except Exception as exc:  # noqa: BLE001 - item H: card, never an unchecked clip
        log.warning("footage matching unavailable for this render (%s: %s); every footage shot will card",
                    type(exc).__name__, exc)
        return _CardingMatcher(f"{type(exc).__name__}: {exc}")


def _render(segments: list[dict], audio: Path, srt: Path, out: Path, orientation: str = "landscape",
            footage: Footage | None = None, music_db: float = -22.0, style: dict | None = None, hook_text: str | None = None,
           sfx_db: float | None = -17.0, timings: list[dict] | None = None, claude=None,
           content_id: str | None = None, topic: str | None = None,
           end_card_text: str | None = None, voice: dict | str | None = None,
           channel_name: str = "") -> Path:
    """segments: [{query, mood, start, end, caption?}] in order, covering the narration.

    `timings` (tts.synthesize output, [{index,start,end,words:[{text,start,end}]}]) switches on
    the word-highlight caption pass: an ASS file where each word's time span shows its 2-3 word
    chunk with that word in the channel accent and the others white. Without usable word
    timings the SRT captions burn exactly as before; when timings are not passed at all, the
    <audio stem>_timings.json tts.synthesize writes next to the audio is used if it exists.

    `claude` (the run's shared client) turns on picture matching for footage segments: each
    shot's candidates are vision-checked against its narration (sprint 1). Without it the
    render keeps the previous footage behaviour.

    `topic` (sprint 2 item B) is the video's title for the ONE footage_plan call: three
    concrete queries per footage segment, cached on disk, every segment its own plan (item L).
    Falls back to hook_text, then the first captions."""
    footage = footage or Footage()
    work = out.parent / f"{out.stem}_work"
    work.mkdir(parents=True, exist_ok=True)
    state = _RenderState()
    # Sprint 5 (item 3): the whole video's planned duration drives the card time budget.
    # Sprint 6 (item 3): the orientation picks the share (12% Shorts / 15% longs) and the
    # single-card cap (2.5 s Shorts); no card may start in the first CARD_FREE_START seconds.
    state.orientation = str(orientation or "")
    state.total_seconds = sum(max(sg["end"] - sg["start"], 1.0) for sg in segments)
    state.slot_seconds = [max(sg["end"] - sg["start"], 1.0) for sg in segments]
    script_all = " ".join(str(s.get("caption") or s.get("text") or "") for s in segments)
    title_all = str(topic or hook_text or (segments[0].get("caption") if segments else ""))[:200]
    matcher = _build_matcher(claude, footage, orientation, content_id)
    # Sprint 1: the matcher needs each segment's narration; compute it once for every segment.
    if matcher is not None:
        segments = [{**seg, "caption": _narration_for(seg, segments, i)} for i, seg in enumerate(segments)]
    # Sprint 2 item B/L: one planning call per video; every footage segment gets its own 3
    # queries (a planned query never repeats another segment's list verbatim). Sprint 4 (A5/A6)
    # also loads the video's reserve queries into the matcher and the planned card phrases.
    if matcher is not None and not isinstance(matcher, _CardingMatcher):
        try:
            from .footage_match import plan_queries, plan_extras
            plans = plan_queries(claude, title_all, script_all, segments, content_id=content_id)
            extras = plan_extras(title_all, script_all, segments)
            state.card_phrases = extras["card_phrases"]
            if not isinstance(matcher, _CardingMatcher) and extras["reserve_queries"]:
                try:
                    matcher.reserve_queries = extras["reserve_queries"]
                except Exception:  # noqa: BLE001 - a legacy matcher without reserves: plans still apply
                    pass
            segments = [{**seg, "planned_queries": plan} for seg, plan in zip(segments, plans + [[]] * len(segments))]
        except Exception as exc:  # noqa: BLE001 - planning is an enhancement: script queries still run
            log.error("footage planning unavailable for this render (%s: %s)", type(exc).__name__, exc)
    # Sprint 1 hook overlap fix: the 2.5 s hook title box must never sit on top of a
    # first-segment graphic. A CARD/TEXT card's text is moved below the hook band; a chart/map/
    # diagram (Pillow or Remotion) cannot move its layout, so that render draws no hook box.
    first_type = shot_type(segments[0].get("query") or "") if segments else "footage"
    if segments and (segments[0].get("card") or segments[0].get("graphic") or segments[0].get("presenter_text")):
        first_type = _typed_seg(segments[0], segments[0].get("query") or "").get("type", first_type)
    movable_card = first_type == "text" or (segments and bool(segments[0].get("card")))
    draw_hook = not (hook_text and orientation != "landscape"
                     and segments and first_type in ("chart", "map", "diagram", "presenter")
                     and not movable_card)
    hook_text_used = hook_text if draw_hook else None
    hook_band = hook_band_px(len(hook_lines_fitted(hook_text_used, style)), _dims(orientation)[1]) \
        if (hook_text_used and orientation != "landscape") else None
    parts = []
    for i, seg in enumerate(segments):
        sec = max(seg["end"] - seg["start"], 1.0)
        # Sprint 6 (item 2f): the trailing follow/subscribe segment is NEVER searched and
        # never carded (a 'FOLLOW FOR SPACE SCIENCE' card shipped in the sprint 5 sample) -
        # it extends the previous accepted picture instead.
        if i > 0 and _is_cta_segment(seg):
            ext = _extend_neighbour(i, parts, segments, orientation, style, state,
                                    hook_band if i == 0 else None, work)
            if ext is not None:
                parts.append(_uniform(ext))
                state.add(i, "footage", seg.get("query") or "", "CTA extends previous picture", sec)
                continue
        parts.append(_fill_slot(seg, sec, orientation, work / f"seg_{i:03d}.mp4", footage, style, matcher,
                                hook_band if i == 0 else None, state, i))
    # Sprint 4 (A1): each segment now carries the query its clip was ACTUALLY chosen for (the
    # matcher may have accepted a planned query rather than the script's own), so the post-cut
    # verify judges the frame against the right query and never rejects a clip for a query it
    # was not chosen for.
    chosen_queries = {r["slot"]: r["query"] for r in state.report if r.get("slot", -1) >= 0}
    if chosen_queries:
        segments = [{**seg, "query": chosen_queries.get(i, seg.get("query"))}
                    for i, seg in enumerate(segments)]
    # Sprint 3 item 0c: verify what is really used, after every segment is cut to its final
    # crop. A rejected stock segment is re-picked once (matcher next candidate / another
    # moment) and re-verified; still bad (or any error) cards the segment.
    if matcher is not None and not isinstance(matcher, _CardingMatcher):
        from .footage_verify import verify_segments, REVERIFY_ROUNDS
        script_text = " ".join(str(s.get("caption") or s.get("text") or "") for s in segments)
        title = str(topic or hook_text or (segments[0].get("caption") if segments else ""))[:200]
        rejects: dict[int, str] = {}
        try:
            rejects = verify_segments(claude, parts, segments, sec_of=lambda i: max(segments[i]["end"] - segments[i]["start"], 1.0),
                                      topic=title, script=script_text, work=work, content_id=content_id)
        except Exception as exc:  # noqa: BLE001 - a broken verify pass must not fail the render
            log.error("footage_verify unavailable (%s: %s); keeping cut segments", type(exc).__name__, exc)
            rejects = {}
        for round_no in range(REVERIFY_ROUNDS + 1):
            if not rejects:
                break
            for i, reason in sorted(rejects.items()):
                seg = segments[i]
                if not _is_stock_shot(seg):
                    continue
                sec = max(seg["end"] - seg["start"], 1.0)
                # Sprint 4 (A4): the rejected source is blacklisted for the rest of this render
                # (a re-pick must never bring the same bad source back for a later slot).
                _blacklist_part(matcher, parts[i])
                if round_no < REVERIFY_ROUNDS:
                    # Sprint 6 (item 2c): a rejected segment is re-picked at least
                    # VERIFY_REPICKS times (different sources; this segment's remaining
                    # matching queries first, then the video's reserves) before any card -
                    # the sprint 5 sample carded 4 of 7 slots after ONE re-pick. Each re-pick
                    # blacklists its own source when it fails, so every attempt is a
                    # different candidate.
                    attempts = 0
                    new_part = None
                    while attempts < VERIFY_REPICKS:
                        attempts += 1
                        log.info("footage_verify: re-picking segment %d, attempt %d/%d (%s)",
                                 i, attempts, VERIFY_REPICKS, reason[:100])
                        try:
                            new_part = _fill_slot(dict(seg, _retry=True), sec, orientation,
                                                  parts[i], footage, style, matcher,
                                                  hook_band if i == 0 else None, state, i)
                        except Exception as exc:  # noqa: BLE001 - a failed re-pick tries the next candidate
                            log.warning("footage_verify: re-pick failed for segment %d: %s", i, exc)
                            new_part = None
                        if new_part is not None and Path(new_part).is_file() and \
                                state.last_report_kind(i) not in ("card",):
                            parts[i] = new_part
                            break
                        _blacklist_part(matcher, parts[i])
                        new_part = None
                    if new_part is not None and Path(new_part).is_file():
                        parts[i] = new_part
                        continue  # will be re-verified in the next round below
                # final fallback: the branded key-words card, never an unverified clip -
                # Sprint 6 (item 2c): a carded slot that does not hold a scripted card first
                # tries to EXTEND a neighbouring accepted picture (<= 6 s) before the card.
                log.info("footage_verify: carding segment %d (%s)", i, reason[:100])
                extended = _extend_neighbour(i, parts, segments, orientation, style, state,
                                             hook_band if i == 0 else None, work)
                if extended is not None:
                    parts[i] = extended
                    state.add(i, "footage", seg.get("query") or "", "extended neighbour over a card", sec)
                    continue
                try:
                    phrase = state.card_phrase(i)
                    bg = state.background_for(orientation, style, parts[i])
                    if phrase:
                        _fallback_card(phrase, sec, orientation, parts[i], style,
                                       hook_band if i == 0 else None, background=bg)
                    else:
                        _fallback_card(card_key_words(seg.get("caption") or seg.get("text") or seg["query"]),
                                       sec, orientation, parts[i], style,
                                       hook_band if i == 0 else None, background=bg)
                    state.add(i, "card", seg.get("query") or "", f"verify card: {reason[:60]}", sec)
                except Exception as exc:  # noqa: BLE001 - a card failure keeps the verified-bad clip out anyway
                    log.warning("footage_verify: card failed for segment %d: %s", i, exc)
            if round_no < REVERIFY_ROUNDS and any(_is_stock_shot(segments[i]) for i in rejects):
                try:
                    rejects = verify_segments(claude, parts, segments,
                                              sec_of=lambda i: max(segments[i]["end"] - segments[i]["start"], 1.0),
                                              topic=title, script=script_text, work=work,
                                              content_id=content_id, call_cap=2)
                except Exception as exc:  # noqa: BLE001 - re-verify failure cards remain handled above
                    log.warning("footage_verify: re-verify failed (%s); keeping current segments", exc)
                    break
            else:
                rejects = {} if round_no >= REVERIFY_ROUNDS else rejects
                if round_no >= REVERIFY_ROUNDS:
                    # the last round's rejects were carded above; nothing further to check
                    rejects = {}
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    visual = work / "visual.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(visual)], check=True)

    # clean frame (no captions) for the thumbnail
    total = sum(max(sg["end"] - sg["start"], 1.0) for sg in segments)
    for i, frac in enumerate((0.08, 0.2, 0.35, 0.5, 0.65, 0.8)):
        clean = out.with_suffix(f".clean{i}.jpg") if i else out.with_suffix(".clean.jpg")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{max(1.0, total * frac):.2f}", "-i", str(visual), "-frames:v", "1", "-q:v", "2", str(clean)], check=True)

    ass = _caption_ass(timings, audio, work, orientation, style)
    if ass is not None:
        # word-highlight pass: the ASS carries its own font (fontsdir) and per-word colour overrides
        cap_path = str(ass.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        log.info("render %s: word-highlight captions (%d events)", out.name,
                 ass.read_text(encoding="utf-8").count("Dialogue:"))
        vf = f"subtitles='{cap_path}'{caption_fontsdir(style)}"
    else:
        srt_path = str(srt.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        vf = f"subtitles='{srt_path}':force_style='{_caption_style(orientation, style)}'{caption_fontsdir(style)}"
    hook = _hook_filter(hook_text_used, work, orientation, style) if hook_text_used else None
    if hook:
        vf = f"{vf},{hook}"
    # Sprint 3 item 3: the follow/subscribe end card over the final beat (1-2 s, after the
    # last caption clears). None when there is no line or the video is too short.
    # Sprint 4 (C): the clean full-frame end card over the last 1.5 s. It is opaque, so it is
    # safe over any final slot and every video keeps it.
    end_card = None
    if end_card_text:
        end_card = _end_card_filter(end_card_text, work, orientation, total, style,
                                    channel_name=str(channel_name or ""))
    if end_card:
        vf = f"{vf},{end_card}"
        log.info("render %s: follow/subscribe end card (last %.1fs)", out.name, END_CARD_SECONDS)
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(visual), "-i", str(audio)]
    music = _music()
    sfx_track = None
    if sfx_db is not None:
        try:
            from .sfx import track
            sfx_track = track(segments, orientation, total, work / "sfx.wav")
        except Exception as exc:  # sound design is optional; never fail a render over it
            log.warning("sfx track skipped: %s", exc)
    mix, n = ["[1:a]"], 1
    filters = []
    from .tts import voice_flag
    duck = voice_flag(voice, "music_duck")
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
        n += 1
        filters.append(f"[{n}:a]volume={music_db}dB[m]")
        if duck:
            # Sprint 3 item 4: music ducks under speech (sidechain from the narration), so the
            # voice stays clear without a blanket lower music level. 6 dB of ducking, fast in,
            # slow out, is gentle enough not to pump on single words.
            filters.append(f"[1:a]asplit=2[voice][sc];[m][sc]sidechaincompress=threshold=0.02:ratio=6:"
                           f"attack=120:release=600[md]")
            mix.append("[md]")
            # the sidechain split consumed [1:a]; the narration enters the mix through [voice]
            mix[0] = "[voice]"
        else:
            mix.append("[m]")
    if sfx_track:
        cmd += ["-i", str(sfx_track)]
        n += 1
        filters.append(f"[{n}:a]volume={sfx_db}dB[s]")
        mix.append("[s]")
    if len(mix) > 1:
        # normalize=0 keeps the narration at full level instead of dividing it by the input count.
        fc = ";".join(filters + [f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:dropout_transition=2:normalize=0,alimiter=limit=0.95[a]"])
        cmd += ["-filter_complex", fc, "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-vf", vf, "-shortest", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    _check_black(out)
    from .qa import freeze_segments
    # Scan the final encode with QA's detector settings. A new candidate may also
    # be static, so each slot has its own bounded retry budget.
    attempts = [0] * len(parts)
    cards = set()
    while freezes := freeze_segments(out):
        from .qa import probe
        offset = 0.0
        for i, seg in enumerate(segments):
            sec = max(seg["end"] - seg["start"], 1.0)
            # Encodes round to frames; accumulated rounding shifts later slots.
            end_offset = offset + probe(parts[i])["duration"]
            if any(start < end_offset and end > offset for start, end in freezes):
                if i in cards:
                    raise RuntimeError(f"render self-check: moving card still frozen in slot {i}")
                if attempts[i] < 3:
                    attempts[i] += 1
                    log.warning("render self-check: freeze overlaps slot %d (%.3f-%.3fs); replacement attempt %d/3",
                                i, offset, end_offset, attempts[i])
                    _fill_slot(dict(seg, _retry=True), sec, orientation, parts[i], footage, style, matcher,
                               hook_band if i == 0 else None, state, i)
                else:
                    log.warning("render self-check: slot %d frozen after 3 replacements; using key-words branded card", i)
                    _background_card(seg.get("caption") or seg.get("text") or seg["query"],
                                     sec, orientation, parts[i], style, top_px=hook_band if i == 0 else None,
                                     keywords=True)
                    cards.add(i)
            offset = end_offset
        if not any(start < offset and end > 0 for start, end in freezes):
            raise RuntimeError("render self-check: freeze outside rendered slots")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                        "-i", str(lst), "-c", "copy", str(visual)], check=True)
        subprocess.run(cmd, check=True)
    shutil.rmtree(work, ignore_errors=True)
    # Sprint 5 (item 4): the honest render report lands next to the video, named per video
    # (<stem>.render_report.json): true seconds per FINAL kind (after every replacement -
    # a scripted_card slot that verify carded reports as 'card'), plus the honest share
    # (video + photo) / total excluding the end card. Below MIN_FOOTAGE_SHARE the render
    # FAILS CLOSED: a video whose time mostly went to cards/charts must not reach
    # QA/publishing as a silent pass (QA's own schema is untouched; the report stays on disk
    # for diagnosis).
    has_end_card = bool(end_card) and total > END_CARD_SECONDS
    total_all, share = state.honest_share(total_excluding=END_CARD_SECONDS if has_end_card else 0.0)
    report = {"slots": state.report, "seconds_by_kind": {k: round(v, 3) for k, v in
                                                          sorted(state.seconds_by_kind().items())},
              "footage_share": round(share, 4),
              "share_basis": "footage+photo seconds / total excluding the end card",
              "total": round(sum(max(sg["end"] - sg["start"], 1.0) for sg in segments), 3),
              "content_id": content_id, "orientation": orientation}
    report_path = out.parent / f"{out.stem}.render_report.json"
    try:
        import json as _json
        report_path.write_text(_json.dumps(report, indent=2, ensure_ascii=False))
    except OSError as exc:
        log.warning("render report could not be written (%s)", exc)
    log.info("render: %s (picture share %.0f%% of %.1fs)", out, share * 100,
             max(0.0, total_all - (END_CARD_SECONDS if has_end_card else 0.0)))
    state.fail_closed(out.name, total_excluding=END_CARD_SECONDS if has_end_card else 0.0)
    return out


def render(segments: list[dict], audio: Path, srt: Path, out: Path, orientation: str = "landscape",
           footage: Footage | None = None, music_db: float = -22.0, style: dict | None = None, hook_text: str | None = None,
           sfx_db: float | None = -17.0, timings: list[dict] | None = None, claude=None,
           content_id: str | None = None, topic: str | None = None,
           end_card_text: str | None = None, voice: dict | str | None = None,
           channel_name: str = "") -> Path:
    try:
        return _render(segments, audio, srt, out, orientation, footage, music_db, style, hook_text, sfx_db, timings, claude, content_id, topic, end_card_text, voice, channel_name)
    finally:
        shutil.rmtree(out.parent / f"{out.stem}_work", ignore_errors=True)


def _graphic_clip(kind: str, spec: str, sec: float, orientation: str, out: Path, style: dict | None = None) -> Path | None:
    """CHART:/MAP: shot as a moving clip (slow push-in, so the freeze detector never fires)."""
    from .graphics import graphic_image
    w, h = _dims(orientation)
    img = graphic_image(kind, spec, (w, h), style)
    if img is None:
        return None
    still = out.with_suffix(".png")
    img.save(still)
    frames = max(1, math.ceil(sec * 30))
    vf = (f"scale={int(w * 1.06)}:{int(h * 1.06)},zoompan=z='1+0.05*on/{frames}':d={frames}:"
          f"x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':s={w}x{h}:fps=30,format=yuv420p")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(still), "-vf", vf,
                    "-frames:v", str(frames), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(out)],
                   check=True, timeout=max(60, sec * 10))
    return out


def apply_shots(segs: list[dict], shots: list | None, fallback_query: str) -> list[dict]:
    """Give each Short segment its own visual from the script's ordered `shots` list: a stock search
    matching that moment, or a typed shot — 'CARD: <words>' text, 'CHART:'/'MAP:' graphics and the
    TIMELINE:/SCALE:/ORBIT:/TEXT:/PRESENTER: kinds. Older scripts without shots keep their single query.

    Sprint 5 (item 3): a CARD/CHART/MAP/TIMELINE spec applies to ONE slot only. When the shots
    list is shorter than the segment list (the sprint 4 long opening had five slots sharing one
    'NO CRATER' card), the overflow slots now take the fallback QUERY, never a repeat of the
    card - a card on every slot read as a glitch and burned the whole card budget."""
    shots = [str(x).strip() for x in (shots or []) if str(x).strip()]
    if not shots:
        return segs
    typed_prefixes = set(PREFIX_TYPES)
    plain = [x for x in shots if x.split(":", 1)[0].strip().upper() not in typed_prefixes] or [fallback_query]
    for i, seg in enumerate(segs):
        if i < len(shots):
            shot = shots[i]
        else:
            # past the end of the list: reuse only FOOTAGE queries - a repeated card, chart or
            # map on later slots reads as a glitch (and one spec must not cover five slots).
            shot = plain[(i - len(shots)) % len(plain)]
        head = shot.split(":", 1)[0].strip().upper()
        if head in typed_prefixes and ":" in shot:
            seg.update(_typed_seg(seg, shot))
            if head == "PRESENTER":
                seg["query"] = seg.get("query") if seg.get("query") not in (None, "", shot) else (seg.get("caption") or "abstract background")
            elif not seg.get("card") and not seg.get("graphic"):
                seg["query"] = shot
        else:
            seg["query"] = shot
            seg["type"] = "footage"
            seg["candidate_queries"] = [fallback_query] if fallback_query and fallback_query != shot else []
    return segs


def segments_from_timings(timings: list[dict], shot_list: list[dict], min_shot: float = 5.0, max_shot: float = 9.0) -> list[dict]:
    """Turn paragraph timings + one query per paragraph into shots no longer than max_shot seconds."""
    q_by_idx = {s["paragraph_index"]: s for s in shot_list}
    segs = []
    for t in timings:
        s = q_by_idx.get(t["index"]) or (shot_list[t["index"] % len(shot_list)] if shot_list else {"query": "abstract technology", "mood": "calm"})
        start, end = t["start"], t["end"]
        # include the inter-paragraph gap in the last shot
        n = max(1, round((end - start) / ((min_shot + max_shot) / 2)))
        step = (end - start) / n
        for k in range(n):
            segs.append({"query": s["query"], "mood": s.get("mood", "calm"), "start": start + k * step, "end": start + (k + 1) * step,
                         "candidate_queries": s.get("candidate_queries", []),
                         "caption": s.get("caption") or " ".join(w["text"] for w in t.get("words", [])
                             if start + k * step <= w["start"] < start + (k + 1) * step)})
    # close gaps so shots are contiguous
    for a, b in zip(segs, segs[1:]):
        a["end"] = b["start"]
    return segs
