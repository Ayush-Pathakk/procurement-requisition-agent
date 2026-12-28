"""Synthetic procurement data and policy. Currency is stored in integer paise."""
import json, os, re, sqlite3
from contextlib import contextmanager
from pathlib import Path
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DEPTS = ["engineering", "marketing", "finance", "hr", "operations"]
# name, category, base price in rupees
ITEMS = [("laptop","it",52000),("monitor","it",12000),("keyboard","it",1500),("mouse","it",700),("chair","furniture",8000),
         ("desk","furniture",11000),("printer","office",18000),("projector","office",40000),("license","software",6000),("drone","restricted",60000)]

def db_path(): return Path(os.getenv("PROCUREMENT_DB") or ROOT / "procurement.db")

@contextmanager
def db(write=False):
    c = sqlite3.connect(db_path(), timeout=15, isolation_level=None)
    c.row_factory = sqlite3.Row
    try:
        c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield c
        c.execute("COMMIT")
    except BaseException:
        c.execute("ROLLBACK"); raise
    finally: c.close()

def init_db():
    """Safe to rerun: never overwrites budgets, requisitions or approvals."""
    c = sqlite3.connect(db_path())
    c.executescript("""PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS suppliers(id INTEGER PRIMARY KEY,name TEXT,eligible INT,reason TEXT);
    CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,name TEXT,kind TEXT,category TEXT,supplier_id INT,price INT,stock INT);
    CREATE TABLE IF NOT EXISTS budgets(department TEXT PRIMARY KEY,available INT CHECK(available>=0));
    CREATE TABLE IF NOT EXISTS policies(key TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE IF NOT EXISTS requisitions(id TEXT PRIMARY KEY,idem TEXT UNIQUE,text TEXT,status TEXT,data TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS approvals(requisition_id TEXT PRIMARY KEY,decision TEXT,role TEXT,reason TEXT,ts TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS audit_logs(n INTEGER PRIMARY KEY,requisition_id TEXT,event TEXT,detail TEXT,ms REAL,ts TEXT DEFAULT CURRENT_TIMESTAMP);""")
    for i in range(1, 21):
        bad = i % 7 == 1
        c.execute("INSERT OR IGNORE INTO suppliers VALUES(?,?,?,?)", (i, f"Fictional Supplier {i:02}", not bad, "compliance documents expired" if bad else ""))
    pid = 0
    for k, (kind, cat, base) in enumerate(ITEMS):
        for j in range(5):
            pid += 1
            sup = 1 if (k, j) == (0, 0) else (k * 3 + j) % 20 + 1
            c.execute("INSERT OR IGNORE INTO products VALUES(?,?,?,?,?,?,?)", (pid, f"{kind.title()} model {j+1}", kind, cat, sup, base*(100+j*4)*1, 100))
    for d, r in zip(DEPTS, [2000000, 800000, 500000, 300000, 1000000]):
        c.execute("INSERT OR IGNORE INTO budgets VALUES(?,?)", (d, r*100))
    for key, v in {"manager_below": 2500000, "head_upto": 10000000, "restricted": "restricted"}.items():
        c.execute("INSERT OR IGNORE INTO policies VALUES(?,?)", (key, str(v)))
    c.commit(); c.close()

def policy():
    with db() as c: return {r["key"]: r["value"] for r in c.execute("SELECT * FROM policies")}

def approval_role(total, category):
    p = policy()
    if category == p["restricted"] or total > int(p["head_upto"]): return "finance"
    return "manager" if total < int(p["manager_below"]) else "department_head"

def audit(rid, event, detail="", ms=None):
    with db(True) as c: c.execute("INSERT INTO audit_logs(requisition_id,event,detail,ms) VALUES(?,?,?,?)", (rid, event, json.dumps(detail, default=str), ms))

def decide(rid, approve, role, reason, data):
    """One transaction: recheck eligibility, stock, price and budget, then reserve exactly once."""
    with db(True) as c:
        old = c.execute("SELECT decision FROM approvals WHERE requisition_id=?", (rid,)).fetchone()
        if old: return old[0], []
        problems = []
        if approve:
            p = c.execute("SELECT p.*,s.eligible FROM products p JOIN suppliers s ON s.id=p.supplier_id WHERE p.id=?", (data["product_id"],)).fetchone()
            if not p["eligible"]: problems.append("supplier no longer eligible")
            if p["stock"] < data["quantity"]: problems.append("insufficient stock")
            if p["price"] != data["unit_price"]: problems.append("price changed")
            if not problems and not c.execute("UPDATE budgets SET available=available-? WHERE department=? AND available>=?", (data["total"], data["department"], data["total"])).rowcount:
                problems.append("insufficient budget")
        status = "rejected" if not approve else ("blocked" if problems else "approved")
        c.execute("INSERT INTO approvals(requisition_id,decision,role,reason) VALUES(?,?,?,?)", (rid, status, role, reason))
    return status, problems

if __name__ == "__main__":
    init_db(); print("Database ready:", db_path())
