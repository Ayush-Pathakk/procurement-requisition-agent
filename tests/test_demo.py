"""Public demo exercises the actual offline API and per-session isolation."""
from pathlib import Path
from streamlit.testing.v1 import AppTest


def button(at, label):
    return next(item for item in at.button if item.label == label)


def no_errors(at):
    assert not at.exception, [e.message for e in at.exception]


def test_public_demo():
    at = AppTest.from_file(Path(__file__).resolve().parents[1] / "demo.py", default_timeout=120).run()
    no_errors(at)
    initial = at.session_state.snapshot["budgets"]["engineering"]
    workspace = at.session_state.demo_dir.name
    button(at, "Run requisition checks").click().run()
    no_errors(at)
    row = at.session_state.snapshot["rows"][0]
    assert row["status"] == "pending_approval"
    assert row["data"]["approver"] == "finance"
    assert at.session_state.snapshot["budgets"]["engineering"] == initial
    next(s for s in at.selectbox if s.label == "Simulated reviewer").set_value("manager")
    button(at, "Approve request").click().run()
    no_errors(at)
    assert at.session_state.snapshot["rows"][0]["status"] == "pending_approval"
    assert at.session_state.snapshot["error"] == "Requires role: finance"
    next(s for s in at.selectbox if s.label == "Simulated reviewer").set_value("finance")
    button(at, "Approve request").click().run()
    no_errors(at)
    assert at.session_state.snapshot["rows"][0]["status"] == "approved"
    assert at.session_state.snapshot["budgets"]["engineering"] == initial - row["data"]["total"]
    button(at, "Reset workspace").click().run()
    no_errors(at)
    assert at.session_state.demo_dir.name != workspace
    assert not at.session_state.snapshot["rows"]
    assert at.session_state.snapshot["budgets"]["engineering"] == initial
    next(s for s in at.selectbox if s.label == "Try a scenario").set_value("Blocked by policy").run()
    button(at, "Run requisition checks").click().run()
    no_errors(at)
    assert at.session_state.snapshot["rows"][0]["status"] == "blocked"
    assert at.session_state.snapshot["budgets"]["engineering"] == initial
    next(s for s in at.selectbox if s.label == "Try a scenario").set_value("Clarification needed").run()
    button(at, "Run requisition checks").click().run()
    no_errors(at)
    assert any(r["status"] == "needs_clarification" for r in at.session_state.snapshot["rows"])
    next(x for x in at.text_input if x.label == "Add missing details").set_value("2 laptops")
    button(at, "Continue checks").click().run()
    no_errors(at)
    selected = at.session_state.selected_id
    assert next(r for r in at.session_state.snapshot["rows"] if r["id"] == selected)["status"] == "pending_approval"
    next(x for x in at.text_input if x.label == "Reason (required for rejection)").set_value("Demo rejection")
    button(at, "Reject request").click().run()
    no_errors(at)
    assert next(r for r in at.session_state.snapshot["rows"] if r["id"] == selected)["status"] == "rejected"
    assert at.session_state.snapshot["budgets"]["engineering"] == initial
    at.session_state.demo_dir.cleanup()
