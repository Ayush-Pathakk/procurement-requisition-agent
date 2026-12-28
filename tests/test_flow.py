import os
from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.testclient import TestClient
from app import core
from app.main import app

@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("PROCUREMENT_DB", str(tmp_path / "t.db")); monkeypatch.setenv("OFFLINE_MODE", "1")

def new(c, text, **kw): return c.post("/requisitions", json={"text": text, "requester": "t"}, **kw).json()
def budget():
    with core.db() as c: return c.execute("SELECT available FROM budgets WHERE department='engineering'").fetchone()[0]

def test_mcp_and_health():
    with TestClient(app) as c:
        assert len(c.get("/tools").json()) == 7
        assert c.get("/health").json()["mcp"] == "ok"

def test_resume_after_restart_and_single_reservation():
    with TestClient(app) as c: r = new(c, "10 laptops for engineering")
    assert r["status"] == "pending_approval"
    with TestClient(app) as c:
        url = f"/requisitions/{r['id']}/approve"; before = budget()
        assert c.post(url, json={"role": "manager"}).status_code == 403
        assert c.post(url, json={"role": "finance"}).json()["status"] == "approved"
        assert c.post(url, json={"role": "finance"}).status_code == 409
        assert before - budget() == r["data"]["total"]

def test_clarify_reject_idempotency_duplicate():
    with TestClient(app) as c:
        r = new(c, "laptops for engineering"); assert r["status"] == "needs_clarification"
        assert c.post(f"/requisitions/{r['id']}/clarify", json={"text": "2 laptops"}).json()["status"] == "pending_approval"
        a = new(c, "2 chairs for hr", headers={"Idempotency-Key": "k"})
        assert new(c, "2 chairs for hr", headers={"Idempotency-Key": "k"})["id"] == a["id"]
        assert new(c, "2 chairs for hr")["data"]["duplicates"] == [a["id"]]
        url = f"/requisitions/{a['id']}/reject"
        assert c.post(url, json={"role": "manager"}).status_code == 422
        assert c.post(url, json={"role": "manager", "reason": "not needed"}).json()["status"] == "rejected"

def test_concurrent_budget_cannot_overspend():
    core.init_db()
    data = {"product_id": 2, "quantity": 1, "department": "engineering", "total": budget()}
    with core.db() as c: data["unit_price"] = c.execute("SELECT price FROM products WHERE id=2").fetchone()[0]
    with ThreadPoolExecutor(2) as ex: got = sorted(x[0] for x in ex.map(lambda i: core.decide(i, True, "finance", "", data), ["a", "b"]))
    assert got == ["approved", "blocked"] and budget() == 0

def test_thresholds():
    core.init_db()
    assert [core.approval_role(x, "it") for x in (2499999, 2500000, 10000000, 10000001)] == ["manager", "department_head", "department_head", "finance"]

def test_llm_failure(monkeypatch):
    async def boom(_): raise ValueError("malformed")
    monkeypatch.setattr("agent.graph.extract", boom)
    with TestClient(app) as c: assert new(c, "2 chairs for hr")["status"] == "failed"
