"""Find a contact/careers email for a company.

Strategy (all best-effort, public-info only):
  1. If the job description already had an email, use it.
  2. Guess the company domain, fetch its homepage + /careers + /contact,
     and scrape any email addresses found (mailto: or text).
  3. Prefer careers@/jobs@/hr@/talent@ style addresses.

This uses ONLY publicly published emails on the company's own website.
It does NOT guess/brute-force personal emails and does NOT scrape
LinkedIn profiles for private contact info (that violates ToS and is
poor outreach hygiene).
"""
from __future__ import annotations

import re
import time

import requests

_UA = {"User-Agent": "Mozilla/5.0 (job-search-helper; personal use)"}
_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
_PREFERRED = ("careers", "jobs", "hr", "talent", "recruit", "hiring", "people")
_JUNK = ("example.com", "sentry", "wixpress", "domain.com", ".png", ".jpg", "@2x")


def _clean_company_slug(name: str) -> str:
    s = name.lower()
    for suffix in (" inc", " llc", " ltd", " pvt", " private", " limited",
                   " technologies", " technology", " solutions", " labs",
                   " software", " systems", " corp", ".", ","):
        s = s.replace(suffix, "")
    s = re.sub(r"[^a-z0-9]", "", s)
    return s


def _scrape_page(url: str) -> list[str]:
    try:
        r = requests.get(url, headers=_UA, timeout=12)
        if r.status_code != 200:
            return []
        emails = set(_EMAIL_RE.findall(r.text))
        return [e for e in emails if not any(j in e.lower() for j in _JUNK)]
    except Exception:
        return []


def _rank(emails: list[str]) -> str:
    if not emails:
        return ""
    for pref in _PREFERRED:
        for e in emails:
            if e.lower().startswith(pref):
                return e
    # otherwise shortest (usually the generic info@/contact@)
    return sorted(emails, key=len)[0]


def find_email(job: dict) -> str:
    if job.get("email"):
        return job["email"]

    company = job.get("company", "")
    if not company:
        return ""

    slug = _clean_company_slug(company)
    if not slug:
        return ""

    found: list[str] = []
    for tld in (".com", ".io", ".co", ".in", ".ai"):
        base = f"https://{slug}{tld}"
        for path in ("", "/careers", "/contact", "/jobs", "/about"):
            found += _scrape_page(base + path)
            if found:
                break
        if found:
            break
        time.sleep(0.3)

    return _rank(list(dict.fromkeys(found)))
