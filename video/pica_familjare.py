"""JUMMY – video story për Combo Pica Familjare (1080x1920).

Përdorimi:
  python3 pica_familjare.py ASSETS_DIR OUT.mp4 [FPS]
ASSETS_DIR duhet të ketë: poster.png (posteri origjinal 1400x1750), bottle.png (shishja pa sfond),
Logo.webp, M900i.ttf, M900.ttf, M800.ttf (Montserrat).
"""
import math
import os
import random
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

A = sys.argv[1] if len(sys.argv) > 1 else '.'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'out.mp4'
FPS = int(sys.argv[3]) if len(sys.argv) > 3 else 60
W, H = 1080, 1920
DUR = 11.0
N = int(DUR * FPS)

RED = (230, 0, 18)
DARK = (122, 0, 8)
YEL = (255, 193, 46)
BROWN = (58, 29, 0)
WHITE = (255, 255, 255)
CHEESE = (252, 214, 122)

# pizza geometry in the poster
PCX, PCY, PR = 611, 892, 446
CUTS = [9.5, 54, 97.5, 143, 188.5, 229.5, 275, 320]
SL_A1, SL_A2 = 54.0, 97.5          # slice that gets pulled out (points down, toward viewer)
SL_MID = math.radians((SL_A1 + SL_A2) / 2)


# ---------------- helpers ----------------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def seg(t, a, b):
    return clamp((t - a) / (b - a))


def e_out(x):
    return 1 - (1 - x) ** 3


def e_in(x):
    return x ** 3


def e_io(x):
    return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2


def e_back(x, s=1.9):
    x -= 1
    return x * x * ((s + 1) * x + s) + 1


def lerp(a, b, x):
    return a + (b - a) * x


def font(name, size):
    return ImageFont.truetype(os.path.join(A, name), size)


def text_img(txt, fnt, fill, track=0, shadow=None, sh_off=(0, 10), sh_blur=10, stroke=0, stroke_fill=None):
    """Render text (optionally tracked) to a tight RGBA image with optional soft shadow."""
    pad = 60
    widths = [fnt.getlength(c) for c in txt]
    tw = int(sum(widths) + track * (len(txt) - 1))
    asc, desc = fnt.getmetrics()
    th = asc + desc
    im = Image.new('RGBA', (tw + pad * 2, th + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = pad
    for c, w in zip(txt, widths):
        d.text((x, pad), c, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
        x += w + track
    if shadow:
        a = im.split()[3]
        sh = Image.new('RGBA', im.size, shadow + (0,))
        sh.putalpha(a.filter(ImageFilter.GaussianBlur(sh_blur)).point(lambda v: int(v * .55)))
        base = Image.new('RGBA', im.size, (0, 0, 0, 0))
        base.alpha_composite(sh, sh_off)
        base.alpha_composite(im)
        im = base
    return im.crop(im.getbbox())


def pill(txt, fnt, bg, fg, padx=40, pady=18, radius=None, shadow=True):
    tw = int(fnt.getlength(txt))
    asc, desc = fnt.getmetrics()
    w, h = tw + padx * 2, asc + desc + pady * 2 - 10
    pad = 30
    im = Image.new('RGBA', (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = radius if radius is not None else h // 2
    if shadow:
        sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 10, pad + w, pad + h + 10), r, fill=(60, 0, 0, 120))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
    d.rounded_rectangle((pad, pad, pad + w, pad + h), r, fill=bg)
    d.text((pad + padx, pad + pady - 6), txt, font=fnt, fill=fg)
    return im


def paste(canvas, im, cx, cy, scale=1.0, angle=0.0, alpha=1.0):
    """Paste RGBA image centred at (cx, cy) with scale / rotation / alpha."""
    if alpha <= 0.003 or scale <= 0.01:
        return
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BICUBIC)
    if angle:
        im = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    if alpha < 1:
        a = im.split()[3].point(lambda v: int(v * alpha))
        im = im.copy()
        im.putalpha(a)
    x, y = int(round(cx - im.width / 2)), int(round(cy - im.height / 2))
    canvas.alpha_composite(im, (x, y)) if 0 <= x and 0 <= y and x + im.width <= W and y + im.height <= H else _safe(canvas, im, x, y)


def _safe(canvas, im, x, y):
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + im.width), min(H, y + im.height)
    if x1 <= x0 or y1 <= y0:
        return
    canvas.alpha_composite(im.crop((x0 - x, y0 - y, x1 - x, y1 - y)), (x0, y0))


# ---------------- assets ----------------
def wedge_mask(size, cx, cy, a1, a2, r):
    m = Image.new('L', size, 0)
    d = ImageDraw.Draw(m)
    d.pieslice((cx - r, cy - r, cx + r, cy + r), a1, a2, fill=255)
    return m


def build_assets():
    P = Image.open(os.path.join(A, 'poster.png')).convert('RGB')
    S = 2 * PR
    crop = P.crop((PCX - PR, PCY - PR, PCX + PR, PCY + PR)).convert('RGBA')
    circ = Image.new('L', (S * 4, S * 4), 0)
    ImageDraw.Draw(circ).ellipse((6, 6, S * 4 - 6, S * 4 - 6), fill=255)
    circ = circ.resize((S, S), Image.LANCZOS)
    pizza = crop.copy()
    pizza.putalpha(circ)
    # slice + rest (slightly widened wedge so the cut follows the real cut lines)
    wm = wedge_mask((S, S), PR, PR, SL_A1 - 0.4, SL_A2 + 0.4, PR + 4).filter(ImageFilter.GaussianBlur(1.2))
    sl = pizza.copy()
    sl.putalpha(Image.fromarray((np.array(circ, float) * np.array(wm, float) / 255).astype(np.uint8)))
    rest = pizza.copy()
    gap = np.array(circ, float) * (1 - np.array(wm, float) / 255)
    rest.putalpha(Image.fromarray(gap.astype(np.uint8)))
    # darker crust inside the gap: a soft shadow cast on the plate area
    shadow = Image.new('RGBA', (S + 200, S + 200), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse((100, 130, S + 100, S + 130), fill=(40, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(40))

    bottle = Image.open(os.path.join(A, 'bottle.png')).convert('RGBA')
    bsh = Image.new('RGBA', (bottle.width + 160, bottle.height + 160), (0, 0, 0, 0))
    bsh.alpha_composite(Image.new('RGBA', bottle.size, (40, 0, 0, 150)), (80, 100))
    bsh.putalpha(Image.fromarray((np.array(bsh.split()[3], float) * 0).astype(np.uint8)))
    a = Image.new('L', bsh.size, 0)
    a.paste(bottle.split()[3].point(lambda v: int(v * .55)), (80, 110))
    bsh = Image.new('RGBA', bsh.size, (40, 0, 0, 255))
    bsh.putalpha(a.filter(ImageFilter.GaussianBlur(22)))

    logo = Image.open(os.path.join(A, 'Logo.webp')).convert('RGBA').resize((190, 190), Image.LANCZOS)
    lm = Image.new('L', (190 * 4, 190 * 4), 0)
    ImageDraw.Draw(lm).rounded_rectangle((0, 0, 190 * 4, 190 * 4), 44 * 4, fill=255)
    logo.putalpha(lm.resize((190, 190), Image.LANCZOS))
    lw = Image.new('RGBA', (230, 230), (0, 0, 0, 0))
    ImageDraw.Draw(lw).rounded_rectangle((8, 14, 222, 228), 52, fill=(60, 0, 0, 110))
    lw = lw.filter(ImageFilter.GaussianBlur(10))
    ImageDraw.Draw(lw).rounded_rectangle((10, 10, 220, 220), 50, fill=WHITE)
    lw.alpha_composite(logo, (20, 20))

    # background: radial red + sunburst rays
    yy, xx = np.mgrid[0:H, 0:W]
    dist = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * .52) / H) ** 2 * 1.4)
    k = np.clip(dist / .75, 0, 1)[..., None]
    bg = (np.array((255, 40, 40)) * (1 - k) + np.array(DARK) * k)
    bg = Image.fromarray(bg.astype(np.uint8), 'RGB').convert('RGBA')
    R = 2300
    rays = Image.new('RGBA', (R, R), (0, 0, 0, 0))
    d = ImageDraw.Draw(rays)
    for i in range(24):
        a0 = i * 15
        d.pieslice((0, 0, R, R), a0, a0 + 7.5, fill=(255, 230, 200, 34))
    rays = rays.filter(ImageFilter.GaussianBlur(3))
    rm = Image.new('L', (R, R), 0)
    ImageDraw.Draw(rm).ellipse((R * .08, R * .08, R * .92, R * .92), fill=255)
    rm = rm.filter(ImageFilter.GaussianBlur(160))
    rays.putalpha(Image.fromarray((np.array(rays.split()[3], float) * np.array(rm, float) / 255).astype(np.uint8)))

    dot = Image.new('L', (120, 120), 0)
    ImageDraw.Draw(dot).ellipse((30, 30, 90, 90), fill=255)
    dot = dot.filter(ImageFilter.GaussianBlur(14))
    steam = Image.new('RGBA', (120, 120), WHITE + (0,))
    steam.putalpha(dot)

    f9i = lambda s: font('M900i.ttf', s)
    f9 = lambda s: font('M900.ttf', s)
    f8 = lambda s: font('M800.ttf', s)
    T = {
        'super': text_img('SUPEROFERTË', f9i(60), WHITE, track=16, shadow=(60, 0, 0), sh_off=(0, 6)),
        'pica': text_img('PICA', f9i(210), WHITE, track=4, shadow=(60, 0, 0), sh_off=(0, 14), sh_blur=14),
        'fam': text_img('FAMILJARE', f9i(132), YEL, track=2, shadow=(60, 0, 0), sh_off=(0, 12), sh_blur=12),
        'krejt': pill('Për krejt familjen', f8(46), WHITE, RED),
        'per': pill('PËR VETËM', f9i(58), WHITE, RED, padx=46, pady=20),
        'price': text_img('15.95€', f9i(250), WHITE, track=0, shadow=(60, 0, 0), sh_off=(0, 18), sh_blur=16),
        'cta': pill('Porosit tani: 043-809-217', f9(50), WHITE, RED, padx=48, pady=26),
        'slogan': text_img('NJË KAFSHATË. E KUPTON.', f8(40), WHITE, track=7, shadow=(60, 0, 0), sh_off=(0, 4), sh_blur=6),
    }
    # sticker "+ COCA-COLA GRATIS"
    st = Image.new('RGBA', (520, 250), (0, 0, 0, 0))
    sd = ImageDraw.Draw(st)
    sd.rounded_rectangle((20, 34, 500, 234), 46, fill=(60, 0, 0, 120))
    st = st.filter(ImageFilter.GaussianBlur(12))
    sd = ImageDraw.Draw(st)
    sd.rounded_rectangle((20, 20, 500, 220), 46, fill=YEL)
    sd.rounded_rectangle((32, 32, 488, 208), 38, outline=BROWN, width=4)
    t1, t2 = f9i(50), f9i(84)
    sd.text((260, 82), '+ COCA-COLA', font=t1, fill=BROWN, anchor='mm')
    sd.text((260, 152), 'GRATIS', font=t2, fill=RED, anchor='mm')
    T['sticker'] = st
    return dict(pizza=pizza, slice=sl, rest=rest, pshadow=shadow, bottle=bottle, bshadow=bsh,
                logo=lw, bg=bg, rays=rays, steam=steam, T=T)


AS = None


def init():
    global AS
    AS = build_assets()


# ---------------- particles ----------------
rnd = random.Random(7)
STEAM = [(rnd.uniform(-260, 260), rnd.uniform(0, 2.4), rnd.uniform(.5, 1.2), rnd.uniform(-30, 30)) for _ in range(26)]
SPARKS = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(380, 900), rnd.uniform(6, 16), rnd.choice([YEL, WHITE, YEL]))
          for _ in range(70)]
STRANDS = [(j % 2, rnd.uniform(25, 230), rnd.uniform(.45, 1.25), rnd.uniform(-1, 1)) for j in range(14)]


def shake(t, t0, amp=26, dur=.45):
    if t < t0 or t > t0 + dur:
        return 0, 0
    k = (1 - (t - t0) / dur) ** 2
    return amp * k * math.sin((t - t0) * 95), amp * k * math.cos((t - t0) * 77)


# ---------------- frame ----------------
def frame(i):
    t = i / FPS
    S = AS
    T = S['T']
    cv = S['bg'].copy()

    # camera shake (sum of impacts)
    sx, sy = 0, 0
    for t0, amp in ((1.0, 30), (5.75, 22), (7.25, 40)):
        dx, dy = shake(t, t0, amp)
        sx += dx
        sy += dy

    # rays
    ra = .4 + .6 * e_out(seg(t, .2, 1.2))
    rays = S['rays'].rotate(t * 9, resample=Image.BILINEAR)
    paste(cv, rays, W / 2 + sx * .3, 1030 + sy * .3, scale=1.0, alpha=ra)

    # ---------------- pizza layout over time ----------------
    pin = e_back(seg(t, 0, 1.0), 1.4)
    pz_scale = lerp(.55, .98, pin)
    pz_y = lerp(2350, 1060, e_out(seg(t, 0, 1.0)))
    pz_x = W / 2
    pz_rot = lerp(-300, 0, e_out(seg(t, 0, 1.0))) + 6 * math.sin(t * 2.2) * seg(t, 1.0, 1.6) * (1 - seg(t, 2.6, 3.1))
    # move left for bottle
    m4 = e_io(seg(t, 5.25, 5.9))
    pz_x = lerp(pz_x, 425, m4)
    pz_y = lerp(pz_y, 1080, m4)
    pz_scale = lerp(pz_scale, .76, m4)
    # group goes up for the price
    m5 = e_io(seg(t, 6.75, 7.2))
    pz_y = lerp(pz_y, 900, m5)
    pz_x = lerp(pz_x, 430, m5)
    pz_scale = lerp(pz_scale, .7, m5)
    # end card: group shrinks higher
    m6 = e_io(seg(t, 8.8, 9.35))
    pz_y = lerp(pz_y, 770, m6)
    pz_x = lerp(pz_x, 450, m6)
    pz_scale = lerp(pz_scale, .58, m6)
    # gentle breathing zoom
    zoom = 1 + .05 * e_io(seg(t, 3.1, 4.6)) * (1 - e_io(seg(t, 4.9, 5.3)))
    pz_scale *= zoom
    cx, cy = pz_x + sx, pz_y + sy

    # bottle
    bin_ = seg(t, 5.3, 6.0)
    b_x = lerp(1500, 845, e_back(bin_, 1.3))
    b_rot = lerp(-38, 0, e_out(bin_))
    b_y, b_scale = 1050, 1.08
    b_y = lerp(b_y, 880, m5)
    b_x = lerp(b_x, 860, m5)
    b_scale = lerp(b_scale, .98, m5)
    b_y = lerp(b_y, 760, m6)
    b_x = lerp(b_x, 815, m6)
    b_scale = lerp(b_scale, .8, m6)

    # pizza shadow
    paste(cv, S['pshadow'], cx, cy + 10, scale=pz_scale)

    # slice animation (only while pizza is still upright, rot≈0)
    sp = e_out(seg(t, 3.15, 4.35))                 # pull out
    back = e_in(seg(t, 4.75, 5.1))                  # snap back
    pull = sp * (1 - back)
    if pull > 0.001:
        rest = S['rest']
        paste(cv, rest, cx, cy, scale=pz_scale, angle=-pz_rot)
        # slice transform: move along its bisector toward the viewer
        dist = 300 * pull
        dirx, diry = math.cos(SL_MID), math.sin(SL_MID)
        k = 1 + .22 * pull
        rot = -7 * pull
        sl = S['slice']
        bb = sl.getbbox()
        slc = sl.crop(bb)
        # centroid of the slice in pizza coords (approx 2/3 radius along bisector)
        gx, gy = PR + dirx * PR * .55, PR + diry * PR * .55
        # screen pos of the crop centre before transform
        ccx = cx + ((bb[0] + bb[2]) / 2 - PR) * pz_scale
        ccy = cy + ((bb[1] + bb[3]) / 2 - PR) * pz_scale
        tx, ty = ccx + dirx * dist, ccy + diry * dist
        # cheese strands between pizza centre area and the slice tip
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        dr = ImageDraw.Draw(lay)
        apex = (cx, cy)
        th = math.radians(rot)
        cs, sn = math.cos(th), math.sin(th)
        for side, r0, brk, wob in STRANDS:
            if pull > brk:      # strand snapped
                continue
            ang = math.radians(SL_A1 + 1.5 if side == 0 else SL_A2 - 1.5)
            px0 = cx + math.cos(ang) * r0 * pz_scale
            py0 = cy + math.sin(ang) * r0 * pz_scale
            vx, vy = (px0 - ccx) * k, (py0 - ccy) * k
            qx = tx + vx * cs + vy * sn
            qy = ty - vx * sn + vy * cs
            stretch = math.hypot(qx - px0, qy - py0)
            wdt = max(3.0, 26 - stretch / 16) * (1 - .5 * max(0, pull - brk + .25) / .25 if pull > brk - .25 else 1)
            mx = (px0 + qx) / 2 + wob * 18
            my = (py0 + qy) / 2 + 26 * pull
            pts = [(lerp(lerp(px0, mx, u), lerp(mx, qx, u), u), lerp(lerp(py0, my, u), lerp(my, qy, u), u))
                   for u in np.linspace(0, 1, 18)]
            for (x0, y0), (x1, y1), u in zip(pts, pts[1:], np.linspace(0, 1, 17)):
                ww = wdt * (1 + 1.4 * (abs(u - .5) * 2) ** 3)      # thicker where it sticks to pizza/slice
                dr.line((x0, y0, x1, y1), fill=CHEESE + (240,), width=max(2, int(ww)))
            dr.line([(x - wdt * .25, y - wdt * .25) for x, y in pts], fill=(255, 244, 205, 170), width=max(1, int(wdt / 3)))
            for (ex, ey) in (pts[0], pts[-1]):
                rr = wdt * 1.1
                dr.ellipse((ex - rr, ey - rr, ex + rr, ey + rr), fill=CHEESE + (220,))
        cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.1)))
        # slice shadow + slice
        sh = Image.new('RGBA', slc.size, (40, 0, 0, 255))
        sh.putalpha(slc.split()[3].point(lambda v: int(v * .5)))
        sh = sh.filter(ImageFilter.GaussianBlur(14))
        paste(cv, sh, tx + 10, ty + 34 * pull, scale=pz_scale * k, angle=rot)
        paste(cv, slc, tx, ty, scale=pz_scale * k, angle=rot)
    else:
        paste(cv, S['pizza'], cx, cy, scale=pz_scale, angle=-pz_rot)

    # steam (after landing, until price)
    sa = seg(t, 1.1, 1.8) * (1 - seg(t, 6.6, 7.1))
    if sa > 0:
        for ox, ph, sp_, sw in STEAM:
            life = ((t * sp_ + ph) % 2.4) / 2.4
            x = cx + ox * pz_scale + sw * math.sin(life * 6 + ph)
            y = cy - 160 * pz_scale - life * 520
            a = math.sin(life * math.pi) * .32 * sa
            paste(cv, S['steam'], x, y, scale=.8 + life * 1.6, alpha=a)

    # bottle (with shadow)
    if bin_ > 0:
        bx, by = b_x + sx, b_y + sy
        paste(cv, S['bshadow'], bx + 6, by + 18, scale=b_scale, angle=b_rot)
        paste(cv, S['bottle'], bx, by, scale=b_scale, angle=b_rot)
        # speed streaks during the whoosh
        if bin_ < .6:
            lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            dd = ImageDraw.Draw(lay)
            for j in range(7):
                yy = by - 260 + j * 85
                ln = 260 * (1 - bin_ / .6)
                dd.line((bx + 140, yy, bx + 140 + ln, yy), fill=(255, 255, 255, 120), width=6)
            cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(2)))

    # landing shockwave ring
    rw = seg(t, 1.0, 1.5)
    if 0 < rw < 1:
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        r = 420 + rw * 420
        ImageDraw.Draw(lay).ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, int(170 * (1 - rw))),
                                    width=int(14 * (1 - rw)) + 2)
        cv.alpha_composite(lay)

    # ---------------- texts ----------------
    # SUPEROFERTË (letters reveal by a moving mask)
    a1 = seg(t, .35, .9) * (1 - seg(t, 8.75, 9.0))
    if a1 > 0:
        im = T['super']
        rv = e_out(seg(t, .35, .9))
        m = im.crop((0, 0, max(1, int(im.width * rv)), im.height))
        paste(cv, m, W / 2 - (im.width - m.width) / 2 + sx * .5, 250 + sy * .5, alpha=a1)

    # PICA / FAMILJARE slam
    for key, t0, y in (('pica', 1.15, 420), ('fam', 1.4, 575)):
        x = seg(t, t0, t0 + .35)
        if x <= 0:
            continue
        sc = lerp(2.4, 1, e_back(x, 1.2))
        out = seg(t, 5.05, 5.3)
        al = clamp(x * 3) * (1 - out)
        paste(cv, T[key], W / 2 + sx * .6, y - 40 * out + sy * .6, scale=sc * (1 - .1 * out), alpha=al)

    # "Për krejt familjen"
    x = seg(t, 3.3, 3.7)
    if x > 0:
        al = clamp(x * 2) * (1 - seg(t, 4.8, 5.05))
        paste(cv, T['krejt'], W / 2, lerp(1720, 1660, e_out(x)), alpha=al)

    # sticker
    x = seg(t, 5.75, 6.1)
    if x > 0:
        sc = lerp(0, 1, e_back(x, 2.2))
        sticker_y = lerp(440, 410, m5)
        al = 1 - seg(t, 8.75, 9.0)
        wob = 3 * math.sin(t * 5) * seg(t, 6.1, 6.6)
        paste(cv, T['sticker'], 560 + sx, sticker_y + sy, scale=sc * (1 - .25 * m6), angle=10 + wob, alpha=al)

    # PËR VETËM + price
    x = seg(t, 6.95, 7.25)
    if x > 0:
        py = lerp(1335, 1215, m6)
        paste(cv, T['per'], W / 2 + sx, lerp(1200, py, e_back(x, 1.5)) + sy, alpha=clamp(x * 2))
    x = seg(t, 7.2, 7.45)
    if x > 0:
        sc = lerp(3.2, 1, e_out(x)) * (1 - .18 * m6) * (1 + .03 * math.sin(max(0, t - 7.5) * 6) * (1 - m6))
        py = lerp(1555, 1395, m6)
        paste(cv, T['price'], W / 2 + sx, py + sy, scale=sc, alpha=clamp(x * 2.5))

    # sparks burst on price
    x = seg(t, 7.25, 8.2)
    if 0 < x < 1:
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        dd = ImageDraw.Draw(lay)
        for ang, dist, sz, col in SPARKS:
            r = e_out(x) * dist
            px = W / 2 + math.cos(ang) * r
            py = 1540 + math.sin(ang) * r * .7
            s = sz * (1 - x)
            dd.ellipse((px - s, py - s, px + s, py + s), fill=col + (int(255 * (1 - x)),))
        cv.alpha_composite(lay)

    # flash on price impact
    fl = seg(t, 7.22, 7.45)
    if 0 < fl < 1:
        cv.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(150 * (1 - fl)))))

    # ---------------- end card ----------------
    x = seg(t, 9.0, 9.45)
    if x > 0:
        paste(cv, S['logo'], W / 2, lerp(120, 250, e_back(x, 1.6)), scale=lerp(.4, 1, e_back(x, 1.6)),
              alpha=clamp(x * 2))
    x = seg(t, 9.25, 9.65)
    if x > 0:
        pulse = 1 + .045 * max(0, math.sin((t - 9.65) * 7)) * seg(t, 9.65, 9.8)
        paste(cv, T['cta'], W / 2, lerp(1700, 1560, e_back(x, 1.4)), scale=pulse, alpha=clamp(x * 2))
    x = seg(t, 9.5, 9.9)
    if x > 0:
        im = T['slogan']
        m = im.crop((0, 0, max(1, int(im.width * e_out(x))), im.height))
        paste(cv, m, W / 2 - (im.width - m.width) / 2, 1685, alpha=clamp(x * 2))

    # fade in / out
    if t < .12:
        cv.alpha_composite(Image.new('RGBA', (W, H), (0, 0, 0, int(255 * (1 - t / .12)))))
    return cv.convert('RGB').tobytes()


def main():
    prev = os.environ.get('PREVIEW')
    if prev:
        init()
        for tt in prev.split(','):
            Image.frombytes('RGB', (W, H), frame(int(float(tt) * FPS))).save(f'prev_{tt}.png')
        return
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                           '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow',
                           '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUT],
                          stdin=subprocess.PIPE)
    with Pool(os.cpu_count(), initializer=init) as pool:
        for j, buf in enumerate(pool.imap(frame, range(N), chunksize=4)):
            ff.stdin.write(buf)
            if j % 60 == 0:
                print(f'{j}/{N}', flush=True)
    ff.stdin.close()
    ff.wait()


if __name__ == '__main__':
    main()
