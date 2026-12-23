"""Database layer for Jan Maang — SQLite with parameterised queries only."""
from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

DB_PATH = Path(__file__).resolve().parent / "jan_maang.db"

ISSUE_TYPES = [
    "Road repair",
    "New road",
    "Traffic signal",
    "Congestion",
    "Drainage",
    "Other",
]

STATUSES = ["proposed", "approved", "in progress", "completed", "rejected"]
RISK_LEVELS = ["Low", "Medium", "High"]
RISK_WEIGHT = {"Low": 1, "Medium": 2, "High": 3}

# priority_score = (net_votes * 2) + (people_affected * 0.5) + (risk_weight * 5)
# net_votes = needed_count - not_needed_count


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create tables and seed demo data on first run."""
    conn = get_conn()
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            mobile TEXT NOT NULL UNIQUE,
            ward TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            is_admin INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS issues (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            ward TEXT NOT NULL,
            issue_type TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            people_affected INTEGER NOT NULL DEFAULT 0,
            safety_risk TEXT NOT NULL DEFAULT 'Low',
            photo BLOB,
            photo_mime TEXT,
            status TEXT NOT NULL DEFAULT 'proposed',
            status_reason TEXT,
            department TEXT,
            budget REAL,
            deadline TEXT,
            is_demo INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            issue_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            vote TEXT NOT NULL CHECK (vote IN ('needed', 'not_needed')),
            created_at TEXT NOT NULL,
            UNIQUE (issue_id, user_id),
            FOREIGN KEY (issue_id) REFERENCES issues(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        """
    )
    conn.commit()

    # Seed only once (when no users exist)
    row = cur.execute("SELECT COUNT(*) AS c FROM users").fetchone()
    if row["c"] == 0:
        _seed_demo(conn)
    conn.close()


def _seed_demo(conn: sqlite3.Connection) -> None:
    """Insert clearly marked demo users, issues and votes."""
    from auth import hash_password

    now = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    cur = conn.cursor()

    demos = [
        ("Demo Admin", "9999999999", "Ward 1", "admin123", 1),
        ("Demo Citizen A", "9876543210", "Ward 1", "citizen123", 0),
        ("Demo Citizen B", "9876543211", "Ward 2", "citizen123", 0),
        ("Demo Citizen C", "9876543212", "Ward 1", "citizen123", 0),
    ]
    user_ids: list[int] = []
    for name, mobile, ward, password, is_admin in demos:
        salt, pw_hash = hash_password(password)
        cur.execute(
            """
            INSERT INTO users (name, mobile, ward, password_hash, salt, is_admin, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (name, mobile, ward, pw_hash, salt, is_admin, now),
        )
        user_ids.append(cur.lastrowid)

    admin_id, cit_a, cit_b, cit_c = user_ids

    issues = [
        (
            cit_a,
            "Ward 1",
            "Road repair",
            "[DEMO] Potholes on Station Road near bus stand",
            "Large potholes cause accidents for two-wheelers every monsoon. "
            "Citizens have complained for two years.",
            1200,
            "High",
            "proposed",
        ),
        (
            cit_a,
            "Ward 1",
            "Drainage",
            "[DEMO] Open drain overflow behind market lane",
            "Drain overflows into homes during rain. Health risk for children.",
            400,
            "High",
            "approved",
        ),
        (
            cit_c,
            "Ward 1",
            "Traffic signal",
            "[DEMO] Missing signal at school crossing",
            "Children cross a busy junction with no signal or zebra marking.",
            800,
            "Medium",
            "proposed",
        ),
        (
            cit_b,
            "Ward 2",
            "Congestion",
            "[DEMO] Evening jam near vegetable market",
            "Narrow road and parked carts block ambulances during peak hours.",
            1500,
            "Medium",
            "in progress",
        ),
        (
            cit_b,
            "Ward 2",
            "New road",
            "[DEMO] Link road to industrial area gate 2",
            "Workers walk 2 km on unsafe shoulder. A short link road is needed.",
            2000,
            "Low",
            "proposed",
        ),
    ]

    issue_ids: list[int] = []
    for (
        uid,
        ward,
        itype,
        title,
        desc,
        people,
        risk,
        status,
    ) in issues:
        cur.execute(
            """
            INSERT INTO issues (
                user_id, ward, issue_type, title, description,
                people_affected, safety_risk, status, is_demo, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (uid, ward, itype, title, desc, people, risk, status, now, now),
        )
        issue_ids.append(cur.lastrowid)

    # Seed votes (one vote per user per issue, same ward only)
    vote_rows = [
        (issue_ids[0], cit_a, "needed"),
        (issue_ids[0], cit_c, "needed"),
        (issue_ids[1], cit_a, "needed"),
        (issue_ids[1], cit_c, "not_needed"),
        (issue_ids[2], cit_c, "needed"),
        (issue_ids[2], cit_a, "needed"),
        (issue_ids[3], cit_b, "needed"),
        (issue_ids[4], cit_b, "needed"),
    ]
    for issue_id, uid, vote in vote_rows:
        cur.execute(
            """
            INSERT INTO votes (issue_id, user_id, vote, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (issue_id, uid, vote, now),
        )

    # Admin status detail on one issue
    cur.execute(
        """
        UPDATE issues
        SET department = ?, budget = ?, deadline = ?, status_reason = ?
        WHERE id = ?
        """,
        (
            "Public Works Department",
            450000.0,
            (date.today().replace(month=12, day=31)).isoformat(),
            "Approved after site inspection (demo).",
            issue_ids[1],
        ),
    )
    cur.execute(
        """
        UPDATE issues
        SET department = ?, budget = ?, deadline = ?, status_reason = ?
        WHERE id = ?
        """,
        (
            "Traffic Police / PWD",
            200000.0,
            (date.today().replace(month=9, day=30)).isoformat(),
            "Work order issued (demo).",
            issue_ids[3],
        ),
    )
    conn.commit()


def risk_weight(level: str) -> int:
    return RISK_WEIGHT.get(level, 1)


def priority_score(needed: int, not_needed: int, people: int, risk: str) -> float:
    net = needed - not_needed
    return (net * 2) + (people * 0.5) + (risk_weight(risk) * 5)


def fetch_user_by_mobile(mobile: str) -> Optional[sqlite3.Row]:
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM users WHERE mobile = ?", (mobile,)
    ).fetchone()
    conn.close()
    return row


def fetch_user_by_id(user_id: int) -> Optional[sqlite3.Row]:
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    conn.close()
    return row


def create_user(name: str, mobile: str, ward: str, password: str) -> tuple[bool, str]:
    from auth import hash_password

    salt, pw_hash = hash_password(password)
    now = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    conn = get_conn()
    try:
        conn.execute(
            """
            INSERT INTO users (name, mobile, ward, password_hash, salt, is_admin, created_at)
            VALUES (?, ?, ?, ?, ?, 0, ?)
            """,
            (name, mobile, ward, pw_hash, salt, now),
        )
        conn.commit()
        return True, "Registered successfully. Please log in."
    except sqlite3.IntegrityError:
        return False, "This mobile number is already registered."
    finally:
        conn.close()


def create_issue(
    user_id: int,
    ward: str,
    issue_type: str,
    title: str,
    description: str,
    people_affected: int,
    safety_risk: str,
    photo: Optional[bytes],
    photo_mime: Optional[str],
) -> int:
    now = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    conn = get_conn()
    cur = conn.execute(
        """
        INSERT INTO issues (
            user_id, ward, issue_type, title, description,
            people_affected, safety_risk, photo, photo_mime,
            status, is_demo, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'proposed', 0, ?, ?)
        """,
        (
            user_id,
            ward,
            issue_type,
            title,
            description,
            people_affected,
            safety_risk,
            photo,
            photo_mime,
            now,
            now,
        ),
    )
    conn.commit()
    issue_id = cur.lastrowid
    conn.close()
    return int(issue_id)


def cast_vote(issue_id: int, user_id: int, vote: str) -> tuple[bool, str]:
    """One vote per user per issue; user must belong to the same ward as the issue."""
    if vote not in ("needed", "not_needed"):
        return False, "Invalid vote."
    conn = get_conn()
    issue = conn.execute(
        "SELECT id, ward FROM issues WHERE id = ?", (issue_id,)
    ).fetchone()
    user = conn.execute(
        "SELECT id, ward FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    if not issue or not user:
        conn.close()
        return False, "Issue or user not found."
    if issue["ward"] != user["ward"]:
        conn.close()
        return False, "You can only vote on issues in your own ward."
    existing = conn.execute(
        "SELECT id FROM votes WHERE issue_id = ? AND user_id = ?",
        (issue_id, user_id),
    ).fetchone()
    if existing:
        conn.close()
        return False, "You have already voted on this issue."
    now = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    conn.execute(
        """
        INSERT INTO votes (issue_id, user_id, vote, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (issue_id, user_id, vote, now),
    )
    conn.commit()
    conn.close()
    return True, "Vote recorded. Thank you!"


def list_issues_with_scores(
    ward: Optional[str] = None,
    issue_type: Optional[str] = None,
    status: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Return issues with vote counts and priority scores, highest first."""
    sql = """
        SELECT
            i.*,
            u.name AS proposer_name,
            COALESCE(SUM(CASE WHEN v.vote = 'needed' THEN 1 ELSE 0 END), 0) AS needed_count,
            COALESCE(SUM(CASE WHEN v.vote = 'not_needed' THEN 1 ELSE 0 END), 0) AS not_needed_count
        FROM issues i
        JOIN users u ON u.id = i.user_id
        LEFT JOIN votes v ON v.issue_id = i.id
        WHERE 1 = 1
    """
    params: list[Any] = []
    if ward:
        sql += " AND i.ward = ?"
        params.append(ward)
    if issue_type:
        sql += " AND i.issue_type = ?"
        params.append(issue_type)
    if status:
        sql += " AND i.status = ?"
        params.append(status)
    sql += " GROUP BY i.id"

    conn = get_conn()
    rows = conn.execute(sql, params).fetchall()
    conn.close()

    results: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        # Do not send huge BLOBs to list views
        d.pop("photo", None)
        needed = int(d["needed_count"])
        not_needed = int(d["not_needed_count"])
        d["net_votes"] = needed - not_needed
        d["priority_score"] = priority_score(
            needed, not_needed, int(d["people_affected"]), d["safety_risk"]
        )
        results.append(d)
    results.sort(key=lambda x: x["priority_score"], reverse=True)
    return results


def get_issue(issue_id: int) -> Optional[dict[str, Any]]:
    conn = get_conn()
    row = conn.execute(
        """
        SELECT i.*, u.name AS proposer_name,
            COALESCE(SUM(CASE WHEN v.vote = 'needed' THEN 1 ELSE 0 END), 0) AS needed_count,
            COALESCE(SUM(CASE WHEN v.vote = 'not_needed' THEN 1 ELSE 0 END), 0) AS not_needed_count
        FROM issues i
        JOIN users u ON u.id = i.user_id
        LEFT JOIN votes v ON v.issue_id = i.id
        WHERE i.id = ?
        GROUP BY i.id
        """,
        (issue_id,),
    ).fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    needed = int(d["needed_count"])
    not_needed = int(d["not_needed_count"])
    d["net_votes"] = needed - not_needed
    d["priority_score"] = priority_score(
        needed, not_needed, int(d["people_affected"]), d["safety_risk"]
    )
    return d


def user_vote_on_issue(issue_id: int, user_id: int) -> Optional[str]:
    conn = get_conn()
    row = conn.execute(
        "SELECT vote FROM votes WHERE issue_id = ? AND user_id = ?",
        (issue_id, user_id),
    ).fetchone()
    conn.close()
    return row["vote"] if row else None


def my_votes(user_id: int) -> list[dict[str, Any]]:
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT v.vote, v.created_at AS voted_at, i.id AS issue_id, i.title, i.ward,
               i.issue_type, i.status, i.safety_risk, i.people_affected
        FROM votes v
        JOIN issues i ON i.id = v.issue_id
        WHERE v.user_id = ?
        ORDER BY v.created_at DESC
        """,
        (user_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_issue_admin(
    issue_id: int,
    status: str,
    status_reason: str,
    department: str,
    budget: Optional[float],
    deadline: Optional[str],
) -> tuple[bool, str]:
    if status not in STATUSES:
        return False, "Invalid status."
    now = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    conn = get_conn()
    cur = conn.execute(
        """
        UPDATE issues
        SET status = ?, status_reason = ?, department = ?, budget = ?,
            deadline = ?, updated_at = ?
        WHERE id = ?
        """,
        (status, status_reason, department, budget, deadline, now, issue_id),
    )
    conn.commit()
    ok = cur.rowcount > 0
    conn.close()
    return (True, "Issue updated.") if ok else (False, "Issue not found.")


def list_wards() -> list[str]:
    conn = get_conn()
    rows = conn.execute(
        "SELECT DISTINCT ward FROM issues ORDER BY ward"
    ).fetchall()
    conn.close()
    return [r["ward"] for r in rows]


def dashboard_counts() -> dict[str, Any]:
    conn = get_conn()
    total_issues = conn.execute("SELECT COUNT(*) AS c FROM issues").fetchone()["c"]
    total_votes = conn.execute("SELECT COUNT(*) AS c FROM votes").fetchone()["c"]
    total_users = conn.execute(
        "SELECT COUNT(*) AS c FROM users WHERE is_admin = 0"
    ).fetchone()["c"]
    by_status = conn.execute(
        "SELECT status, COUNT(*) AS c FROM issues GROUP BY status"
    ).fetchall()
    by_type = conn.execute(
        "SELECT issue_type, COUNT(*) AS c FROM issues GROUP BY issue_type"
    ).fetchall()
    by_ward = conn.execute(
        "SELECT ward, COUNT(*) AS c FROM issues GROUP BY ward"
    ).fetchall()
    conn.close()
    return {
        "total_issues": total_issues,
        "total_votes": total_votes,
        "total_users": total_users,
        "by_status": {r["status"]: r["c"] for r in by_status},
        "by_type": {r["issue_type"]: r["c"] for r in by_type},
        "by_ward": {r["ward"]: r["c"] for r in by_ward},
    }
