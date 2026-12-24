#!/usr/bin/env python3
"""JUMMY - video kampanje me burgera te vertete (1080x1920).
Perdorimi: python3 video/burgera_kampanja.py video/burgera_assets dalja.mp4 120
PREVIEW=0.1,2.4,...  -> ruan vetem fotot e atyre sekondave (dalja = fotoja)."""
import sys, os, subprocess, math
from multiprocessing import Pool
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
cv2.setNumThreads(1)
A, OUT, FPS = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 120
W, H, EX, DUR = 1080, 1920, 600, 10.5
P2 = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pica_assets')
LAND = dict(C=2.5, B=3.0, A=3.5, D=3.625, E=4.0)      # goditjet (120 BPM)
CUTS = [0, .5, 1.0, 1.5]; T_JUMP, T_END = 6.0, 7.5

clamp = lambda x: 0. if x < 0 else 1. if x > 1 else x
seg = lambda t, a, b: clamp((t-a)/(b-a))
e_out = lambda x: 1-(1-x)**4
e_io = lambda x: x*x*(3-2*x)
def e_back(x, s=2.2): x -= 1; return x*x*((s+1)*x+s)+1
lerp = lambda a, b, k: a+(b-a)*k

# ---------- materiali ----------
def load():
    g = globals()
    src = cv2.imread(f'{A}/src.jpg'); g['K'] = src.shape[1]/1600
    g['PLATE'] = cv2.imread(f'{A}/plate.jpg'); g['FULL'] = cv2.imread(f'{A}/full.jpg')
    # foto e plote me detaj per makro
    sh = cv2.addWeighted(src, 1.55, cv2.GaussianBlur(src, (0, 0), 1.6), -.55, 0)
    g['SRC'] = grade(sh); S = {}
    for n in 'ABCDEF':
        m = cv2.imread(f'{A}/m_{n}.png', 0); m = cv2.resize(m, (src.shape[1], src.shape[0]), interpolation=cv2.INTER_CUBIC)
        x, y, w, h = cv2.boundingRect((m > 8).astype(np.uint8)); x -= 4; y -= 4; w += 8; h += 8
        a = np.clip((m[y:y+h, x:x+w].astype(np.float32)-70)/140, 0, 1)
        S[n] = dict(rgb=g['SRC'][y:y+h, x:x+w].copy(), a=a, c=((x+w/2)/K, (y+h/2)/K+EX), wh=(w, h))
        # mbush ngjyren jashte konturit qe skaji te mos kete vije te bardhe/kuqe
        core = (a > .97).astype(np.uint8); core = cv2.erode(core, np.ones((3, 3), np.uint8))
        r = S[n]['rgb'].astype(np.float32); num = cv2.GaussianBlur(r*core[..., None], (0, 0), 3); den = cv2.GaussianBlur(core.astype(np.float32), (0, 0), 3)
        f = num/np.maximum(den, 1e-3)[..., None]; k = (core == 0)&(den > .01); r[k] = f[k]; S[n]['rgb'] = np.clip(r, 0, 255).astype(np.uint8)
    g['S'] = S; g['PLATE'] = grade(PLATE); g['FULL'] = grade(FULL)
    g['BGE'] = bg_end(); g['T'] = texts()
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g['VIG'] = (1-.42*np.clip(np.hypot((xx-W/2)/760, (yy-H/2)/1180)-.42, 0, 1)**1.4)[..., None].astype(np.float32)
    g['TOPSH'] = (np.clip(1-yy/820, 0, 1)**1.3)[..., None].astype(np.float32)
    rng = np.random.default_rng(11)
    g['GRAIN'] = [rng.normal(0, 2.0, (H, W, 1)).astype(np.float32) for _ in range(4)]
    g['PART'] = particles()

def grade(im):
    f = im.astype(np.float32)/255; f = np.clip((f-.03)*1.03, 0, 1)
    f = f*(1-.30)+(.30)*(f*f*(3-2*f)); f = f**1.12
    l = f.mean(2, keepdims=True); f = np.clip(l+(f-l)*1.0, 0, 1)
    f = f*np.array([1.05, .955, 1.0], np.float32); f = np.clip(f, 0, 1)
    return (f*255).astype(np.uint8)

def bg_end():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); d = np.clip(np.hypot((xx-540)/900, (yy-900)/1150), 0, 1)[..., None]
    c0, c1 = np.array([24, 22, 236], np.float32), np.array([8, 0, 120], np.float32); b = c0*(1-d)+c1*d
    t = FULL[2550:3180, 0:1600].astype(np.float32); t = cv2.resize(t-cv2.GaussianBlur(t, (0, 0), 25), (W, H)); return b+t*.5

def font(n, s): return ImageFont.truetype(f'{P2}/{n}.ttf', s)
def ttext(s, fn, size, col=(255, 255, 255), shadow=.55, blur=16, pill=None, pad=70):
    f = font(fn, size); x0, y0, x1, y1 = f.getbbox(s); w, h = x1-x0, y1-y0; px, py = (54, 38) if pill else (0, 0)
    im = Image.new('RGBA', (w+2*(pad+px), h+2*(pad+py)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if pill:   # skaje te lemuara: vizato 4x dhe zvogelo
        b = Image.new('L', (im.width*4, im.height*4), 0); ImageDraw.Draw(b).rounded_rectangle((pad*4, pad*4, (pad+w+2*px)*4, (pad+h+2*py)*4), radius=(h+2*py)*2, fill=255)
        im.paste(pill+(255,), (0, 0), b.resize(im.size, Image.LANCZOS)); im.putalpha(b.resize(im.size, Image.LANCZOS))
    d.text((pad+px-x0, pad+py-y0), s, font=f, fill=col)
    a = np.array(im).astype(np.float32); al = a[..., 3]/255; s_ = cv2.GaussianBlur(np.roll(al, 8, 0), (0, 0), blur)*shadow
    o = al+s_*(1-al); rgb = a[..., :3][..., ::-1]*(al/np.maximum(o, 1e-4))[..., None]
    return rgb, o
def texts():
    L = Image.open(f'{P2}/Logo.webp').convert('RGBA'); L = np.array(L).astype(np.float32)
    r = Image.new('L', (L.shape[1]*4, L.shape[0]*4), 0); ImageDraw.Draw(r).rounded_rectangle((8, 8, L.shape[1]*4-9, L.shape[0]*4-9), radius=190, fill=255)
    L[..., 3] = np.minimum(L[..., 3], np.array(r.resize((L.shape[1], L.shape[0]), Image.LANCZOS)))
    return dict(w0=ttext('CILIN', 'M900i', 300), w1=ttext('PO E', 'M900i', 300), w2=ttext('MERR', 'M900i', 300), w3=ttext('TI?', 'M900i', 380),
        h1=ttext('BURGERA', 'M900i', 178), h2=ttext('NGA 2.00€', 'M900i', 122, col=(230, 1, 3), pill=(255, 255, 255)),
        s1=ttext('NJË KAFSHATË.', 'M900i', 108), s2=ttext('E KUPTON.', 'M900i', 156),
        c1=ttext('Porosit tani', 'M900', 62, col=(230, 1, 3), pill=(255, 255, 255), shadow=.35), c2=ttext('043 809 217', 'M900', 92),
        logo=(L[..., :3][..., ::-1], L[..., 3]/255))

def particles():
    r = np.random.default_rng(5); out = []
    for n, tl in LAND.items():
        for _ in range(20 if n != 'E' else 46):
            a = r.uniform(0, 6.28); v = r.uniform(350, 1150)*(1.25 if n == 'E' else 1)
            out.append((n, tl, a, v, r.uniform(1.0, 2.6), r.uniform(-9, 9), r.uniform(.3, .75), r.choice(3, p=[.7, .3, 0]), r.uniform(.55, 1.)))
    fl = [(r.uniform(0, W), r.uniform(0, H), r.uniform(.5, 3.2), r.uniform(0, 6.3), r.uniform(-1.6, 1.6), r.uniform(-60, 60), r.choice(3, p=[.75, .25, 0])) for _ in range(46)]
    return out, fl
PC = [(150, 205, 238), (52, 98, 158), (60, 160, 70)]       # susam, therrime, erz (BGR)

# ---------- vizatimi ----------
def blend(fr, rgb, a, M, alpha=1., dark=None, blur=0):
    """ngjit nje shtrese me matrice 2x3; punon vetem ne pjesen qe duket"""
    h, w = a.shape; c = (M@np.array([[0, w, w, 0], [0, 0, h, h], [1, 1, 1, 1.]])).T; pd = int(blur*3)+2
    x0, y0 = np.floor(c.min(0)-pd).astype(int); x1, y1 = np.ceil(c.max(0)+pd).astype(int)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1-x0 < 2 or y1-y0 < 2 or alpha <= .003: return
    N = M.copy(); N[:, 2] -= (x0, y0); sz = (int(x1-x0), int(y1-y0))
    sc = math.sqrt(abs(np.linalg.det(M[:, :2]))); fl = cv2.INTER_LINEAR if sc > .6 else cv2.INTER_AREA
    if sc < .5:   # shmang dridhjen e skajeve kur zvogelohet
        k = .5; rgb = cv2.resize(rgb, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); a = cv2.resize(a, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_AREA); N[:, :2] /= k
    al = cv2.warpAffine(a, N, sz, flags=cv2.INTER_LINEAR)
    if blur > .4: al = cv2.GaussianBlur(al, (0, 0), blur)
    al = (al*alpha)[..., None]; R = fr[y0:y1, x0:x1]
    if dark is not None: R += (np.array(dark, np.float32)-R)*al; return
    im = cv2.warpAffine(rgb, N, sz, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    if blur > .4: im = cv2.GaussianBlur(im, (0, 0), blur)
    R += (im-R)*al
def mat(cx, cy, s, rot, px, py, sy=1.):
    c, n = math.cos(rot)*s, math.sin(rot)*s
    m = np.array([[c, -n*sy, 0], [n, c*sy, 0]], np.float64); m[:, 2] = np.array([px, py])-m[:, :2]@np.array([cx, cy]); return m
def cam(cx, cy, z, rot=0, ox=0, oy=0): return mat(cx, cy, z, rot, W/2+ox, H/2+oy)
def bgd(img, C, blur=0):
    f = cv2.warpAffine(img, C, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if blur > .4: f = cv2.GaussianBlur(f, (0, 0), blur)
    return f.astype(np.float32)
def put(fr, key, x, y, s=1., rot=0., a=1.):
    rgb, al = T[key]; blend(fr, rgb, al, mat(al.shape[1]/2, al.shape[0]/2, s, rot, x, y), a)
def sprite(fr, n, C, dx=0, dy=0, s=1., r=0., lift=0., sy=1., sh=True, blur=0, a=1.):
    """burger ne vendin e vet ne tabaka + zhvendosje; lift = lartesia per hijen"""
    q = S[n]; w, h = q['wh']; z = math.hypot(C[0, 0], C[1, 0]); cr = math.atan2(C[1, 0], C[0, 0])
    p = C@np.array([q['c'][0]+dx, q['c'][1]+dy, 1])
    if sh:
        g = C@np.array([q['c'][0]+dx*.35+16+lift*150, q['c'][1]+dy*.35+24+lift*210, 1])
        blend(fr, q['rgb'], q['a'], mat(w/2, h/2, z/K*(1+lift*.25), cr+r, g[0], g[1]), .5*(1-.75*clamp(lift))*a, dark=(18, 14, 60), blur=11+lift*48)
    blend(fr, q['rgb'], q['a'], mat(w/2, h/2, z*s/K, cr+r, p[0], p[1], sy), a, blur=blur)

def shake(t, ev, amp, d=.32, f=17):
    x = t-ev
    if x < 0 or x > d*2.2: return 0, 0, 0
    k = amp*math.exp(-x/d*3.2); return k*math.sin(x*f*6.28+ev*7), k*.9*math.cos(x*f*5.1+ev*3), k*.00055*math.sin(x*f*4.4+1)
def dots(fr, L):
    lay = np.clip(fr, 0, 255).astype(np.uint8)
    for x, y, r, an, c, ax in L:
        if -30 < x < W+30 and -30 < y < H+30:
            cv2.ellipse(lay, (int((x+2)*16), int((y+3)*16)), (int(r*16), int(r*ax*16)), math.degrees(an), 0, 360, tuple(int(v*.35) for v in PC[c]), -1, cv2.LINE_AA, 4)
            cv2.ellipse(lay, (int(x*16), int(y*16)), (int(r*16), int(r*ax*16)), math.degrees(an), 0, 360, PC[c], -1, cv2.LINE_AA, 4)
    fr[:] = lay
def word(fr, key, t, t0, x, y, rot=-.05):
    k = seg(t, t0, t0+.13); put(fr, key, x, y, lerp(1.55, 1., e_out(k))*(1+.03*seg(t, t0, t0+.5)), rot, clamp(k*3))

# ---------- skenat ----------
#        qendra (koord. 1600x2000), zoom fillim->fund, kendi
MAC = [((800, 1440), (1.95, 1.72), -.05), ((1130, 660), (2.15, 1.88), .06), ((1010, 1040), (2.25, 1.98), -.07), ((660, 690), (2.2, 1.9), .05)]
def macro(t):
    i = min(3, int(t/.5)); u = (t-i*.5)/.5; (cx, cy), (z0, z1), r = MAC[i]
    z = lerp(z0, z1, e_out(clamp(u*1.4)))+.10*u; z *= 1+.35*(1-e_out(clamp(u/.22)))
    sx, sy, sr = shake(t, i*.5, 16)
    C = cam(cx*K+(u-.5)*46*(1 if i % 2 else -1), (cy-150)*K, z/K, r*(1-.5*u)+sr, sx, sy)
    f = bgd(SRC, C); f *= 1-.62*TOPSH; f += 90*math.exp(-(t-i*.5)/.035)
    word(f, f'w{i}', t, i*.5, 540, 430); return f

def drop(t):
    ox = oy = r = 0; punch = 0
    for n, tl in LAND.items():
        a = shake(t, tl, 34 if n == 'E' else 20); ox += a[0]; oy += a[1]; r += a[2]
        if t > tl: punch += (.075 if n == 'E' else .038)*math.exp(-(t-tl)/.09)
    sl = e_io(seg(t, 2.0, 6.0)); z = lerp(.735, .70, e_out(seg(t, 2, 4)))+.035*seg(t, 4, 6)
    C = cam(800, EX+905-lerp(0, 45, e_io(seg(t, 3.6, 4.4))), z*(1+punch), lerp(-.055, .0, e_out(seg(t, 2, 4.2)))+r+.012*seg(t, 4, 6), ox, oy+lerp(0, 40, e_io(seg(t, 3.6, 4.4))))
    kf = seg(t, 4.0, 4.16)
    f = bgd(PLATE, C) if kf < 1 else bgd(FULL, C)
    if kf < 1:
        for n in sorted(LAND, key=LAND.get):
            tl = LAND[n]; u = (t-(tl-.36))/.36
            if u <= 0: continue
            if u < 1:
                e = u**2.1; h = 1-e; d = dict(A=(-420, -260), B=(420, -300), C=(-460, 160), D=(480, 80), E=(60, 420))[n]
                sprite(f, n, C, d[0]*h*1.9, d[1]*h*1.9, 1+3.2*h, (.9 if n in 'BD' else -.9)*h, lift=h*1.1, a=clamp(u*30))
            else:
                x = t-tl; q = math.exp(-x/.085)*math.cos(x*32)
                hop = sum(.03*math.exp(-(t-o)/.07)*math.sin(min((t-o)*26, 3.14)) for o in LAND.values() if o > tl and t > o)
                sprite(f, n, C, 0, -hop*260, 1+.075*q*-1+hop, 0, lift=hop*2, sy=1-.05*q)
        if kf > 0: f += (bgd(FULL, C)-f)*e_io(kf)
    L = []
    for n, tl, a, v, tau, w, r_, c, k in PART[0]:
        x = t-tl
        if 0 < x < 1.1:
            q = S[n]['c']; s0 = 150; d = s0+v*(1-math.exp(-x*3.4))/3.4*1.5; p = C@np.array([q[0]+math.cos(a)*d, q[1]+math.sin(a)*d, 1])
            up = 1+1.3*math.sin(min(x*3.1, 3.14))*k; L.append((p[0], p[1], 8.5*k*up*(1-seg(x, .8, 1.1)), a+w*x*(1 if x < 1 else 0), int(c), .58))
    dots(f, L)
    for n, tl in LAND.items():
        if t >= tl: f += (75 if n == 'E' else 34)*math.exp(-(t-tl)/.03)
    if t < 2.12: f += 90*math.exp(-(t-2)/.035)
    if t > 4.35:
        f *= 1-.42*TOPSH*seg(t, 4.35, 4.7)
        word(f, 'h1', t, 4.5, 540, 345, -.045)
        if t > 5.0: word(f, 'h2', t, 5.0, 540, 535, -.045)
    return f

def jump(t):
    """slow-motion: burgeri kercen drejt kameres"""
    u = seg(t, T_JUMP, T_END); up = e_out(clamp(u/.62)); ex = max(0, (u-.80)/.20)**2.6
    C = cam(800, EX+905-45+up*60, .735+.20*up, .012+.05*up, 0, 40*(1-up)); f = bgd(PLATE, C, 0)
    for n in 'ABCD': sprite(f, n, C)
    bl = up*13
    if bl > .5: s = cv2.resize(f, (W//2, H//2), interpolation=cv2.INTER_AREA); f = cv2.resize(cv2.GaussianBlur(s, (0, 0), bl/2), (W, H))
    f *= 1-up*np.array([.62, .62, .34], np.float32)
    q = S['E']; w, h = q['wh']; p0 = C@np.array([q['c'][0], q['c'][1], 1]); z0 = math.hypot(C[0, 0], C[1, 0])/K
    s = lerp(z0, 1.06, up)*(1+.10*u)*(1+3.6*ex); rot = lerp(.02, -.20, up)+.10*u-.5*ex
    x, y = lerp(p0[0], 545, up), lerp(p0[1], 930, up)-26*math.sin(u*3.0)
    _, fl = PART; back, front = [], []
    for px, py, sz, a, wv, vx, c in fl:
        k = up*(.35+sz*.3); X = 540+(px-540)*(.35+.65*up)*(1+.14*u*sz)*(1+ex*2)+vx*u*.4; Y = 940+(py-940)*(.35+.65*up)*(1+.14*u*sz)*(1+ex*2)+u*u*60*sz-60*u
        (front if sz > 2.1 else back).append((X, Y, 5.5*sz*clamp(up*3), a+wv*u*2.2, int(c), .58))
    dots(f, back)
    F = S['F']; fw, fh = F['wh']
    for i, (ax, ay, fs, fr0, vr) in enumerate([(150, 520, 1.15, .4, 1.5), (930, 610, 1.35, -.8, -1.3), (200, 1390, 1.5, 1.3, -1.1), (905, 1440, 1.2, 2.2, 1.4), (720, 330, .95, 1.0, 1.2)]):
        X = lerp(540, ax, up)+(ax-540)*(.10*u+ex*2.2); Y = lerp(1150, ay, up)+(ay-940)*(.08*u+ex*2.2)+u*u*50
        blend(f, F['rgb'], F['a'], mat(fw/2, fh/2, fs*clamp(up*1.6)*(1+ex*1.5)+1e-3, fr0+vr*(up*.8+u*.6), X, Y), clamp(up*5), blur=2.2 if i in (0, 4) else 0)
    blend(f, q['rgb'], q['a'], mat(w/2, h/2, s*1.02, rot, x+30, y+70), .45*up, dark=(10, 6, 34), blur=34)
    blend(f, q['rgb'], q['a'], mat(w/2, h/2, s, rot, x, y))
    dots(f, front); return f

def end(t):
    x = t-T_END; f = BGE.copy(); z = 1+.05*x/3
    sx, sy, sr = shake(t, T_END, 24)
    q = S['E']; w, h = q['wh']; k = e_out(seg(x, 0, .38)); s = lerp(2.6, .92, k)*(1+.035*x/3); y = 835+12*math.sin(x*2.1); rot = lerp(-.5, -.06, k)+.02*math.sin(x*1.6)
    # drita prapa burgerit
    g = np.exp(-(((np.arange(W)-540)/430.)**2))[None, :]*np.exp(-(((np.arange(H)-y)/430.)**2))[:, None]; f += (g*k)[..., None].astype(np.float32)*np.array([26, 40, 62], np.float32)
    _, fl = PART; L = [(540+(px-540)*(1.05+.03*x)+sx, 835+(py-940)*(.95+.03*x)+sy+8*math.sin(x*1.5+a), 3.6*sz, a+wv*x*.5, int(c), .58) for px, py, sz, a, wv, vx, c in fl if not (py > 1130 and 60 < px < 1020)]
    dots(f, L)
    blend(f, q['rgb'], q['a'], mat(w/2, h/2, s*.96, rot, 560+sx, y+75+sy), .55, dark=(4, 0, 44), blur=36)
    blend(f, q['rgb'], q['a'], mat(w/2, h/2, s, rot, 540+sx, y+sy))
    f += 120*math.exp(-x/.05)
    a = seg(x, .25, .45); put(f, 'logo', 540, 345, lerp(.6, .84, e_back(a)) if a else .1, 0, a)
    if x > .5: word(f, 's1', t, T_END+.5, 540, 1245, -.045)
    if x > .75: word(f, 's2', t, T_END+.75, 540, 1378, -.045)
    a = seg(x, 1.1, 1.4)
    if a:
        pu = 1+.03*max(0, math.sin((x-1.5)*6.283))**3 if x > 1.5 else 1
        put(f, 'c1', 540, 1530+60*(1-e_out(a)), pu, 0, a)
    a = seg(x, 1.25, 1.55); put(f, 'c2', 540, 1640+60*(1-e_out(a)), 1, 0, a)
    return f

def scene(t): return macro(t) if t < 2 else drop(t) if t < T_JUMP else jump(t) if t < T_END else end(t)
def fast(t):
    return any(c <= t < c+.12 for c in CUTS) or 2.1 < t < 4.2 or 6 <= t < 6.35 or 7.15 < t < 7.8
def frame(i, fps=None):
    fps = fps or FPS; t = i/fps; n = (6 if fps >= 100 else 8) if fast(t) else 1; acc = 0
    lo = max([b for b in CUTS+[2., T_JUMP, T_END]+[0.] if b <= t+1e-6])   # mos e perziej prerjen
    for j in range(n):
        acc = acc+scene(max(lo, t-(j/n)*(.9/fps)+1e-7))
    f = acc/n*VIG+GRAIN[i % 4]
    return np.clip(f, 0, 255).astype(np.uint8)
def work(i): return frame(i).tobytes()

if __name__ == '__main__':
    load()
    if os.environ.get('PREVIEW'):
        ts = [float(x) for x in os.environ['PREVIEW'].split(',')]
        with Pool(4) as p: fs = p.starmap(frame, [(round(x*120), 120) for x in ts])
        c = 5; fs = [cv2.resize(x, (400, 711), interpolation=cv2.INTER_AREA) for x in fs]; fs += [np.zeros_like(fs[0])]*(-len(fs) % c)
        cv2.imwrite(OUT, np.vstack([np.hstack(fs[k:k+c]) for k in range(0, len(fs), c)])); sys.exit()
    N = round(DUR*FPS); a, b = (int(x) for x in os.environ.get('RANGE', f'0,{N}').split(','))
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
        '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
    with Pool(4) as p:
        for fr in p.imap(work, range(a, b), chunksize=4): ff.stdin.write(fr)
    ff.stdin.close(); sys.exit(ff.wait())
