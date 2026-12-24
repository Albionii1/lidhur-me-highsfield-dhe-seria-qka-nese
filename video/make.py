import math, sys, subprocess
import numpy as np
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
FPS = int(sys.argv[2]) if len(sys.argv) > 2 else 120
DUR = 10.0
NF = int(DUR * FPS)
SRC = sys.argv[3] if len(sys.argv) > 3 else 'poster.png'
OUT = sys.argv[1]
BLACK = '/usr/share/fonts/opentype/inter/Inter-Black.otf'
XB = '/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf'
DJ = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
RED = (215, 25, 42)
YEL = (255, 206, 64)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def lerp(a, b, t): return a + (b - a) * t
def e_io(t): t = clamp(t); return 4*t*t*t if t < .5 else 1 - (-2*t + 2)**3 / 2
def e_out(t): t = clamp(t); return 1 - (1 - t)**3
def e_in(t): t = clamp(t); return t*t*t
def e_back(t, k=1.9):
    t = clamp(t); t -= 1
    return 1 + (k + 1) * t**3 + k * t**2
def prog(t, a, d): return clamp((t - a) / d)

A = {}

def rounded_mask(w, h, r):
    m = Image.new('L', (w*2, h*2), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w*2-1, h*2-1), r*2, fill=255)
    return m.resize((w, h), Image.LANCZOS)

def pm(img): return img.convert('RGBa')

def text_img(txt, font, fill, shadow=12, glow=None, pad=60):
    f = ImageFont.truetype(font[0], font[1])
    b = f.getbbox(txt)
    w, h = b[2] - b[0] + pad*2, b[3] - b[1] + pad*2
    base = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(base)
    d.text((pad - b[0], pad - b[1]), txt, font=f, fill=fill)
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    if glow:
        g = Image.new('RGBA', (w, h), glow + (0,))
        g.putalpha(base.getchannel('A').filter(ImageFilter.GaussianBlur(22)).point(lambda v: min(255, int(v * 1.6))))
        out.alpha_composite(g)
    if shadow:
        s = Image.new('RGBA', (w, h), (60, 0, 0, 0))
        s.putalpha(base.getchannel('A').filter(ImageFilter.GaussianBlur(shadow)).point(lambda v: int(v * .55)))
        out.alpha_composite(s, (0, 8))
    out.alpha_composite(base)
    return out

def soft_dot(r, col):
    n = r * 4
    yy, xx = np.mgrid[0:n, 0:n]
    d = np.sqrt((xx - n/2 + .5)**2 + (yy - n/2 + .5)**2) / (n/2)
    a = np.clip(1 - d, 0, 1)**2
    arr = np.zeros((n, n, 4), np.uint8)
    arr[..., :3] = col
    arr[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(arr, 'RGBA')

def star(size):
    n = size
    im = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    c = n / 2
    pts = []
    for i in range(8):
        ang = i * math.pi / 4 - math.pi / 2
        r = c * (0.98 if i % 2 == 0 else 0.22)
        pts.append((c + r * math.cos(ang), c + r * math.sin(ang)))
    glow = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(glow).polygon(pts, fill=(255, 210, 90, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(n / 14))
    im.alpha_composite(glow)
    ImageDraw.Draw(im).polygon(pts, fill=(255, 236, 150, 255))
    return im

def init():
    P = Image.open(SRC).convert('RGB')
    A['pw'], A['ph'] = P.size
    UP = 2
    big = P.resize((P.width*UP, P.height*UP), Image.LANCZOS).filter(ImageFilter.UnsharpMask(2, 60, 2))
    big = big.convert('RGBA')
    big.putalpha(rounded_mask(big.width, big.height, 70))
    A['poster'] = pm(big); A['up'] = UP
    bl = big.filter(ImageFilter.GaussianBlur(70))
    bl = Image.blend(bl, Image.new('RGBA', bl.size, (40, 12, 10, 255)), .35)
    fm = np.clip((np.arange(big.height) - 922*UP) / (40*UP), 0, 1)
    fmask = Image.fromarray((np.repeat(fm[:, None], big.width, 1) * 255).astype(np.uint8), 'L')
    bb2 = big.copy(); bb2.paste(bl, (0, 0), fmask); bb2.putalpha(big.getchannel('A'))
    A['poster_b'] = pm(bb2)
    # blurred background
    s = max(W / P.width, H / P.height) * 1.15
    bg = P.resize((int(P.width*s), int(P.height*s)), Image.LANCZOS)
    bg = bg.crop(((bg.width-W)//2, (bg.height-H)//2, (bg.width-W)//2+W, (bg.height-H)//2+H))
    bg = bg.filter(ImageFilter.GaussianBlur(45))
    bg = Image.blend(bg, Image.new('RGB', (W, H), (20, 6, 6)), .45)
    A['bg'] = bg.convert('RGBA')
    # shadow
    sh = Image.new('L', (P.width + 200, P.height + 200), 0)
    ImageDraw.Draw(sh).rounded_rectangle((100, 100, 100+P.width, 100+P.height), 40, fill=200)
    sh = sh.filter(ImageFilter.GaussianBlur(40))
    shi = Image.new('RGBA', sh.size, (0, 0, 0, 0)); shi.putalpha(sh)
    A['shadow'] = pm(shi)
    # combo crop for end card
    cb = P.crop((728, 480, 958, 722)).resize((230*3, 242*3), Image.LANCZOS).filter(ImageFilter.UnsharpMask(2, 70, 2))
    cw, ch = 560, int(560 * 242 / 230)
    cb = cb.resize((cw, ch), Image.LANCZOS).convert('RGBA')
    card = Image.new('RGBA', (cw + 24, ch + 24), (255, 255, 255, 255))
    card.putalpha(rounded_mask(cw + 24, ch + 24, 52))
    cbm = cb.copy(); cbm.putalpha(rounded_mask(cw, ch, 42))
    card.alpha_composite(cbm, (12, 12))
    full = Image.new('RGBA', (card.width + 160, card.height + 160), (0, 0, 0, 0))
    s2 = Image.new('L', full.size, 0)
    ImageDraw.Draw(s2).rounded_rectangle((80, 100, 80+card.width, 100+card.height), 52, fill=150)
    s2 = s2.filter(ImageFilter.GaussianBlur(30))
    sh2 = Image.new('RGBA', full.size, (60, 0, 0, 0)); sh2.putalpha(s2)
    full.alpha_composite(sh2); full.alpha_composite(card, (80, 80))
    A['combo'] = pm(full)
    # pill logo
    pw_, ph_ = 440, 140
    pill = Image.new('RGBA', (pw_ + 120, ph_ + 120), (0, 0, 0, 0))
    s3 = Image.new('L', pill.size, 0)
    ImageDraw.Draw(s3).rounded_rectangle((60, 70, 60+pw_, 70+ph_), 70, fill=120)
    s3 = s3.filter(ImageFilter.GaussianBlur(18))
    t3 = Image.new('RGBA', pill.size, (60, 0, 0, 0)); t3.putalpha(s3); pill.alpha_composite(t3)
    body = Image.new('RGBA', (pw_, ph_), (255, 255, 255, 255)); body.putalpha(rounded_mask(pw_, ph_, 70))
    pill.alpha_composite(body, (60, 60))
    f = ImageFont.truetype(BLACK, 92); bb = f.getbbox('JUMMY')
    ImageDraw.Draw(pill).text((60 + (pw_ - (bb[2]-bb[0]))/2 - bb[0], 60 + (ph_ - (bb[3]-bb[1]))/2 - bb[1]), 'JUMMY', font=f, fill=RED)
    A['pill'] = pm(pill)
    # texts
    A['t_combo'] = pm(text_img('Classic Combo', (BLACK, 112), (255, 248, 235)))
    A['t_price'] = pm(text_img('3.90 €', (BLACK, 270), (255, 250, 238), glow=(255, 170, 40)))
    words = [('NJË', (255, 255, 255)), ('KAFSHATË.', (255, 255, 255)), ('E', YEL), ('KUPTON.', YEL)]
    A['words'] = [pm(text_img(w, (BLACK, 84), c, shadow=8)) for w, c in words]
    fw = ImageFont.truetype(BLACK, 84)
    A['wwidth'] = [fw.getlength(w) for w, _ in words]
    A['space'] = fw.getlength(' ')
    # CTA button
    bw, bh = 900, 160
    btn = Image.new('RGBA', (bw, bh), (255, 255, 255, 255))
    btn.putalpha(rounded_mask(bw, bh, 80))
    d = ImageDraw.Draw(btn)
    ft = ImageFont.truetype(BLACK, 66)
    txt = 'Porosit 043-809-217'
    ic = P.crop((268, 1288, 325, 1345)).resize((84, 84), Image.LANCZOS)
    g = np.asarray(ic)[..., 1].astype(np.float32)
    icm = Image.fromarray(np.clip((g - 60) * 255 / 150, 0, 255).astype(np.uint8), 'L')
    iw = 84
    tw = ft.getlength(txt)
    x0 = (bw - (iw + 22 + tw)) / 2
    bbt = ft.getbbox(txt)
    ty = (bh - (bbt[3] - bbt[1])) / 2 - bbt[1]
    btn.paste(Image.new('RGBA', (84, 84), RED + (255,)), (int(x0), (bh - 84) // 2), icm)
    d.text((x0 + iw + 22, ty), txt, font=ft, fill=RED)
    A['btn'] = btn
    A['btn_mask'] = rounded_mask(bw, bh, 80)
    # order badge
    f4 = ImageFont.truetype(BLACK, 62); txt4 = 'Porosia u bë!'
    t4w = f4.getlength(txt4); b4 = f4.getbbox(txt4)
    bw4, bh4 = int(t4w + 200), 130
    badge = Image.new('RGBA', (bw4 + 100, bh4 + 100), (0, 0, 0, 0))
    s4 = Image.new('L', badge.size, 0)
    ImageDraw.Draw(s4).rounded_rectangle((50, 60, 50+bw4, 60+bh4), 65, fill=140)
    s4 = s4.filter(ImageFilter.GaussianBlur(16))
    t4 = Image.new('RGBA', badge.size, (0, 0, 0, 0)); t4.putalpha(s4); badge.alpha_composite(t4)
    body4 = Image.new('RGBA', (bw4, bh4), (255, 255, 255, 255)); body4.putalpha(rounded_mask(bw4, bh4, 65))
    badge.alpha_composite(body4, (50, 50))
    d4 = ImageDraw.Draw(badge)
    cx4, cy4 = 50 + 75, 50 + bh4 / 2
    d4.ellipse((cx4 - 40, cy4 - 40, cx4 + 40, cy4 + 40), fill=(34, 185, 84))
    d4.line([(cx4 - 19, cy4 + 1), (cx4 - 5, cy4 + 15), (cx4 + 20, cy4 - 14)], fill=(255, 255, 255), width=11, joint='curve')
    d4.text((50 + 135, 50 + (bh4 - (b4[3]-b4[1]))/2 - b4[1]), txt4, font=f4, fill=(30, 20, 20))
    A['badge'] = pm(badge)
    A['star'] = pm(star(90))
    va = np.zeros((H, W, 4), np.uint8)
    ramp = np.clip((np.arange(H) - (H - 380)) / 380, 0, 1) ** 1.6
    va[..., 0] = 25; va[..., 1] = 5; va[..., 2] = 5
    va[..., 3] = (ramp * 235).astype(np.uint8)[:, None]
    A['vig'] = Image.fromarray(va, 'RGBA')
    A['dots'] = [pm(soft_dot(r, c)) for r, c in [(5, (255, 190, 90)), (8, (255, 150, 60)), (12, (255, 215, 140)), (4, (255, 240, 200))]]
    rng = np.random.default_rng(7)
    A['parts'] = [(rng.uniform(0, W), rng.uniform(0, H + 200), rng.uniform(40, 140), rng.integers(0, 4), rng.uniform(0, 6.28), rng.uniform(.4, 1)) for _ in range(46)]
    # end background (numpy)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W / 2, 700
    dist = np.sqrt((xx - cx)**2 + (yy - cy)**2)
    A['ang'] = np.arctan2(yy - cy, xx - cx)
    A['rfall'] = np.clip(1 - dist / 1500, 0, 1)
    g = np.clip(dist / 1400, 0, 1)[..., None]
    c1 = np.array([238, 42, 50], np.float32); c2 = np.array([128, 8, 20], np.float32)
    A['endbg'] = c1 * (1 - g) + c2 * g
    wx, wy = 540, 960
    A['wdist'] = np.sqrt((xx - wx)**2 + (yy - wy)**2)

def place(canvas, sp, cx, cy, s, alpha=1.0, rot=0.0):
    if s <= 0.01 or alpha <= 0.003: return
    w, h = sp.size
    c, si = math.cos(rot), math.sin(rot)
    hw, hh = w * s / 2, h * s / 2
    xs = [cx + dx*c - dy*si for dx, dy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
    ys = [cy + dx*si + dy*c for dx, dy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
    bx0, by0 = max(0, int(math.floor(min(xs)))), max(0, int(math.floor(min(ys))))
    bx1, by1 = min(W, int(math.ceil(max(xs))) + 1), min(H, int(math.ceil(max(ys))) + 1)
    if bx1 <= bx0 or by1 <= by0: return
    ox, oy = bx0 - cx, by0 - cy
    a_, b_ = c / s, si / s
    d_, e_ = -si / s, c / s
    cc = a_ * ox + b_ * oy + w / 2
    ff = d_ * ox + e_ * oy + h / 2
    out = sp.transform((bx1 - bx0, by1 - by0), Image.AFFINE, (a_, b_, cc, d_, e_, ff), resample=Image.BICUBIC).convert('RGBA')
    if alpha < 0.999:
        out.putalpha(out.getchannel('A').point([int(v * alpha) for v in range(256)]))
    canvas.alpha_composite(out, (bx0, by0))

def particles(canvas, t, alpha, rise=1.0):
    for (x0, y0, sp, k, ph, a0) in A['parts']:
        y = (y0 - sp * t * rise) % (H + 200) - 100
        x = x0 + 18 * math.sin(t * 1.3 + ph)
        tw = .55 + .45 * math.sin(t * 3 + ph * 2)
        place(canvas, A['dots'][k], x, y, 1.0, alpha * a0 * tw)

# ---------- scene 1: poster camera ----------
PHONE = (835, 560)
TAP = (790, 798)
def cam(t):
    pw, ph = A['pw'], A['ph']
    s0 = 1000 / pw
    if t < 1.8:
        k = e_io(t / 1.8 * .5) * 2 if False else t / 1.8
        s = lerp(s0, s0 * 1.06, e_io(k)); c = (lerp(pw/2, pw/2 + 30, k), lerp(ph/2, ph/2 - 10, k))
    elif t < 2.9:
        k = e_io((t - 1.8) / 1.1)
        s = lerp(s0 * 1.06, 2.3, k); c = (lerp(pw/2 + 30, PHONE[0], k), lerp(ph/2 - 10, PHONE[1], k))
    else:
        k = (t - 2.9) / 3
        s = lerp(2.3, 2.42, e_out(k)); c = (PHONE[0], lerp(PHONE[1], PHONE[1] + 10, k))
    # press bump
    bump = math.exp(-((t - 3.05) / .07)**2)
    s *= 1 - .025 * bump
    return s, c

def to_screen(p, s, c): return ((p[0] - c[0]) * s + W/2, (p[1] - c[1]) * s + H/2)

def scene1(t):
    cv = A['bg'].copy()
    s, c = cam(t)
    up = A['up']
    # shadow
    pw, ph = A['pw'], A['ph']
    sh = A['shadow']
    place(cv, sh, (pw/2 - c[0]) * s + W/2, (ph/2 - c[1]) * s + H/2 + 20 * s, s, .9)
    px_, py_ = (pw/2 - c[0]) * s + W/2, (ph/2 - c[1]) * s + H/2
    xb = prog(t, 1.55, .45)
    if xb < 1: place(cv, A['poster'], px_, py_, s / up)
    if xb > 0: place(cv, A['poster_b'], px_, py_, s / up, xb)
    # sparkles anchored to poster
    for i, (px, py, sz, ph_) in enumerate([(985, 352, 1.0, 0), (1022, 600, .8, 1.7), (640, 300, .6, 3.1), (1060, 900, .7, 2.2), (560, 960, .5, 4.0)]):
        sx, sy = to_screen((px, py), s, c)
        tw = .55 + .45 * math.sin(t * 5 + ph_)
        place(cv, A['star'], sx, sy, sz * tw * (s / 0.9) * .6, .95, t * .6 + ph_)
    particles(cv, t, .55)
    # tap ripple
    tx, ty = to_screen(TAP, s, c)
    for d0 in (0.0, 0.16):
        k = (t - 3.05 - d0) / .55
        if 0 <= k <= 1:
            r = 20 + 150 * e_out(k)
            ov = Image.new('RGBA', (int(2*r + 20), int(2*r + 20)), (0, 0, 0, 0))
            ImageDraw.Draw(ov).ellipse((10, 10, 10 + 2*r, 10 + 2*r), outline=(255, 255, 255, int(230 * (1 - k))), width=10)
            cv.alpha_composite(ov, (int(tx - r - 10), int(ty - r - 10))) if tx - r - 10 >= 0 else None
    k = prog(t, 2.95, .12); k2 = prog(t, 3.15, .2)
    if 0 < k and k2 < 1:
        ov = Image.new('RGBA', (90, 90), (0, 0, 0, 0))
        ImageDraw.Draw(ov).ellipse((5, 5, 85, 85), fill=(255, 255, 255, int(150 * k * (1 - k2))))
        cv.alpha_composite(ov, (int(tx - 45), int(ty - 45)))
    # badge
    kb = prog(t, 3.35, .55)
    if kb > 0:
        sc = e_back(kb, 2.2)
        place(cv, A['badge'], W/2, lerp(220, 330, e_out(kb)), sc, clamp(kb * 3), math.radians(-3) * (1 - e_out(kb)))
    # fade in
    if t < .45:
        f = e_out(t / .45)
        cv = Image.blend(Image.new('RGBA', (W, H), (0, 0, 0, 255)), cv, f)
    return cv

# ---------- scene 3: end card ----------
def scene3(u, t):
    ang = A['ang']
    rays = (0.5 + 0.5 * np.sin(14 * (ang + 0.18 * t))) ** 6
    lum = A['endbg'] + (rays * A['rfall'] * 38)[..., None] + (A['rfall']**2 * 30)[..., None]
    cv = Image.fromarray(np.clip(lum, 0, 255).astype(np.uint8), 'RGB').convert('RGBA')
    particles(cv, t, .7, 1.3)
    k = prog(u, .1, .5)
    place(cv, A['pill'], W/2, 215, e_back(k, 2.0), clamp(k * 4))
    k = prog(u, .25, .7)
    fl = 10 * math.sin(u * 2.2)
    place(cv, A['combo'], W/2, lerp(760, 660, e_out(k)) + fl, lerp(.6, 1, e_back(k, 1.6)), clamp(k * 3), math.radians(lerp(-8, -2, e_out(k)) + .8 * math.sin(u * 1.7)))
    k = prog(u, .65, .45)
    place(cv, A['t_combo'], W/2, lerp(1135, 1085, e_out(k)), 1, clamp(k * 1.5))
    k = prog(u, .9, .55)
    pulse = 1 + .025 * math.sin((u - 1.5) * 5) if u > 1.5 else 1
    place(cv, A['t_price'], W/2, 1270, e_back(k, 2.4) * pulse, clamp(k * 4))
    k = prog(u, 1.45, .5)
    if k > 0:
        btn = A['btn'].copy()
        # shine sweep
        ph = ((u - 1.9) % 1.6) / 1.6
        if u > 1.9 and ph < .55:
            sx = lerp(-250, btn.width + 250, ph / .55)
            band = Image.new('L', btn.size, 0)
            ImageDraw.Draw(band).polygon([(sx - 40, 0), (sx + 50, 0), (sx - 10, btn.height), (sx - 100, btn.height)], fill=150)
            band = band.filter(ImageFilter.GaussianBlur(10))
            band = Image.composite(band, Image.new('L', btn.size, 0), A['btn_mask'])
            gl = Image.new('RGBA', btn.size, (255, 225, 150, 0)); gl.putalpha(band)
            btn.alpha_composite(gl)
        bs = e_back(k, 2.0) * (1 + .035 * math.sin((u - 2) * 6.5) if u > 2 else 1)
        shd = Image.new('RGBA', (btn.width + 80, btn.height + 80), (0, 0, 0, 0))
        m = Image.new('L', shd.size, 0); ImageDraw.Draw(m).rounded_rectangle((40, 52, 40 + btn.width, 52 + btn.height), 80, fill=120)
        shd.putalpha(m.filter(ImageFilter.GaussianBlur(16)))
        place(cv, pm(shd), W/2, 1495 + 6, bs, clamp(k * 4))
        place(cv, pm(btn), W/2, 1495, bs, clamp(k * 4))
    # slogan words
    ws, sp = A['wwidth'], A['space']
    lines = [(0, 1, 1690), (2, 3, 1790)]
    for a, b, y in lines:
        tot = ws[a] + sp + ws[b]
        xs = [W/2 - tot/2 + ws[a]/2, W/2 - tot/2 + ws[a] + sp + ws[b]/2]
        for j, i in enumerate((a, b)):
            k = prog(u, 2.1 + i * .32, .35)
            place(cv, A['words'][i], xs[j], y + 25 * (1 - e_out(k)), lerp(1.45, 1, e_out(k)), clamp(k * 2.2))
    return cv

T3 = 5.6
def frame(i):
    t = i / FPS
    if t < 5.25:
        cv = scene1(t)
    else:
        u = t - T3
        k = prog(t, 5.25, .6)
        if k >= 1:
            cv = scene3(u, t)
        else:
            s1 = scene1(t)
            s3 = scene3(u, t)
            r = 2300 * e_in(k) ** .9
            d = A['wdist']
            m = np.clip(r - d + .5, 0, 1)
            ring = np.clip(1 - np.abs(d - r) / 14, 0, 1) * (1 - k)
            a1 = np.asarray(s1.convert('RGB'), np.float32); a3 = np.asarray(s3.convert('RGB'), np.float32)
            o = a1 * (1 - m[..., None]) + a3 * m[..., None]
            o = o * (1 - ring[..., None]) + 255 * ring[..., None]
            cv = Image.fromarray(o.astype(np.uint8), 'RGB')
    return cv.convert('RGB').tobytes()

if __name__ == '__main__':
    if len(sys.argv) > 4:  # preview stills
        init()
        for tt in sys.argv[4].split(','):
            Image.frombytes('RGB', (W, H), frame(int(float(tt) * FPS))).save(f'prev_{tt}.png')
        sys.exit()
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
    with Pool(4, initializer=init) as pool:
        for n, b in enumerate(pool.imap(frame, range(NF), chunksize=6)):
            ff.stdin.write(b)
            if n % 120 == 0: print(n, flush=True)
    ff.stdin.close(); ff.wait()
    print('done', ff.returncode)
