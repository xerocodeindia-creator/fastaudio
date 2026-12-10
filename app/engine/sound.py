"""SFX (only on infographic beats, no whoosh on image cuts) and the final mix."""
import subprocess, wave
import numpy as np

SR = 44100


def _tone(f0, f1, d, decay):
    t = np.arange(int(SR * d)) / SR; f = np.linspace(f0, f1, len(t)); ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * decay)


def pop(pitch=1.0):
    s = _tone(900 * pitch, 420 * pitch, 0.09, 45); h = _tone(2200 * pitch, 1500 * pitch, 0.03, 120); s[:len(h)] += 0.3 * h
    return s * np.minimum(1, np.arange(len(s)) / (SR * 0.002))


def tick():
    t = np.arange(int(SR * 0.025)) / SR
    return np.random.RandomState(1).randn(len(t)) * np.exp(-t * 260) * 0.6 + np.sin(2 * np.pi * 3200 * t) * np.exp(-t * 200) * 0.4


def thump():
    return _tone(110, 40, 0.35, 9) * 1.2


def shimmer():
    t = np.arange(int(SR * 0.7)) / SR
    s = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * (5 + i)) for i, f in enumerate([1568, 2093, 2637, 3136]))
    return s * np.minimum(1, t / 0.01) * 0.35


def whoosh(seed=0):
    n = int(SR * 0.32); t = np.arange(n) / SR
    noise = np.random.RandomState(seed).randn(n)
    env = np.sin(np.pi * np.clip(t / 0.32, 0, 1)) ** 2
    # sweep: crude band-pass by mixing differently smoothed noise
    k1 = np.convolve(noise, np.ones(6) / 6, "same"); k2 = np.convolve(noise, np.ones(40) / 40, "same")
    mixw = np.linspace(0, 1, n)
    return (k1 * mixw + k2 * (1 - mixw) * 3) * env * 0.5


def make_sfx(path, dur, info_events, whooshes=()):
    """info_events: list of (bar_times, takeaway_time or None)."""
    out = np.zeros(int(SR * (dur + 1)))

    def add(sig, t, g):
        i = int(max(0, t) * SR); n = min(len(sig), len(out) - i)
        if n > 0:
            out[i:i + n] += sig[:n] * g
    for ev in info_events:
        bars, tk = ev[0], ev[1]
        light = len(ev) > 2 and ev[2] == "pop"
        for i, t in enumerate(bars):
            add(pop(1 + 0.12 * i), t - 0.03, 0.26 if light else 0.32)
            if not light:
                for k in range(6):
                    add(tick(), t + 0.1 + k * 0.12, 0.07)
        if tk is not None:
            add(thump(), tk, 0.38); add(shimmer(), tk, 0.4)
    last = -9
    for i, t in enumerate(sorted(whooshes)):
        if t - last < 0.6:
            continue
        add(whoosh(i), t - 0.16, 0.16); last = t
    out = np.clip(out, -1, 1)
    with wave.open(path, "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes((out * 32767).astype(np.int16).tobytes())


def mix(voice, sfx, bgm, out_wav, dur, bgm_vol=0.22):
    inputs = ["-i", voice, "-i", sfx]
    if bgm:
        inputs += ["-stream_loop", "-1", "-i", bgm]
        fc = (f"[0:a]apad,atrim=0:{dur}[v];[1:a]atrim=0:{dur},volume=0.8[s];"
              f"[2:a]atrim=0:{dur},volume={bgm_vol},afade=t=out:st={max(0, dur - 1.2)}:d=1.2[m];"
              f"[v][s][m]amix=inputs=3:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    else:
        fc = f"[0:a]apad,atrim=0:{dur}[v];[1:a]atrim=0:{dur},volume=0.8[s];[v][s]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", fc, "-map", "[a]", "-ar", "44100", "-ac", "2", out_wav], check=True)
