"""Render brand assets for the 5 new channels via headless Chrome (HTML/SVG -> PNG)."""
import subprocess, sys, pathlib

FONTS = pathlib.Path('/home/ammaad/Documents/faceless-business/assets/fonts/ofl')
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'out')
OUT.mkdir(parents=True, exist_ok=True)

FONTFACE = f"""
@font-face{{font-family:Mont;src:url(file://{FONTS}/Montserrat-Black.ttf)}}
@font-face{{font-family:MontX;src:url(file://{FONTS}/Montserrat-ExtraBold.ttf)}}
@font-face{{font-family:Pop;src:url(file://{FONTS}/Poppins-ExtraBold.ttf)}}
@font-face{{font-family:Bebas;src:url(file://{FONTS}/BebasNeue-Regular.ttf)}}
@font-face{{font-family:Oswald;src:url(file://{FONTS}/Oswald-Bold.ttf)}}
@font-face{{font-family:Exo;src:url(file://{FONTS}/Exo2-Black.ttf)}}
"""

# ---------- icons (viewBox 0 0 200 200) ----------

def icon_numbers(c):
    a, b, d = c['accent'], c['accent2'], c['ink']
    return f"""
<defs><clipPath id="g"><circle cx="100" cy="100" r="74"/></clipPath></defs>
<circle cx="100" cy="100" r="74" fill="none" stroke="{d}" stroke-width="7"/>
<g clip-path="url(#g)" fill="none" stroke="{d}" stroke-width="4" opacity=".55">
 <ellipse cx="100" cy="100" rx="34" ry="74"/><line x1="100" y1="20" x2="100" y2="180"/>
 <line x1="20" y1="70" x2="180" y2="70"/><line x1="20" y1="130" x2="180" y2="130"/>
</g>
<g clip-path="url(#g)">
 <rect x="52" y="112" width="24" height="80" rx="3" fill="{b}"/>
 <rect x="88" y="84" width="24" height="110" rx="3" fill="{a}"/>
 <rect x="124" y="52" width="24" height="140" rx="3" fill="{d}"/>
</g>
<circle cx="100" cy="100" r="74" fill="none" stroke="{d}" stroke-width="7"/>
<path d="M140 34 l18 -10 l-2 20" fill="none" stroke="{a}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>
"""

def icon_drawn(c):
    d, a = c['ink'], c['accent']
    import math
    teeth = []
    for i in range(10):
        ang = i * 36
        teeth.append(f'<rect x="91" y="30" width="18" height="22" rx="3" transform="rotate({ang} 100 100)"/>')
    return f"""
<defs><filter id="sk"><feTurbulence type="fractalNoise" baseFrequency=".04" numOctaves="2" seed="3"/>
<feDisplacementMap in="SourceGraphic" scale="3.2"/></filter></defs>
<g filter="url(#sk)">
<circle cx="100" cy="100" r="80" fill="none" stroke="{d}" stroke-width="2" stroke-dasharray="6 7" opacity=".6"/>
<line x1="12" y1="100" x2="188" y2="100" stroke="{d}" stroke-width="2" stroke-dasharray="3 6" opacity=".5"/>
<line x1="100" y1="12" x2="100" y2="188" stroke="{d}" stroke-width="2" stroke-dasharray="3 6" opacity=".5"/>
<g fill="none" stroke="{d}" stroke-width="7" stroke-linejoin="round">{''.join(teeth)}</g>
<circle cx="100" cy="100" r="50" fill="{c['bg']}" stroke="{d}" stroke-width="7"/>
<circle cx="100" cy="100" r="19" fill="none" stroke="{a}" stroke-width="7"/>
<path d="M128 150 L170 108 L182 120 L140 162 L124 166 Z" fill="{a}" stroke="{d}" stroke-width="5" stroke-linejoin="round"/>
<path d="M124 166 l4 -16 l12 12 z" fill="{d}"/>
</g>
"""

def icon_powers(c):
    a, b, d = c['accent'], c['accent2'], c['ink']
    rays = ''.join(f'<line x1="100" y1="14" x2="100" y2="30" transform="rotate({r} 100 100)"/>' for r in range(-60, 61, 20))
    return f"""
<defs><radialGradient id="ir" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{b}"/><stop offset="1" stop-color="{a}"/></radialGradient></defs>
<g stroke="{a}" stroke-width="6" stroke-linecap="round">{rays}</g>
<path d="M18 104 Q100 26 182 104 Q100 182 18 104 Z" fill="none" stroke="{d}" stroke-width="8" stroke-linejoin="round"/>
<circle cx="100" cy="104" r="40" fill="url(#ir)"/>
<path d="M100 72 Q112 104 100 136 Q88 104 100 72 Z" fill="{c['bg']}"/>
<circle cx="114" cy="90" r="7" fill="{d}" opacity=".9"/>
"""

def icon_began(c):
    a, d = c['accent'], c['ink']
    return f"""
<g fill="none" stroke="{d}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round">
<line x1="52" y1="24" x2="148" y2="24"/><line x1="52" y1="176" x2="148" y2="176"/>
<path d="M62 24 C62 74 96 82 96 100 C96 118 62 126 62 176"/>
<path d="M138 24 C138 74 104 82 104 100 C104 118 138 126 138 176"/>
</g>
<path d="M74 52 L126 52 C122 70 104 80 100 92 C96 80 78 70 74 52 Z" fill="{a}"/>
<line x1="100" y1="100" x2="100" y2="140" stroke="{a}" stroke-width="3" stroke-dasharray="4 5"/>
<path d="M70 168 C78 150 92 144 100 144 C108 144 122 150 130 168 Z" fill="{a}"/>
<path d="M100 146 c-2 -10 -12 -14 -18 -12 c4 8 10 12 18 12 z M100 146 c2 -12 12 -16 20 -14 c-4 9 -11 13 -20 14 z" fill="{d}"/>
"""

def icon_islam(c):
    a, d = c['accent2'], c['ink']
    import math
    def star(r1, r2, n=8, rot=0):
        pts = []
        for i in range(2 * n):
            r = r1 if i % 2 == 0 else r2
            t = math.radians(rot + i * 180 / n - 90)
            pts.append(f'{100 + r * math.cos(t):.2f},{100 + r * math.sin(t):.2f}')
        return ' '.join(pts)
    return f"""
<rect x="44" y="44" width="112" height="112" fill="none" stroke="{a}" stroke-width="6"/>
<rect x="44" y="44" width="112" height="112" fill="none" stroke="{a}" stroke-width="6" transform="rotate(45 100 100)"/>
<polygon points="{star(66, 54, 8, 22.5)}" fill="none" stroke="{a}" stroke-width="0"/>
<circle cx="100" cy="100" r="44" fill="{c['bg']}" stroke="{a}" stroke-width="4"/>
<path d="M78 134 L78 98 C78 80 92 70 100 62 C108 70 122 80 122 98 L122 134 Z" fill="{a}"/>
<path d="M88 134 L88 102 C88 92 95 86 100 82 C105 86 112 92 112 102 L112 134 Z" fill="{c['bg']}"/>
<circle cx="100" cy="112" r="0"/>
<line x1="70" y1="134" x2="130" y2="134" stroke="{a}" stroke-width="5" stroke-linecap="round"/>
"""


def icon_escape(c):
    a, d = c['accent'], c['ink']
    return f"""
<defs><linearGradient id="tr" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="{a}" stop-opacity="0"/><stop offset="1" stop-color="{a}"/></linearGradient>
<clipPath id="pl"><circle cx="100" cy="100" r="78"/></clipPath></defs>
<circle cx="100" cy="100" r="78" fill="none" stroke="{d}" stroke-width="6"/>
<g clip-path="url(#pl)"><ellipse cx="100" cy="196" rx="120" ry="62" fill="{a}" opacity=".18"/>
<ellipse cx="100" cy="196" rx="120" ry="62" fill="none" stroke="{a}" stroke-width="5"/></g>
<path d="M44 150 C80 140 120 100 146 54" fill="none" stroke="url(#tr)" stroke-width="9" stroke-linecap="round"/>
<g transform="translate(150 48) rotate(32)">
 <path d="M0 -26 C9 -16 10 0 8 14 L-8 14 C-10 0 -9 -16 0 -26 Z" fill="{d}"/>
 <path d="M-8 6 L-15 18 L-8 15 Z M8 6 L15 18 L8 15 Z" fill="{d}"/>
 <circle cx="0" cy="-6" r="3.5" fill="{c['bg']}"/>
 <path d="M-5 16 L0 28 L5 16 Z" fill="{a}"/>
</g>
<circle cx="62" cy="58" r="3" fill="{d}"/><circle cx="84" cy="40" r="2" fill="{d}" opacity=".7"/><circle cx="56" cy="90" r="2" fill="{d}" opacity=".6"/>
"""

def icon_tongues(c):
    a, d = c['accent'], c['ink']
    return f"""
<path d="M28 40 h96 a14 14 0 0 1 14 14 v50 a14 14 0 0 1 -14 14 h-58 l-22 20 v-20 h-16 a14 14 0 0 1 -14 -14 v-50 a14 14 0 0 1 14 -14 z" fill="{a}"/>
<path d="M88 86 h86 a12 12 0 0 1 12 12 v48 a12 12 0 0 1 -12 12 h-12 v18 l-20 -18 h-54 a12 12 0 0 1 -12 -12 v-48 a12 12 0 0 1 12 -12 z" fill="{c['bg']}" stroke="{d}" stroke-width="6"/>
<text x="66" y="84" text-anchor="middle" font-family="Pop" font-size="38" fill="{c['bg']}">Aa</text>
<text x="131" y="140" text-anchor="middle" font-family="'Noto Sans CJK SC',sans-serif" font-weight="900" font-size="44" fill="{d}">文</text>
"""

def rgb(t): return '#%02x%02x%02x' % tuple(t)

CH = {
 'worldinnumbers': dict(name='World in Numbers', lines=['WORLD IN', 'NUMBERS'], icon=icon_numbers,
     bg='#0A1816', bg2='#12302b', ink='#F1FBF7', accent=rgb([52,211,153]), accent2='#FBBF24', font='Mont',
     tag='Countries, prices and sizes compared in one minute, with real numbers.',
     handle='@worldinnumbersexplained', cadence='NEW SHORTS DAILY', pattern='grid'),
 'howitworksdrawn': dict(name='How It Works, Drawn', lines=['HOW IT WORKS,', 'DRAWN'], icon=icon_drawn,
     bg='#1C120A', bg2='#2e1e11', ink='#FFF4E6', accent=rgb([251,146,60]), accent2=rgb([251,146,60]), font='Pop',
     tag='The science of everyday things, drawn so it clicks in a minute.',
     handle='@howitworksdrawn', cadence='NEW SHORTS DAILY', pattern='blueprint'),
 'hiddenpowers': dict(name='Hidden Powers', lines=['HIDDEN', 'POWERS'], icon=icon_powers,
     bg='#180A1E', bg2='#2c1238', ink='#FDF4FF', accent=rgb([232,121,249]), accent2='#A3E635', font='Exo',
     tag='Animal superpowers and the tricks your own brain plays on you.',
     handle='@hiddenpowersdaily', cadence='NEW SHORTS DAILY', pattern='glow'),
 'whereitallbegan': dict(name='Where It All Began', lines=['WHERE IT', 'ALL BEGAN'], icon=icon_began,
     bg='#1A1408', bg2='#2e2410', ink='#FBF3DC', accent=rgb([250,204,21]), accent2=rgb([250,204,21]), font='Serif',
     tag='The real origins of words, events and things everyone gets wrong.',
     handle='@whereitallbegandaily', cadence='NEW SHORTS DAILY', pattern='paper'),
 'islamheritage': dict(name='Islam Heritage Daily', lines=['ISLAM HERITAGE', 'DAILY'], icon=icon_islam,
     bg='#081A1C', bg2='#0d2b2e', ink='#FBF6E9', accent=rgb([45,212,191]), accent2='#D9B45A', font='Serif',
     tag='Islamic history, scholars, places and good manners, told with sources.',
     handle='@islamheritagedaily', cadence='NEW SHORTS DAILY', pattern='girih'),
 'escapevelocity': dict(name='Escape Velocity', lines=['ESCAPE', 'VELOCITY'], icon=icon_escape,
     bg='#04070E', bg2='#0b1630', ink='#F0FBFF', accent=rgb([34,211,238]), accent2=rgb([34,211,238]), font='Exo',
     tag='Launches, missions and the science that gets us off this rock.',
     handle='@escapevelocitydaily', cadence='NEW VIDEOS EVERY WEEK', pattern='stars'),
 'tentongues': dict(name='Ten Tongues', lines=['TEN', 'TONGUES'], icon=icon_tongues,
     bg='#140E24', bg2='#251a42', ink='#F5F3FF', accent=rgb([167,139,250]), accent2=rgb([167,139,250]), font='Pop',
     tag='One everyday English word a day, taught in ten languages.',
     handle='@tentongues', cadence='A NEW WORD EVERY DAY', pattern='glyphs'),
}

def fontcss(c):
    return {'Serif': "'Noto Serif Display',serif;font-weight:800", 'Mont': 'Mont', 'Pop': 'Pop', 'Exo': 'Exo'}[c['font']]

def pattern(c, w, h):
    p = c['pattern']; ink = c['ink']; a = c['accent']
    if p == 'grid':
        return f"""<defs><pattern id="pg" width="80" height="80" patternUnits="userSpaceOnUse"><path d="M80 0H0V80" fill="none" stroke="{ink}" stroke-opacity=".06" stroke-width="2"/></pattern>
<radialGradient id="rg" cx=".5" cy=".45" r=".7"><stop offset="0" stop-color="{c['bg2']}"/><stop offset="1" stop-color="{c['bg']}"/></radialGradient></defs>
<rect width="{w}" height="{h}" fill="url(#rg)"/><rect width="{w}" height="{h}" fill="url(#pg)"/>"""
    if p == 'blueprint':
        return f"""<defs><pattern id="ps" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" fill="none" stroke="#fff" stroke-opacity=".07" stroke-width="1.5"/></pattern>
<pattern id="pl" width="120" height="120" patternUnits="userSpaceOnUse"><path d="M120 0H0V120" fill="none" stroke="#fff" stroke-opacity=".13" stroke-width="2.5"/></pattern>
<radialGradient id="rg" cx=".5" cy=".45" r=".75"><stop offset="0" stop-color="{c['bg']}"/><stop offset="1" stop-color="{c['bg2']}"/></radialGradient></defs>
<rect width="{w}" height="{h}" fill="url(#rg)"/><rect width="{w}" height="{h}" fill="url(#ps)"/><rect width="{w}" height="{h}" fill="url(#pl)"/>"""
    if p == 'glow':
        return f"""<defs><radialGradient id="rg" cx=".5" cy=".5" r=".6"><stop offset="0" stop-color="{c['bg2']}"/><stop offset="1" stop-color="{c['bg']}"/></radialGradient>
<radialGradient id="g1" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{a}" stop-opacity=".35"/><stop offset="1" stop-color="{a}" stop-opacity="0"/></radialGradient>
<radialGradient id="g2" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{c['accent2']}" stop-opacity=".18"/><stop offset="1" stop-color="{c['accent2']}" stop-opacity="0"/></radialGradient></defs>
<rect width="{w}" height="{h}" fill="url(#rg)"/>
<ellipse cx="{w*.3}" cy="{h*.4}" rx="{w*.35}" ry="{h*.5}" fill="url(#g1)"/><ellipse cx="{w*.75}" cy="{h*.65}" rx="{w*.3}" ry="{h*.45}" fill="url(#g2)"/>"""
    if p == 'paper':
        return f"""<defs><filter id="pn"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="7"/><feColorMatrix values="0 0 0 0 .95 0 0 0 0 .85 0 0 0 0 .6 0 0 0 .08 0"/></filter>
<radialGradient id="rg" cx=".5" cy=".45" r=".75"><stop offset="0" stop-color="{c['bg2']}"/><stop offset="1" stop-color="{c['bg']}"/></radialGradient></defs>
<rect width="{w}" height="{h}" fill="url(#rg)"/><rect width="{w}" height="{h}" filter="url(#pn)"/>"""
    if p == 'stars':
        import random; r=random.Random(5)
        dots=''.join(f'<circle cx="{r.random()*w:.0f}" cy="{r.random()*h:.0f}" r="{r.choice([1,1,1.5,2,2.5])*w/1000:.2f}" fill="#fff" opacity="{r.uniform(.25,.9):.2f}"/>' for _ in range(int(w*h/9000)))
        return f"""<defs><radialGradient id="rg" cx=".5" cy=".55" r=".7"><stop offset="0" stop-color="{c['bg2']}"/><stop offset="1" stop-color="{c['bg']}"/></radialGradient></defs>
<rect width="{w}" height="{h}" fill="url(#rg)"/>{dots}"""
    if p == 'glyphs':
        import random; r=random.Random(3)
        gl=['A','文','अ','ع','ñ','é','Я','あ','ç','ب','ã','字']
        t=''.join(f'<text x="{r.random()*w:.0f}" y="{r.random()*h:.0f}" font-size="{r.uniform(.04,.09)*min(w,h)*1.6:.0f}" fill="{a}" opacity="{r.uniform(.05,.12):.2f}" font-family="Pop,\'Noto Sans CJK SC\',\'Noto Sans Devanagari\',\'Noto Sans Arabic\',sans-serif">{r.choice(gl)}</text>' for _ in range(int(w*h/40000)+8))
        return f"""<defs><radialGradient id="rg" cx=".5" cy=".5" r=".7"><stop offset="0" stop-color="{c['bg2']}"/><stop offset="1" stop-color="{c['bg']}"/></radialGradient></defs>
<rect width="{w}" height="{h}" fill="url(#rg)"/>{t}"""
    if p == 'girih':
        tile = 140
        return f"""<defs><pattern id="gp" width="{tile}" height="{tile}" patternUnits="userSpaceOnUse">
<g fill="none" stroke="{a}" stroke-opacity=".10" stroke-width="2">
<rect x="35" y="35" width="70" height="70"/><rect x="35" y="35" width="70" height="70" transform="rotate(45 70 70)"/>
<path d="M0 0L35 35M140 0L105 35M0 140L35 105M140 140L105 105"/></g></pattern>
<radialGradient id="rg" cx=".5" cy=".45" r=".75"><stop offset="0" stop-color="{c['bg']}"/><stop offset="1" stop-color="{c['bg2']}"/></radialGradient></defs>
<rect width="{w}" height="{h}" fill="url(#rg)"/><rect width="{w}" height="{h}" fill="url(#gp)"/>"""

def page(w, h, body):
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{FONTFACE}
html,body{{margin:0;width:{w}px;height:{h}px;overflow:hidden}} .abs{{position:absolute;inset:0}}</style></head>
<body><div style="position:relative;width:{w}px;height:{h}px">{body}</div></body></html>"""

def svg(w, h, inner, cls='abs'):
    return f'<svg class="{cls}" width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">{inner}</svg>'

def avatar(c, s=800):
    icon = f'<g transform="translate({s*.2},{s*.2}) scale({s*.6/200})">{c["icon"](c)}</g>'
    return page(s, s, svg(s, s, pattern(c, s, s) + icon))

def title_html(c, size, align='left', color=None):
    color = color or c['ink']
    l1, l2 = c['lines']
    return (f'<div style="font-family:{fontcss(c)};color:{color};font-size:{size}px;line-height:.98;letter-spacing:.01em;text-align:{align}">'
            f'{l1}<br><span style="color:{c["accent"]}">{l2}</span></div>')

def banner(c, w=2560, h=1440):
    # safe area for all devices: 1546x423 centred
    icon_px = 380
    icon = svg(icon_px, icon_px, f'<g transform="scale({icon_px/200})">{c["icon"](c)}</g>', cls='')
    body = svg(w, h, pattern(c, w, h)) + f"""
<div class="abs" style="display:flex;align-items:center;justify-content:center;gap:54px">
 {icon}
 <div style="max-width:1250px">
  {title_html(c, 130)}
  <div style="font-family:MontX;color:{c['ink']};opacity:.85;font-size:38px;margin-top:22px;line-height:1.25">{c['tag']}</div>
  <div style="font-family:Mont;color:{c['accent']};font-size:30px;letter-spacing:.18em;margin-top:18px">{c['cadence']}</div>
 </div>
</div>"""
    return page(w, h, body)

def cover(c, w=1640, h=624):
    icon_px = 300
    icon = svg(icon_px, icon_px, f'<g transform="scale({icon_px/200})">{c["icon"](c)}</g>', cls='')
    body = svg(w, h, pattern(c, w, h)) + f"""
<div class="abs" style="display:flex;align-items:center;justify-content:center;gap:50px;padding-top:0">
 {icon}<div style="max-width:950px">{title_html(c, 104)}
 <div style="font-family:MontX;color:{c['ink']};opacity:.85;font-size:32px;margin-top:18px;line-height:1.25">{c['tag']}</div></div></div>"""
    return page(w, h, body)

def card(c, s=1080):
    icon = svg(420, 420, f'<g transform="scale(2.1)">{c["icon"](c)}</g>', cls='')
    body = svg(s, s, pattern(c, s, s)) + f"""
<div class="abs" style="display:flex;flex-direction:column;align-items:center;justify-content:center;gap:30px;text-align:center;padding:0 90px">
 {icon}{title_html(c, 104, 'center')}
 <div style="font-family:MontX;color:{c['ink']};opacity:.85;font-size:36px;line-height:1.3">{c['tag']}</div>
 <div style="font-family:Mont;color:{c['accent']};font-size:30px;letter-spacing:.14em">{c['handle']}</div></div>"""
    return page(s, s, body)

def watermark(c, s=150):
    icon = f'<g transform="translate(10,10) scale({(s-20)/200})">{c["icon"](c)}</g>'
    return page(s, s, svg(s, s, f'<circle cx="{s/2}" cy="{s/2}" r="{s/2}" fill="{c["bg"]}"/>' + icon))

def shoot(html, path, w, h):
    tmp = path.with_suffix('.html'); tmp.write_text(html)
    subprocess.run(['google-chrome', '--headless=new', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files',
                    f'--window-size={w},{h}', f'--screenshot={path}', '--default-background-color=00000000',
                    '--virtual-time-budget=3000', f'file://{tmp}'], check=True, capture_output=True)
    tmp.unlink()

if __name__ == '__main__':
    keys = sys.argv[2:] or list(CH)
    for k in keys:
        c = CH[k]; d = OUT / k; d.mkdir(exist_ok=True)
        shoot(avatar(c), d / 'avatar-800.png', 800, 800)
        shoot(banner(c), d / 'youtube-banner-2560x1440.png', 2560, 1440)
        shoot(cover(c), d / 'facebook-cover-1640x624.png', 1640, 624)
        shoot(card(c), d / 'profile-card-1080.png', 1080, 1080)
        shoot(watermark(c), d / 'watermark-150.png', 150, 150)
        print('ok', k)
