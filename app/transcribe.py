"""Reel -> Script: download a reel's audio (yt-dlp), transcribe with ElevenLabs Scribe, give Hinglish text.

Own queue thread, so a transcript never waits behind a video render.
"""
import os, queue, re, shutil, subprocess, threading, traceback, unicodedata
import requests
from . import db

Q = queue.Queue()
TX = os.path.join(db.DATA, "tx")
STT_URL = "https://api.elevenlabs.io/v1/speech-to-text"
MAX_SEC = 15 * 60

db.ex("""create table if not exists transcripts(id integer primary key autoincrement, url text, src text, status text,
  stage text, error text, text text, roman text, lang text, caption text, author text, duration real,
  created real, finished real)""")


class TxError(Exception):
    pass


URL_RE = re.compile(r"https?://(?:www\.|m\.)?(?:instagram\.com|instagr\.am)/[^\s,;\"'<>]+", re.I)
ANY_URL_RE = re.compile(r"https?://[^\s,;\"'<>]+", re.I)


def clean_url(u):
    u = u.strip().rstrip(").]")
    m = re.match(r"(https?://(?:www\.|m\.)?(?:instagram\.com|instagr\.am)/(?:[^/?#]+/)?(?:reels?|p|tv)/[A-Za-z0-9_-]+)", u, re.I)
    return (m.group(1).replace("/reels/", "/reel/") + "/") if m else u.split("#")[0]


def find_urls(text):
    found = URL_RE.findall(text or "") or ANY_URL_RE.findall(text or "")
    out = []
    for u in found:
        c = clean_url(u)
        if c not in out:
            out.append(c)
    return out


# ---------- Devanagari -> Roman Hinglish ----------
_C = {"क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
      "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
      "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
      "ष": "sh", "स": "s", "ह": "h", "ळ": "l"}
_NUK = {"क": "q", "ख": "kh", "ग": "g", "ज": "z", "ड": "r", "ढ": "rh", "फ": "f", "य": "y"}
_PRE = {"क़": "q", "ख़": "kh", "ग़": "g", "ज़": "z", "ड़": "r", "ढ़": "rh", "फ़": "f", "य़": "y"}
_V = {"अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o",
      "औ": "au", "ऑ": "o", "ऍ": "e"}
_M = {"ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
      "ॉ": "o", "ॅ": "e"}
_DIG = {chr(0x966 + i): str(i) for i in range(10)}
_EXC = {"है": "hai", "हैं": "hain", "मैं": "main", "में": "mein", "नहीं": "nahi", "यह": "yeh", "वह": "woh",
        "कि": "ki", "हम": "hum", "तुम": "tum", "क्या": "kya", "क्यों": "kyun", "यहाँ": "yahan", "वहाँ": "wahan",
        "यहां": "yahan", "वहां": "wahan", "हाँ": "haan", "हां": "haan", "और": "aur", "भी": "bhi", "ही": "hi",
        "तो": "toh", "अब": "ab", "सब": "sab", "कब": "kab", "जब": "jab", "तब": "tab", "पर": "par", "कर": "kar",
        "घर": "ghar", "डर": "dar", "मगर": "magar", "अगर": "agar"}


def _word(w):
    if w in _EXC:
        return _EXC[w]
    units = []  # [cons, vowel, nasal]
    i = 0
    while i < len(w):
        ch = w[i]
        if ch in _PRE:
            units.append([_PRE[ch], "a", ""])
        elif ch in _C:
            if i + 1 < len(w) and w[i + 1] == "़":
                units.append([_NUK.get(ch, _C[ch]), "a", ""]); i += 1
            else:
                units.append([_C[ch], "a", ""])
        elif ch in _V:
            units.append(["", _V[ch], ""])
        elif ch in _M and units:
            units[-1][1] = _M[ch]
        elif ch == "्" and units:
            units[-1][1] = ""
        elif ch in "ंँ" and units:
            units[-1][2] = "n"
        elif ch == "ः" and units:
            units[-1][2] = "h"
        elif ch in "।॥":
            units.append(["#.", "", ""])
        elif ch in _DIG:
            units.append(["#" + _DIG[ch], "", ""])
        else:
            units.append(["#" + ch, "", ""])
        i += 1
    n = len(units)
    for k, u in enumerate(units):
        if u[1] != "a" or not u[0] or u[0].startswith("#") or u[2]:
            continue
        if k == 0:
            continue
        last = k == n - 1
        prev_has_v = units[k - 1][1] != "" and not units[k - 1][0].startswith("#")
        nxt = units[k + 1] if k + 1 < n else None
        if last:
            if n > 1 and not (units[k - 1][1] == "" and units[k - 1][0]):  # keep 'a' after a cluster (e.g. 'mantra')
                u[1] = ""
        elif prev_has_v and nxt and nxt[0] and not nxt[0].startswith("#") and nxt[1] not in ("", "a") and k + 1 == n - 1:
            u[1] = ""  # samajhna, badalna
    syl = sum(1 for u in units if u[1] and not u[0].startswith("#"))
    out = []
    for k, (c, v, nas) in enumerate(units):
        if c.startswith("#"):
            out.append(c[1:]); continue
        if k == n - 1 and not nas:
            v = {"aa": "a", "ee": "i", "oo": "u"}.get(v, v)
        elif v == "aa" and c and syl > 1:
            v = "a"  # Hinglish: wala, gayab, bharat
        out.append(c + v + nas)
    s = "".join(out)
    return s


def romanize(text):
    if not re.search("[ऀ-ॿ]", text or ""):
        return text
    text = unicodedata.normalize("NFC", text)
    parts = re.split(r"([ऀ-ॿ]+)", text)
    res = []
    for p in parts:
        if p and re.match(r"[ऀ-ॿ]", p):
            res.append(_word(p))
        else:
            res.append(p.replace("।", ".").replace("॥", "."))
    s = "".join(res)
    s = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), s)
    return s


# ---------- steps ----------
def _download(url, d, cookies):
    import yt_dlp
    opts = {"format": "ba/b", "outtmpl": os.path.join(d, "media.%(ext)s"), "quiet": True, "no_warnings": True,
            "noplaylist": True, "playlist_items": "1", "socket_timeout": 30, "retries": 2,
            "max_filesize": 300 << 20, "noprogress": True}
    if cookies:
        cp = os.path.join(d, "cookies.txt")
        with open(cp, "w") as f:
            f.write(cookies.strip() + "\n")
        opts["cookiefile"] = cp
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(url, download=True)
    except Exception as e:
        m = str(e)
        print('yt-dlp error:', url, m[:400], flush=True)
        low = m.lower()
        if "login" in low or "rate" in low or "cookies" in low or "401" in m or "403" in m:
            raise TxError("Instagram ne login maanga (server se bina login nahi de raha). Settings mein Instagram cookies daalo, "
                          "ya reel ki video file seedha upload kar do.")
        if "private" in low:
            raise TxError("Yeh reel private hai.")
        if "unsupported url" in low:
            raise TxError("Yeh link reel/post ka nahi lag raha.")
        raise TxError("Download nahi hua: " + re.sub(r"\x1b\[[0-9;]*m", "", m)[:220])
    if info and info.get("entries"):
        info = info["entries"][0]
    files = [f for f in os.listdir(d) if f.startswith("media.")]
    if not files:
        raise TxError("Reel mein video/audio nahi mila.")
    return os.path.join(d, files[0]), info or {}


def _to_mp3(src, d):
    out = os.path.join(d, "audio.mp3")
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-vn", "-ac", "1", "-ar", "22050", "-b:a", "64k",
                        "-t", str(MAX_SEC), out], capture_output=True, text=True)
    if r.returncode or not os.path.exists(out) or os.path.getsize(out) < 1000:
        raise TxError("Is video mein aawaz nahi mili.")
    dur = 0.0
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                       capture_output=True, text=True)
    try:
        dur = float(p.stdout.strip())
    except ValueError:
        pass
    return out, dur


def _stt(path, key, lang):
    if not key:
        raise TxError("Settings mein ElevenLabs key nahi hai.")
    data = {"model_id": "scribe_v2", "tag_audio_events": "false", "timestamps_granularity": "none"}
    if lang and lang != "auto":
        data["language_code"] = lang
    with open(path, "rb") as f:
        r = requests.post(STT_URL, headers={"xi-api-key": key}, data=data,
                          files={"file": ("audio.mp3", f, "audio/mpeg")}, timeout=300)
    if r.status_code == 401:
        raise TxError("ElevenLabs key galat hai ya Speech-to-Text ki permission nahi hai.")
    if r.status_code == 422 and "model" in r.text:
        with open(path, "rb") as f:
            data["model_id"] = "scribe_v1"
            r = requests.post(STT_URL, headers={"xi-api-key": key}, data=data,
                              files={"file": ("audio.mp3", f, "audio/mpeg")}, timeout=300)
    if r.status_code >= 400:
        try:
            det = r.json().get("detail")
            det = det.get("message") if isinstance(det, dict) else det
        except Exception:
            det = r.text
        raise TxError(f"ElevenLabs error {r.status_code}: {str(det)[:200]}")
    j = r.json()
    return (j.get("text") or "").strip(), j.get("language_code") or ""


def _run(tid):
    t = db.q("select * from transcripts where id=?", (tid,), one=True)
    if not t:
        return
    d = os.path.join(TX, str(tid)); os.makedirs(d, exist_ok=True)

    def st(s):
        db.ex("update transcripts set status='running', stage=? where id=?", (s, tid))
    try:
        cap = author = ""
        if t["src"] == "file":
            media = t["url"]
        else:
            same = db.q("select * from transcripts where url=? and status='done' and id<>? order by id desc limit 1",
                        (t["url"], tid), one=True)
            if same:
                db.ex("update transcripts set status='done', stage='done', text=?, roman=?, lang=?, caption=?, author=?, "
                      "duration=?, finished=? where id=?", (same["text"], same["roman"], same["lang"], same["caption"],
                      same["author"], same["duration"], db.now(), tid))
                return
            st("download")
            media, info = _download(t["url"], d, db.get_setting("ig_cookies", ""))
            cap = (info.get("description") or "").strip()
            author = info.get("uploader") or info.get("channel") or info.get("uploader_id") or ""
        st("audio")
        mp3, dur = _to_mp3(media, d)
        st("stt")
        text, lang = _stt(mp3, db.get_setting("elevenlabs_key"), db.get_setting("stt_lang", "auto"))
        if not text:
            raise TxError("Reel mein koi bolne wali aawaz nahi mili (sirf music ho sakta hai).")
        db.ex("update transcripts set status='done', stage='done', text=?, roman=?, lang=?, caption=?, author=?, "
              "duration=?, finished=? where id=?", (text, romanize(text), lang, cap[:3000], author[:120], dur, db.now(), tid))
    except TxError as e:
        db.ex("update transcripts set status='error', error=?, finished=? where id=?", (str(e), db.now(), tid))
    except Exception as e:
        traceback.print_exc()
        db.ex("update transcripts set status='error', error=?, finished=? where id=?",
              (f"{type(e).__name__}: {e}"[:400], db.now(), tid))
    finally:
        shutil.rmtree(d, ignore_errors=True)
        if t["src"] == "file" and t["url"] and os.path.exists(t["url"]):
            try:
                os.remove(t["url"])
            except OSError:
                pass


def add_urls(urls):
    ids = []
    for u in urls:
        tid = db.ex("insert into transcripts(url,src,status,stage,created) values(?,?,?,?,?)", (u, "url", "queued", "queued", db.now()))
        ids.append(tid); Q.put(tid)
    return ids


def add_file(path, name):
    tid = db.ex("insert into transcripts(url,src,status,stage,created,author) values(?,?,?,?,?,?)",
                (path, "file", "queued", "queued", db.now(), name[:120]))
    Q.put(tid)
    return tid


def loop():
    while True:
        tid = Q.get()
        try:
            _run(tid)
        finally:
            Q.task_done()


def start():
    for r in db.q("select id from transcripts where status in ('queued','running') order by id"):
        db.ex("update transcripts set status='queued' where id=?", (r["id"],)); Q.put(r["id"])
    threading.Thread(target=loop, daemon=True).start()
