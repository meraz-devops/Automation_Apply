"""Storage layer with two interchangeable backends.

  * If SUPABASE_URL + SUPABASE_KEY are set  -> Supabase (Postgres, cloud).
  * Otherwise                               -> local SQLite (applyai.db).

Both expose the SAME functions, so pipeline.py / app.py don't care which
one is active. Run discovery LOCALLY (writes to Supabase), review on the
CLOUD dashboard (reads the same Supabase). For local-only testing, just
don't set the Supabase vars and it uses SQLite.

Supabase setup (one-time): create a project, then in the SQL editor run
the CREATE TABLE in README ("Supabase setup"). Use the *service_role* key
in your LOCAL .env (it can write), and the *anon* key in Streamlit Cloud
secrets if your dashboard only reads — simplest is service_role in both.
"""
from __future__ import annotations

import os
import sqlite3
import time

DB_PATH = "applyai.db"

_COLUMNS = [
    "id", "title", "company", "location", "url", "email", "source",
    "score", "reason", "subject", "body", "status", "created_at",
]


def _use_supabase() -> bool:
    return bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_KEY"))


# ── Supabase client (lazy) ───────────────────────────────────────────────────
_sb = None


def _client():
    global _sb
    if _sb is not None:
        return _sb
    from supabase import create_client
    _sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
    return _sb


def _row(job: dict) -> dict:
    return {
        "id": job["id"], "title": job.get("title", ""),
        "company": job.get("company", ""), "location": job.get("location", ""),
        "url": job.get("url", ""), "email": job.get("email", ""),
        "source": job.get("source", ""), "score": int(job.get("score", 0) or 0),
        "reason": job.get("reason", ""), "subject": job.get("subject", ""),
        "body": job.get("body", ""), "status": job.get("status", "new"),
        "created_at": job.get("created_at") or time.time(),
    }


# ── SQLite helpers ───────────────────────────────────────────────────────────
def _conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


# ── Public API ───────────────────────────────────────────────────────────────
def init():
    if _use_supabase():
        # Table is created once via the SQL editor (see README). Nothing to do.
        return
    with _conn() as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id            TEXT PRIMARY KEY,
            title         TEXT,
            company       TEXT,
            location      TEXT,
            url           TEXT,
            email         TEXT,
            source        TEXT,
            score         INTEGER,
            reason        TEXT,
            subject       TEXT,
            body          TEXT,
            status        TEXT DEFAULT 'new',
            created_at    REAL
        )""")


def upsert_job(job: dict):
    if _use_supabase():
        _client().table("jobs").upsert(_row(job)).execute()
        return
    with _conn() as c:
        c.execute("""
            INSERT INTO jobs
              (id,title,company,location,url,email,source,score,reason,
               subject,body,status,created_at)
            VALUES (:id,:title,:company,:location,:url,:email,:source,:score,
                    :reason,:subject,:body,:status,:created_at)
            ON CONFLICT(id) DO UPDATE SET
              score=excluded.score, reason=excluded.reason,
              email=excluded.email, subject=excluded.subject,
              body=excluded.body
        """, _row(job))


def exists(job_id: str) -> bool:
    if _use_supabase():
        res = _client().table("jobs").select("id").eq("id", job_id).limit(1).execute()
        return bool(res.data)
    with _conn() as c:
        return c.execute("SELECT 1 FROM jobs WHERE id=?", (job_id,)).fetchone() is not None


def all_jobs(min_score: int = 0) -> list[dict]:
    if _use_supabase():
        res = (_client().table("jobs").select("*")
               .gte("score", min_score)
               .order("score", desc=True).order("created_at", desc=True)
               .execute())
        return res.data or []
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM jobs WHERE score >= ? ORDER BY score DESC, created_at DESC",
            (min_score,),
        ).fetchall()
        return [dict(r) for r in rows]


def set_status(job_id: str, status: str):
    if _use_supabase():
        _client().table("jobs").update({"status": status}).eq("id", job_id).execute()
        return
    with _conn() as c:
        c.execute("UPDATE jobs SET status=? WHERE id=?", (status, job_id))


def update_draft(job_id: str, subject: str, body: str):
    if _use_supabase():
        (_client().table("jobs")
         .update({"subject": subject, "body": body}).eq("id", job_id).execute())
        return
    with _conn() as c:
        c.execute("UPDATE jobs SET subject=?, body=? WHERE id=?",
                  (subject, body, job_id))
