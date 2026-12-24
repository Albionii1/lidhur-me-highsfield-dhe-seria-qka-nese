#!/usr/bin/env python3
"""Zeri origjinal per burgera_kampanja (i sintetizuar, pa te drejta autori). python3 burgera_zeri.py dalja.wav"""
import sys, wave, numpy as np
from scipy.signal import butter, sosfilt
SR, D = 48000, 10.5; N = int(SR*D); mix = np.zeros((N, 2)); kickbus = np.zeros(N); r = np.random.default_rng(2)
tt = lambda d: np.arange(int(SR*d))/SR
def flt(x, f, k, o=2): return sosfilt(butter(o, np.array(f)/(SR/2), k, output='sos'), x)
def add(t, x, g=1., pan=0.):
    i = max(0, int(t*SR)); x = x[:N-i]; mix[i:i+len(x), 0] += x*g*min(1, 1-pan); mix[i:i+len(x), 1] += x*g*min(1, 1+pan)
def kick(d=.38, f=48, top=150): t = tt(d); return np.sin(2*np.pi*(f*t+top/28*(1-np.exp(-28*t))))*np.exp(-t*8)+flt(r.normal(0, 1, len(t)), 2500, 'high')*np.exp(-t*260)*.25
def boom(d=1.3): t = tt(d); return np.tanh(1.8*np.sin(2*np.pi*(36*t+110/16*(1-np.exp(-16*t))))*np.exp(-t*3.1))+flt(r.normal(0, 1, len(t)), 700, 'low')*np.exp(-t*13)*1.3
def slap(d=.25): t = tt(d); n = r.normal(0, 1, len(t)); return flt(n, [700, 5200], 'band')*(np.exp(-t*34)+.5*np.exp(-((t-.013)/.004)**2))
def hat(d=.06, k=75): t = tt(d); return flt(r.normal(0, 1, len(t)), 7500, 'high')*np.exp(-t*k)
def whoosh(d, up=True):
    t = tt(d); x = r.normal(0, 1, len(t)); lo, mi, hi = flt(x, [200, 700], 'band'), flt(x, [700, 2200], 'band'), flt(x, [2200, 7000], 'band'); u = t/d
    u = u if up else 1-u; return (lo*(1-u)+mi*np.sin(np.pi*u)+hi*u**2*.8)*(u**2.2)*np.minimum(1, (d-t)/.012)*np.minimum(1, t/.01)
def bass(f, d): t = tt(d); s = sum(np.sin(2*np.pi*f*k*t)/k for k in range(1, 9)); return np.tanh(flt(s, 480, 'low')*1.5)*np.minimum(1, t/.006)*np.minimum(1, (d-t)/.02)
def stab(fs, d=.5): t = tt(d); s = sum(np.sin(2*np.pi*f*k*t+k)/k for f in fs for k in (1, 2, 3, 5)); return flt(s, 2600, 'low')*np.exp(-t*7)*np.minimum(1, t/.003)
B = .5
def K(t, g=.95):
    add(t, kick(), g); i = int(t*SR); e = 1-.75*np.exp(-tt(.3)*13); kickbus[i:i+len(e)] = np.maximum(kickbus[i:i+len(e)], (1-e)[:N-i])
bed = []
# 0-2: kater prerje
for i in range(4): K(i*B); add(i*B, slap(), .55); add(i*B, boom(.5), .35); add(i*B+.25, hat(), .3, .3); add(i*B+.375, hat(), .2, -.3)
add(1.55, whoosh(.45), .5)
# renia e burgerave
for t, big in ((2.5, 0), (3.0, 0), (3.5, 0), (3.625, 0), (4.0, 1)):
    add(t-.36, whoosh(.36), .55, .35 if big == 0 and t < 3 else -.2); add(t, boom(1.6 if big else .6), .95 if big else .6); add(t, slap(), .8 if big else .6); K(t, .8)
t = tt(1.5); add(2.5, flt(r.normal(0, 1, len(t)), 3000, 'high')*(t/1.5)**3, .16)
# ritmi 4-6
for i in range(4):
    K(4+i*B); add(4.25+i*B, hat(.14, 26), .3, .2)
    for q in (.125, .375): add(4+i*B+q, hat(), .17, -.3)
    if i % 2: add(4+i*B, slap(.3), .7)
bl = [(4, 49), (4.375, 49), (4.75, 58.27), (5, 65.41), (5.375, 49), (5.75, 43.65)]
for t0, f in bl: bed.append((t0, bass(f, .3), .42))
add(4.5, stab([196, 233.1, 293.7]), .16); add(5.0, stab([196, 261.6, 311.1]), .2)
# slow-motion: zbrazje, rrahje zemre, ngritje
add(6.0, whoosh(.5, False), .7); add(6.0, boom(1.4), .6)
t = tt(1.5); u = t/1.5; add(6.0, np.sin(2*np.pi*(55*t+20*u**2*t))*np.minimum(1, t/.2)*.5*(1-u**8), .35)
for h in (6.55, 6.72): add(h, kick(.3, 42, 50), .55)
ph = np.cumsum(180*2**(u*2.6))/SR; add(6.0, (flt(r.normal(0, 1, len(t)), [900, 6000], 'band')*.8+np.sin(2*np.pi*ph)*.25)*u**3*np.minimum(1, (1.5-t)/.02), .5)
# fundi
add(7.5, boom(2.0), 1.05); add(7.5, slap(), .9); add(7.5, flt(r.normal(0, 1, SR*2), 5000, 'high')*np.exp(-tt(2)*2.6), .2)
for i in range(5):
    K(7.5+i*B)
    if i % 2: add(7.5+i*B, slap(.3), .65)
    for q in (.125, .25, .375): add(7.5+i*B+q, hat(.12 if q == .25 else .06, 30 if q == .25 else 75), .26 if q == .25 else .16, .3 if q == .25 else -.3)
for t0, f in [(7.5, 49), (7.875, 49), (8.25, 58.27), (8.5, 65.41), (8.875, 49), (9.25, 73.4), (9.5, 65.41)]: bed.append((t0, bass(f, .3), .42))
for t0, c in ((8.0, [196, 233.1, 293.7]), (8.25, [233.1, 293.7, 349.2]), (8.6, [261.6, 311.1, 392])): add(t0, stab(c, .7), .22)
K(10.0); add(10.0, boom(.5), .7); add(10.0, slap(), .7); add(10.0, bass(49, .45), .4)
b = np.zeros(N)
for t0, x, g in bed: i = int(t0*SR); b[i:i+len(x)] += x*g
mix += (b*(1-kickbus))[:, None]
mix = flt(mix.T, 28, 'high').T; mix = np.tanh(mix*1.15)
mix[-int(.06*SR):] *= np.linspace(1, 0, int(.06*SR))[:, None]; mix *= .55/np.abs(mix).max()
w = wave.open(sys.argv[1], 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32767).astype('<i2').tobytes()); w.close()
