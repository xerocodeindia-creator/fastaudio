"""Single background worker: renders one job at a time (keeps the VPS free for n8n and the dashboards)."""
import json, os, queue, threading, traceback
from . import db
from .engine import pipeline

Q = queue.Queue()
JOBS = os.path.join(db.DATA, "jobs")
BGM = os.environ.get("BGM_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "bgm.mp3"))


def enqueue(job_id):
    Q.put(job_id)


def _run(job_id):
    j = db.q("select * from jobs where id=?", (job_id,), one=True)
    s = db.q("select * from scripts where id=?", (j["script_id"],), one=True)
    script = json.loads(s["data"])
    ch = db.q("select * from channels where slug=?", (s["channel"],), one=True)
    settings = {
        "elevenlabs_key": db.get_setting("elevenlabs_key"),
        "model_id": db.get_setting("model_id", "eleven_v4"),
        "voice_id": (ch["voice_id"] if ch and ch["voice_id"] else db.get_setting("default_voice_id")),
        "speed": (ch["speed"] if ch else 1.25),
        "bgm_path": BGM if (not ch or ch["bgm"]) and os.path.exists(BGM) else None,
        "bgm_vol": float(db.get_setting("bgm_vol", "0.22")),
    }
    jd = os.path.join(JOBS, str(job_id))

    def prog(stage, p):
        db.ex("update jobs set stage=?, progress=? where id=?", (stage, round(p, 3), job_id))
    db.ex("update jobs set status='running' where id=?", (job_id,))
    try:
        r = pipeline.run(jd, script, j["zip"], settings, voice_mp3=j["voice_mp3"],
                         scale=0.5 if j["kind"] == "preview" else 1.0, progress=prog)
        mf = os.path.join(jd, "model.txt")
        model = open(mf).read().strip() if os.path.exists(mf) else ("upload" if j["voice_mp3"] else "")
        db.ex("update jobs set status='done', stage='done', progress=1, video=?, finished=?, model=? where id=?",
              (r["video"], db.now(), model, job_id))
        db.ex("update scripts set status=? where id=?", ("video" if j["kind"] == "final" else "preview", s["id"]))
        if j["kind"] == "final":
            try:
                from .engine import thumb
                thumb.for_job(db.q("select * from jobs where id=?", (job_id,), one=True))
            except Exception:  # noqa: BLE001
                traceback.print_exc()
    except pipeline.JobError as e:
        db.ex("update jobs set status='error', error=?, finished=? where id=?", (str(e), db.now(), job_id))
    except Exception as e:
        traceback.print_exc()
        db.ex("update jobs set status='error', error=?, finished=? where id=?", (f"{type(e).__name__}: {e}"[:500], db.now(), job_id))


def loop():
    while True:
        jid = Q.get()
        try:
            _run(jid)
            from . import telegram
            threading.Thread(target=telegram.on_job, args=(jid,), daemon=True).start()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        finally:
            Q.task_done()


def start():
    if db.get_setting("model_v4_migrated", "") != "1":
        if not db.get_setting("model_id", "").startswith("eleven_v4"):
            db.set_setting("model_id", "eleven_v4")
        db.set_setting("model_v4_migrated", "1")
    for r in db.q("select id from jobs where status in ('queued','running') order by id"):
        db.ex("update jobs set status='queued' where id=?", (r["id"],)); Q.put(r["id"])
    threading.Thread(target=loop, daemon=True).start()
