# ApplyAI — Semi-Auto DevOps Job Application Helper

Aapke liye banaya gaya **time-saving** job-application tool. Yeh full robot
nahi hai (jaan-boojh kar) — yeh **90% kaam karta hai**, aap last 10% (review +
send) karte ho. Isse aapka time bachta hai **bina account-ban ya spam ke risk**
ke.

## Yeh kya karta hai

1. **Discover** — RemoteOK / Remotive (safe public APIs) se DevOps jobs laata
   hai, aur optionally aapke **logged-in LinkedIn** se latest posts (human-paced).
2. **Score** — AI (Gemini → Groq fallback) aapke resume ke against har job ko
   0–100 score deta hai. Sirf good matches rakhta hai.
3. **Find email** — job mein email ho to use leta hai; warna company ki
   website (career/contact page) se public email dhoondhta hai.
4. **Draft** — har job ke liye tailored application email banata hai.
5. **Review & Send** — ek dashboard pe sab dikhata hai. Aap edit karke
   **1-click "Open in Gmail"** → CV attach → send. Bas.

## ⚠️ Important — pehle yeh karo

- **Jo API keys aapne chat mein bheji thi (Gemini + Groq), unhe DELETE karo
  aur nayi banao.** Wo ab compromised hain.
  - Gemini: https://aistudio.google.com/app/apikey
  - Groq: https://console.groq.com/keys
- **Kisi ko bhi portal ke password mat do** — yeh tool aapke pehle se
  logged-in browser ko use karta hai, password kahin store nahi hota.
- LinkedIn/Indeed automation unke ToS ke against ho sakta hai. Tool ise
  human-paced + discovery-only rakhta hai to risk kam ho — par responsibility
  aapki. Auto-apply jaan-boojh kar nahi banaya.

## Setup (Windows)

```powershell
# 1. project folder mein jao
cd C:\Users\Bol7\Automation-Apply

# 2. virtual env (recommended)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. dependencies
pip install -r requirements.txt

# 4. browser for LinkedIn module
playwright install chromium

# 5. config: keys daalo
copy .env.example .env
notepad .env          # apni FRESH Gemini + Groq keys daalo

# 6. apna resume daalo
notepad profile\resume.txt    # placeholder hata kar apna CV paste karo

# 7. preferences (optional) — role, experience, locations
notepad config.yaml
```

## Chalana

```powershell
# Step A — jobs dhoondho + score + draft (quick test pehle):
python run_discovery.py --limit 5
# theek lage to poora:
python run_discovery.py

# Step B — review karo aur bhejo:
streamlit run app.py
# browser khulega -> har job dikhega -> edit -> "Open in Gmail" -> CV attach -> send
```

LinkedIn pehli baar: ek Chrome window khulega, usme **manually login** karo,
phir terminal mein ENTER dabao. Aapka login `.pw-profile/` mein save rehta hai
(yeh git mein nahi jaata).

## Files

| File | Kaam |
|---|---|
| `config.yaml` | aapki preferences (role, experience, filters) |
| `profile/resume.txt` | aapka CV text (AI isse padhta hai) |
| `.env` | API keys (kabhi commit/share mat karna) |
| `run_discovery.py` | jobs dhoondho + drafts banao |
| `app.py` | review & send dashboard |
| `src/ai.py` | Gemini + Groq drafting/scoring |
| `src/sources/` | remote boards + linkedin discovery |
| `src/email_finder.py` | company email finder |

## Honest limits (taaki galat expectation na ho)

- **Email-finder best-effort hai** — har company ka email nahi milega. Jinka
  nahi milta, dashboard mein aap manually paste kar sakte ho.
- **Mass cold emailing recruiters = spam**, aur ulta nuksan karta hai. Tool
  drafts banata hai par bhejne ka control aap ke paas hai — soch-samajh kar,
  relevant jobs pe hi bhejo.
- **Auto-send SMTP** jaan-boojh kar default off hai. Agar aapko zaroor chahiye
  to `src/` mein ek `smtp_send.py` add karke `app.py` mein wire kar sakte ho —
  par main strongly recommend karta hoon "Open in Gmail" wala manual review
  rakho. Quality > quantity job search mein.

## 🌐 Free hosting — dashboard ko cloud pe chalao

Local pe chalana zaroori nahi. Dashboard ko **free** cloud pe host kar sakte ho
taaki kahin se bhi (phone se bhi) drafts review/send kar sako.

**Architecture:** discovery aap **local** chalao (LinkedIn ko aapka browser
chahiye — cloud pe wo safe nahi). Dono — local discovery aur cloud dashboard —
ek **free Supabase (Postgres) database** share karte hain. SQLite ki jagah
Supabase tab use hota hai jab `SUPABASE_URL` + `SUPABASE_KEY` set ho; warna
local SQLite default rehta hai (zero config testing ke liye).

### Step 1 — Supabase (free Postgres) setup

1. https://supabase.com pe free account + ek naya project banao.
2. Project ke **SQL Editor** mein yeh table bana lo:

   ```sql
   create table if not exists jobs (
     id          text primary key,
     title       text,
     company     text,
     location    text,
     url         text,
     email       text,
     source      text,
     score       int,
     reason      text,
     subject     text,
     body        text,
     status      text default 'new',
     created_at  double precision
   );
   ```

3. **Project Settings → API** se `Project URL` aur `service_role` key copy karo.
4. Local `.env` mein daalo:

   ```
   SUPABASE_URL=https://your-project.supabase.co
   SUPABASE_KEY=your_service_role_key
   ```

5. Ab `python run_discovery.py` chalao — jobs ab Supabase mein jaayenge.

### Step 2 — Dashboard deploy (Streamlit Community Cloud, 100% free)

1. Is project ko ek **GitHub repo** mein push karo (`.env`, `secrets.toml`,
   `resume.txt` gitignored hain — wo upload nahi honge, sahi hai).
2. https://share.streamlit.io pe jao → **New app** → apna repo + branch +
   `app.py` select karo.
3. App ki **Settings → Secrets** mein paste karo (same as `.env`):

   ```toml
   SUPABASE_URL = "https://your-project.supabase.co"
   SUPABASE_KEY = "your_service_role_key"
   ```

4. Deploy. Tumhe ek public URL milega — bookmark kar lo, kahin se khol lo.

> **Platform comparison:** Streamlit Community Cloud (best fit, free, idle pe
> sleep + request pe ~30s wake) > Hugging Face Spaces (free, kam sleep) >
> Render free (sleep + slow wake). Aapke Streamlit dashboard ke liye **Streamlit
> Cloud** sabse aasan + free hai.

> **Note:** `service_role` key powerful hoti hai — sirf Streamlit Secrets /
> local `.env` mein rakho, kabhi commit/share mat karo. Zyada secure chaho to
> Supabase mein Row Level Security + `anon` key (read-only dashboard) set kar
> sakte ho.

## Roadmap ideas (jab base chal jaye)

- Naukri.com support (India ke liye best, email-based apply common).
- Daily scheduled run (Windows Task Scheduler / cron) → subah drafts ready.
- Follow-up reminder (3-4 din baad).
- Resume PDF auto-attach via Gmail API.
```
