"""LinkedIn discovery the SAFE way.

Design choices that keep your account safe:
  * Uses a PERSISTENT browser profile (.pw-profile/) — you log in ONCE,
    manually, in the window that opens. We never handle your password.
  * Human-paced: random delays, small batch size, non-headless.
  * DISCOVERY ONLY: reads recent DevOps job posts and the company name.
    It does NOT auto-apply and does NOT mass-message.

For each job it then visits the company's site (best-effort) to find a
careers/contact email — see email_finder.py.

Note: LinkedIn's ToS discourages automation. Keeping it human-paced,
small-batch, and logged-in-as-you minimizes risk, but use at your own
discretion. The first run will pause for you to log in.
"""
from __future__ import annotations

import os
import random
import time
from urllib.parse import quote_plus

PROFILE_DIR = os.path.join(os.getcwd(), ".pw-profile")


def _sleep(cfg):
    lo = cfg.get("min_delay", 3)
    hi = cfg.get("max_delay", 8)
    time.sleep(random.uniform(lo, hi))


def discover(keywords: list[str], cfg: dict) -> list[dict]:
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        print("[linkedin] Playwright not installed. Run: playwright install chromium")
        return []

    max_jobs = cfg.get("max_jobs_per_run", 15)
    jobs: list[dict] = []

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            PROFILE_DIR,
            headless=False,  # you must SEE it to log in / stay human
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        # Ensure logged in
        page.goto("https://www.linkedin.com/feed/", timeout=60000)
        _sleep(cfg)
        if "login" in page.url or "authwall" in page.url:
            print("\n" + "=" * 60)
            print(" Please LOG IN to LinkedIn in the opened window.")
            print(" After you see your feed, come back and press ENTER here.")
            print("=" * 60)
            input("Press ENTER once logged in... ")

        query = " OR ".join(keywords)
        # f_TPR=r604800 = posted in last 7 days; f_E=1,2 = entry/associate level
        url = (
            "https://www.linkedin.com/jobs/search/?"
            f"keywords={quote_plus(query)}&f_TPR=r604800&f_E=1%2C2&sortBy=DD"
        )
        page.goto(url, timeout=60000)
        _sleep(cfg)

        cards = page.locator("div.job-card-container, li.jobs-search-results__list-item")
        count = min(cards.count(), max_jobs)
        print(f"[linkedin] Found {cards.count()} cards, scanning {count}...")

        for i in range(count):
            try:
                card = cards.nth(i)
                card.scroll_into_view_if_needed()
                card.click()
                _sleep(cfg)

                title = _text(page, "h1, .job-details-jobs-unified-top-card__job-title")
                company = _text(
                    page,
                    ".job-details-jobs-unified-top-card__company-name, "
                    ".jobs-unified-top-card__company-name",
                )
                desc = _text(page, ".jobs-description__content, #job-details")
                link = page.url

                if title:
                    jobs.append({
                        "id": f"linkedin-{abs(hash(title + company)) % (10**8)}",
                        "title": title.strip(),
                        "company": company.strip(),
                        "location": "",
                        "url": link,
                        "email": "",  # filled later by email_finder
                        "description": desc[:4000],
                        "source": "linkedin",
                    })
            except Exception as e:
                print(f"[linkedin] card {i} skipped: {e}")
                continue

        ctx.close()

    print(f"[linkedin] Collected {len(jobs)} jobs.")
    return jobs


def _text(page, selector: str) -> str:
    try:
        loc = page.locator(selector).first
        if loc.count() > 0:
            return loc.inner_text(timeout=3000)
    except Exception:
        pass
    return ""
