"""Telegram bot for Reel Studio: topics arrive in Telegram, Ashish taps buttons, previews / HD videos come back there.

Flow: new script -> message with [✅ Ye banao] [✕ Skip] [📄 Script]
      Ye banao  -> preview render -> preview video with [✅ HD banao] [✕ Chhodo]
      HD banao  -> final render  -> HD video + title/description/hashtags with [📲 Instagram par post]
Any plain text he types becomes a topic request for the next morning.
Only the one linked chat is obeyed.
"""
import json, os, secrets, threading, time, traceback, urllib.parse, urllib.request, uuid

from . import db

API = "https://api.telegram.org"


def _tok():
    return (db.get_setting("tg_token") or "").strip()


def _chat():
    return (db.get_setting("tg_chat_id") or "").strip()


def _req(method, params=None, files=None, timeout=60):
    url = f"{API}/bot{_tok()}/{method}"
    if files:
        bnd = uuid.uuid4().hex
        body = b""
        for k, v in (params or {}).items():
            if isinstance(v, (dict, list)):
                v = json.dumps(v)
            body += f"--{bnd}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
        for k, (fname, data) in files.items():
            body += f"--{bnd}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{fname}\"\r\nContent-Type: {'image/jpeg' if fname.endswith('.jpg') else 'video/mp4'}\r\n\r\n".encode() + data + b"\r\n"
        body += f"--{bnd}--\r\n".encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={bnd}"})
    else:
        req = urllib.request.Request(url, data=json.dumps(params or {}).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read()).get("result")
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("description", str(e))
        except Exception:  # noqa: BLE001
            msg = str(e)
        raise RuntimeError(f"Telegram: {msg}")


def _kb(rows):
    return {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in rows]}


def send(text, rows=None, chat=None):
    chat = chat or _chat()
    if not (_tok() and chat):
        return None
    p = {"chat_id": chat, "text": text[:4000], "disable_web_page_preview": True}
    if rows:
        p["reply_markup"] = _kb(rows)
    try:
        return _req("sendMessage", p)
    except Exception:  # noqa: BLE001
        traceback.print_exc()


def link_info():
    """Bot username + /start link with the secret code (shown in Settings)."""
    code = db.get_setting("tg_link_code")
    if not code:
        code = secrets.token_hex(4); db.set_setting("tg_link_code", code)
    me = _req("getMe") if _tok() else None
    u = (me or {}).get("username", "")
    return {"username": u, "link": f"https://t.me/{u}?start={code}" if u else "", "linked": bool(_chat())}


# ---------- what gets sent ----------
def _script(sid):
    r = db.q("select * from scripts where id=?", (sid,), one=True)
    return (r, json.loads(r["data"])) if r else (None, None)


def notify_script(sid):
    if db.get_setting("tg_notify", "1") != "1":
        return
    r, d = _script(sid)
    if not r or any(s.get("kind", "image") == "image" for s in d.get("scenes", [])):
        return
    secs = d.get("target_seconds") or ""
    send(f"🆕 {d['title']}\n\n{d.get('topic', '')}\n{('~' + str(secs) + ' sec') if secs else ''}".strip(),
         [[("✅ Ye banao", f"mk:{sid}"), ("✕ Skip", f"sk:{sid}"), ("📄 Script", f"sc:{sid}")]])


def _post_text(d):
    p = d.get("post") or {}
    tags = " ".join(t if t.startswith("#") else "#" + t for t in (p.get("hashtags") or []))
    parts = [f"🎬 {p.get('yt_title') or d['title']}", "", (p.get("caption") or "").strip(), "", tags]
    return "\n".join(parts).strip()[:1000]


def on_job(job_id):
    """Called by the worker when a job finishes (done or error)."""
    j = db.q("select * from jobs where id=?", (job_id,), one=True)
    if not j or not j["tg"] or not (_tok() and _chat()):
        return
    r, d = _script(j["script_id"])
    sid = j["script_id"]
    try:
        if j["status"] == "error":
            send(f"❌ {d['title']}\nVideo nahi bani: {(j['error'] or '')[:600]}", [[("🔁 Dobara try", f"mk:{sid}" if j["kind"] == "preview" else f"hd:{sid}")]])
            return
        data = open(j["video"], "rb").read()
        if j["kind"] == "preview":
            cap = f"👀 Preview: {d['title']}\nTheek lage to HD banao."
            rows = [[("✅ HD banao", f"hd:{sid}"), ("✕ Chhodo", f"sk:{sid}")]]
        else:
            cap = _post_text(d) + (f"\n\nAawaz: {j['model']}" if j["model"] else "")
            rows = [[("📲 Instagram par post", f"ig:{sid}")]]
        if len(data) > 48 * 1024 * 1024:
            send(cap + "\n\n(Video 50 MB se badi hai, website se download karo)", rows); return
        _req("sendVideo", {"chat_id": _chat(), "caption": cap[:1024], "supports_streaming": "true",
                           "reply_markup": _kb(rows)}, files={"video": (f"reel_{sid}.mp4", data)}, timeout=300)
        if j["kind"] == "final":
            tp = os.path.join(os.path.dirname(j["video"]), "thumb.jpg")
            if os.path.exists(tp):
                _req("sendDocument", {"chat_id": _chat(), "caption": "🖼 Thumbnail (Reels + Shorts)"},
                     files={"document": (f"thumbnail_{sid}.jpg", open(tp, "rb").read())}, timeout=120)
    except Exception:  # noqa: BLE001
        traceback.print_exc()


# ---------- button presses / messages ----------
def _start_job(sid, kind):
    from . import worker
    busy = db.q("select id from jobs where script_id=? and status in ('queued','running')", (sid,), one=True)
    if busy:
        return False
    jid = db.ex("insert into jobs(script_id,kind,status,stage,created,zip,voice_mp3,tg) values(?,?,?,?,?,?,?,1)",
                (sid, kind, "queued", "queued", time.time(), "", None))
    worker.enqueue(jid)
    return True


def _answer(cb, text):
    try:
        _req("answerCallbackQuery", {"callback_query_id": cb["id"], "text": text[:190]})
    except Exception:  # noqa: BLE001
        pass


def _callback(cb):
    data = cb.get("data", "")
    act, _, sid = data.partition(":")
    sid = int(sid) if sid.isdigit() else 0
    r, d = _script(sid)
    if not r:
        return _answer(cb, "Script nahi mili")
    if act == "mk":
        ok = _start_job(sid, "preview")
        _answer(cb, "Preview ban raha hai (2-3 min)" if ok else "Pehle se ban raha hai")
        if ok:
            send(f"⏳ Preview ban raha hai: {d['title']}")
    elif act == "hd":
        ok = _start_job(sid, "final")
        _answer(cb, "HD video ban rahi hai" if ok else "Pehle se ban raha hai")
        if ok:
            send(f"⏳ HD video ban rahi hai: {d['title']} (3-5 min)")
    elif act == "sk":
        db.ex("update scripts set status='archived' where id=?", (sid,))
        _answer(cb, "Skip kar diya")
    elif act == "sc":
        _answer(cb, "Script bhej raha hoon")
        send(f"📄 {d['title']}\n\n{d.get('voice_text', '')}")
    elif act == "ig":
        _answer(cb, "Pakka?")
        send(f"📲 '{d['title']}' abhi Instagram par post karein?", [[("✅ Haan, post karo", f"igy:{sid}"), ("✕ Nahi", f"ign:{sid}")]])
    elif act == "igy":
        from . import instagram
        try:
            if not all(instagram.creds()):
                raise RuntimeError("Pehle website Settings mein Instagram jodo")
            instagram.enqueue(sid)
            _answer(cb, "Post line mein")
            send(f"📤 Instagram par ja raha hai: {d['title']} (1-5 min). Website par status dikhega.")
        except Exception as e:  # noqa: BLE001
            _answer(cb, "Nahi hua"); send(f"❌ {e}")
    elif act == "ign":
        _answer(cb, "Theek hai")


def _message(m):
    chat = str(m["chat"]["id"])
    text = (m.get("text") or "").strip()
    if text.startswith("/start"):
        code = text[6:].strip()
        if not _chat() and code and code == db.get_setting("tg_link_code"):
            db.set_setting("tg_chat_id", chat)
            send("✅ Reel Studio Telegram se jud gaya!\n\nRoz ke topics yahan aayenge. Button dabao, preview aur HD video yahin milegi.\nKoi bhi topic likh ke bhejo, agli subah uski script aa jaayegi.\n/topics = aaj ke baaki topics", chat=chat)
        elif chat == _chat():
            send("Ye bot pehle se juda hai. /topics bhejo.", chat=chat)
        return
    if chat != _chat():
        return
    if text in ("/topics", "/list"):
        rows = db.q("""select id from scripts where status not in ('archived','video','approved','posted')
                       and channel in (select slug from channels where active=1) order by id desc limit 30""")
        if not rows:
            send("Abhi koi naya topic nahi hai.")
        for r in reversed(rows):
            notify_script(r["id"])
        return
    if text and not text.startswith("/"):
        ch = db.q("select slug from channels where active=1 order by slug limit 1", one=True)
        db.ex("insert into topic_requests(channel,text,created,status) values(?,?,?,?)",
              (ch["slug"] if ch else "finance", text[:300], time.time(), "pending"))
        send(f"📝 Topic add ho gaya: {text[:300]}\nAgli subah iski script aa jaayegi.")


def _loop():
    off = 0
    while True:
        if not _tok():
            time.sleep(20); continue
        try:
            ups = _req("getUpdates", {"offset": off, "timeout": 30, "allowed_updates": ["message", "callback_query"]}, timeout=45) or []
            for u in ups:
                off = u["update_id"] + 1
                try:
                    if "callback_query" in u:
                        cb = u["callback_query"]
                        if str(cb.get("message", {}).get("chat", {}).get("id")) == _chat():
                            _callback(cb)
                    elif "message" in u:
                        _message(u["message"])
                except Exception:  # noqa: BLE001
                    traceback.print_exc()
        except Exception:  # noqa: BLE001
            traceback.print_exc(); time.sleep(10)


def start():
    threading.Thread(target=_loop, daemon=True).start()
