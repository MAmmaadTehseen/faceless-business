"""Typographic word cards for the words channel: PNG stills rendered with Pillow + raqm.

No stock footage. Each card is a dark background, a language colour bar, the word in its native
script, the romanisation and IPA, then optional lines (example sentence, memory hook). Fonts are
Noto per script when installed; missing fonts fall back to the channel font, which only covers Latin
and Cyrillic, so the workflow installs fonts-noto-core/cjk/extra.
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

from .common import ASSETS_DIR, log

LATIN = ASSETS_DIR / "fonts" / "DejaVuSans-Bold.ttf"
FONT_DIRS = [Path("/usr/share/fonts"), Path.home() / ".fonts", Path.home() / ".local/share/fonts", ASSETS_DIR / "fonts"]
# Preferred font file name stems per script, in order.
SCRIPT_FONTS = {
    "latin": ["NotoSans-Bold", "DejaVuSans-Bold"],
    "cyrillic": ["NotoSans-Bold", "DejaVuSans-Bold"],
    "devanagari": ["NotoSansDevanagari-Bold", "NotoSansDevanagari-Regular", "NotoSansDevanagari"],
    "bengali": ["NotoSansBengali-Bold", "NotoSansBengali-Regular", "NotoSansBengali"],
    "arabic": ["NotoNaskhArabic-Bold", "NotoSansArabic-Bold", "NotoSansArabic-Regular", "NotoSansArabic"],
    "nastaliq": ["NotoNastaliqUrdu-Bold", "NotoNastaliqUrdu-Regular", "NotoNastaliqUrdu", "NotoNaskhArabic-Bold", "NotoSansArabic-Bold", "NotoSansArabic"],
    "cjk": ["NotoSansCJK-Bold", "NotoSansCJKsc-Bold", "NotoSansCJK-Regular", "NotoSansCJKjp-Bold", "NotoSansSC-Bold", "NotoSansJP-Bold"],
}
_FOUND: dict[str, Path | None] = {}


def font_path(script: str) -> Path:
    if script in _FOUND:
        return _FOUND[script] or LATIN
    found = None
    for stem in SCRIPT_FONTS.get(script, SCRIPT_FONTS["latin"]):
        for base in FONT_DIRS:
            if not base.exists():
                continue
            hits = sorted(base.rglob(stem + ".ttf")) + sorted(base.rglob(stem + ".otf")) + sorted(base.rglob(stem + ".ttc"))
            if hits:
                found = hits[0]
                break
        if found:
            break
    if not found and script not in ("latin", "cyrillic"):
        log.warning("cards: no font for script %r; falling back to %s (glyphs may be missing)", script, LATIN.name)
    _FOUND[script] = found
    return found or LATIN


def font(script: str, size: int) -> ImageFont.FreeTypeFont:
    path = font_path(script)
    try:
        return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM if features.check_feature("raqm") else ImageFont.Layout.BASIC)
    except OSError:
        return ImageFont.truetype(str(LATIN), size)


# Unicode ranges -> script key (matches SCRIPT_FONTS). Model-written English text may quote native
# script (a Mandarin note ending "... traditional characters: 學習."), and rendering that with the
# Latin font draws tofu boxes, which QA correctly blocks (words run 1965, 2026-12-01).
_SCRIPT_RANGES: tuple[tuple[int, int, str], ...] = (
    (0x1100, 0x11FF, "cjk"),        # Hangul Jamo
    (0x2E80, 0x9FFF, "cjk"),        # CJK radicals..CJK Unified Ideographs
    (0xA960, 0xA97F, "cjk"),        # Hangul syllables A
    (0xAC00, 0xD7FF, "cjk"),        # Hangul syllables
    (0xF900, 0xFAFF, "cjk"),        # CJK compatibility ideographs
    (0xFE30, 0xFE4F, "cjk"),        # CJK compatibility forms
    (0xFF00, 0xFF60, "cjk"),        # fullwidth forms
    (0x20000, 0x2FFFF, "cjk"),      # CJK ext B..F
    (0x0900, 0x097F, "devanagari"),
    (0x0980, 0x09FF, "bengali"),
    (0x0400, 0x04FF, "cyrillic"),
    (0x0600, 0x06FF, "arabic"),
    (0x0750, 0x077F, "arabic"),
    (0xFB50, 0xFDFF, "arabic"),
    (0xFE70, 0xFEFF, "arabic"),
)


def script_of(text: str) -> str:
    """Dominant non-Latin script in text; "latin" when text is Latin-only or empty."""
    for ch in text:
        cp = ord(ch)
        for lo, hi, script in _SCRIPT_RANGES:
            if lo <= cp <= hi:
                return script
    return "latin"


def runs(text: str) -> list[tuple[str, str]]:
    """Split text into (chunk, script) runs so each is drawn with a font that covers it."""
    out: list[tuple[str, str]] = []
    for ch in text:
        script = script_of(ch)
        if out and out[-1][1] == script:
            out[-1] = (out[-1][0] + ch, script)
        else:
            out.append((ch, script))
    return [(chunk, script) for chunk, script in out if chunk]


def _direction(script: str) -> str | None:
    return "rtl" if script in ("arabic", "nastaliq") else None


def _fit(draw: ImageDraw.ImageDraw, text: str, script: str, max_w: int, size: int, min_size: int = 28) -> ImageFont.FreeTypeFont:
    while size > min_size:
        f = font(script, size)
        if draw.textlength(text, font=f, direction=_direction(script)) <= max_w:
            return f
        size = int(size * 0.9)
    return font(script, min_size)


def line_height(script: str, size_px: int) -> int:
    """Vertical step for one wrapped line of `script` (sprint 2 item J): nastaliq needs 2.0x
    (tall vertical swings), every other script 1.45x. The height budget and the drawing loop
    both use this, so an Urdu line can never overflow the reserved space."""
    return int(size_px * (2.0 if script == "nastaliq" else 1.45))


def draw_line(draw: ImageDraw.ImageDraw, xy: tuple[int, int], line: str, size_px: int,
              fill, anchor: str = "la") -> float:
    """Measure AND draw one mixed-script line, each run in its own font (sprint 2 item J).

    Shared by the wrap/height pass and the drawing pass, so what was measured is exactly what
    is drawn: run fonts, widths and the per-script vertical step live in one place. Returns
    the line's total width."""
    x, y = xy
    for chunk, cscript in runs(line):
        f = font(cscript, size_px)
        _text(draw, (x, y), chunk, f, fill, cscript, anchor)
        x += draw.textlength(chunk, font=f, direction=_direction(cscript))
    return x - xy[0]


def wrap_line(draw: ImageDraw.ImageDraw, text: str, size_px: int, max_w: int,
              script: str = "latin") -> list[tuple[str, str]]:
    """Wrap `text` into (line, script) pieces that fit max_w; `script` is the line's own tag
    (from the caller's lines=[(text, script)]), used for its vertical step and RTL direction.

    Sprint 2 item J: widths are measured per script run at the size the line will draw at, and
    a long unbreakable run (CJK/Arabic have no spaces) is hard-broken, never overflowed."""
    width = lambda s: _runs_width(draw, s, size_px)  # noqa: E731
    words, lines, cur = str(text).split(), [], ""
    for wd in words:
        cand = (cur + " " + wd).strip()
        if width(cand) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    if not lines:
        return [(str(text), script)] if str(text) else []
    out: list[str] = []
    for line in lines:
        while width(line) > max_w and len(line) > 4:
            keep = max(4, len(line) // 2)
            while keep > 1 and width(line[:keep]) > max_w:
                keep -= 1
            out.append(line[:keep])
            line = line[keep:]
        if line:
            out.append(line)
    return [(line, script) for line in out]


def _runs_width(draw: ImageDraw.ImageDraw, text: str, size_px: int) -> float:
    """Width of a mixed-script line as render_card draws it: each run with its own font."""
    return sum(draw.textlength(chunk, font=font(script, size_px), direction=_direction(script))
               for chunk, script in runs(text))


def _text(draw, xy, text, f, fill, script="latin", anchor="la"):
    kw = {"direction": _direction(script)} if _direction(script) and features.check_feature("raqm") else {}
    draw.text(xy, text, font=f, fill=fill, anchor=anchor, **kw)


def render_card(out: Path, *, size: tuple[int, int], bg: tuple, accent: tuple, colour: tuple,
                kicker: str, headline: str, headline_script: str = "latin", sub: str = "",
                sub2: str = "", lines: list[tuple[str, str]] | None = None, footer: str = "",
                chips: list[tuple[str, str]] | None = None, headline_scale: float = 1.0) -> Path:
    """Draw one card. lines = [(text, script)] paragraphs beneath the headline block, shrunk to fit
    above the caption area; chips = [(text, script)] short items drawn inline on one row."""
    w, h = size
    portrait = h > w
    img = Image.new("RGB", size, tuple(bg))
    # Soft diagonal glow in the language colour so cards are never flat black (QA black-frame check).
    glow = Image.new("RGB", size, tuple(bg))
    gd = ImageDraw.Draw(glow)
    for i in range(0, max(w, h), 8):
        t = i / max(w, h)
        c = tuple(int(bg[k] + (colour[k] - bg[k]) * 0.22 * (1 - t)) for k in range(3))
        gd.line([(0, i), (i, 0)], fill=c, width=9)
    img = Image.blend(img, glow, 0.9)
    d = ImageDraw.Draw(img)
    bar = max(10, h // 54)
    d.rectangle((0, 0, w, bar), fill=tuple(colour))
    margin = int(w * 0.07)
    max_w = w - 2 * margin
    # Burned captions: the renderer's SRT captions sit around 46-62 percent of the height on a
    # portrait card (libass scales MarginV 110 by 1920/288) and lower on landscape; card text
    # stays out of that band (sprint 1: captions must not cover card text).
    portrait = h > w
    caption_band = (0.64, 0.09) if portrait else (0.67, 0.24)
    bottom = h - int(h * caption_band[1])
    caption_band_end = int(h * caption_band[0])
    y = bar + int(h * (0.06 if portrait else 0.07))
    kf = font("latin", int(h * (0.024 if portrait else 0.034)))
    _text(d, (margin, y), kicker.upper(), kf, tuple(accent))
    if footer and d.textlength(kicker.upper(), font=kf) + d.textlength(footer, font=kf) + int(w * 0.04) <= max_w:
        _text(d, (w - margin, y), footer, kf, (150, 150, 170), anchor="ra")
    elif footer:
        # Narrow cards: the footer sits just above the caption area instead, shrunk to fit the
        # card width (the 54-char tagline at the kicker size ran off the right edge; QA blocked
        # fire-short-08/09 twice on 2026-11-30).
        ff = _fit(d, footer, "latin", max_w, kf.size)
        _text(d, (margin, h - int(margin * 1.3)), footer, ff, (150, 150, 170), anchor="ld")
    y += int(kf.size * 2.2)
    hf = _fit(d, headline, headline_script, max_w, int(h * (0.16 if portrait else 0.26) * headline_scale))
    # Nastaliq needs extra vertical room for its descenders.
    box = d.textbbox((margin, y), headline, font=hf, anchor="la")
    extra = int(hf.size * (0.6 if headline_script == "nastaliq" else 0.15))
    _text(d, (margin, y), headline, hf, (255, 255, 255), headline_script)
    y = box[3] + extra + int(h * 0.02)
    if sub:
        sf = _fit(d, sub, "latin", max_w, int(h * (0.06 if portrait else 0.085)))
        _text(d, (margin, y), sub, sf, tuple(colour))
        y += int(sf.size * 1.35)
    if sub2:
        s2 = _fit(d, sub2, "latin", max_w, int(h * (0.036 if portrait else 0.05)))
        _text(d, (margin, y), sub2, s2, (200, 200, 215))
        y += int(s2.size * 1.6)
    if chips:
        cf = font("latin", int(h * (0.036 if portrait else 0.05)))
        x = margin
        row = int(cf.size * 1.7)
        for i, (text, script) in enumerate(chips):
            f = font(script, cf.size)
            sep = d.textlength(" · ", font=cf) if x > margin else 0
            width = d.textlength(text, font=f, direction=_direction(script))
            if x > margin and x + sep + width > w - margin:
                x, y = margin, y + row
                sep = 0
            if sep:
                _text(d, (x, y), " · ", cf, (150, 150, 170))
                x += sep
            _text(d, (x, y), text, f, (235, 235, 245), script)
            x += width
        y += row
    y += int(h * 0.02)
    if lines and portrait:
        y = max(y, caption_band_end)
    if lines:
        # Every line renders per script run through the shared draw_line/line_height pair
        # (item J): the height budget and the drawing both measure each run in its own font
        # and both use the nastaliq 2.0x step, so Urdu lines fit the reserved space and a
        # Devanagari hook quoting Urdu or a Mandarin note quoting Latin never draws tofu boxes.
        size_px = int(h * (0.04 if portrait else 0.05))
        while True:
            heights = []
            for text, script in lines:
                wrapped = wrap_line(d, text, size_px, max_w, script)
                heights.append(sum(line_height(s, size_px) for _, s in wrapped) + int(size_px * 0.4))
            if y + sum(heights) <= bottom or size_px <= int(h * 0.024):
                break
            size_px = int(size_px * 0.92)
        for text, script in lines:
            for line, line_script in wrap_line(d, text, size_px, max_w, script):
                draw_line(d, (margin, y), line, size_px, (235, 235, 245))
                y += line_height(line_script, size_px)
            y += int(size_px * 0.4)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG")
    return out


def card_clip(png: Path, sec: float, out: Path, orientation: str = "landscape") -> Path:
    """A still card becomes a slowly zooming 30 fps clip so freeze detectors see motion."""
    w, h = (1920, 1080) if orientation == "landscape" else (1080, 1920)
    frames = max(1, math.ceil(sec * 30))
    # A slow breathing zoom with a gentle drift: every frame differs by a pixel or two, so the
    # freeze detector (-60 dB) never sees a still, however long the card stays up.
    vf = (f"scale={w * 2}:{h * 2}:flags=lanczos,"
          f"zoompan=z='1.045+0.04*sin(on/19)':d={frames}:"
          f"x='iw/2-iw/zoom/2+{w // 40}*sin(on/31)':y='ih/2-ih/zoom/2+{h // 60}*cos(on/23)':"
          f"s={w}x{h}:fps=30,format=yuv420p")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(png), "-vf", vf,
                    "-frames:v", str(frames), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(out)],
                   check=True, timeout=max(60, sec * 20))
    return out
