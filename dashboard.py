import json
from pathlib import Path
import httpx, streamlit as st
API = "http://127.0.0.1:8000"
st.set_page_config(page_title="Procurement requisitions", layout="wide")

def api(method, path, **kw):
    try:
        r = httpx.request(method, API + path, timeout=100, **kw)
    except httpx.HTTPError:
        st.error("Cannot reach the backend. Start the FastAPI server first."); st.stop()
    if r.is_error: st.error(r.json().get("detail", r.text)); st.stop()
    return r.json()

st.title("Procurement requisitions")
st.info("Mode: " + api("GET", "/health")["llm_mode"] + ". Reviewer roles are simulated.")
with st.form("new"):
    who = st.text_input("Your name")
    text = st.text_area("What do you need?", "Purchase 10 laptops for the engineering department with a maximum budget of ₹600,000.")
    if st.form_submit_button("Submit request"):
        st.success("Created " + api("POST", "/requisitions", json={"text": text, "requester": who or "demo user"})["id"])
rows = api("GET", "/requisitions")
if rows:
    st.dataframe([{"id": r["id"], "status": r["status"], "request": r["text"]} for r in rows], hide_index=True)
    r = st.selectbox("Open requisition (pending first)", sorted(rows, key=lambda r: r["status"] != "pending_approval"), format_func=lambda r: f"{r['id']} ({r['status']})")
    d = r["data"]
    if "total" in d:
        st.write(f"**{d['quantity']} × {d['product_name']}**, total ₹{d['total']/100:,.2f}. Budget at check: ₹{d['budget_available']/100:,.2f}. Approver: {d['approver']}.")
        st.write("Supplier:", d["supplier"]["name"])
        for v in d["violations"]: st.error(v)
        if d["duplicates"]: st.warning("Possible duplicate of " + ", ".join(d["duplicates"]))
        if d["restricted"]: st.warning("Restricted category: finance review required")
    with st.expander("Full details"): st.json(d)
    if r["status"] == "needs_clarification":
        more = st.text_input("Missing: " + ", ".join(d["missing"]))
        if st.button("Send details") and more: api("POST", f"/requisitions/{r['id']}/clarify", json={"text": more}); st.rerun()
    if r["status"] == "pending_approval":
        role = st.selectbox("Acting as", ["manager", "department_head", "finance"])
        reason = st.text_input("Reason (required to reject)")
        for label, path in (("Approve", "approve"), ("Reject", "reject")):
            if st.button(label): api("POST", f"/requisitions/{r['id']}/{path}", json={"role": role, "reason": reason}); st.rerun()
    with st.expander("Audit trail"): st.dataframe(api("GET", f"/requisitions/{r['id']}/audit"), hide_index=True)
rep = Path(__file__).parent / "evaluation" / "results.json"
if rep.exists():
    with st.expander("Evaluation results (offline mock)"): st.json(json.loads(rep.read_text()))
