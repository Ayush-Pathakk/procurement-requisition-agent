# Procurement Requisition Agent

**[Try the live interactive demo](https://ayush-procurement-agent.streamlit.app/)** — no login or API key required. All purchasing and approvals run in an isolated offline sandbox.

A simulated system for turning purchase requests into checked requisitions. It checks suppliers, stock and department budgets, then asks a human reviewer to approve or reject the request. All data is fictional.

## Getting started

Use Python 3.11 and run these commands from the project folder:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Start the backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, start the dashboard:

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py
```

Open [http://localhost:8501](http://localhost:8501) to try the app. Run it without a key for an offline regex-based demo, or copy `.env.example` to `.env` and add your Groq API key for LLM extraction.

## Example

Enter "Purchase 10 laptops for the engineering department with a maximum budget of INR 600,000."

The agent checks supplier eligibility, stock and budget, then routes the request for finance approval. Reviewer roles are simulated and no purchase or payment is made.

## How it works

- Streamlit for the dashboard and FastAPI for the backend.
- LangGraph for clarification, verification and human approval.
- MCP tools for read-only supplier, product, budget and policy checks.
- SQLite for requisitions, checkpoints and audit records.

## Testing

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe evaluation\evaluate.py
```

The evaluation covers 26 fictional scenarios in offline mode, not live LLM accuracy. The app is a single-process demo with simulated approvals, not a production purchasing system.

## Public demo (no key or backend server required)

Run `python -m streamlit run demo.py` from the project root after installing the requirements. This entrypoint is compatible with Streamlit Community Cloud (Python 3.11) and starts the original FastAPI/LangGraph/MCP workflow in offline mode for each action, with separate temporary SQLite data per browser session. Requests and approvals are fictional; reset clears only the current session. No external LLM requests, purchase or payment occurs.