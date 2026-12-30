"""One offline API interaction against a session-specific demo database."""
import json
import os
import sys
from pathlib import Path

from fastapi.testclient import TestClient


def main():
    # The public demo must never run against the project's local database/key.
    if os.getenv("OFFLINE_MODE") != "1" or not os.getenv("PROCUREMENT_DB"):
        raise RuntimeError("An isolated offline database is required")
    path = Path(os.environ["PROCUREMENT_DB"]).resolve()
    if path.name != "demo.db" or not path.parent.name.startswith("procurement-demo-"):
        raise RuntimeError("Expected a temporary demo database")

    from app.main import app
    from app import core

    packet = json.load(sys.stdin)
    action = packet.get("action", "refresh")
    rid = packet.get("rid")
    payload = packet.get("payload", {})
    with TestClient(app) as client:
        response = None
        if action == "submit":
            # Limit storage and compute per session; resetting clears this sandbox only.
            with core.db() as db:
                count = db.execute("SELECT count(*) FROM requisitions").fetchone()[0]
            if count >= 20:
                error = "This sandbox has reached 20 requests. Reset it to start again."
            else:
                response = client.post("/requisitions", json=payload)
                error = None
        elif action in {"clarify", "approve", "reject"} and rid:
            response = client.post(f"/requisitions/{rid}/{action}", json=payload)
            error = None
        elif action == "refresh":
            error = None
        else:
            raise ValueError("Unknown demo action")

        selected = None
        if response is not None:
            if response.is_success:
                selected = response.json()["id"]
            else:
                detail = response.json().get("detail", "Request could not be completed.")
                error = detail if isinstance(detail, str) else "Please check the supplied fields."

        rows = client.get("/requisitions").json()
        health = client.get("/health").json()
        with core.db() as db:
            budgets = {row["department"]: row["available"] for row in db.execute("SELECT department,available FROM budgets")}
            audit = [dict(row) for row in db.execute("SELECT * FROM audit_logs ORDER BY n")]
        print(json.dumps({"rows": rows, "budgets": budgets, "audit": audit, "health": health,
                          "selected": selected, "error": error}))


if __name__ == "__main__":
    main()
