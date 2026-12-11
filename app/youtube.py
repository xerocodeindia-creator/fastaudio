"""YouTube Shorts auto-upload (YouTube Data API v3, OAuth).

Ashish makes a Google Cloud OAuth client himself and puts its Client ID + Secret in Settings, then taps
"YouTube jodo" once. We keep only the refresh token. Uploads: now, at a set time, or on daily auto slots.
"""
import datetime, json, os, secrets, threading, time, traceback, urllib.parse, urllib.request

from . import db

PUBLIC_BASE = os.environ.get("PUBLIC_BASE", "https://reels.thetask.tech")
REDIRECT = PUBLIC_BASE + "/api/youtube/callback"
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"

db.ex("""create table if not exists yt_posts(id integer primary key autoincrement, script_id integer, job_id integer,
  title text, description text, status text default 'queued', when_ts real, created real, video_id text, url text,
  error text, auto integer default 0)""")


def creds():
    return (db.get_setting("yt_client_id") or "").strip(), (db.get_setting("yt_client_secret") or "").strip(), (db.get_setting("yt_refresh") or "").strip()


def connected():
    return all(creds())


def auth_url():
    cid, sec, _ = creds()
    if not cid or not sec:
        raise RuntimeError("Pehle Settings mein Google Client ID aur Client Secret daalo")
    st = secrets.token_urlsafe(16); db.set_setting("yt_state", st)
    q = {"client_id": cid, "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPES,
         "access_type": "offline", "prompt": "consent", "include_granted_scopes": "true", "state": st}
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(q)


def _post_form(url, data):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(),
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Google: {e.read().decode(errors='ignore')[:300]}")


def finish_auth(code, state):
    if not state or state != db.get_setting("yt_state"):
        raise RuntimeError("Link purana ho gaya, Settings se dobara 'YouTube jodo' dabao")
    cid, sec, _ = creds()
    r = _post_form("https://oauth2.googleapis.com/token", {"code": code, "client_id": cid, "client_secret": sec,
                                                           "redirect_uri": REDIRECT, "grant_type": "authorization_code"})
    if not r.get("refresh_token"):
        raise RuntimeError("Google ne refresh token nahi diya. myaccount.google.com/permissions se app hata ke dobara jodo")
    db.set_setting("yt_refresh", r["refresh_token"])
    try:
        db.set_setting("yt_channel", channel_title(r["access_token"]))
    except Exception:  # noqa: BLE001
        pass


def _access():
    cid, sec, ref = creds()
    if not ref:
        raise RuntimeError("YouTube juda nahi hai (Settings → YouTube jodo)")
    return _post_form("https://oauth2.googleapis.com/token", {"client_id": cid, "client_secret": sec,
                                                              "refresh_token": ref, "grant_type": "refresh_token"})["access_token"]


def channel_title(tok=None):
    tok = tok or _access()
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true",
                                 headers={"Authorization": f"Bearer {tok}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        items = json.loads(r.read()).get("items") or []
    return items[0]["snippet"]["title"] if items else ""


def meta_for(data):
    p = data.get("post") or {}
    title = (p.get("yt_title") or data.get("title") or "Reel").strip()
    if "#shorts" not in title.lower() and len(title) <= 91:
        title += " #Shorts"
    tags = [t.lstrip("#") for t in (p.get("hashtags") or [])]
    desc = (p.get("yt_description") or p.get("caption") or "").strip()
    if p.get("credits") and "credits" not in desc.lower():
        desc += "\n\nImage credits: " + "; ".join(p["credits"])
    desc += "\n\n" + " ".join("#" + t for t in tags + ["shorts"])
    return title[:100], desc[:4900], tags[:15]


def _latest_video_job(sid):
    return db.q("select id from jobs where script_id=? and kind='final' and status='done' and video is not null order by id desc limit 1", (sid,), one=True)


def enqueue(sid, when_ts=None, auto=0, title=None, description=None):
    j = _latest_video_job(sid)
    if not j:
        raise RuntimeError("Is script ki HD video abhi bani nahi")
    if db.q("select id from yt_posts where script_id=? and status in ('queued','posting','posted')", (sid,), one=True):
        raise RuntimeError("Ye video YouTube par pehle se upload / line mein hai")
    d = json.loads(db.q("select data from scripts where id=?", (sid,), one=True)["data"])
    t, ds, _ = meta_for(d)
    return db.ex("insert into yt_posts(script_id,job_id,title,description,status,when_ts,created,auto) values(?,?,?,?,?,?,?,?)",
                 (sid, j["id"], (title or t)[:100], (description or ds)[:4900], "queued", when_ts or time.time(), time.time(), auto))


def upload(pid):
    p = db.q("select * from yt_posts where id=?", (pid,), one=True)
    j = db.q("select video from jobs where id=?", (p["job_id"],), one=True)
    d = json.loads(db.q("select data from scripts where id=?", (p["script_id"],), one=True)["data"])
    _, _, tags = meta_for(d)
    db.ex("update yt_posts set status='posting', error=null where id=?", (pid,))
    tok = _access()
    body = {"snippet": {"title": p["title"], "description": p["description"], "tags": tags, "categoryId": "27",
                        "defaultLanguage": "hi", "defaultAudioLanguage": "hi"},
            "status": {"privacyStatus": db.get_setting("yt_privacy", "public"), "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": False}}
    size = os.path.getsize(j["video"])
    init = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(body).encode(), method="POST",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
    try:
        with urllib.request.urlopen(init, timeout=60) as r:
            loc = r.headers["Location"]
        put = urllib.request.Request(loc, data=open(j["video"], "rb").read(), method="PUT",
                                     headers={"Authorization": f"Bearer {tok}", "Content-Type": "video/mp4"})
        with urllib.request.urlopen(put, timeout=600) as r:
            res = json.loads(r.read())
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="ignore")
        try:
            msg = json.loads(msg)["error"]["message"]
        except Exception:  # noqa: BLE001
            pass
        raise RuntimeError(f"YouTube: {str(msg)[:300]}")
    vid = res["id"]
    db.ex("update yt_posts set status='posted', video_id=?, url=? where id=?", (vid, f"https://youtube.com/shorts/{vid}", pid))
    return vid


def _ist_now():
    return datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)


def _auto_tick():
    if db.get_setting("yt_auto", "0") != "1" or not connected():
        return
    times = [t.strip() for t in (db.get_setting("yt_auto_times", "") or "").split(",") if t.strip()]
    now = _ist_now(); today = now.date().isoformat()
    for t in times:
        try:
            hh, mm = [int(x) for x in t.split(":")]
        except ValueError:
            continue
        if (now.hour, now.minute) < (hh, mm):
            continue
        key = f"yt_slot_{today}_{hh:02d}{mm:02d}"
        if db.get_setting(key):
            continue
        db.set_setting(key, "1")
        if (now.hour * 60 + now.minute) - (hh * 60 + mm) > 30:
            continue
        r = db.q("""select s.id from scripts s where s.status in ('video','posted') and s.channel in (select slug from channels where active=1)
                    and exists (select 1 from jobs j where j.script_id=s.id and j.kind='final' and j.status='done')
                    and not exists (select 1 from yt_posts p where p.script_id=s.id and p.status in ('queued','posting','posted'))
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
            due = db.q("select id from yt_posts where status='queued' and when_ts<=? order by when_ts limit 1", (time.time(),), one=True)
            if due:
                try:
                    upload(due["id"])
                except Exception as e:  # noqa: BLE001
                    db.ex("update yt_posts set status='error', error=? where id=?", (str(e)[:500], due["id"]))
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        time.sleep(30)


def start():
    db.ex("update yt_posts set status='error', error='Server restart ke beech mein tha. YouTube Studio mein check karo, nahi dikhe to Dobara bhejo' where status='posting'")
    threading.Thread(target=_loop, daemon=True).start()
