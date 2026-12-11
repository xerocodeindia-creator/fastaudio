"""Post finished reels to Instagram (Content Publishing API) — now, at a set time, or on daily auto slots.

Ashish puts his own Instagram User ID and access token in Settings. Instagram downloads the video from a
secret public link on this website, then we publish it.
"""
import datetime, hashlib, hmac, json, os, threading, time, traceback, urllib.parse, urllib.request

from . import db

API_VER = "v25.0"
PUBLIC_BASE = os.environ.get("PUBLIC_BASE", "https://reels.thetask.tech")

db.ex("""create table if not exists posts(id integer primary key autoincrement, script_id integer, job_id integer,
  caption text, status text default 'queued', when_ts real, created real, container text, media_id text,
  permalink text, error text, auto integer default 0)""")


def _secret():
    s = db.get_setting("public_secret")
    if not s:
        import secrets
        s = secrets.token_urlsafe(24); db.set_setting("public_secret", s)
    return s


def video_sig(job_id):
    return hmac.new(_secret().encode(), f"vid:{job_id}".encode(), hashlib.sha256).hexdigest()[:32]


def public_video_url(job_id):
    return f"{PUBLIC_BASE}/pub/video/{job_id}/{video_sig(job_id)}.mp4"


def _host(token):
    return "graph.instagram.com" if token.startswith("IG") else "graph.facebook.com"


def _call(method, path, token, **params):
    url = f"https://{_host(token)}/{API_VER}/{path}"
    params["access_token"] = token
    data = None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
    else:
        data = urllib.parse.urlencode(params).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, method=method), timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read()).get("error", {})
            msg = err.get("error_user_msg") or err.get("message") or str(e)
        except Exception:  # noqa: BLE001
            msg = str(e)
        raise RuntimeError(f"Instagram: {msg}")


def creds():
    return (db.get_setting("ig_user_id") or "").strip(), (db.get_setting("ig_token") or "").strip()


def check():
    uid, tok = creds()
    if not uid or not tok:
        raise RuntimeError("Settings mein Instagram User ID aur Access Token daalo")
    r = _call("GET", uid, tok, fields="username")
    lim = {}
    try:
        lim = _call("GET", f"{uid}/content_publishing_limit", tok, fields="quota_usage,config")
    except Exception:  # noqa: BLE001
        pass
    return {"username": r.get("username"), "limit": lim.get("data", [{}])[0] if lim.get("data") else {}}


def caption_for(script_data):
    p = script_data.get("post") or {}
    cap = (p.get("caption") or script_data.get("title") or "").strip()
    tags = [t if t.startswith("#") else "#" + t for t in (p.get("hashtags") or [])]
    tags = [t for t in tags if t.lower() not in cap.lower()]
    if tags:
        cap += "\n\n" + " ".join(tags[:30])
    return cap[:2200]


def _latest_video_job(sid):
    return db.q("select id from jobs where script_id=? and kind='final' and status='done' and video is not null order by id desc limit 1", (sid,), one=True)


def enqueue(sid, caption=None, when_ts=None, auto=0):
    j = _latest_video_job(sid)
    if not j:
        raise RuntimeError("Is script ki HD video abhi bani nahi")
    if db.q("select id from posts where script_id=? and status in ('queued','posting','posted')", (sid,), one=True):
        raise RuntimeError("Ye reel pehle se post / line mein hai")
    if caption is None:
        caption = caption_for(json.loads(db.q("select data from scripts where id=?", (sid,), one=True)["data"]))
    return db.ex("insert into posts(script_id,job_id,caption,status,when_ts,created,auto) values(?,?,?,?,?,?,?)",
                 (sid, j["id"], caption[:2200], "queued", when_ts or time.time(), time.time(), auto))


def publish(pid):
    p = db.q("select * from posts where id=?", (pid,), one=True)
    uid, tok = creds()
    if not uid or not tok:
        raise RuntimeError("Settings mein Instagram User ID aur Access Token daalo")
    db.ex("update posts set status='posting', error=null where id=?", (pid,))
    extra = {}
    try:
        from .engine import thumb
        if thumb.for_job(db.q("select * from jobs where id=?", (p["job_id"],), one=True)):
            extra["cover_url"] = f"{PUBLIC_BASE}/pub/thumb/{p['job_id']}/{video_sig(p['job_id'])}.jpg"
    except Exception:  # noqa: BLE001
        pass
    c = _call("POST", f"{uid}/media", tok, media_type="REELS", video_url=public_video_url(p["job_id"]),
              caption=p["caption"] or "", share_to_feed="true", **extra)
    cid = c["id"]
    db.ex("update posts set container=? where id=?", (cid, pid))
    for _ in range(90):  # up to ~7.5 min for Instagram to process the video
        time.sleep(5)
        st = _call("GET", cid, tok, fields="status_code,status")
        code = st.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram ne video reject ki: {st.get('status') or code}")
    else:
        raise RuntimeError("Instagram video process karne mein bahut der laga raha hai")
    m = _call("POST", f"{uid}/media_publish", tok, creation_id=cid)
    mid = m["id"]
    link = ""
    try:
        link = _call("GET", mid, tok, fields="permalink").get("permalink", "")
    except Exception:  # noqa: BLE001
        pass
    db.ex("update posts set status='posted', media_id=?, permalink=? where id=?", (mid, link, pid))
    db.ex("update scripts set status='posted' where id=?", (p["script_id"],))
    return link


# ---------- auto slots: e.g. "10:00,19:00" IST, posts the oldest ready video that is not posted yet ----------
def _ist_now():
    return datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)


def _auto_tick():
    if db.get_setting("ig_auto", "0") != "1" or not all(creds()):
        return   # waits silently until Ashish connects Instagram
    times = [t.strip() for t in (db.get_setting("ig_auto_times", "") or "").split(",") if t.strip()]
    now = _ist_now(); today = now.date().isoformat()
    for t in times:
        try:
            hh, mm = [int(x) for x in t.split(":")]
        except ValueError:
            continue
        if (now.hour, now.minute) < (hh, mm):
            continue
        key = f"ig_slot_{today}_{hh:02d}{mm:02d}"
        if db.get_setting(key):
            continue
        db.set_setting(key, "1")
        if (now.hour * 60 + now.minute) - (hh * 60 + mm) > 30:   # missed by a lot (server was down): skip
            continue
        r = db.q("""select s.id from scripts s where s.status='video' and s.channel in (select slug from channels where active=1)
                    and not exists (select 1 from posts p where p.script_id=s.id and p.status in ('queued','posting','posted'))
                    order by s.id asc limit 1""", one=True)
        if r:
            try:
                enqueue(r["id"], auto=1)
            except Exception:  # noqa: BLE001
                traceback.print_exc()


def _loop():
    while True:
        try:
            _auto_tick()
            due = db.q("select id from posts where status='queued' and when_ts<=? order by when_ts limit 1", (time.time(),), one=True)
            if due:
                try:
                    publish(due["id"])
                except Exception as e:  # noqa: BLE001
                    db.ex("update posts set status='error', error=? where id=?", (str(e)[:500], due["id"]))
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        time.sleep(20)


def start():
    db.ex("update posts set status='error', error='Server restart ke beech mein tha. Instagram par check karo, nahi dikhe to Dobara bhejo dabao' where status='posting'")
    threading.Thread(target=_loop, daemon=True).start()
