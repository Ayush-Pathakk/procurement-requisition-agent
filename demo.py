"""Public, no-login procurement sandbox; all records are fictional."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

import streamlit as st

ROOT = Path(__file__).resolve().parent
SAMPLES = {
    "Finance approval": "Purchase 10 laptops for the engineering department with a maximum budget of INR 600,000.",
    "Manager approval": "Purchase 2 chairs for the hr department with a maximum budget of INR 20,000.",
    "Blocked by policy": "Purchase 10 laptops for the engineering department with a maximum budget of INR 100,000.",
    "Clarification needed": "Purchase laptops for the engineering department.",
    "Ineligible supplier": "Purchase 2 laptops for the engineering department from supplier 1.",
}
STATUS = {
    "pending_approval": "Awaiting approval",
    "needs_clarification": "Needs clarification",
    "approved": "Approved",
    "blocked": "Blocked",
    "rejected": "Rejected",
    "failed": "Failed",
    "processing": "Processing",
}
ROLES = {"manager": "Manager", "department_head": "Department head", "finance": "Finance"}
COLORS = {"approved": "#0F766E", "pending_approval": "#A8660A", "needs_clarification": "#A8660A",
          "blocked": "#B83F24", "rejected": "#B83F24", "failed": "#B83F24"}

st.set_page_config(page_title="Procurement Requisition Agent", page_icon="🧾", layout="wide")
st.markdown("""
<style>
    .stApp { background: #FAF6EC; color: #223B57; }
    .block-container { max-width: 1250px; padding-top: 2rem; }
    [data-testid="stSidebar"] { background: #EEE4CB; }
    [data-testid="stMetric"] { background: white; border: 1px solid #E6D8BE; padding: .9rem 1rem; border-radius: 12px; }
    [data-testid="stForm"] { background: #FFFCF5; border: 1px solid #E6D8BE; border-radius: 12px; padding: 1rem; }
    .hero { background: #223B57; color: #fff9ed; padding: 1.8rem 2rem; border: 1px solid #223B57;
            border-radius: 16px; border-top: 6px solid #E9A72E; margin-bottom: 1.3rem; }
    .hero h1 { color: #fff9ed; font-size: clamp(1.65rem, 4vw, 2.5rem); line-height: 1.15; margin: .35rem 0 .7rem; padding: 0; }
    .hero p { color: #EEE4CB; margin: 0; font-size: 1rem; max-width: 70ch; }
    .eyebrow { font-size: .76rem; letter-spacing: .16em; color: #E9A72E; font-weight: 700; text-transform: uppercase; }
    .status { padding: .65rem 1rem; border: 1px solid currentColor; border-radius: 9px; font-weight: 650;
              background: #FFFCF5; margin: .3rem 0 1rem; }
    .process { display: flex; flex-wrap: wrap; gap: .5rem; padding: .3rem 0; }
    .step { background: #EEE4CB; border-left: 3px solid #E9A72E; border-radius: 5px; padding: .45rem .7rem;
            color: #223B57; font-size: .85rem; font-weight: 600; }
    h2,h3 { color: #223B57; }
    [data-testid="stBaseButton-primary"] { background: #E9A72E !important; color: #223B57 !important; border-color: #C77813 !important; }
    [data-testid="stBaseButton-primary"]:hover { background: #F0BD56 !important; }
    @media(max-width: 600px) { .hero { padding: 1.2rem; } .block-container { padding-top: 1rem; } }
</style>
<div class="hero">
  <div class="eyebrow">Portfolio demo · Agentic AI</div>
  <h1>Procurement Requisition Agent</h1>
  <p>From a purchase request to rule-based validation, a simulated human decision and an auditable budget reservation.</p>
</div>
<div class="process"><span class="step">01 · Extract</span><span class="step">02 · Validate via tools</span><span class="step">03 · Human review</span><span class="step">04 · Audit &amp; reserve</span></div>
""", unsafe_allow_html=True)
st.caption("Fictional data • Session-isolated SQLite • Offline regex extraction • No external API calls or purchases")


def money(paise):
    return f"₹{paise / 100:,.0f}" if paise % 100 == 0 else f"₹{paise / 100:,.2f}"


@st.cache_resource
def backend_slots():
    # Keep model-free demos within free-host compute limits during concurrent requests.
    return threading.BoundedSemaphore(2)


def reset():
    old = st.session_state.get("demo_dir")
    if old is not None:
        old.cleanup()
    st.session_state.demo_dir = tempfile.TemporaryDirectory(prefix="procurement-demo-")
    st.session_state.snapshot = None
    st.session_state.pop("selected_id", None)
    st.session_state.pop("demo_message", None)
    st.session_state.pop("demo_error", None)


def run(action="refresh", rid=None, payload=None):
    env = {**os.environ, "OFFLINE_MODE": "1", "GROQ_API_KEY": "",
           "PROCUREMENT_DB": str(Path(st.session_state.demo_dir.name) / "demo.db")}
    slots = backend_slots()
    if not slots.acquire(timeout=15):
        st.session_state.demo_error = "The demo is busy. Please try again shortly."
        return False
    try:
        result = subprocess.run(
            [sys.executable, "-m", "demo_backend"], cwd=ROOT, env=env,
            input=json.dumps({"action": action, "rid": rid, "payload": payload or {}}),
            text=True, encoding="utf-8", capture_output=True, timeout=115, check=False,
        )
        if result.returncode != 0:
            raise RuntimeError("Backend returned an error")
        snapshot = json.loads(result.stdout.strip().splitlines()[-1])
        st.session_state.snapshot = snapshot
        if snapshot["selected"] and snapshot["selected"] != st.session_state.get("selected_id"):
            st.session_state.selected_id = snapshot["selected"]
        st.session_state.demo_error = snapshot["error"]
        return not bool(snapshot["error"])
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
        st.session_state.demo_error = "The isolated workflow could not complete. Try refreshing or resetting the sandbox."
        return False
    finally:
        slots.release()


if "demo_dir" not in st.session_state:
    reset()

with st.sidebar:
    st.markdown("### Demo workspace")
    st.caption("Your requests, approvals and budget changes are separate from everyone else's. A refresh may clear session state. Do not enter actual purchasing or personal information.")
    st.button("Reset workspace", on_click=reset, use_container_width=True)
    st.markdown("---")
    st.markdown("#### Approval policy")
    st.markdown("**Manager** · below ₹25,000\n\n**Department head** · ₹25,000 – ₹100,000\n\n**Finance** · above ₹100,000 or restricted")
    st.markdown("---")
    st.link_button("View GitHub project", "https://github.com/Ayush-Pathakk/procurement-requisition-agent", use_container_width=True)

if st.session_state.snapshot is None:
    with st.spinner("Preparing your fictional workspace…"):
        run()
if st.session_state.snapshot is None:
    st.error(st.session_state.get("demo_error") or "Could not initialize the temporary workspace.")
    if st.button("Retry setup"):
        st.rerun()
    st.stop()

snapshot = st.session_state.snapshot
if st.session_state.get("demo_error"):
    st.error(st.session_state.demo_error)
if st.session_state.get("demo_message"):
    st.success(st.session_state.pop("demo_message"))

left, right = st.columns([1.04, 1], gap="large")
with left:
    st.subheader("01 / Submit a requisition")
    def select_sample():
        st.session_state.request_text = SAMPLES[st.session_state.sample]

    if "request_text" not in st.session_state:
        st.session_state.request_text = SAMPLES["Finance approval"]
    st.selectbox("Try a scenario", list(SAMPLES), key="sample", on_change=select_sample)
    with st.form("new_request"):
        request = st.text_area("Purchase request", key="request_text", height=138, max_chars=500)
        submitted = st.form_submit_button("Run requisition checks", type="primary", use_container_width=True)
    if submitted:
        with st.spinner("Checking suppliers, stock, budget and approval policy…"):
            if run("submit", payload={"text": request, "requester": "Demo visitor"}):
                st.session_state.demo_message = "Requisition evaluated. Review the decision on the right."
        st.rerun()
    st.markdown("**Department budgets**")
    st.caption("Balances update only when a simulated reviewer approves a valid request.")
    st.dataframe(
        [{"Department": k.title(), "Available (INR)": money(v)} for k, v in snapshot["budgets"].items()],
        hide_index=True, use_container_width=True,
    )
    with st.expander("How this demonstration works"):
        st.markdown("The actual FastAPI endpoints call a LangGraph workflow and seven read-only MCP tools. The production project optionally supports Groq-powered extraction; this public demo intentionally uses deterministic regex extraction. The human decision is simulated. Approving a request invokes the same SQLite budget reservation logic. No payment or supplier contact occurs.")

with right:
    st.subheader("02 / Review & decide")
    rows = snapshot["rows"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Requests", len(rows))
    c2.metric("Awaiting review", sum(r["status"] == "pending_approval" for r in rows))
    c3.metric("Approved", sum(r["status"] == "approved" for r in rows))

    if not rows:
        st.info("Run one of the scenarios to see a real workflow output, the required approver and the audit trail here.")
    else:
        by_id = {r["id"]: r for r in rows}
        ids = list(by_id)
        if st.session_state.get("selected_id") not in ids:
            st.session_state.selected_id = ids[0]
        selected = st.selectbox("Requisition", ids, key="selected_id", format_func=lambda r: f"{r} · {STATUS.get(by_id[r]['status'], by_id[r]['status'])}")
        row = by_id[selected]
        data = row["data"]
        status = row["status"]
        st.markdown(f'<div class="status" style="color:{COLORS.get(status, "#223B57")}">{STATUS.get(status, "Unknown")}</div>', unsafe_allow_html=True)
        st.caption(row["text"])

        if "total" in data:
            v1, v2 = st.columns(2)
            v1.metric("Estimated total", money(data["total"]))
            v2.metric("Budget at check", money(data["budget_available"]))
            st.markdown(f'**{data["quantity"]} × {data["product_name"]}** · {data["department"].title()}')
            st.write("Supplier:", data["supplier"]["name"])
            st.write("Required reviewer:", ROLES.get(data["approver"], data["approver"]))
            if data.get("duplicates"):
                st.warning("Possible duplicate requisition detected.")
            if data.get("restricted"):
                st.warning("Restricted category: finance review required.")
        for violation in data.get("violations", []):
            st.error(violation)

        if status == "needs_clarification":
            st.warning("Missing fields: " + ", ".join(data.get("missing", [])))
            with st.form("clarification_" + selected):
                more = st.text_input("Add missing details", max_chars=500, placeholder="e.g. 2 laptops")
                go = st.form_submit_button("Continue checks", type="primary", use_container_width=True)
            if go:
                with st.spinner("Resuming the workflow…"):
                    run("clarify", selected, {"text": more})
                st.rerun()

        if status == "pending_approval":
            with st.form("decision_" + selected):
                role = st.selectbox("Simulated reviewer", list(ROLES), index=list(ROLES).index(data["approver"]), format_func=ROLES.get)
                reason = st.text_input("Reason (required for rejection)", max_chars=500)
                ac, rc = st.columns(2)
                approve = ac.form_submit_button("Approve request", type="primary", use_container_width=True)
                reject = rc.form_submit_button("Reject request", use_container_width=True)
            if approve or reject:
                with st.spinner("Applying the simulated decision…"):
                    if run("approve" if approve else "reject", selected, {"role": role, "reason": reason}):
                        st.session_state.demo_message = "Decision recorded. Any budget reservation is fictional."
                st.rerun()
        elif status == "approved":
            st.success("Approved. The actual workflow reserved the fictional budget exactly once.")
        elif status == "rejected":
            st.info("Rejected. No budget was reserved.")

        with st.expander("03 / Workflow audit trail", expanded=True):
            trace = [a for a in snapshot["audit"] if a["requisition_id"] == selected]
            st.dataframe([{"Step": i + 1, "Event": a["event"], "Time (ms)": round(a["ms"], 2) if a["ms"] is not None else None} for i, a in enumerate(trace)],
                         hide_index=True, use_container_width=True)
            if trace:
                event = st.selectbox("Inspect audit event", list(range(len(trace))),
                                     format_func=lambda i: f"{i+1}. {trace[i]['event']}", key="trace_" + selected)
                st.json(json.loads(trace[event]["detail"]))
        with st.expander("Extracted fields & checks"):
            st.json(data)

st.markdown("---")
health = snapshot.get("health", {})
st.caption(f"Backend: {'SQLite ✓' if health.get('database') == 'ok' else 'SQLite unavailable'} · {'MCP ✓' if health.get('mcp') == 'ok' else 'MCP unavailable'} · Offline demo only")
