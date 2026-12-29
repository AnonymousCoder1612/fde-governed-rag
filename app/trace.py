import sqlite3
import json
import time
from pathlib import Path

DB_PATH = Path("traces.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS traces (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp REAL,
            query TEXT,
            ticket_id TEXT,
            retrieved_chunks TEXT,
            proposed_action TEXT,
            raw_response TEXT,
            final_response TEXT,
            gate_status TEXT,
            gate_reasons TEXT,
            latency_ms REAL
        )
    """)
    conn.commit()
    conn.close()

def log_trace(
    query: str,
    ticket_id: str,
    retrieved_chunks: list,
    proposed_action: dict,
    raw_response: str,
    final_response: str,
    gate_status: str,
    gate_reasons: list,
    latency_ms: float,
):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """INSERT INTO traces 
        (timestamp, query, ticket_id, retrieved_chunks, proposed_action, raw_response, final_response, gate_status, gate_reasons, latency_ms)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            time.time(),
            query,
            ticket_id,
            json.dumps(retrieved_chunks),
            json.dumps(proposed_action),
            raw_response,
            final_response,
            gate_status,
            json.dumps(gate_reasons),
            round(latency_ms, 2),
        ),
    )
    conn.commit()
    conn.close()
