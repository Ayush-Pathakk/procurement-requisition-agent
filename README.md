# Procurement Requisition Agent

A simulated purchase-request workflow that extracts requisition details, checks supplier eligibility and budget through MCP, and routes requests for human approval. No purchase or payment is made.

## Run locally on Windows

From the project root with Python 3.11 (64-bit):

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip check
```

The app works offline using a regex-based extractor. To use Groq instead, copy `.env.example` to `.env` and set `GROQ_API_KEY`. Set `OFFLINE_MODE=1` to force offline mode.

Start the API and dashboard in separate terminals:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.address 127.0.0.1 --server.port 8501
```

Open the [dashboard](http://127.0.0.1:8501) or [API docs](http://127.0.0.1:8000/docs). Windows batch scripts are provided as optional shortcuts.

## Architecture

```mermaid
flowchart LR
 Streamlit --> FastAPI --> LangGraph
 LangGraph -->|stdio| MCP[MCP server] --> DB[(SQLite)]
 LangGraph --> Groq
```

1. Extract request fields; ask for missing details.
2. Check offers, supplier eligibility, stock, policies and budget with read-only MCP tools.
3. Block invalid requests or pause for the required human reviewer.
4. Recheck and reserve budget in a single transaction on approval.

LangGraph persists checkpoints in `procurement.checkpoints`. SQLite stores requisitions, approvals and audit logs.

## Example

Submit: **Purchase 10 laptops for the engineering department with a maximum budget of INR 600,000.**

The workflow selects an eligible supplier and routes the request to the finance reviewer. Approval reserves the budget. Reviewer roles are simulated.

## Tests and evaluation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe evaluation\evaluate.py
```

The test suite covers MCP calls, workflow persistence, clarification, idempotency, concurrent budget updates and error handling. The evaluation runs 26 offline scenarios and writes `evaluation/results.json`; it does not measure live LLM accuracy.

## Limitations

- Fictional suppliers, products, budgets and policies; one product type per request.
- Simulated reviewer roles, without authentication. Single backend process only.
- Offline evaluation tests workflow outcomes and routing, not live extraction accuracy or rate-limit handling.
- Live model availability is not checked at startup.

If the environment needs rebuilding, recreate `.venv` using the pinned requirements. Keep MCP below 2.0 (the server uses the 1.x API) and run commands from the project root.
