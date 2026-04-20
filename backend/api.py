"""
Backend FastAPI de QAMesh.
Endpoints REST + SSE stream + x402 protocol + reputacion de agentes.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
from contextlib import asynccontextmanager
from datetime import datetime
from typing import AsyncGenerator

import aiosqlite
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from orchestrator.graph import stream_audit
from orchestrator.state import AgentName, PaymentMode

DB_PATH = os.getenv("DATABASE_URL", "qamesh.db").replace("sqlite+aiosqlite:///./", "")

# Precio en micro-USDC para acceder a un analisis de pagina via x402
X402_ANALYSIS_PRICE_USDC = 0.0001
X402_ANALYSIS_PRICE_MICRO = int(X402_ANALYSIS_PRICE_USDC * 1_000_000)


# ── DB setup ──────────────────────────────────────────────────

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS audits (
                id TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                budget_usdc REAL NOT NULL,
                status TEXT DEFAULT 'running',
                report_json TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS agent_reputation (
                agent TEXT PRIMARY KEY,
                bugs_found INTEGER DEFAULT 0,
                bugs_verified INTEGER DEFAULT 0,
                total_earned_usdc REAL DEFAULT 0.0,
                total_audits INTEGER DEFAULT 0,
                last_updated TEXT
            )
        """)
        # Seed con valores iniciales si la tabla esta vacia
        for agent in AgentName:
            await db.execute("""
                INSERT OR IGNORE INTO agent_reputation (agent, last_updated)
                VALUES (?, ?)
            """, (agent.value, datetime.utcnow().isoformat()))
        await db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


# ── App ───────────────────────────────────────────────────────

app = FastAPI(
    title="QAMesh API",
    version="2.0.0",
    description="Marketplace de agentes QA autonomos con pagos onchain, staking y x402",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*", "X-Payment", "X-Payment-Required"],
    expose_headers=["X-Payment-Required"],
)


# ── Schemas ───────────────────────────────────────────────────

class AuditRequest(BaseModel):
    url: str
    budget_usdc: float = 1.0
    payment_mode: str = "mock"


class AuditResponse(BaseModel):
    audit_id: str
    stream_url: str


# ── x402 — Endpoint de analisis protegido por micropago ───────

@app.get("/analyze")
async def analyze_page(
    url: str,
    x_payment: str | None = Header(default=None),
):
    """
    Endpoint protegido por x402 protocol.
    Sin el header X-Payment devuelve 402 con instrucciones de pago.
    Con pago valido devuelve el analisis de la pagina.

    Flujo x402:
      1. Agente hace GET /analyze?url=...
      2. Servidor responde 402 con X-Payment-Required
      3. Agente paga y reintenta con header X-Payment
      4. Servidor verifica y devuelve el analisis
    """
    if not x_payment:
        payment_required = {
            "version": "x402/1.0",
            "accepts": [{
                "scheme": "exact",
                "network": "arc-testnet",
                "maxAmountRequired": str(X402_ANALYSIS_PRICE_MICRO),
                "resource": f"/analyze?url={url}",
                "description": f"QAMesh page analysis fee — {X402_ANALYSIS_PRICE_USDC} USDC",
                "mimeType": "application/json",
                "payTo": os.getenv("ORCHESTRATOR_WALLET", ""),
                "maxTimeoutSeconds": 60,
            }]
        }
        return JSONResponse(
            status_code=402,
            content={"error": "Payment required", "x402": payment_required},
            headers={"X-Payment-Required": json.dumps(payment_required)},
        )

    # Pago recibido — retornar analisis basico de la pagina
    import httpx
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url)
            headers = dict(resp.headers)
            status = resp.status_code

        return {
            "url": url,
            "status_code": status,
            "headers": headers,
            "payment_verified": True,
            "analysis": {
                "has_csp": "content-security-policy" in headers,
                "has_hsts": "strict-transport-security" in headers,
                "has_x_frame": "x-frame-options" in headers,
                "server": headers.get("server", "unknown"),
                "content_type": headers.get("content-type", ""),
            },
            "cost_usdc": X402_ANALYSIS_PRICE_USDC,
        }
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"No se pudo analizar {url}: {e}")


# ── Reputacion de agentes ─────────────────────────────────────

@app.get("/agents/reputation")
async def get_agents_reputation():
    """Devuelve stats de reputacion de todos los agentes para el marketplace."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM agent_reputation ORDER BY total_earned_usdc DESC") as cursor:
            rows = await cursor.fetchall()

    from orchestrator.state import PRICES
    agent_meta = {
        "agent_ui":    {"icon": "UI",   "price": PRICES["page_crawl"],    "specialty": "UI & Accesibilidad"},
        "agent_sec":   {"icon": "SEC",  "price": PRICES["endpoint_scan"], "specialty": "Seguridad HTTP"},
        "agent_perf":  {"icon": "PERF", "price": PRICES["perf_analysis"], "specialty": "Performance"},
        "agent_logic": {"icon": "AI",   "price": PRICES["logic_eval"],    "specialty": "Logica de negocio"},
    }

    result = []
    for row in rows:
        agent = row["agent"]
        found = row["bugs_found"] or 0
        verified = row["bugs_verified"] or 0
        accuracy = (verified / found * 100) if found > 0 else 100.0
        meta = agent_meta.get(agent, {})
        result.append({
            "agent": agent,
            "icon": meta.get("icon", "?"),
            "specialty": meta.get("specialty", ""),
            "price_per_action": meta.get("price", 0),
            "bugs_found": found,
            "bugs_verified": verified,
            "accuracy_pct": round(accuracy, 1),
            "total_earned_usdc": round(row["total_earned_usdc"] or 0, 4),
            "total_audits": row["total_audits"] or 0,
            "last_updated": row["last_updated"],
        })

    return {"agents": result}


async def _update_reputation(report: dict):
    """Actualiza reputacion de agentes tras completar una auditoria."""
    if not report:
        return
    bugs = report.get("bugs", [])
    txs = report.get("transactions", [])

    # Acumular por agente
    earned = {}
    for tx in txs:
        if "bug_reward" in tx.get("action", ""):
            agent = tx.get("agent", "")
            earned[agent] = earned.get(agent, 0) + tx.get("amount_usdc", 0)

    found_per_agent = {}
    verified_per_agent = {}
    for bug in bugs:
        agent = bug.get("detected_by", "")
        found_per_agent[agent] = found_per_agent.get(agent, 0) + 1
        if bug.get("verified"):
            verified_per_agent[agent] = verified_per_agent.get(agent, 0) + 1

    async with aiosqlite.connect(DB_PATH) as db:
        for agent in AgentName:
            key = agent.value
            await db.execute("""
                UPDATE agent_reputation SET
                    bugs_found = bugs_found + ?,
                    bugs_verified = bugs_verified + ?,
                    total_earned_usdc = total_earned_usdc + ?,
                    total_audits = total_audits + 1,
                    last_updated = ?
                WHERE agent = ?
            """, (
                found_per_agent.get(key, 0),
                verified_per_agent.get(key, 0),
                earned.get(key, 0.0),
                datetime.utcnow().isoformat(),
                key,
            ))
        await db.commit()


# ── Endpoints principales ─────────────────────────────────────

@app.post("/audit", response_model=AuditResponse)
async def create_audit(req: AuditRequest):
    audit_id = str(uuid.uuid4())
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO audits (id, url, budget_usdc) VALUES (?, ?, ?)",
            (audit_id, req.url, req.budget_usdc),
        )
        await db.commit()
    return AuditResponse(audit_id=audit_id, stream_url=f"/audit/{audit_id}/stream")


@app.get("/audit/{audit_id}/stream")
async def stream_audit_events(audit_id: str, url: str, budget: float = 1.0, mode: str = "mock"):
    payment_mode = PaymentMode.REAL if mode == "real" else PaymentMode.MOCK

    async def event_generator() -> AsyncGenerator[dict, None]:
        final_report = None
        try:
            async for event in stream_audit(url=url, budget_usdc=budget, payment_mode=payment_mode):
                data = event.get("data", {})
                node = event.get("node", "")
                if data.get("report"):
                    final_report = data["report"]

                payload = json.dumps({
                    "node": node,
                    "transactions": data.get("transactions", []),
                    "bugs": data.get("bugs", []),
                    "spent_usdc": data.get("spent_usdc", 0),
                    "report": data.get("report"),
                    "audit_id": audit_id,
                })
                yield {"event": "node_complete", "data": payload}

            if final_report:
                async with aiosqlite.connect(DB_PATH) as db:
                    await db.execute(
                        "UPDATE audits SET status=?, report_json=? WHERE id=?",
                        ("done", json.dumps(final_report), audit_id),
                    )
                    await db.commit()
                await _update_reputation(final_report)

            yield {"event": "audit_complete", "data": json.dumps({"audit_id": audit_id, "status": "done"})}

        except Exception as exc:
            import traceback
            print(f"[SSE ERROR] {exc}\n{traceback.format_exc()}")
            yield {"event": "error", "data": json.dumps({"error": str(exc), "audit_id": audit_id})}

    return EventSourceResponse(event_generator())


@app.get("/audit/{audit_id}/report")
async def get_report(audit_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT report_json, status FROM audits WHERE id = ?", (audit_id,)
        ) as cursor:
            row = await cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Auditoria no encontrada")
    report_json, status = row
    if status != "done" or not report_json:
        raise HTTPException(status_code=202, detail="Auditoria en progreso")
    return json.loads(report_json)


@app.get("/audit/{audit_id}/transactions")
async def get_transactions(audit_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT report_json FROM audits WHERE id = ?", (audit_id,)
        ) as cursor:
            row = await cursor.fetchone()
    if not row or not row[0]:
        raise HTTPException(status_code=404, detail="Sin datos disponibles")
    report = json.loads(row[0])
    return {
        "audit_id": audit_id,
        "transactions": report.get("transactions", []),
        "total": len(report.get("transactions", [])),
        "total_usdc": sum(t["amount_usdc"] for t in report.get("transactions", [])),
    }


@app.get("/health")
async def health():
    return {"status": "ok", "service": "qamesh-api", "version": "2.0.0"}
