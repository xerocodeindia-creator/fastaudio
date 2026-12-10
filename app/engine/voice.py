"""Voice: ElevenLabs TTS with character timestamps, speed-up, and word timings.

Two ways to get word timings:
1. ElevenLabs /with-timestamps (exact): character times -> word times.
2. Fallback for an uploaded MP3: silence detection + dynamic-programming fit (from the Parle-G kit).
"""
import base64, json, re, subprocess
import requests

TAG = re.compile(r"\[[^\]]*\]")


def spoken_words(text):
    """Words actually spoken (audio tags removed)."""
    return TAG.sub(" ", text).split()


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def list_voices(api_key):
    r = requests.get("https://api.elevenlabs.io/v1/voices", headers={"xi-api-key": api_key}, timeout=30)
    if r.status_code == 401 and "missing_permissions" in r.text:
        raise RuntimeError("Key sahi hai, lekin isme 'Voices: Read' ki permission band hai. ElevenLabs mein nayi key banao jisme "
                           "Text to Speech, Speech to Text aur Voices (Read) on ho. Tab tak neeche aawaz ki ID khud daal sakte ho.")
    if r.status_code == 401:
        raise RuntimeError("ElevenLabs ne key reject kar di. Key dobara copy karke daalo.")
    if r.status_code != 200:
        raise RuntimeError(f"ElevenLabs error {r.status_code}: {r.text[:200]}")
    return [{"voice_id": v["voice_id"], "name": v.get("name", ""), "category": v.get("category", "")}
            for v in r.json().get("voices", [])]


def resolve_voice(api_key, v):
    """Accept a voice ID or a voice name; return the ID."""
    v = (v or "").strip()
    if re.fullmatch(r"[A-Za-z0-9]{16,40}", v):
        return v
    want = norm(v)
    for x in list_voices(api_key):
        if norm(x["name"]) == want or (want and want in norm(x["name"])):
            return x["voice_id"]
    raise RuntimeError(f"ElevenLabs mein '{v}' naam ki aawaz nahi mili. Settings mein channel ki aawaz list se chuno.")


def tts_with_timestamps(api_key, voice_id, text, model_id="eleven_v3", stability=0.5, similarity=0.75):
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps?output_format=mp3_44100_128"
    body = {"text": text, "model_id": model_id,
            "voice_settings": {"stability": stability, "similarity_boost": similarity}}
    r = requests.post(url, json=body, headers={"xi-api-key": api_key}, timeout=300)
    if r.status_code != 200:
        raise RuntimeError(f"ElevenLabs error {r.status_code}: {r.text[:300]}")
    j = r.json()
    audio = base64.b64decode(j["audio_base64"])
    al = j.get("alignment") or j.get("normalized_alignment")
    return audio, al


def words_from_alignment(al, script_words):
    """Turn ElevenLabs character alignment into [(word, start, end)] matching script_words.
    Returns None if they cannot be matched (caller falls back)."""
    if not al:
        return None
    chars, st, en = al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]
    toks, cur, cs, ce, inside = [], "", None, None, False
    for c, a, b in zip(chars, st, en):
        if c == "[":
            inside = True
        if inside:
            if c == "]":
                inside = False
            continue
        if c.isspace():
            if cur:
                toks.append((cur, cs, ce)); cur = ""
            continue
        if not cur:
            cs = a
        cur += c; ce = b
    if cur:
        toks.append((cur, cs, ce))
    toks = [t for t in toks if norm(t[0])]
    sw = [w for w in script_words if norm(w)]
    if len(toks) != len(sw):
        return None
    out = []
    for w, (t, a, b) in zip(sw, toks):
        out.append([w, float(a), float(b)])
    return out


def speed_up(src, dst, rate):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af", f"atempo={rate}",
                    "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", dst], check=True)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip()
    return float(out)


def syl(w):
    w = re.sub(r"[^a-zA-Z]", "", w.lower())
    return max(1, len(re.findall(r"[aeiou]+", w)))


def align_by_silence(audio_path, words):
    """Fallback: fit words to speech intervals found by silencedetect (Parle-G kit method)."""
    W = [syl(w) for w in words]
    punct = [1 if re.search(r"[.,?!]$", w) else 0 for w in words]
    out = subprocess.run(["ffmpeg", "-i", audio_path, "-af", "silencedetect=n=-32dB:d=0.12", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    ss = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", out)]
    se = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", out)]
    dur = duration(audio_path)
    iv, t = [], 0.0
    for a, b in zip(ss, se):
        if a - t > 0.05:
            iv.append((t, a))
        t = b
    if dur - t > 0.05:
        iv.append((t, dur))
    iv = [(a, b) for a, b in iv if b - a > 0.08]
    N, M = len(words), len(iv)
    if M == 0:
        iv, M = [(0.0, dur)], 1
    if M > N:  # merge smallest gaps until we have at most N intervals
        while len(iv) > N:
            gaps = [iv[i + 1][0] - iv[i][1] for i in range(len(iv) - 1)]
            k = gaps.index(min(gaps)); iv[k:k + 2] = [(iv[k][0], iv[k + 1][1])]
        M = len(iv)
    rate = sum(W) / sum(b - a for a, b in iv)
    INF = 1e18
    pre = [0]
    for x in W:
        pre.append(pre[-1] + x)
    cost = [[INF] * (N + 1) for _ in range(M + 1)]
    back = [[None] * (N + 1) for _ in range(M + 1)]
    cost[0][0] = 0
    for m in range(1, M + 1):
        d = iv[m - 1][1] - iv[m - 1][0]
        for n in range(1, N + 1):
            best, bk = INF, None
            for k in range(max(0, n - 18), n):
                if cost[m - 1][k] >= INF:
                    continue
                s = (pre[n] - pre[k]) / rate
                c = cost[m - 1][k] + (s - d) ** 2 / max(d, 0.3) + (0 if punct[n - 1] else 0.25)
                if c < best:
                    best, bk = c, k
            cost[m][n], back[m][n] = best, bk
    if cost[M][N] >= INF:  # give up on intervals: spread evenly by syllables
        tot = dur * 0.98; t = 0.0; outw = []
        for w, s in zip(words, W):
            d = tot * s / sum(W); outw.append([w, round(t, 3), round(t + d, 3)]); t += d
        return outw
    n, segs = N, []
    for m in range(M, 0, -1):
        k = back[m][n]; segs.append((iv[m - 1], k, n)); n = k
    segs.reverse()
    wt = []
    for (a, b), k, n in segs:
        s = pre[n] - pre[k]; t = a
        for i in range(k, n):
            d = (b - a) * W[i] / s; wt.append([words[i], round(t, 3), round(t + d, 3)]); t += d
    return wt
