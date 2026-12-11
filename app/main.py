import re
import hashlib, hmac, json, os, secrets, time, shutil, datetime
from fastapi import FastAPI, Request, HTTPException, UploadFile, File, Form, Depends
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse, HTMLResponse
from . import db, worker, transcribe
from .engine import pipeline

app = FastAPI(title="Reel Studio")
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
UP = os.path.join(db.DATA, "uploads"); os.makedirs(UP, exist_ok=True)


# ---------- auth ----------
def _secret():
    s = db.get_setting("session_secret")
    if not s:
        s = secrets.token_hex(32); db.set_setting("session_secret", s)
    return s


def _hash(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000).hex()


def _token(days=30):
    exp = str(int(time.time()) + days * 86400)
    return exp + "." + hmac.new(_secret().encode(), exp.encode(), "sha256").hexdigest()


def _valid(tok):
    try:
        exp, sig = tok.split(".")
        return int(exp) > time.time() and hmac.compare_digest(sig, hmac.new(_secret().encode(), exp.encode(), "sha256").hexdigest())
    except Exception:
        return False


def user(request: Request):
    if not _valid(request.cookies.get("rs", "")):
        raise HTTPException(401, "Login karo")
    return True


def user_or_api(request: Request):
    tok = request.headers.get("x-api-token", "")
    api = db.get_setting("api_token")
    if tok and api and hmac.compare_digest(tok, api):
        return "api"
    return user(request)


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC, "index.html"), headers={"Cache-Control": "no-store"})


@app.get("/api/me")
def me(request: Request):
    return {"setup": bool(db.get_setting("pw_hash")), "logged_in": _valid(request.cookies.get("rs", ""))}


def _login_resp():
    r = JSONResponse({"ok": True})
    r.set_cookie("rs", _token(), max_age=30 * 86400, httponly=True, secure=True, samesite="lax")
    return r


@app.post("/api/setup")
async def setup(request: Request):
    if db.get_setting("pw_hash"):
        raise HTTPException(400, "Password pehle se set hai")
    pw = (await request.json()).get("password", "")
    if len(pw) < 8:
        raise HTTPException(400, "Password kam se kam 8 characters ka rakho")
    salt = secrets.token_hex(8); db.set_setting("pw_salt", salt); db.set_setting("pw_hash", _hash(pw, salt))
    if not db.get_setting("api_token"):
        db.set_setting("api_token", secrets.token_urlsafe(32))
    return _login_resp()


_fails = {}


def _ip(request):
    xf = request.headers.get("x-forwarded-for", "")
    return (xf.split(",")[0].strip() if xf else "") or request.headers.get("x-real-ip") or request.client.host


@app.post("/api/reset_password")
async def reset_password(request: Request):
    ip = "reset:" + _ip(request)
    n, t0 = _fails.get(ip, (0, 0))
    if n >= 5 and time.time() - t0 < 900:
        raise HTTPException(429, "Bahut galat try. 15 minute baad karo")
    b = await request.json()
    api = db.get_setting("api_token") or ""
    if not api or not hmac.compare_digest(str(b.get("token", "")).strip(), api):
        _fails[ip] = (n + 1, time.time()); raise HTTPException(401, "Token galat hai")
    pw = b.get("password", "")
    if len(pw) < 8:
        raise HTTPException(400, "Password kam se kam 8 characters ka rakho")
    _fails.pop(ip, None)
    salt = secrets.token_hex(8); db.set_setting("pw_salt", salt); db.set_setting("pw_hash", _hash(pw, salt))
    return _login_resp()


@app.post("/api/login")
async def login(request: Request):
    ip = _ip(request)
    n, t0 = _fails.get(ip, (0, 0))
    if n >= 8 and time.time() - t0 < 900:
        raise HTTPException(429, "Bahut galat try. 15 minute baad karo")
    pw = (await request.json()).get("password", "")
    if not hmac.compare_digest(_hash(pw, db.get_setting("pw_salt", "")), db.get_setting("pw_hash", "x")):
        _fails[ip] = (n + 1, time.time()); raise HTTPException(401, "Galat password")
    _fails.pop(ip, None)
    return _login_resp()


@app.post("/api/logout")
def logout():
    r = JSONResponse({"ok": True}); r.delete_cookie("rs"); return r


# ---------- settings & channels ----------
@app.get("/api/settings")
def get_settings(_=Depends(user)):
    k = db.get_setting("elevenlabs_key") or ""
    return {"elevenlabs_key_set": bool(k), "elevenlabs_key_hint": ("..." + k[-4:]) if k else "",
            "model_id": db.get_setting("model_id", "eleven_v4"), "default_voice_id": db.get_setting("default_voice_id", ""),
            "bgm_vol": float(db.get_setting("bgm_vol", "0.22")), "api_token": db.get_setting("api_token", ""),
            "ig_cookies_set": bool(db.get_setting("ig_cookies", "")), "stt_lang": db.get_setting("stt_lang", "auto"),
            "ig_user_id": db.get_setting("ig_user_id", ""), "ig_token_set": bool(db.get_setting("ig_token", "")),
            "ig_auto": db.get_setting("ig_auto", "0") == "1", "ig_auto_times": db.get_setting("ig_auto_times", "10:00,19:00"),
            "tg_token_set": bool(db.get_setting("tg_token", "")), "tg_linked": bool(db.get_setting("tg_chat_id", "")),
            "tg_notify": db.get_setting("tg_notify", "1") == "1",
            "yt_client_id": db.get_setting("yt_client_id", ""), "yt_secret_set": bool(db.get_setting("yt_client_secret", "")),
            "yt_connected": bool(db.get_setting("yt_refresh", "")), "yt_channel": db.get_setting("yt_channel", ""),
            "yt_auto": db.get_setting("yt_auto", "0") == "1", "yt_auto_times": db.get_setting("yt_auto_times", "12:30,19:30"),
            "yt_privacy": db.get_setting("yt_privacy", "public"), "yt_redirect": "https://reels.thetask.tech/api/youtube/callback"}


@app.post("/api/settings")
async def save_settings(request: Request, _=Depends(user)):
    b = await request.json()
    if b.get("elevenlabs_key"):
        db.set_setting("elevenlabs_key", b["elevenlabs_key"].strip())
    for k in ("model_id", "default_voice_id"):
        if k in b:
            db.set_setting(k, str(b[k]).strip())
    if "bgm_vol" in b:
        db.set_setting("bgm_vol", str(max(0.0, min(1.0, float(b["bgm_vol"])))))
    if "ig_cookies" in b and (b["ig_cookies"] or b.get("clear_ig_cookies")):
        c = str(b["ig_cookies"] or "").strip()
        if c and "instagram.com" not in c:
            raise HTTPException(400, "Yeh Instagram ki cookies.txt nahi lag rahi")
        db.set_setting("ig_cookies", c)
    if b.get("stt_lang") in ("auto", "hi", "en"):
        db.set_setting("stt_lang", b["stt_lang"])
    if "ig_user_id" in b:
        db.set_setting("ig_user_id", re.sub(r"\D", "", str(b["ig_user_id"])))
    if b.get("ig_token"):
        db.set_setting("ig_token", str(b["ig_token"]).strip())
    if "ig_auto" in b:
        db.set_setting("ig_auto", "1" if b["ig_auto"] else "0")
    if "ig_auto_times" in b:
        ts = [t.strip() for t in str(b["ig_auto_times"]).split(",") if re.fullmatch(r"\d{1,2}:\d{2}", t.strip())]
        db.set_setting("ig_auto_times", ",".join(f"{int(t.split(':')[0]):02d}:{t.split(':')[1]}" for t in ts[:24]))
    if "yt_client_id" in b:
        v = str(b["yt_client_id"]).strip()
        if v != db.get_setting("yt_client_id", ""):
            db.set_setting("yt_client_id", v); db.set_setting("yt_refresh", "")
    if b.get("yt_client_secret"):
        db.set_setting("yt_client_secret", str(b["yt_client_secret"]).strip())
    if "yt_auto" in b:
        db.set_setting("yt_auto", "1" if b["yt_auto"] else "0")
    if "yt_auto_times" in b:
        ts = [t.strip() for t in str(b["yt_auto_times"]).split(",") if re.fullmatch(r"\d{1,2}:\d{2}", t.strip())]
        db.set_setting("yt_auto_times", ",".join(f"{int(t.split(':')[0]):02d}:{t.split(':')[1]}" for t in ts[:24]))
    if b.get("yt_privacy") in ("public", "unlisted", "private"):
        db.set_setting("yt_privacy", b["yt_privacy"])
    if b.get("yt_unlink"):
        db.set_setting("yt_refresh", ""); db.set_setting("yt_channel", "")
    if b.get("tg_token"):
        t = str(b["tg_token"]).strip()
        if not re.fullmatch(r"\d+:[\w-]{30,}", t):
            raise HTTPException(400, "Ye Telegram bot token nahi lag raha (BotFather wala 123456:ABC... jaisa hota hai)")
        if t != db.get_setting("tg_token"):
            db.set_setting("tg_token", t); db.set_setting("tg_chat_id", "")
    if "tg_notify" in b:
        db.set_setting("tg_notify", "1" if b["tg_notify"] else "0")
    if b.get("tg_unlink"):
        db.set_setting("tg_chat_id", "")
    if b.get("new_api_token"):
        db.set_setting("api_token", secrets.token_urlsafe(32))
    return {"ok": True}


@app.get("/api/voices")
def voices(_=Depends(user)):
    from .engine import voice as V
    k = db.get_setting("elevenlabs_key")
    if not k:
        raise HTTPException(400, "Pehle ElevenLabs key daalo")
    try:
        return V.list_voices(k)
    except Exception as e:
        raise HTTPException(400, str(e)[:200])


@app.get("/api/channels")
def channels(_=Depends(user_or_api)):
    return [dict(r) for r in db.q("select * from channels order by name")]


@app.post("/api/channels")
async def save_channel(request: Request, _=Depends(user_or_api)):
    b = await request.json()
    slug = "".join(c for c in b.get("slug", "").lower() if c.isalnum() or c in "-_")
    if not slug:
        raise HTTPException(400, "Channel ka slug chahiye")
    db.ex("""insert into channels(slug,name,voice_id,speed,bgm,rules,per_day,active,auto_videos) values(?,?,?,?,?,?,?,?,?)
          on conflict(slug) do update set name=excluded.name, voice_id=excluded.voice_id, speed=excluded.speed,
          bgm=excluded.bgm, rules=excluded.rules, per_day=excluded.per_day, active=excluded.active, auto_videos=excluded.auto_videos""",
          (slug, b.get("name") or slug, b.get("voice_id", ""), float(b.get("speed", 1.25)), int(bool(b.get("bgm", True))),
           b.get("rules", ""), int(b.get("per_day", 3)), int(bool(b.get("active", True))), max(0, min(30, int(b.get("auto_videos", 0) or 0)))))
    return {"ok": True}


@app.delete("/api/channels/{slug}")
def del_channel(slug: str, _=Depends(user)):
    db.ex("delete from channels where slug=?", (slug,)); return {"ok": True}


# ---------- scripts ----------
def _summary(r, jobs=None):
    d = json.loads(r["data"])
    imgs = len([s for s in d.get("scenes", []) if s.get("kind", "image") == "image"])
    return {"id": r["id"], "channel": r["channel"], "title": r["title"], "day": r["day"], "status": r["status"],
            "created": r["created"], "images": imgs, "target_seconds": d.get("target_seconds"),
            "topic": d.get("topic", ""), "hook": (d.get("post") or {}).get("cover_text", ""),
            "job": (jobs or {}).get(r["id"])}


@app.get("/api/scripts")
def list_scripts(channel: str = "", status: str = "", _=Depends(user_or_api)):
    sql, args = "select * from scripts where 1=1", []
    if channel:
        sql += " and channel=?"; args.append(channel)
    if status:
        sql += " and status=?"; args.append(status)
    sql += " order by id desc limit 300"
    jobs = {}
    for j in db.q("select script_id,status,stage,progress,error,kind from jobs where id in (select max(id) from jobs where kind='final' group by script_id)"):
        jobs[j["script_id"]] = {"status": j["status"], "progress": j["progress"], "error": (j["error"] or "")[:200]}
    return [_summary(r, jobs) for r in db.q(sql, args)]


@app.get("/api/recent_titles")
def recent_titles(days: int = 60, _=Depends(user_or_api)):
    since = time.time() - days * 86400
    return [{"channel": r["channel"], "title": r["title"], "topic": json.loads(r["data"]).get("topic", "")}
            for r in db.q("select channel,title,data from scripts where created>? order by id desc", (since,))]


@app.get("/api/scripts/{sid}")
def get_script(sid: int, _=Depends(user_or_api)):
    r = db.q("select * from scripts where id=?", (sid,), one=True)
    if not r:
        raise HTTPException(404)
    out = _summary(r); out["data"] = json.loads(r["data"])
    out["jobs"] = [dict(j) for j in db.q("select id,kind,status,stage,progress,error,created,finished from jobs where script_id=? order by id desc", (sid,))]
    return out


def _validate(d):
    for k in ("channel", "title", "voice_text", "scenes"):
        if not d.get(k):
            raise HTTPException(400, f"'{k}' missing")
    try:
        pipeline.check_script(d)
    except pipeline.JobError as e:
        raise HTTPException(400, str(e))
    DATA = ("info", "number", "compare", "line", "percent", "versus")
    if not any(x.get("kind") in DATA for x in d.get("scenes", [])):
        raise HTTPException(400, "Kam se kam 1 infographic scene chahiye (info bar chart, number, compare, line ya percent)")
    from .engine import gfx
    ok_kinds = ("image", "info") + gfx.KINDS
    for i, x in enumerate(d.get("scenes", [])):
        nw = len([w for w in re.sub(r"\[[^\]]*\]", " ", x.get("text", "")).split() if re.search(r"\w", w)])
        if x.get("kind") in gfx.KINDS and x.get("kind") != "cta" and nw > 8:
            raise HTTPException(400, f"Scene {i + 1} mein {nw} shabd hain. Har 2-3 second mein visual badalna zaroori hai: ek graphic scene mein max 8 shabd, ise do scene mein todo")
        if x.get("kind", "image") not in ok_kinds:
            raise HTTPException(400, f"Scene {i + 1}: kind '{x.get('kind')}' nahi chalega. Chalne wale: {', '.join(ok_kinds)}")
    sc = d.get("scenes", [])
    if str(d.get("style", "")).lower() == "infographic":
        kinds = [x.get("kind") for x in sc]
        bad = [i + 1 for i, k in enumerate(kinds) if k in ("image", "character", "set", "impact", "stack", "photo")]
        if bad:
            raise HTTPException(400, f"Sirf-infographic reel: scene {bad} mein 3D/image kind hai. Sirf number, line, percent, compare, info, versus, list, headline, map, logo, cta")
        if kinds and kinds[0] in ("headline", "list", "cta"):
            raise HTTPException(400, "Sirf-infographic reel ka pehla scene text nahi, ek animated graphic ho (number, line, percent, compare, info, map)")
        if kinds.count("headline") > 2:
            raise HTTPException(400, "Max 2 headline scenes")
        for i in range(2, len(kinds)):
            if kinds[i] == kinds[i - 1] == kinds[i - 2]:
                raise HTTPException(400, f"Scene {i - 1}-{i + 1}: teen '{kinds[i]}' scene lagatar hain")
        if kinds and kinds[-1] != "cta":
            raise HTTPException(400, "Aakhri scene 'cta' hona chahiye")
    elif sc and not any(x.get("kind", "image") == "image" for x in sc):
        from .engine import props
        kinds = [x.get("kind") for x in sc]
        for i, x in enumerate(sc):
            if x.get("kind") == "set":
                g = x.get("gfx") or {}
                nm = g.get("set") or g.get("prop")
                for n in (nm if isinstance(nm, list) else [nm]):
                    if not props.name(n):
                        raise HTTPException(400, f"Scene {i + 1}: set '{n}' nahi hai. Chalne wale: {', '.join(props.PROPS)}")
        if kinds and kinds[0] != "impact":
            raise HTTPException(400, "Pehla scene 'impact' hook hona chahiye (close-up + number slam), aur usme 'set' se kahani ki asli cheez (phone, building, car...)")
        for i in (1, 2):
            if len(kinds) > i and kinds[i] in ("character", "headline"):
                raise HTTPException(400, f"Scene {i + 1}: pehle 5 second mein plain character ya headline nahi. 'Kaise? Aage bataunga' jaisi line ko set/data scene par rakho (asli cheez dikhao)")
        if kinds.count("set") < 3:
            raise HTTPException(400, "Kam se kam 3 'set' scene chahiye: jis cheez ki baat ho rahi hai (FSSAI building, bank, ATM, factory, phone screen...) wo 3D mein dikhao, sirf character + text nahi")
        if kinds.count("character") > 4:
            raise HTTPException(400, "Character scenes bahut zyada hain (max 4). Baaki jagah 'set' props, map, stack ya data scenes use karo")
        for i in range(2, len(kinds)):
            if kinds[i] == kinds[i - 1] == kinds[i - 2] and kinds[i] not in ("set",):
                raise HTTPException(400, f"Scene {i - 1}-{i + 1}: teen '{kinds[i]}' scene lagatar hain. Video boring lagegi, beech mein alag kind daalo")
    tail = " ".join(re.sub(r"\[[^\]]*\]", " ", d["voice_text"]).lower().split()[-25:])
    if not re.search(r"comment|likho|follow|save kar|share kar|batao", tail):
        raise HTTPException(400, "Script ke end mein CTA chahiye (jaise 'comment karo <keyword>' ya 'haan ya na likho')")


@app.post("/api/scripts")
async def add_scripts(request: Request, who=Depends(user_or_api)):
    b = await request.json()
    items = b if isinstance(b, list) else [b]
    ids = []
    warnings = []
    for d in items:
        _validate(d)
        try:
            from .engine import webimg
            from starlette.concurrency import run_in_threadpool
            credits, missing = await run_in_threadpool(webimg.prepare, d)
            if credits:
                post = d.setdefault("post", {})
                post["credits"] = credits
                line = "Image credits: " + "; ".join(credits)
                if line not in post.get("caption", ""):
                    post["caption"] = (post.get("caption", "") + "\n\n" + line).strip()
            if missing:
                warnings.append(f"{d['title']}: ye images nahi mili (naam/logo card dikhega): {', '.join(missing)}")
        except Exception as e:  # noqa: BLE001
            warnings.append(f"images check nahi ho paaya: {e}")
        sid = db.ex("insert into scripts(channel,title,created,day,status,data) values(?,?,?,?,?,?)",
                    (d["channel"], d["title"], time.time(), d.get("day") or (datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).date().isoformat(), "new", json.dumps(d, ensure_ascii=False)))
        ids.append(sid)
        if d.get("request_id"):
            db.ex("update topic_requests set status='used', script_id=? where id=?", (sid, int(d["request_id"])))
        _auto_render(sid, d)
    from . import telegram
    import threading
    def _tg(ids=list(ids)):
        for i in ids:
            telegram.notify_script(i); time.sleep(0.5)
    threading.Thread(target=_tg, daemon=True).start()
    return {"ok": True, "ids": ids, "warnings": warnings}


# ---------- topics Ashish asks for ----------
@app.get("/api/topic_requests")
def topic_requests(status: str = "", _=Depends(user_or_api)):
    sql, args = "select * from topic_requests", []
    if status:
        sql += " where status=?"; args.append(status)
    return [dict(r) for r in db.q(sql + " order by id desc limit 100", args)]


@app.post("/api/topic_requests")
async def add_topic_request(request: Request, _=Depends(user_or_api)):
    b = await request.json()
    txt = str(b.get("text", "")).strip()[:300]
    if len(txt) < 3:
        raise HTTPException(400, "Topic likho")
    rid = db.ex("insert into topic_requests(channel,text,created,status) values(?,?,?,?)",
                (b.get("channel") or "finance", txt, time.time(), "pending"))
    return {"ok": True, "id": rid}


@app.delete("/api/topic_requests/{rid}")
def del_topic_request(rid: int, _=Depends(user_or_api)):
    db.ex("delete from topic_requests where id=? and status='pending'", (rid,)); return {"ok": True}


def _auto_render(sid, d):
    """Infographic channels can make their videos by themselves (no images needed): first N scripts of the day."""
    ch = db.q("select * from channels where slug=?", (d["channel"],), one=True)
    n = (ch["auto_videos"] or 0) if ch else 0
    if n <= 0 or any(x.get("kind", "image") == "image" for x in d.get("scenes", [])):
        return
    day0 = time.time() - 20 * 3600
    done = db.q("""select count(*) c from jobs j join scripts s on s.id=j.script_id where s.channel=? and j.auto=1 and j.created>?""",
                (d["channel"], day0), one=True)["c"]
    if done >= n:
        return
    jid = db.ex("insert into jobs(script_id,kind,status,stage,created,zip,voice_mp3,auto) values(?,?,?,?,?,?,?,1)",
                (sid, "final", "queued", "queued", time.time(), "", None))
    worker.enqueue(jid)


@app.put("/api/scripts/{sid}")
async def update_script(sid: int, request: Request, _=Depends(user)):
    d = await request.json(); _validate(d)
    db.ex("update scripts set data=?, title=?, channel=? where id=?", (json.dumps(d, ensure_ascii=False), d["title"], d["channel"], sid))
    return {"ok": True}


def _replace_scene_words(d, idx, new_text):
    """Change scene idx's words and the same words inside voice_text (audio tags stay where they are)."""
    from .engine import voice as V
    cnt = lambda t: len([w for w in V.spoken_words(t) if V.norm(w)])
    start = sum(cnt(sc["text"]) for sc in d["scenes"][:idx])
    n_old = cnt(d["scenes"][idx]["text"])
    vt = d["voice_text"]
    spans = []  # char spans of counted words in voice_text, outside [tags]
    for m in re.finditer(r"\[[^\]]*\]|\S+", vt):
        tok = m.group(0)
        if tok.startswith("[") and tok.endswith("]"):
            continue
        for wm in re.finditer(r"[^\s\[\]]+", tok):
            if V.norm(wm.group(0)):
                spans.append((m.start() + wm.start(), m.start() + wm.end()))
    if start + n_old > len(spans):
        raise HTTPException(400, "Script aur scenes match nahi kar rahe, JSON se theek karo")
    if n_old:
        a, b = spans[start][0], spans[start + n_old - 1][1]
        vt = vt[:a] + new_text.strip() + vt[b:]
    else:
        a = spans[start][0] if start < len(spans) else len(vt)
        vt = vt[:a] + new_text.strip() + " " + vt[a:]
    d["voice_text"] = re.sub(r"[ \t]{2,}", " ", vt)
    d["scenes"][idx]["text"] = new_text.strip()


@app.post("/api/scripts/{sid}/scene/{idx}")
async def edit_scene(sid: int, idx: int, request: Request, _=Depends(user)):
    r = db.q("select data from scripts where id=?", (sid,), one=True)
    if not r:
        raise HTTPException(404)
    d = json.loads(r["data"]); b = await request.json()
    if not (0 <= idx < len(d["scenes"])):
        raise HTTPException(400, "Galat scene")
    if "text" in b:
        t = " ".join(str(b["text"]).split())
        if not t:
            raise HTTPException(400, "Line khali nahi ho sakti")
        _replace_scene_words(d, idx, t)
    if "prompt" in b and d["scenes"][idx].get("kind", "image") == "image":
        d["scenes"][idx]["prompt"] = str(b["prompt"]).strip()
    _validate(d)
    db.ex("update scripts set data=? where id=?", (json.dumps(d, ensure_ascii=False), sid))
    return {"ok": True, "voice_text": d["voice_text"]}


@app.get("/api/scripts/{sid}/imgs")
def list_imgs(sid: int, _=Depends(user)):
    idir = os.path.join(UP, str(sid), "imgs")
    out = {}
    if os.path.isdir(idir):
        for f in os.listdir(idir):
            m = re.match(r"(\d{3})\.", f)
            if m:
                out[int(m.group(1))] = int(os.path.getmtime(os.path.join(idir, f)))
    return out


@app.get("/api/scripts/{sid}/img/{n}")
def get_img(sid: int, n: int, _=Depends(user)):
    idir = os.path.join(UP, str(sid), "imgs")
    if os.path.isdir(idir):
        for f in os.listdir(idir):
            if f.startswith(f"{n:03d}."):
                return FileResponse(os.path.join(idir, f), headers={"Cache-Control": "private, max-age=3600"})
    raise HTTPException(404)


@app.post("/api/scripts/{sid}/status")
async def set_status(sid: int, request: Request, _=Depends(user)):
    st = (await request.json()).get("status")
    if st not in ("new", "images", "preview", "video", "approved", "posted", "archived"):
        raise HTTPException(400)
    db.ex("update scripts set status=? where id=?", (st, sid)); return {"ok": True}


@app.post("/api/scripts/archive_upto")
async def archive_upto(request: Request, _=Depends(user_or_api)):
    """Hide (archive) every script with id <= upto. Nothing is deleted from disk."""
    b = await request.json()
    n = db.ex("update scripts set status='archived' where id<=? and status!='archived'", (int(b["upto"]),))
    return {"ok": True}


@app.delete("/api/scripts/{sid}")
def del_script(sid: int, _=Depends(user_or_api)):
    db.ex("update scripts set status='archived' where id=?", (sid,)); return {"ok": True}


@app.get("/api/scripts/{sid}/prompts.txt")
def prompts_txt(sid: int, _=Depends(user)):
    r = db.q("select * from scripts where id=?", (sid,), one=True)
    d = json.loads(r["data"]); out = []
    for i, b in enumerate(d.get("prompt_batches", []), 1):
        out.append(f"===== PROMPT {i} =====\n{b}\n")
    return PlainTextResponse("\n".join(out), headers={"Content-Disposition": f'attachment; filename="prompts_{sid}.txt"'})


# ---------- render ----------
async def _save(up: UploadFile, dest, limit_mb):
    size = 0
    with open(dest, "wb") as f:
        while chunk := await up.read(1 << 20):
            size += len(chunk)
            if size > limit_mb << 20:
                raise HTTPException(413, f"File {limit_mb} MB se badi hai")
            f.write(chunk)


@app.post("/api/scripts/{sid}/img_reset")
def img_reset(sid: int, _=Depends(user)):
    shutil.rmtree(os.path.join(UP, str(sid), "imgs"), ignore_errors=True)
    return {"ok": True}


@app.post("/api/scripts/{sid}/img")
async def img_one(sid: int, n: int = Form(...), file: UploadFile = File(...), _=Depends(user)):
    if not (1 <= n <= 400) or not db.q("select id from scripts where id=?", (sid,), one=True):
        raise HTTPException(400, "Galat image")
    ext = os.path.splitext(file.filename or "")[1].lower()
    ext = ext if ext in (".jpg", ".jpeg", ".png", ".webp") else ".jpg"
    d = os.path.join(UP, str(sid), "imgs"); os.makedirs(d, exist_ok=True)
    for old in os.listdir(d):
        if old.startswith(f"{n:03d}."):
            os.remove(os.path.join(d, old))
    await _save(file, os.path.join(d, f"{n:03d}{ext}"), 40)
    return {"ok": True}


@app.post("/api/scripts/{sid}/render")
async def render(sid: int, kind: str = Form("preview"), images: UploadFile = File(None), voice: UploadFile = File(None),
                 use_uploaded: int = Form(0), _=Depends(user_or_api)):
    if not db.q("select id from scripts where id=?", (sid,), one=True):
        raise HTTPException(404)
    d = os.path.join(UP, str(sid)); os.makedirs(d, exist_ok=True)
    zp = os.path.join(d, "images.zip")
    idir = os.path.join(d, "imgs")
    if use_uploaded or (not (images is not None and images.filename) and os.path.isdir(idir) and os.listdir(idir)):
        files = sorted(os.listdir(idir)) if os.path.isdir(idir) else []
        if not files:
            raise HTTPException(400, "Images upload nahi hui, dobara daalo")
        import zipfile
        with zipfile.ZipFile(zp + ".tmp", "w", zipfile.ZIP_STORED) as z:
            for f in files:
                z.write(os.path.join(idir, f), f)
        os.replace(zp + ".tmp", zp)
        db.ex("update scripts set status='images' where id=? and status='new'", (sid,))
    elif images is not None and images.filename:
        await _save(images, zp, 800)
        db.ex("update scripts set status='images' where id=? and status='new'", (sid,))
    sc = json.loads(db.q("select data from scripts where id=?", (sid,), one=True)["data"])
    if not any(x.get("kind", "image") == "image" for x in sc.get("scenes", [])):
        zp = ""
    elif not os.path.exists(zp):
        raise HTTPException(400, "Pehle images ki ZIP upload karo")
    vp = None
    if voice is not None and voice.filename:
        vp = os.path.join(d, "voice.mp3"); await _save(voice, vp, 50)
    elif os.path.exists(os.path.join(d, "voice.mp3")) and kind == "final":
        vp = os.path.join(d, "voice.mp3")
    jid = db.ex("insert into jobs(script_id,kind,status,stage,created,zip,voice_mp3) values(?,?,?,?,?,?,?)",
                (sid, "final" if kind == "final" else "preview", "queued", "queued", time.time(), zp, vp))
    worker.enqueue(jid)
    return {"ok": True, "job": jid}


@app.post("/api/autopost")
async def autopost(request: Request, _=Depends(user_or_api)):
    """Daily Instagram auto-post slots (India time). Posts only once Instagram is connected."""
    b = await request.json()
    ts = [t.strip() for t in str(b.get("times", "")).split(",") if re.fullmatch(r"\d{1,2}:\d{2}", t.strip())]
    db.set_setting("ig_auto", "1" if b.get("on") else "0")
    if ts:
        db.set_setting("ig_auto_times", ",".join(f"{int(t.split(':')[0]):02d}:{t.split(':')[1]}" for t in ts[:24]))
    return {"ok": True, "on": db.get_setting("ig_auto"), "times": db.get_setting("ig_auto_times")}


# ---------- YouTube Shorts upload ----------
@app.get("/api/youtube/auth")
def yt_auth(_=Depends(user)):
    from . import youtube
    try:
        return RedirectResponse(youtube.auth_url())
    except RuntimeError as e:
        return HTMLResponse(f"<p style='font:18px sans-serif;padding:30px'>{e}</p>")


@app.get("/api/youtube/callback")
def yt_callback(code: str = "", state: str = "", error: str = ""):
    from . import youtube
    if error:
        return HTMLResponse(f"<p style='font:18px sans-serif;padding:30px'>YouTube judna cancel hua ({error}). <a href='/'>Wapas</a></p>")
    try:
        youtube.finish_auth(code, state)
    except Exception as e:  # noqa: BLE001
        return HTMLResponse(f"<p style='font:18px sans-serif;padding:30px'>Nahi jud paaya: {e} <a href='/'>Wapas</a></p>")
    return HTMLResponse("<p style='font:20px sans-serif;padding:30px'>✅ YouTube jud gaya! <a href='/'>Website par wapas jao</a></p>")


@app.post("/api/scripts/{sid}/youtube")
async def yt_post(sid: int, request: Request, _=Depends(user_or_api)):
    from . import youtube
    b = await request.json()
    if not youtube.connected():
        raise HTTPException(400, "Pehle Settings mein YouTube jodo")
    when = None
    if b.get("when"):
        try:
            dt = datetime.datetime.fromisoformat(str(b["when"])[:16])
            when = (dt - datetime.timedelta(hours=5, minutes=30)).replace(tzinfo=datetime.timezone.utc).timestamp()
        except ValueError:
            raise HTTPException(400, "Time samajh nahi aaya")
    try:
        pid = youtube.enqueue(sid, when, title=b.get("title"), description=b.get("description"))
    except RuntimeError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "post": pid}


@app.get("/api/yt_posts")
def yt_posts(script_id: int = 0, _=Depends(user_or_api)):
    sql, args = "select id,script_id,title,status,when_ts,created,url,error,auto from yt_posts", []
    if script_id:
        sql += " where script_id=?"; args.append(script_id)
    return [dict(r) for r in db.q(sql + " order by id desc limit 100", args)]


@app.post("/api/yt_posts/{pid}/{action}")
def yt_post_action(pid: int, action: str, _=Depends(user_or_api)):
    if action == "cancel":
        db.ex("update yt_posts set status='cancelled' where id=? and status='queued'", (pid,))
    elif action == "retry":
        db.ex("update yt_posts set status='queued', error=null, when_ts=? where id=? and status='error'", (time.time(), pid))
    else:
        raise HTTPException(400)
    return {"ok": True}


# ---------- Telegram bot ----------
@app.get("/api/telegram/link")
def tg_link(_=Depends(user)):
    from . import telegram
    try:
        return telegram.link_info()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, str(e))


# ---------- Instagram posting ----------
@app.post("/api/instagram/check")
def ig_check(_=Depends(user_or_api)):
    from . import instagram
    try:
        return {"ok": True, **instagram.check()}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, str(e))


@app.post("/api/scripts/{sid}/instagram")
async def ig_post(sid: int, request: Request, _=Depends(user_or_api)):
    from . import instagram
    b = await request.json()
    when = None
    if b.get("when"):   # "2026-12-11T19:00" in India time
        try:
            dt = datetime.datetime.fromisoformat(str(b["when"])[:16])
            when = (dt - datetime.timedelta(hours=5, minutes=30)).replace(tzinfo=datetime.timezone.utc).timestamp()
        except ValueError:
            raise HTTPException(400, "Time samajh nahi aaya")
    if not all(instagram.creds()):
        raise HTTPException(400, "Pehle Settings mein Instagram account jodo (User ID + token)")
    try:
        pid = instagram.enqueue(sid, b.get("caption"), when)
    except RuntimeError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "post": pid}


@app.get("/api/posts")
def ig_posts(script_id: int = 0, _=Depends(user_or_api)):
    sql, args = "select id,script_id,caption,status,when_ts,created,permalink,error,auto from posts", []
    if script_id:
        sql += " where script_id=?"; args.append(script_id)
    return [dict(r) for r in db.q(sql + " order by id desc limit 100", args)]


@app.post("/api/posts/{pid}/{action}")
def ig_post_action(pid: int, action: str, _=Depends(user_or_api)):
    if action == "cancel":
        db.ex("update posts set status='cancelled' where id=? and status='queued'", (pid,))
    elif action == "retry":
        db.ex("update posts set status='queued', error=null, when_ts=? where id=? and status='error'", (time.time(), pid))
    else:
        raise HTTPException(400)
    return {"ok": True}


@app.get("/pub/video/{jid}/{sig}.mp4")
def public_video(jid: int, sig: str):
    """Secret link Instagram uses to download the reel (no login, but unguessable)."""
    from . import instagram
    if not hmac.compare_digest(sig, instagram.video_sig(jid)):
        raise HTTPException(404)
    r = db.q("select video from jobs where id=? and kind='final'", (jid,), one=True)
    if not r or not r["video"] or not os.path.exists(r["video"]):
        raise HTTPException(404)
    return FileResponse(r["video"], media_type="video/mp4")


@app.get("/api/jobs/{jid}")
def job(jid: int, _=Depends(user_or_api)):
    r = db.q("select * from jobs where id=?", (jid,), one=True)
    if not r:
        raise HTTPException(404)
    d = dict(r); d.pop("zip", None); d.pop("voice_mp3", None); d.pop("video", None)
    d["queue_ahead"] = db.q("select count(*) c from jobs where status in ('queued','running') and id<?", (jid,), one=True)["c"]
    return d


@app.get("/api/jobs/{jid}/video")
def video(jid: int, dl: int = 0, _=Depends(user_or_api)):
    r = db.q("select j.video, s.title from jobs j join scripts s on s.id=j.script_id where j.id=?", (jid,), one=True)
    if not r or not r["video"] or not os.path.exists(r["video"]):
        raise HTTPException(404)
    name = "".join(c for c in r["title"] if c.isalnum() or c in " -_").strip().replace(" ", "_")[:60] or "reel"
    return FileResponse(r["video"], media_type="video/mp4",
                        filename=f"{name}_{os.path.basename(r['video'])}" if dl else None)


@app.get("/api/jobs/{jid}/thumb")
def job_thumb(jid: int, dl: int = 0, _=Depends(user_or_api)):
    """Reels / Shorts cover (1080x1920), made on first request if the job has none yet."""
    from .engine import thumb, gl
    gl.disable_here()
    j = db.q("select * from jobs where id=? and kind='final'", (jid,), one=True)
    p = thumb.for_job(j) if j else None
    if not p:
        raise HTTPException(404)
    t = db.q("select title from scripts where id=?", (j["script_id"],), one=True)
    name = "".join(c for c in (t["title"] if t else "reel") if c.isalnum() or c in " -_").strip().replace(" ", "_")[:60] or "reel"
    return FileResponse(p, media_type="image/jpeg", filename=f"{name}_thumbnail.jpg" if dl else None)


@app.get("/pub/thumb/{jid}/{sig}.jpg")
def public_thumb(jid: int, sig: str):
    from . import instagram
    from .engine import thumb, gl
    gl.disable_here()
    if not hmac.compare_digest(sig, instagram.video_sig(jid)):
        raise HTTPException(404)
    j = db.q("select * from jobs where id=? and kind='final'", (jid,), one=True)
    p = thumb.for_job(j) if j else None
    if not p:
        raise HTTPException(404)
    return FileResponse(p, media_type="image/jpeg")


# ---------- reel -> script ----------
TX_COLS = "id,url,src,status,stage,error,text,roman,lang,caption,author,duration,created,finished"


def _tx(r):
    d = dict(r)
    if d["src"] == "file":
        d["url"] = ""
    return d


@app.post("/api/transcripts")
async def tx_add(request: Request, _=Depends(user_or_api)):
    b = await request.json()
    urls = transcribe.find_urls(b.get("text", "") if isinstance(b.get("text"), str) else "\n".join(b.get("urls") or []))
    if not urls:
        raise HTTPException(400, "Koi Instagram link nahi mila")
    if len(urls) > 50:
        raise HTTPException(400, "Ek baar mein 50 links tak")
    return {"ok": True, "ids": transcribe.add_urls(urls)}


@app.post("/api/transcripts/upload")
async def tx_upload(files: list[UploadFile] = File(...), _=Depends(user)):
    ids = []
    d = os.path.join(UP, "tx"); os.makedirs(d, exist_ok=True)
    for f in files[:30]:
        if not f.filename:
            continue
        ext = os.path.splitext(f.filename)[1][:8] or ".mp4"
        p = os.path.join(d, secrets.token_hex(8) + ext)
        await _save(f, p, 300)
        ids.append(transcribe.add_file(p, f.filename))
    if not ids:
        raise HTTPException(400, "Koi file nahi mili")
    return {"ok": True, "ids": ids}


@app.get("/api/transcripts")
def tx_list(ids: str = "", limit: int = 60, _=Depends(user_or_api)):
    if ids:
        il = [int(x) for x in ids.split(",") if x.strip().isdigit()][:100]
        if not il:
            return []
        rows = db.q(f"select {TX_COLS} from transcripts where id in ({','.join('?'*len(il))}) order by id", il)
    else:
        rows = db.q(f"select {TX_COLS} from transcripts order by id desc limit ?", (max(1, min(limit, 300)),))
    ahead = db.q("select count(*) c from transcripts where status in ('queued','running')", one=True)["c"]
    return [dict(_tx(r), pending=ahead) for r in rows]


@app.post("/api/transcripts/{tid}/retry")
def tx_retry(tid: int, _=Depends(user)):
    r = db.q("select src,status from transcripts where id=?", (tid,), one=True)
    if not r or r["src"] != "url" or r["status"] != "error":
        raise HTTPException(400, "Sirf fail hua link dobara chal sakta hai")
    db.ex("update transcripts set status='queued', stage='queued', error=null where id=?", (tid,))
    transcribe.Q.put(tid)
    return {"ok": True}


@app.delete("/api/transcripts/{tid}")
def tx_del(tid: int, _=Depends(user)):
    db.ex("delete from transcripts where id=? and status in ('done','error')", (tid,))
    return {"ok": True}


@app.on_event("startup")
def _start():
    worker.start()
    transcribe.start()
    from . import instagram, telegram, youtube
    instagram.start()
    telegram.start()
    youtube.start()
