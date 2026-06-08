"""AI layer: Gemini primary, Groq fallback.

Two jobs:
  - score_match(resume, job)  -> int 0..100 + one-line reason
  - draft_email(resume, job, profile, tone) -> {subject, body}
Both degrade gracefully: if no keys / both providers fail, a local
heuristic / template is used so the pipeline never hard-crashes.
"""
from __future__ import annotations

import json
import os
import re

# Lazy imports so the module loads even if a provider lib is missing.
_gemini = None
_groq = None


def _get_gemini():
    global _gemini
    if _gemini is not None:
        return _gemini
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key or key.startswith("your_"):
        _gemini = False
        return False
    try:
        import google.generativeai as genai
        genai.configure(api_key=key)
        _gemini = genai.GenerativeModel(os.getenv("GEMINI_MODEL", "gemini-2.0-flash"))
    except Exception as e:  # pragma: no cover
        print(f"[ai] Gemini init failed: {e}")
        _gemini = False
    return _gemini


def _get_groq():
    global _groq
    if _groq is not None:
        return _groq
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key or key.startswith("your_"):
        _groq = False
        return False
    try:
        from groq import Groq
        _groq = Groq(api_key=key)
    except Exception as e:  # pragma: no cover
        print(f"[ai] Groq init failed: {e}")
        _groq = False
    return _groq


def _ask(prompt: str) -> str | None:
    """Try Gemini, then Groq. Return raw text or None."""
    g = _get_gemini()
    if g:
        try:
            resp = g.generate_content(prompt)
            return (resp.text or "").strip()
        except Exception as e:
            print(f"[ai] Gemini call failed, falling back to Groq: {e}")
    q = _get_groq()
    if q:
        try:
            resp = q.chat.completions.create(
                model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
            )
            return resp.choices[0].message.content.strip()
        except Exception as e:
            print(f"[ai] Groq call failed: {e}")
    return None


def _extract_json(text: str) -> dict | None:
    if not text:
        return None
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


# ── Match scoring ───────────────────────────────────────────────────────────

def score_match(resume: str, job: dict) -> tuple[int, str]:
    jd = f"{job.get('title','')}\n{job.get('company','')}\n{job.get('description','')}"
    prompt = (
        "You are a strict technical recruiter. Score how well this candidate "
        "fits the job from 0-100. Respond ONLY with JSON: "
        '{\"score\": <int>, \"reason\": \"<short reason>\"}.\n\n'
        f"=== CANDIDATE RESUME ===\n{resume[:6000]}\n\n"
        f"=== JOB ===\n{jd[:4000]}\n"
    )
    out = _ask(prompt)
    data = _extract_json(out or "")
    if data and "score" in data:
        try:
            return int(data["score"]), str(data.get("reason", ""))[:200]
        except Exception:
            pass
    return _heuristic_score(resume, jd)


def _heuristic_score(resume: str, jd: str) -> tuple[int, str]:
    """Keyword-overlap fallback when AI is unavailable."""
    skills = [
        "docker", "kubernetes", "k8s", "terraform", "aws", "azure", "gcp",
        "ci/cd", "jenkins", "gitlab", "ansible", "prometheus", "grafana",
        "linux", "bash", "python", "helm", "argocd", "devops", "sre",
        "cloud", "monitoring", "automation",
    ]
    r = resume.lower()
    j = jd.lower()
    hits = [s for s in skills if s in r and s in j]
    score = min(100, 30 + len(hits) * 7)
    return score, f"Heuristic match on: {', '.join(hits[:6]) or 'general fit'}"


# ── Email drafting ──────────────────────────────────────────────────────────

def draft_email(resume: str, job: dict, profile: dict, tone: str = "professional") -> dict:
    prompt = (
        f"Write a {tone}, concise job-application email (max 160 words) for the "
        "candidate below applying to the job below. ATS-friendly, no fluff, "
        "highlight 2-3 most relevant skills/achievements. "
        "Respond ONLY as JSON: {\"subject\": \"...\", \"body\": \"...\"}.\n"
        f"Candidate name: {profile.get('name')}\n"
        f"Candidate email: {profile.get('email')}\n"
        f"Candidate phone: {profile.get('phone','')}\n"
        f"LinkedIn: {profile.get('linkedin','')}\n\n"
        f"=== RESUME ===\n{resume[:5000]}\n\n"
        f"=== JOB ===\n{job.get('title','')} at {job.get('company','')}\n"
        f"{job.get('description','')[:3000]}\n"
    )
    out = _ask(prompt)
    data = _extract_json(out or "")
    if data and data.get("body"):
        return {
            "subject": data.get("subject")
            or f"Application: {job.get('title','')} — {profile.get('name')}",
            "body": data["body"],
        }
    return _template_email(job, profile)


def _template_email(job: dict, profile: dict) -> dict:
    name = profile.get("name", "")
    role = job.get("title", "the role")
    company = job.get("company", "your company")
    subject = f"Application: {role} — {name}"
    body = (
        f"Hi {company} hiring team,\n\n"
        f"I'm applying for the {role} position. I'm a DevOps engineer with "
        "hands-on experience in Docker, Kubernetes, CI/CD pipelines, "
        "Terraform and cloud (AWS). I build and automate reliable delivery "
        "pipelines and infrastructure.\n\n"
        "My resume is attached. I'd welcome a quick conversation.\n\n"
        f"Best regards,\n{name}\n"
        f"{profile.get('email','')}  {profile.get('phone','')}\n"
        f"{profile.get('linkedin','')}"
    )
    return {"subject": subject, "body": body}
