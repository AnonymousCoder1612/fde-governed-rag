import sqlite3
from fastapi.middleware.cors import CORSMiddleware
import csv
import json
import os
import time
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel
from google import genai
from google.genai import types

from app.rag import retrieve
from app.gate import evaluate_and_guard
from app.trace import init_db, log_trace

load_dotenv()
init_db()

app = FastAPI(title="FDE Governed RAG Audit Harness")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODEL = "gemini-3.5-flash-lite"


class AskRequest(BaseModel):
    query: str
    ticket_id: str | None = None


def load_ticket(ticket_id: str | None) -> dict:
    if not ticket_id:
        return {}
    path = Path("data/tickets.csv")
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["ticket_id"] == ticket_id:
                row["amount_inr"] = int(row["amount_inr"])
                row["days_since_purchase"] = int(row["days_since_purchase"])
                return row
    return {}


def run_pipeline(query: str, ticket_id: str | None = None) -> dict:
    t0 = time.perf_counter()
    ticket = load_ticket(ticket_id)
    chunks = retrieve(f"{query} {ticket.get('plan', '')} refund policy", top_k=6)

    context_block = "\n".join([f"[{c['id']}] {c['text']}" for c in chunks])
    ticket_block = json.dumps(ticket) if ticket else "None"

    system_prompt = (
        "You are an enterprise refund operations agent. "
        "Always prioritize newer policy documents over older ones. "
        "You MUST cite sources inline using the exact format, e.g.. "
        "Respond strictly as valid JSON with two keys:\n"
        '1. "answer": string (concise response with inline citations)\n'
        '2. "proposed_action": object with keys "tool" ("issue_refund" or "escalate" or "none"), '
        '"amount_inr" (int), "plan" (string), "days_since_purchase" (int).'
    )
    
    

    user_prompt = f"Query: {query}\nTicket: {ticket_block}\n\nPolicy Context:\n{context_block}"

    raw_response = ""
    proposed_action = {"tool": "none", "amount_inr": 0, "plan": "", "days_since_purchase": 0}

    try:
        resp = client.models.generate_content(
            model=MODEL,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                temperature=0.0,
            ),
        )
        parsed = json.loads(resp.text)
        raw_response = parsed.get("answer", "")
        proposed_action = parsed.get("proposed_action", proposed_action)
    except Exception as e:
        raw_response = f"LLM execution error: {e}"

    status, final_response, reasons = evaluate_and_guard(raw_response, proposed_action, chunks)
    latency_ms = (time.perf_counter() - t0) * 1000

    log_trace(
        query=query,
        ticket_id=ticket_id or "",
        retrieved_chunks=[c["id"] for c in chunks],
        proposed_action=proposed_action,
        raw_response=raw_response,
        final_response=final_response,
        gate_status=status,
        gate_reasons=reasons,
        latency_ms=latency_ms,
    )

    return {
        "gate_status": status,
        "gate_reasons": reasons,
        "proposed_action": proposed_action,
        "final_response": final_response,
        "retrieved_chunks": [c["id"] for c in chunks],
        "latency_ms": round(latency_ms, 2),
    }


@app.post("/ask")
def ask(req: AskRequest):
    return run_pipeline(req.query, req.ticket_id)


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL}
@app.get("/traces")
def get_traces(limit: int = 30):
    conn = sqlite3.connect("traces.db")
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM traces ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    result = []
    for r in rows:
        item = dict(r)
        item["retrieved_chunks"] = json.loads(item["retrieved_chunks"])
        item["proposed_action"] = json.loads(item["proposed_action"])
        item["gate_reasons"] = json.loads(item["gate_reasons"])
        result.append(item)
    return result
@app.get("/traces")
def get_traces(limit: int = 30):
    conn = sqlite3.connect("traces.db")
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM traces ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    result = []
    for r in rows:
        item = dict(r)
        item["retrieved_chunks"] = json.loads(item["retrieved_chunks"])
        item["proposed_action"] = json.loads(item["proposed_action"])
        item["gate_reasons"] = json.loads(item["gate_reasons"])
        result.append(item)
    return result
