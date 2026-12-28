"""Evaluate the offline extractor and workflow, not the live LLM."""
import json, os, sys, tempfile, time
from pathlib import Path
here = Path(__file__).parent; sys.path.insert(0, str(here.parent))
os.environ.update(OFFLINE_MODE="1", PROCUREMENT_DB=str(Path(tempfile.mkdtemp()) / "eval.db"))
from fastapi.testclient import TestClient
from app.main import app
from app import core

cases = json.loads((here / "scenarios.json").read_text())
ok = routed = routable = calls = auto = 0; times = []; failures = []
with TestClient(app) as c:
    for text, status, role in cases:
        t = time.perf_counter(); r = c.post("/requisitions", json={"text": text, "requester": "eval"}).json(); times.append(time.perf_counter() - t)
        got = (r["status"], r["data"].get("approver") if status == "pending_approval" else None)
        ok += got == (status, role)
        if got != (status, role): failures.append([text, got])
        if role: routable += 1; routed += got[1] == role
        calls += sum(e["event"].startswith("tool:") for e in c.get(f"/requisitions/{r['id']}/audit").json())
        auto += r["status"] == "approved"
res = {"mode": "offline mock", "scenarios": len(cases), "task_success": ok, "approval_routing": f"{routed}/{routable}",
       "approved_without_human": auto, "avg_tool_calls": round(calls / len(cases), 1), "avg_latency_s": round(sum(times) / len(times), 3), "failures": failures}
(here / "results.json").write_text(json.dumps(res, indent=2)); print(json.dumps(res, indent=2))
sys.exit(bool(failures))
