"""
Jan Maang: Vote for Local Infrastructure
Streamlit + SQLite citizen priority voting app (college project).
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

import pandas as pd
import streamlit as st

from auth import current_user, login, logout, register, require_login
from db import (
    ISSUE_TYPES,
    RISK_LEVELS,
    RISK_WEIGHT,
    STATUSES,
    cast_vote,
    create_issue,
    dashboard_counts,
    get_issue,
    init_db,
    list_issues_with_scores,
    list_wards,
    my_votes,
    update_issue_admin,
    user_vote_on_issue,
)

st.set_page_config(
    page_title="Jan Maang — Vote for Local Infrastructure",
    page_icon="🗳️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def show_formula() -> None:
    st.markdown(
        """
**Priority score formula** (shown to everyone):

\\[
\\text{net\\_votes} = \\text{needed} - \\text{not\\_needed}
\\]

\\[
\\text{risk\\_weight} = \\{Low: 1,\\ Medium: 2,\\ High: 3\\}
\\]

\\[
\\text{priority\\_score} = (\\text{net\\_votes} \\times 2)
+ (\\text{people\\_affected} \\times 0.5)
+ (\\text{risk\\_weight} \\times 5)
\\]

Higher score = higher local demand + more people + higher safety risk.
"""
    )


def page_home() -> None:
    st.title("🗳️ Jan Maang")
    st.subheader("Vote for Local Infrastructure")
    st.write(
        "In many Indian cities, roads and traffic works sometimes happen where "
        "they are **not needed**, and are delayed where citizens actually need them. "
        "**Jan Maang** lets people in a ward propose issues, vote Needed / Not needed, "
        "and see a transparent priority ranking for local officers."
    )

    counts = dashboard_counts()
    c1, c2, c3 = st.columns(3)
    c1.metric("Issues", counts["total_issues"])
    c2.metric("Votes", counts["total_votes"])
    c3.metric("Citizens registered", counts["total_users"])

    with st.expander("How priority scoring works", expanded=True):
        show_formula()

    st.markdown("### Top priorities (all wards)")
    issues = list_issues_with_scores()[:10]
    if not issues:
        st.info("No issues yet. Propose the first one after you log in.")
        return

    df = pd.DataFrame(
        [
            {
                "Rank": i + 1,
                "Title": row["title"],
                "Ward": row["ward"],
                "Type": row["issue_type"],
                "Status": row["status"],
                "Risk": row["safety_risk"],
                "People": row["people_affected"],
                "Needed": row["needed_count"],
                "Not needed": row["not_needed_count"],
                "Priority": round(row["priority_score"], 1),
            }
            for i, row in enumerate(issues)
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)
    st.caption("Titles starting with [DEMO] are sample records for the project report.")


def page_dashboard() -> None:
    st.title("📊 Dashboard")
    st.write("Filter and explore issues by ward, type and status.")

    wards = ["All"] + (list_wards() or ["Ward 1", "Ward 2"])
    types = ["All"] + ISSUE_TYPES
    statuses = ["All"] + STATUSES

    f1, f2, f3 = st.columns(3)
    ward = f1.selectbox("Ward", wards)
    itype = f2.selectbox("Issue type", types)
    status = f3.selectbox("Status", statuses)

    issues = list_issues_with_scores(
        ward=None if ward == "All" else ward,
        issue_type=None if itype == "All" else itype,
        status=None if status == "All" else status,
    )

    counts = dashboard_counts()
    m1, m2, m3 = st.columns(3)
    m1.metric("Showing", len(issues))
    m2.metric("All votes", counts["total_votes"])
    m3.metric("All issues", counts["total_issues"])

    if issues:
        chart_df = pd.DataFrame(
            {
                "Title": [r["title"][:40] for r in issues],
                "Priority score": [r["priority_score"] for r in issues],
            }
        ).set_index("Title")
        st.subheader("Priority scores")
        st.bar_chart(chart_df)

    c_left, c_right = st.columns(2)
    with c_left:
        st.subheader("By type")
        if counts["by_type"]:
            st.bar_chart(pd.Series(counts["by_type"], name="Issues"))
        st.subheader("By ward")
        if counts["by_ward"]:
            st.bar_chart(pd.Series(counts["by_ward"], name="Issues"))
    with c_right:
        st.subheader("By status")
        if counts["by_status"]:
            st.bar_chart(pd.Series(counts["by_status"], name="Issues"))

    st.subheader("Issue list")
    if not issues:
        st.info("No issues match these filters.")
        return

    for row in issues:
        badge = "🧪 DEMO" if row.get("is_demo") else "📍"
        with st.expander(
            f"{badge} #{row['id']} · {row['title']} · score {row['priority_score']:.1f}"
        ):
            st.write(f"**Ward:** {row['ward']}  |  **Type:** {row['issue_type']}")
            st.write(
                f"**Status:** {row['status']}  |  **Risk:** {row['safety_risk']}  |  "
                f"**People affected:** {row['people_affected']}"
            )
            st.write(
                f"**Votes:** Needed {row['needed_count']} · Not needed {row['not_needed_count']} "
                f"· Net {row['net_votes']}"
            )
            st.write(row["description"])
            st.caption(
                f"Proposed by {row['proposer_name']} on {row['created_at']}"
            )
            if row.get("department"):
                st.write(
                    f"**Department:** {row['department']}  |  "
                    f"**Budget:** ₹{row['budget'] or '—'}  |  "
                    f"**Deadline:** {row['deadline'] or '—'}"
                )
            if row.get("status_reason"):
                st.write(f"**Admin note:** {row['status_reason']}")


def page_propose() -> None:
    st.title("📝 Propose an issue")
    user = require_login()
    if not user:
        return
    if user["is_admin"]:
        st.info("Admins usually update status on the Admin page. You may still propose.")

    st.write(f"Logged in as **{user['name']}** · your ward is **{user['ward']}**.")
    st.caption("You can only propose for your own ward.")

    with st.form("propose_form", clear_on_submit=True):
        title = st.text_input("Title (short and clear)", max_chars=120)
        issue_type = st.selectbox("Type", ISSUE_TYPES)
        description = st.text_area("Description", height=120)
        people = st.number_input("People affected (estimate)", min_value=1, max_value=100000, value=100)
        risk = st.selectbox("Safety risk", RISK_LEVELS, index=1)
        photo = st.file_uploader("Photo (optional)", type=["jpg", "jpeg", "png", "webp"])
        submitted = st.form_submit_button("Submit issue", type="primary")

    if not submitted:
        return

    title = (title or "").strip()
    description = (description or "").strip()
    if len(title) < 8:
        st.error("Title must be at least 8 characters.")
        return
    if len(description) < 20:
        st.error("Please write a longer description (at least 20 characters).")
        return

    photo_bytes: Optional[bytes] = None
    photo_mime: Optional[str] = None
    if photo is not None:
        photo_bytes = photo.getvalue()
        if len(photo_bytes) > 3 * 1024 * 1024:
            st.error("Photo must be under 3 MB.")
            return
        photo_mime = photo.type or "image/jpeg"

    issue_id = create_issue(
        user_id=user["id"],
        ward=user["ward"],
        issue_type=issue_type,
        title=title,
        description=description,
        people_affected=int(people),
        safety_risk=risk,
        photo=photo_bytes,
        photo_mime=photo_mime,
    )
    st.success(f"Issue #{issue_id} submitted for {user['ward']}. Neighbours can now vote.")
    st.balloons()


def page_vote() -> None:
    st.title("👍 Vote in your ward")
    user = require_login()
    if not user:
        return

    st.write(f"You can vote only on issues in **{user['ward']}**.")
    with st.expander("Priority formula"):
        show_formula()

    issues = list_issues_with_scores(ward=user["ward"])
    if not issues:
        st.info("No issues in your ward yet. Propose one!")
        return

    for row in issues:
        badge = "[DEMO] " if row.get("is_demo") else ""
        st.markdown(f"### {badge}#{row['id']} — {row['title']}")
        st.write(
            f"**Type:** {row['issue_type']} · **Status:** {row['status']} · "
            f"**Risk:** {row['safety_risk']} · **People:** {row['people_affected']}"
        )
        st.write(row["description"])
        st.write(
            f"Needed: **{row['needed_count']}** · Not needed: **{row['not_needed_count']}** · "
            f"Priority: **{row['priority_score']:.1f}**"
        )

        # Show photo if present
        full = get_issue(row["id"])
        if full and full.get("photo"):
            st.image(full["photo"], caption="Issue photo", use_container_width=True)

        existing = user_vote_on_issue(row["id"], user["id"])
        if existing:
            label = "Needed" if existing == "needed" else "Not needed"
            st.success(f"You already voted: **{label}**")
        else:
            b1, b2, _ = st.columns([1, 1, 2])
            if b1.button("Needed ✅", key=f"need_{row['id']}", type="primary"):
                ok, msg = cast_vote(row["id"], user["id"], "needed")
                (st.success if ok else st.error)(msg)
                if ok:
                    st.rerun()
            if b2.button("Not needed ❌", key=f"not_{row['id']}"):
                ok, msg = cast_vote(row["id"], user["id"], "not_needed")
                (st.success if ok else st.error)(msg)
                if ok:
                    st.rerun()
        st.divider()


def page_my_votes() -> None:
    st.title("📋 My votes")
    user = require_login()
    if not user:
        return
    rows = my_votes(user["id"])
    if not rows:
        st.info("You have not voted yet.")
        return
    df = pd.DataFrame(
        [
            {
                "Issue #": r["issue_id"],
                "Title": r["title"],
                "Ward": r["ward"],
                "Type": r["issue_type"],
                "Your vote": "Needed" if r["vote"] == "needed" else "Not needed",
                "Status": r["status"],
                "Voted at": r["voted_at"],
            }
            for r in rows
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)


def page_admin() -> None:
    st.title("🛠️ Admin — update issue status")
    user = require_login()
    if not user:
        return
    if not user["is_admin"]:
        st.error("Admin access only. Log in with the demo admin account (see README).")
        return

    issues = list_issues_with_scores()
    if not issues:
        st.info("No issues to manage.")
        return

    labels = {
        i["id"]: f"#{i['id']} · {i['title']} ({i['status']})" for i in issues
    }
    choice = st.selectbox(
        "Select issue",
        options=list(labels.keys()),
        format_func=lambda i: labels[i],
    )
    issue = get_issue(choice)
    if not issue:
        st.error("Issue not found.")
        return

    st.write(f"**Ward:** {issue['ward']} · **Type:** {issue['issue_type']}")
    st.write(f"**Priority score:** {issue['priority_score']:.1f}")
    st.write(issue["description"])

    with st.form("admin_form"):
        status = st.selectbox(
            "Status",
            STATUSES,
            index=STATUSES.index(issue["status"]) if issue["status"] in STATUSES else 0,
        )
        reason = st.text_area(
            "Reason / note",
            value=issue.get("status_reason") or "",
            height=100,
        )
        department = st.text_input(
            "Department",
            value=issue.get("department") or "",
        )
        budget = st.number_input(
            "Budget (INR)",
            min_value=0.0,
            value=float(issue["budget"] or 0),
            step=1000.0,
        )
        deadline_val = issue.get("deadline")
        try:
            default_deadline = (
                date.fromisoformat(deadline_val) if deadline_val else date.today()
            )
        except ValueError:
            default_deadline = date.today()
        deadline = st.date_input("Deadline", value=default_deadline)
        submitted = st.form_submit_button("Save changes", type="primary")

    if submitted:
        if len((reason or "").strip()) < 5:
            st.error("Please add a short reason (at least 5 characters).")
        else:
            ok, msg = update_issue_admin(
                issue_id=choice,
                status=status,
                status_reason=reason.strip(),
                department=department.strip(),
                budget=float(budget) if budget else None,
                deadline=deadline.isoformat() if deadline else None,
            )
            (st.success if ok else st.error)(msg)
            if ok:
                st.rerun()


def page_auth() -> None:
    st.title("🔐 Login / Register")
    user = current_user()
    if user:
        st.success(
            f"You are logged in as **{user['name']}** "
            f"({user['ward']}"
            f"{', admin' if user['is_admin'] else ''})."
        )
        if st.button("Log out"):
            logout()
            st.rerun()
        st.markdown("---")
        st.markdown("### Demo accounts (from README)")
        st.code(
            "Admin   mobile 9999999999  password admin123\n"
            "Citizen mobile 9876543210  password citizen123  (Ward 1)\n"
            "Citizen mobile 9876543211  password citizen123  (Ward 2)",
            language=None,
        )
        return

    tab_login, tab_reg = st.tabs(["Login", "Register"])

    with tab_login:
        with st.form("login_form"):
            mobile = st.text_input("Mobile number", placeholder="9876543210")
            password = st.text_input("Password", type="password")
            go = st.form_submit_button("Log in", type="primary")
        if go:
            ok, msg = login(mobile, password)
            (st.success if ok else st.error)(msg)
            if ok:
                st.rerun()
        st.caption("Demo: 9876543210 / citizen123  ·  Admin: 9999999999 / admin123")

    with tab_reg:
        with st.form("reg_form"):
            name = st.text_input("Full name")
            mobile = st.text_input("Mobile number (10 digits)", placeholder="98XXXXXXXX")
            ward = st.text_input("Ward", placeholder="Ward 1")
            password = st.text_input("Password (min 6 characters)", type="password")
            password2 = st.text_input("Confirm password", type="password")
            go = st.form_submit_button("Create account", type="primary")
        if go:
            if password != password2:
                st.error("Passwords do not match.")
            else:
                ok, msg = register(name, mobile, ward, password)
                (st.success if ok else st.error)(msg)


def main() -> None:
    init_db()

    with st.sidebar:
        st.markdown("## Jan Maang")
        st.caption("Vote for Local Infrastructure")
        user = current_user()
        if user:
            st.write(f"**{user['name']}**")
            st.caption(f"{user['ward']}" + (" · Admin" if user["is_admin"] else ""))
        else:
            st.caption("Not logged in")

        pages = [
            "Home",
            "Dashboard",
            "Propose issue",
            "Vote",
            "My votes",
            "Admin",
            "Login / Register",
        ]
        page = st.radio("Go to", pages, label_visibility="collapsed")
        st.markdown("---")
        st.caption("SQLite · Streamlit · College project")
        st.caption(f"Local time concept: IST · {datetime.now().strftime('%Y-%m-%d')}")

    if page == "Home":
        page_home()
    elif page == "Dashboard":
        page_dashboard()
    elif page == "Propose issue":
        page_propose()
    elif page == "Vote":
        page_vote()
    elif page == "My votes":
        page_my_votes()
    elif page == "Admin":
        page_admin()
    else:
        page_auth()


if __name__ == "__main__":
    main()
