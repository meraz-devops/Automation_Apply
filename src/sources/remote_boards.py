"""Safe job discovery via PUBLIC APIs (no scraping, no ToS issues).

  - Remotive:  https://remotive.com/api/remote-jobs
  - RemoteOK:  https://remoteok.com/api

Returns a normalized list of job dicts:
  {id, title, company, location, url, email, description, source}
"""
from __future__ import annotations

import re
import time

import requests

_UA = {"User-Agent": "Mozilla/5.0 (job-search-helper; personal use)"}
_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")


def _find_email(text: str) -> str:
    if not text:
        return ""
    m = _EMAIL_RE.search(text)
    return m.group(0) if m else ""


def _strip_html(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html or "").strip()


def fetch_remotive(keywords: list[str], limit: int = 40) -> list[dict]:
    jobs: list[dict] = []
    for kw in keywords:
        try:
            r = requests.get(
                "https://remotive.com/api/remote-jobs",
                params={"search": kw, "limit": limit},
                headers=_UA, timeout=20,
            )
            r.raise_for_status()
            for j in r.json().get("jobs", []):
                desc = _strip_html(j.get("description", ""))
                jobs.append({
                    "id": f"remotive-{j.get('id')}",
                    "title": j.get("title", ""),
                    "company": j.get("company_name", ""),
                    "location": j.get("candidate_required_location", "Remote"),
                    "url": j.get("url", ""),
                    "email": _find_email(desc),
                    "description": desc[:4000],
                    "source": "remotive",
                })
        except Exception as e:
            print(f"[remotive] '{kw}' failed: {e}")
        time.sleep(1)
    return jobs


def fetch_remoteok(keywords: list[str]) -> list[dict]:
    jobs: list[dict] = []
    try:
        r = requests.get("https://remoteok.com/api", headers=_UA, timeout=20)
        r.raise_for_status()
        data = r.json()
        kws = [k.lower() for k in keywords]
        for j in data:
            if not isinstance(j, dict) or "position" not in j:
                continue  # first element is metadata
            title = j.get("position", "")
            tags = " ".join(j.get("tags", [])).lower()
            if not any(k in title.lower() or k in tags for k in kws):
                continue
            desc = _strip_html(j.get("description", ""))
            jobs.append({
                "id": f"remoteok-{j.get('id')}",
                "title": title,
                "company": j.get("company", ""),
                "location": j.get("location", "Remote"),
                "url": j.get("url", ""),
                "email": _find_email(desc),
                "description": desc[:4000],
                "source": "remoteok",
            })
    except Exception as e:
        print(f"[remoteok] failed: {e}")
    return jobs


def fetch_all(keywords: list[str]) -> list[dict]:
    jobs = fetch_remotive(keywords) + fetch_remoteok(keywords)
    # dedupe by (title, company)
    seen, out = set(), []
    for j in jobs:
        key = (j["title"].lower().strip(), j["company"].lower().strip())
        if key in seen:
            continue
        seen.add(key)
        out.append(j)
    return out
