"""Review-and-send dashboard.

  * Lists every drafted application, sorted by match score.
  * You can edit subject/body, then:
      - "Open in Gmail"  -> opens a prefilled Gmail compose (you attach CV,
                            hit send). SAFE: nothing is sent without you.
      - "Mark sent" / "Skip" to track status.
  * Auto-send (SMTP) is intentionally NOT wired by default to keep you
    in control and avoid spam. See README for how to enable if you must.

Run:  streamlit run app.py
"""
import os
from urllib.parse import quote

import pandas as pd
import streamlit as st

# On Streamlit Cloud there's no .env file — secrets come from st.secrets.
# Bridge them into os.environ so src/store.py (which reads os.getenv) works
# identically on cloud and locally. Locally, python-dotenv / real env vars
# still apply and this loop is a harmless no-op.
try:
    for _k in ("SUPABASE_URL", "SUPABASE_KEY", "GEMINI_API_KEY", "GROQ_API_KEY"):
        if _k in st.secrets and not os.getenv(_k):
            os.environ[_k] = str(st.secrets[_k])
except Exception:
    pass  # st.secrets raises if no secrets file exists locally — that's fine

from src import store  # noqa: E402  (import after env bridge)

st.set_page_config(page_title="ApplyAI — Review & Send", layout="wide")
store.init()

st.title("🤖 ApplyAI — Review & Send")
st.caption("Tool ne drafts bana diye. Aap review karke 1-click bhejo. "
           "Kuch bhi automatically nahi jaata — aap control mein ho.")

# ── Sidebar filters ─────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Filters")
    min_score = st.slider("Min match score", 0, 100, 55, 5)
    show_status = st.multiselect(
        "Status", ["new", "approved", "sent", "skipped"], default=["new"]
    )
    only_with_email = st.checkbox("Only jobs with an email", value=False)
    st.divider()
    st.markdown("**Tip:** Run discovery first:\n\n`python run_discovery.py`")

jobs = store.all_jobs(min_score=min_score)
if show_status:
    jobs = [j for j in jobs if j["status"] in show_status]
if only_with_email:
    jobs = [j for j in jobs if j["email"]]

# ── Summary metrics ─────────────────────────────────────────────────────────
all_jobs = store.all_jobs(0)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total jobs", len(all_jobs))
c2.metric("With email", sum(1 for j in all_jobs if j["email"]))
c3.metric("Sent", sum(1 for j in all_jobs if j["status"] == "sent"))
c4.metric("Showing", len(jobs))

st.divider()

if not jobs:
    st.info("Koi job nahi mili in filters mein. Discovery chalao ya filters badlo.")
    st.stop()

# ── Job cards ────────────────────────────────────────────────────────────────
for job in jobs:
    with st.container(border=True):
        top = st.columns([6, 1])
        top[0].subheader(f"{job['title']} — {job['company']}")
        top[0].caption(
            f"Score **{job['score']}** · {job['source']} · "
            f"{job['location'] or 'n/a'} · status: `{job['status']}`"
        )
        top[1].markdown(f"[Open job]({job['url']})" if job["url"] else "")

        if job["reason"]:
            st.caption(f"💡 {job['reason']}")

        email = st.text_input("Contact email", value=job["email"] or "",
                              key=f"email_{job['id']}",
                              placeholder="No email found — paste one if you have it")

        subject = st.text_input("Subject", value=job["subject"],
                                key=f"subj_{job['id']}")
        body = st.text_area("Body", value=job["body"], height=200,
                            key=f"body_{job['id']}")

        cols = st.columns([2, 2, 2, 2])

        if cols[0].button("💾 Save draft", key=f"save_{job['id']}"):
            store.update_draft(job["id"], subject, body)
            st.success("Saved.")

        # Open in Gmail (safe — opens compose, you attach CV + click send)
        if email:
            gmail_url = (
                "https://mail.google.com/mail/?view=cm&fs=1"
                f"&to={quote(email)}&su={quote(subject)}&body={quote(body)}"
            )
            cols[1].link_button("📧 Open in Gmail", gmail_url)
        else:
            cols[1].button("📧 Open in Gmail", disabled=True,
                           key=f"nomail_{job['id']}",
                           help="No email — paste one above first")

        if cols[2].button("✅ Mark sent", key=f"sent_{job['id']}"):
            store.set_status(job["id"], "sent")
            st.rerun()

        if cols[3].button("⏭️ Skip", key=f"skip_{job['id']}"):
            store.set_status(job["id"], "skipped")
            st.rerun()
