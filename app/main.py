import asyncio, json, uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.types import Command
from app import core
from agent.graph import build_graph, live
from procurement_mcp.client import mcp_session

@asynccontextmanager
async def lifespan(app):
    core.init_db()
    async with mcp_session() as s, AsyncSqliteSaver.from_conn_string(str(core.db_path().with_suffix(".checkpoints"))) as cp:
        app.state.mcp, app.state.graph, app.state.lock = s, build_graph(s, cp), asyncio.Lock()
        yield

app = FastAPI(title="Procurement Requisition Agent", lifespan=lifespan)

class New(BaseModel):
    text: str = Field(min_length=3, max_length=2000)
    requester: str = Field(min_length=1, max_length=80)
class Clarify(BaseModel):
    text: str = Field(min_length=1, max_length=500)
class Decision(BaseModel):
    role: str  # Simulated role; no authentication.
    reason: str = Field("", max_length=500)

def get(rid):
    with core.db() as c: r = c.execute("SELECT * FROM requisitions WHERE id=?", (rid,)).fetchone()
    if not r: raise HTTPException(404, "Requisition not found")
    return {**dict(r), "data": json.loads(r["data"])}

async def run(rid, inp):
    try:
        out = await asyncio.wait_for(app.state.graph.ainvoke(inp, {"configurable": {"thread_id": rid}}), 90)
        status, data = out["status"], out.get("data", {})
    except Exception as e:
        core.audit(rid, "workflow_error", type(e).__name__)
        with core.db(True) as c: c.execute("UPDATE requisitions SET status='failed' WHERE id=? AND status='processing'", (rid,))
        raise HTTPException(503, "Workflow step failed; see audit trail")
    with core.db(True) as c: c.execute("UPDATE requisitions SET status=?,data=? WHERE id=?", (status, json.dumps({**get_data(c, rid), **data}), rid))
    core.audit(rid, "state", status)
    return get(rid)

def get_data(c, rid): return json.loads(c.execute("SELECT data FROM requisitions WHERE id=?", (rid,)).fetchone()[0])

@app.get("/health")
async def health():
    out = {"llm_mode": "live" if live() else "offline demo (mock)"}
    try:
        with core.db() as c: c.execute("SELECT 1")
        out["database"] = "ok"
    except Exception: out["database"] = "unavailable"
    try: await asyncio.wait_for(app.state.mcp.send_ping(), 5); out["mcp"] = "ok"
    except Exception: out["mcp"] = "unavailable"
    return out

@app.get("/tools")
async def tools(): return [{"name": t.name, "description": t.description} for t in (await app.state.mcp.list_tools()).tools]

@app.post("/requisitions", status_code=201)
async def create(body: New, idempotency_key: str | None = Header(None)):
    async with app.state.lock:
        if idempotency_key:
            with core.db() as c: r = c.execute("SELECT id FROM requisitions WHERE idem=?", (idempotency_key,)).fetchone()
            if r: return get(r[0])
        rid = uuid.uuid4().hex[:12]
        with core.db(True) as c: c.execute("INSERT INTO requisitions(id,idem,text,status,data) VALUES(?,?,?,'processing',?)", (rid, idempotency_key, body.text, json.dumps({"requester": body.requester})))
        return await run(rid, {"rid": rid, "text": body.text})

@app.get("/requisitions")
def list_all():
    with core.db() as c: return [{**dict(r), "data": json.loads(r["data"])} for r in c.execute("SELECT * FROM requisitions ORDER BY created DESC")]

@app.get("/requisitions/{rid}")
def one(rid: str): return get(rid)

@app.post("/requisitions/{rid}/clarify")
async def clarify(rid: str, body: Clarify):
    async with app.state.lock:
        if get(rid)["status"] != "needs_clarification": raise HTTPException(409, "Not awaiting clarification")
        return await run(rid, Command(resume=body.text))

async def resolve(rid, body, approve):
    async with app.state.lock:
        r = get(rid)
        if r["status"] != "pending_approval": raise HTTPException(409, f"Cannot decide a {r['status']} requisition")
        if body.role != r["data"]["approver"]: raise HTTPException(403, f"Requires role: {r['data']['approver']}")
        if not approve and not body.reason.strip(): raise HTTPException(422, "Rejection reason required")
        return await run(rid, Command(resume={"approve": approve, "role": body.role, "reason": body.reason}))

@app.post("/requisitions/{rid}/approve")
async def approve(rid: str, body: Decision): return await resolve(rid, body, True)
@app.post("/requisitions/{rid}/reject")
async def reject(rid: str, body: Decision): return await resolve(rid, body, False)

@app.get("/requisitions/{rid}/audit")
def trail(rid: str):
    get(rid)
    with core.db() as c: return [dict(r) for r in c.execute("SELECT * FROM audit_logs WHERE requisition_id=? ORDER BY n", (rid,))]
