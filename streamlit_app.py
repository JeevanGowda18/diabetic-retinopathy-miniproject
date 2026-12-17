"""DR Vision AI — Streamlit frontend.

Connects to the existing Flask backend API at the URL set in
``BACKEND_URL`` (default: https://diabetic-retinopathy-miniproject.onrender.com).
"""
import streamlit as st
import requests
from datetime import datetime

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BACKEND_URL = st.secrets.get("BACKEND_URL", "https://diabetic-retinopathy-miniproject.onrender.com")
API = f"{BACKEND_URL}/api"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _headers(token: str | None = None) -> dict:
    h = {"Accept": "application/json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def api_get(path: str, token: str | None = None):
    return requests.get(f"{API}{path}", headers=_headers(token), timeout=30)


def api_post(path: str, data: dict | None = None, token: str | None = None):
    return requests.post(f"{API}{path}", json=data or {}, headers=_headers(token), timeout=30)


def handle_error(resp: requests.Response, default: str = "Request failed") -> str:
    try:
        return resp.json().get("message", default)
    except Exception:
        return f"{default} (HTTP {resp.status_code})"


def login(email: str, password: str):
    resp = api_post("/auth/login", {"email": email, "password": password})
    if resp.status_code == 200:
        return resp.json()["data"]["token"], resp.json()["data"]["user"]
    return None, handle_error(resp)


# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="DR Vision AI",
    page_icon="👁️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Auth state
# ---------------------------------------------------------------------------
if "token" not in st.session_state:
    st.session_state.token = None
if "user" not in st.session_state:
    st.session_state.user = None

# ---------------------------------------------------------------------------
# Sidebar navigation
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("👁️ DR Vision AI")
    st.caption("Explainable AI for diabetic retinopathy screening")

    if st.session_state.token:
        user = st.session_state.user or {}
        st.write(f"**Logged in:** {user.get('name', 'User')}")
        st.write(f"**Role:** {user.get('role', '—')}")
        if st.button("Sign out", use_container_width=True):
            st.session_state.token = None
            st.session_state.user = None
            st.rerun()

    st.divider()
    page = st.radio(
        "Navigate",
        [
            "Dashboard",
            "Patients",
            "Patient History",
            "Notifications",
        ],
        index=0,
    )

# ---------------------------------------------------------------------------
# Login page
# ---------------------------------------------------------------------------
if not st.session_state.token:
    st.title("Sign in")
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        with st.form("login_form"):
            email = st.text_input("Email", placeholder="admin@drvisionai.local")
            password = st.text_input("Password", type="password", placeholder="ChangeMe-2026")
            submitted = st.form_submit_button("Sign in", use_container_width=True)
            if submitted:
                token, result = login(email, password)
                if token:
                    st.session_state.token = token
                    st.session_state.user = result
                    st.success("Signed in successfully!")
                    st.rerun()
                else:
                    st.error(result or "Login failed")
    st.stop()

# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
if page == "Dashboard":
    st.title("Dashboard")

    resp = api_get("/health", st.session_state.token)
    if resp.status_code == 200:
        data = resp.json()
        st.success(f"Backend status: {data.get('status', 'ok')}")
    else:
        st.error(f"Backend unreachable: {handle_error(resp)}")

    st.divider()
    st.subheader("Quick stats (from backend)")
    resp = api_get("/admin/dashboard", st.session_state.token)
    if resp.status_code == 200:
        d = resp.json()["data"]["totals"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Patients", d.get("patients", 0))
        c2.metric("Screenings", d.get("screenings", 0))
        c3.metric("Awaiting review", d.get("screeningsAwaitingReview", 0))
        c4.metric("Reports", d.get("reports", 0))
    else:
        st.error(f"Could not load dashboard: {handle_error(resp)}")

# ---------------------------------------------------------------------------
# Patients
# ---------------------------------------------------------------------------
elif page == "Patients":
    st.title("Patients")
    resp = api_get("/patients", st.session_state.token)
    if resp.status_code == 200:
        patients = resp.json()["data"].get("items", [])
        if not patients:
            st.info("No patients found.")
        else:
            for p in patients:
                with st.expander(f"{p.get('name', '—')} ({p.get('patientId', '—')})"):
                    st.write(f"**ID:** {p.get('patientId')}")
                    st.write(f"**Age:** {p.get('age', '—')}")
                    st.write(f"**Gender:** {p.get('gender', '—')}")
                    st.write(f"**Phone:** {p.get('phone', '—')}")
                    st.write(f"**Email:** {p.get('email', '—')}")
                    st.write(f"**Doctor ID:** {p.get('doctorId', '—')}")
                    if st.button("View history", key=f"hist_{p['id']}"):
                        st.session_state["history_patient"] = p
                        st.session_state["page"] = "Patient History"
                        st.rerun()
    else:
        st.error(f"Could not load patients: {handle_error(resp)}")

# ---------------------------------------------------------------------------
# Patient History
# ---------------------------------------------------------------------------
elif page == "Patient History":
    st.title("Patient History")

    p = st.session_state.get("history_patient")
    if not p:
        st.info("Select a patient from the Patients page to view their history.")
        if st.button("Go to Patients"):
            st.session_state["page"] = "Patients"
            st.rerun()
    else:
        st.write(f"**Patient:** {p.get('name', '—')}  |  **ID:** {p.get('patientId', '—')}")
        resp = api_get(f"/patients/{p['id']}/history", st.session_state.token)
        if resp.status_code == 200:
            data = resp.json()["data"]
            summary = data.get("summary", {})
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total screenings", summary.get("totalScreenings", 0))
            c2.metric("Doctor verified", summary.get("verifiedCount", 0))
            c3.metric("Awaiting review", summary.get("pendingCount", 0))
            c4.metric("Reports", summary.get("reportCount", 0))

            st.divider()
            st.subheader("Timeline (oldest first)")
            for entry in data.get("timeline", []):
                ai = entry.get("ai") or {}
                ver = entry.get("verification", {})
                with st.container():
                    cols = st.columns([2, 3, 3, 2, 2])
                    cols[0].write(entry.get("screeningDate", "—")[:10])
                    cols[1].write(entry.get("screeningId", "—"))
                    cols[2].write(f"{ai.get('classLabel', '—')} ({ai.get('confidence', 0) * 100:.1f}%)" if ai else "—")
                    cols[3].write(f"{ver.get('reviewStatus', '—')}")
                    cols[4].write(f"{ver.get('doctorName', '—') or 'Not verified'}")

                    if ver.get("verified") and ver.get("clinicalAssessment"):
                        st.caption(f"🩺 Doctor assessment: {ver['clinicalAssessment']}")
                    if ver.get("observations"):
                        st.caption(f"📝 Observations: {ver['observations']}")
                    st.divider()
        else:
            st.error(f"Could not load history: {handle_error(resp)}")

# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------
elif page == "Notifications":
    st.title("Notifications")
    resp = api_get("/notifications", st.session_state.token)
    if resp.status_code == 200:
        data = resp.json()["data"]
        st.metric("Unread", data.get("unreadCount", 0))
        if st.button("Mark all as read"):
            r2 = api_post("/notifications/read-all", token=st.session_state.token)
            if r2.status_code == 200:
                st.success("All marked as read")
                st.rerun()
            else:
                st.error(handle_error(r2))

        items = data.get("items", [])
        if not items:
            st.info("No notifications.")
        for n in items:
            with st.container():
                st.write(f"**{n.get('title', 'Notification')}**")
                st.caption(n.get("description", ""))
                st.write(f"📅 {n.get('createdAt', '—')[:16]}")
                if n.get("screeningCode"):
                    st.write(f"🏥 Screening: {n['screeningCode']}")
                if not n.get("isRead"):
                    if st.button("Mark read", key=f"read_{n['id']}"):
                        r3 = api_post(f"/notifications/{n['id']}/read", token=st.session_state.token)
                        if r3.status_code == 200:
                            st.success("Marked as read")
                            st.rerun()
                st.divider()
    else:
        st.error(f"Could not load notifications: {handle_error(resp)}")
