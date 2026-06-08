"""The orchestrator: discover -> score -> find email -> draft -> store."""
from __future__ import annotations

import os

import yaml
from dotenv import load_dotenv

from . import ai, email_finder, store
from .sources import linkedin, remote_boards

load_dotenv()


def load_config(path: str = "config.yaml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_resume(path: str = "profile/resume.txt") -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _exp_ok(job: dict, max_years: int) -> bool:
    """Skip jobs explicitly asking for more than max_years experience."""
    import re
    text = f"{job.get('title','')} {job.get('description','')}".lower()
    for m in re.finditer(r"(\d+)\+?\s*(?:-|to)?\s*(\d+)?\s*years?", text):
        low = int(m.group(1))
        if low > max_years + 1:   # a little tolerance
            return False
    if "senior" in job.get("title", "").lower() or "lead" in job.get("title", "").lower():
        return False
    return True


def run(config_path: str = "config.yaml", limit: int | None = None) -> dict:
    cfg = load_config(config_path)
    resume = load_resume()
    store.init()

    profile = cfg["profile"]
    search = cfg["search"]
    sources = cfg.get("sources", {})
    keywords = search["keywords"]
    max_exp = search.get("max_experience_years", 2)
    min_score = search.get("min_match_score", 55)
    tone = cfg.get("email", {}).get("templates_tone", "professional")

    # 1. DISCOVER
    raw: list[dict] = []
    if sources.get("remote_boards", True):
        print("[pipeline] Fetching remote boards...")
        raw += remote_boards.fetch_all(keywords)
    if sources.get("linkedin", False):
        print("[pipeline] Discovering on LinkedIn (your browser)...")
        raw += linkedin.discover(keywords, cfg.get("linkedin", {}))

    print(f"[pipeline] {len(raw)} raw jobs discovered.")

    stats = {"discovered": len(raw), "kept": 0, "drafted": 0, "with_email": 0}
    processed = 0

    for job in raw:
        if limit and processed >= limit:
            break
        if store.exists(job["id"]):
            continue
        if not _exp_ok(job, max_exp):
            continue

        # 2. SCORE
        score, reason = ai.score_match(resume, job)
        job["score"], job["reason"] = score, reason
        if score < min_score:
            job["status"] = "skipped"
            store.upsert_job(job)
            continue

        # 3. FIND EMAIL (if missing)
        if not job.get("email"):
            job["email"] = email_finder.find_email(job)
        if job["email"]:
            stats["with_email"] += 1

        # 4. DRAFT
        draft = ai.draft_email(resume, job, profile, tone)
        job["subject"], job["body"] = draft["subject"], draft["body"]
        job["status"] = "new"

        store.upsert_job(job)
        stats["kept"] += 1
        stats["drafted"] += 1
        processed += 1
        print(f"  ✓ [{score:>3}] {job['title']} @ {job['company']} "
              f"{'<'+job['email']+'>' if job['email'] else '(no email found)'}")

    print(f"\n[pipeline] Done. {stats}")
    return stats
