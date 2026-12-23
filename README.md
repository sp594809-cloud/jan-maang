# Jan Maang: Vote for Local Infrastructure

A beginner-friendly **Python + Streamlit + SQLite** college project that lets citizens in a ward propose local infrastructure issues (roads, signals, drainage, congestion), vote **Needed** or **Not needed**, and see a transparent **priority ranking** for officers.

> Problem: In India, infrastructure work is sometimes done where it is not needed, and delayed where citizens actually need it. Jan Maang shows what each ward wants.

---

## Features

1. **Register / Login** — name, mobile, ward, password (hashed with PBKDF2; no real OTP).
2. **Propose an issue** — ward (own ward only), type, title, description, optional photo, people affected, safety risk.
3. **Vote** — Needed / Not needed; **one vote per user per issue**; only for the user's own ward.
4. **Priority ranking** — formula shown on the Home and Vote pages.
5. **Admin page** — set status (proposed → approved → in progress → completed / rejected) with reason, department, budget, deadline.
6. **Dashboard** — filters and bar charts by ward, type and status.

---

## Priority score formula (shown in the app)

```
net_votes     = needed_count - not_needed_count
risk_weight   = { Low: 1, Medium: 2, High: 3 }
priority_score = (net_votes * 2) + (people_affected * 0.5) + (risk_weight * 5)
```

Higher score means stronger local support + more people affected + higher safety risk.

---

## Demo accounts (seeded on first run)

| Role    | Mobile     | Password    | Ward   |
|---------|------------|-------------|--------|
| Admin   | 9999999999 | admin123    | Ward 1 |
| Citizen | 9876543210 | citizen123  | Ward 1 |
| Citizen | 9876543211 | citizen123  | Ward 2 |
| Citizen | 9876543212 | citizen123  | Ward 1 |

Sample issues are titled with **`[DEMO]`** so they are easy to spot in screenshots for your report.

---

## Project structure

```
jan-maang/
├── app.py                 # Streamlit UI (sidebar navigation)
├── auth.py                # Register / login / PBKDF2 hashing / session
├── db.py                  # SQLite schema, seed data, parameterised queries
├── requirements.txt
├── README.md
├── .gitignore
└── .streamlit/
    └── config.toml        # Simple green theme, wide layout defaults
```

On first launch, `init_db()` creates `jan_maang.db` next to the code and inserts demo users, issues and votes.

---

## Setup (beginner)

### 1. Install Python 3.10+

Check:

```bash
python --version
```

### 2. Download this project

Clone:

```bash
git clone https://github.com/sp594809-cloud/jan-maang.git
cd jan-maang
```

Or download the ZIP from GitHub and unzip it.

### 3. Create a virtual environment (recommended)

**Windows**

```bash
python -m venv .venv
.venv\Scripts\activate
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Run the app

```bash
streamlit run app.py
```

Your browser opens at `http://localhost:8501`. Log in with a demo account above.

To reset demo data, stop the app, delete `jan_maang.db`, and run again.

---

## Free public working link (Streamlit Community Cloud)

This repository is public. You can host a free link yourself in a few minutes:

1. Open [https://share.streamlit.io](https://share.streamlit.io) and sign in with **GitHub**.
2. Click **New app**.
3. Choose repository **`sp594809-cloud/jan-maang`**, branch **`main`**, main file **`app.py`**.
4. Click **Deploy**.
5. After a minute you get a URL like `https://jan-maang-xxxxx.streamlit.app`.

That URL is your **working link** for demos and viva. SQLite on Streamlit Cloud is ephemeral (data resets when the app sleeps/redeploys) — fine for a college demo; see Limitations.

---

## How the code works (for your project report)

1. **`db.py`** — Opens a SQLite file with `sqlite3`. Creates `users`, `issues`, and `votes` tables. All SQL uses `?` placeholders (parameterised) to avoid injection. Photos are stored as BLOBs. `list_issues_with_scores()` aggregates Needed / Not needed counts and computes the priority formula in Python.
2. **`auth.py`** — Passwords are never stored in plain text. `hashlib.pbkdf2_hmac` with a random salt (120,000 iterations) produces the hash. Login checks with `hmac.compare_digest`. Session state in Streamlit remembers who is logged in.
3. **`app.py`** — Sidebar switches pages: Home, Dashboard, Propose, Vote, My votes, Admin, Login/Register. Forms validate length and mobile format. Voting and admin updates call `db.py` helpers that enforce ward rules and uniqueness.
4. **Demo seed** — If the users table is empty, four demo accounts and five `[DEMO]` issues (with sample votes) are inserted so the dashboard is never empty on first open.

---

## Security choices

- Parameterised SQL only (`?` placeholders).
- PBKDF2 password hashing + per-user salt.
- Admin actions gated by `is_admin` flag.
- One vote per `(issue_id, user_id)` via a UNIQUE constraint.
- Ward check before accepting a vote.

This is a **college demo**, not a production government system (see Limitations).

---

## Limitations

- No real OTP / Aadhaar / DigiLocker verification — anyone can register with any mobile number.
- SQLite is a single local file — not ideal for many simultaneous writers or multi-server hosting.
- On Streamlit Community Cloud the database resets when the app restarts/sleeps.
- Photos are stored inside SQLite (simple, but not scalable).
- No map / GPS pin; ward is typed text.
- Priority formula is a teaching heuristic, not an official municipal model.
- No email/SMS alerts when status changes.
- Admin is a seeded flag, not role-based access control with audit logs.

---

## Future scope

- OTP login (MSG91 / Firebase) and ward verification against municipal GIS.
- PostgreSQL or Supabase for durable cloud storage.
- Map picker (Folium / Leaflet) for exact location.
- Officer dashboard with PDF export of ranked ward demands.
- Multilingual UI (Hindi + regional languages).
- Push notifications when an issue moves to “in progress” or “completed”.
- Open data API so researchers can study demand vs spending.
- Fairness checks so one ward cannot dominate city-wide rankings unfairly.

---

## Tech stack

| Layer    | Choice                          |
|----------|---------------------------------|
| UI       | Streamlit                       |
| Language | Python 3                        |
| Database | SQLite (stdlib)                 |
| Charts   | Streamlit `st.bar_chart` + pandas |
| Auth     | PBKDF2 via `hashlib`            |

---

## License

MIT — free to use for academic submissions. Replace demo branding with your college name as needed.

---

Built as a college project: **Jan Maang — Vote for Local Infrastructure**.
