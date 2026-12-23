# Cuts the game's sounds out of CC0 field recordings (raw/snd, from Freesound, listed on the credits page) -> public/snd/*.mp3
# Loops are made seamless: the end is blended into the start, and .4 s of the start is repeated, so src/audio.js can loop [.1, .1 + length] whatever the decoder adds.
import json, pathlib, subprocess, numpy as np
from scipy.io import wavfile
from scipy import ndimage, signal
R = pathlib.Path(__file__).resolve().parent.parent; S = R / 'raw/snd/w'; O = R / 'build/snd'; O.mkdir(parents=True, exist_ok=True); SR = 44100; info = {}
def src(n): sr, x = wavfile.read(S / f'{n}.wav'); return x.astype(np.float64) / 32768
def filt(x, kind, f): return signal.sosfiltfilt(signal.butter(4, f, kind, fs=SR, output='sos'), x)
def rms(x): return np.sqrt((x ** 2).mean() + 1e-12)
def fade(x, a=.004, b=.03): n, m = int(a * SR), int(b * SR); x = x.copy(); x[:n] *= np.linspace(0, 1, n); x[-m:] *= np.linspace(1, 0, m) ** 2; return x
def save(n, x, peak=None, level=None, loop=0):
    x = x * (peak / np.abs(x).max()) if peak else x * (level / rms(x)); x = np.clip(x, -.99, .99); wavfile.write(O / f'{n}.wav', SR, (x * 32767).astype(np.int16)); info[n] = round(loop, 3)
def shot(n, x, a, b, peak=.8, hp=0, lp=0, fo=.05): x = x[int(a * SR):int(b * SR)]; x = filt(x, 'highpass', hp) if hp else x; x = filt(x, 'lowpass', lp) if lp else x; save(n, fade(x, .003, fo), peak=peak)
def loop(n, x, a, T, cross=.6, level=.12, hp=0, lp=0, even=0):
    c, t = int(cross * SR), int(T * SR); y = x[int(a * SR):int(a * SR) + t + c]; y = filt(y, 'highpass', hp) if hp else y; y = filt(y, 'lowpass', lp) if lp else y
    if even: e = np.sqrt(np.maximum(ndimage.uniform_filter1d(y ** 2, int(even * SR), mode='reflect'), 0)) + 1e-4; y = y / e * rms(y)      # no swells that would give the loop away
    w = np.linspace(0, 1, c); z = y[:t].copy(); z[:c] = y[:c] * np.sqrt(w) + y[t:t + c] * np.sqrt(1 - w); save(n, np.r_[z, z[:int(.4 * SR)]], level=level, loop=T)
b = src('bell'); shot('bell1', b, .63, 2.05, .85, 500, fo=.4); shot('bell2', b, 2.18, 3.9, .85, 500, fo=.4); shot('bell3', b, 4.02, 5.1, .85, 500, fo=.3)
s = src('spokes'); t = filt(s[int(10.8 * SR):int(12.6 * SR)], 'highpass', 900); e = np.abs(t); e = ndimage.uniform_filter1d(e, 400); pk, _ = signal.find_peaks(e, distance=int(.12 * SR), height=e.max() * .35); print('ticks', len(pk))
for i, k in enumerate(pk[-3:]): save(f'tick{i + 1}', fade(t[max(0, k - 500):k + 2200], .001, .03), peak=.7)
g = src('gravel'); shot('skid', g, 11.55, 12.45, .8, 250, fo=.2); loop('soft', g, 6.6, 2.2, .5, .1, 200, 9000, even=.12)
c = src('church'); shot('toll', c, 45.25, 52.5, .7, fo=2.0)
m = src('metal'); d = src('doors'); q = np.zeros(int(1.5 * SR)); u = filt(m[int(43.7 * SR):int(44.7 * SR)], 'highpass', 250); u /= np.abs(u).max(); v = d[int(4.38 * SR):int(4.95 * SR)]; v /= np.abs(v).max(); q[:len(v)] += v; q[int(.05 * SR):int(.05 * SR) + len(u)] += u * np.linspace(.9, .1, len(u)); w = m[int(4.85 * SR):int(5.5 * SR)]; w /= np.abs(w).max(); q[int(.42 * SR):int(.42 * SR) + len(w)] += w * .5; save('crash', fade(q, .002, .3), peak=.95)
shot('thud', d, 1.6, 2.0, .9, 0, 1400, .15); shot('clank', m, 4.86, 5.5, .6, 200, fo=.2)
loop('engine', src('idle'), 3, 6, .8, .16, 28, 3500); loop('road', src('van'), 3.0, 1.5, .35, .12, 160, even=.2); z = src('etrain'); loop('tram', z, 41, 6, 1.0, .13, 50, even=.8)
loop('city', src('citybirds'), 42, 16, 1.5, .07, 90, even=2.5); loop('park', src('park'), .3, 8.5, 1.0, .06, 150, even=1.5); loop('crowd', src('chatter2'), .5, 14, 1.5, .08, 140, even=2); loop('traffic', src('traffic'), 60, 18, 2, .07, 60, even=4)
o = src('dove'); shot('coo', o, 9.4, 11.0, .5, 250, 3000, .1); a = src('air'); y = np.concatenate([a[int(.18 * SR):int(.23 * SR)]]); h = np.random.default_rng(3).standard_normal(int(.75 * SR)); h = filt(h, 'highpass', 1800) * np.exp(-np.linspace(0, 5, len(h))) * np.minimum(1, np.linspace(0, 40, len(h))); h /= np.abs(h).max(); h[:len(y)] += y / np.abs(y).max() * .8; thump = d[int(5.95 * SR):int(6.3 * SR)]; h[int(.38 * SR):int(.38 * SR) + len(thump)] += filt(thump, 'lowpass', 1800) / np.abs(thump).max() * .6; save('doors', fade(h, .003, .1), peak=.7)
(R / 'public/snd').mkdir(exist_ok=True); H = '/home/horly/claude-work/repos/cluj-ride'
subprocess.run(['ssh', 'horly-server', f"docker run --rm --name cluj-ff --user 1000:1000 --entrypoint sh -v {H}:/w jrottenberg/ffmpeg:8-ubuntu -c 'cd /w/build/snd; for f in *.wav; do case $f in city.wav|park.wav|crowd.wav|traffic.wav|tram.wav) q=48k; r=32000;; *) q=72k; r=44100;; esac; ffmpeg -v error -y -i $f -ac 1 -ar $r -b:a $q /w/public/snd/${{f%.wav}}.mp3; done'"], stderr=subprocess.DEVNULL)
print(json.dumps(info)); print(sum(f.stat().st_size for f in (R / 'public/snd').glob('*.mp3')) // 1024, 'KB', len(list((R / 'public/snd').glob('*.mp3'))))
