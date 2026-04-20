"""
Grafo principal de QAMesh usando LangGraph.

Flujo:
  START
    → initialize_audit
    → fund_agents
    → fan_out (paralelo: agent_ui, agent_sec, agent_perf, agent_logic)
    → aggregate_bugs
    → verify_bugs
    → pay_rewards
    → generate_report
    → END
"""
from __future__ import annotations

import asyncio
import os

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from orchestrator.state import AuditState, PaymentMode, initial_state
from orchestrator.nodes.initialize import initialize_audit
from orchestrator.nodes.fund_agents import fund_agents
from orchestrator.nodes.agent_ui import agent_ui_node
from orchestrator.nodes.agent_sec import agent_sec_node
from orchestrator.nodes.agent_perf import agent_perf_node
from orchestrator.nodes.agent_logic import agent_logic_node
from orchestrator.nodes.aggregate import aggregate_bugs
from orchestrator.nodes.verify import verify_bugs
from orchestrator.nodes.pay_rewards import pay_rewards
from orchestrator.nodes.report import generate_report


def build_graph() -> CompiledStateGraph:
    """Construye y compila el grafo LangGraph de QAMesh."""

    builder = StateGraph(AuditState)

    # ── Nodos ────────────────────────────────────────────────
    builder.add_node("initialize_audit", initialize_audit)
    builder.add_node("fund_agents", fund_agents)
    builder.add_node("agent_ui", agent_ui_node)
    builder.add_node("agent_sec", agent_sec_node)
    builder.add_node("agent_perf", agent_perf_node)
    builder.add_node("agent_logic", agent_logic_node)
    builder.add_node("aggregate_bugs", aggregate_bugs)
    builder.add_node("verify_bugs", verify_bugs)
    builder.add_node("pay_rewards", pay_rewards)
    builder.add_node("generate_report", generate_report)

    # ── Edges ────────────────────────────────────────────────
    builder.add_edge(START, "initialize_audit")
    builder.add_edge("initialize_audit", "fund_agents")

    # Fan-out: fund_agents lanza los 4 agentes en paralelo
    builder.add_edge("fund_agents", "agent_ui")
    builder.add_edge("fund_agents", "agent_sec")
    builder.add_edge("fund_agents", "agent_perf")
    builder.add_edge("fund_agents", "agent_logic")

    # Fan-in: todos los agentes convergen en aggregate
    builder.add_edge("agent_ui", "aggregate_bugs")
    builder.add_edge("agent_sec", "aggregate_bugs")
    builder.add_edge("agent_perf", "aggregate_bugs")
    builder.add_edge("agent_logic", "aggregate_bugs")

    builder.add_edge("aggregate_bugs", "verify_bugs")
    builder.add_edge("verify_bugs", "pay_rewards")
    builder.add_edge("pay_rewards", "generate_report")
    builder.add_edge("generate_report", END)

    return builder.compile()


# ── Instancia global del grafo ────────────────────────────────
graph = build_graph()


# ── Punto de entrada para correr una auditoria ───────────────

async def run_audit(
    url: str,
    budget_usdc: float = 1.0,
    payment_mode: PaymentMode = PaymentMode.MOCK,
) -> dict:  # noqa: E501
    """
    Ejecuta una auditoria completa y retorna el reporte final.
    Uso:
        report = await run_audit("https://example.com", budget_usdc=1.0)
    """
    from orchestrator.payments.nanopay import reset_payment_client
    reset_payment_client()

    state = initial_state(url=url, budget_usdc=budget_usdc, payment_mode=payment_mode)
    final_state = await graph.ainvoke(state)
    return final_state


async def stream_audit(
    url: str,
    budget_usdc: float = 1.0,
    payment_mode: PaymentMode = PaymentMode.MOCK,
):
    """
    Ejecuta una auditoria con streaming nodo a nodo via graph.astream().
    Cada chunk contiene el output del nodo que acaba de completarse.
    """
    from orchestrator.payments.nanopay import reset_payment_client
    reset_payment_client()

    state = initial_state(url=url, budget_usdc=budget_usdc, payment_mode=payment_mode)

    # astream() emite {node_name: node_output} cuando cada nodo termina
    async for chunk in graph.astream(state, stream_mode="updates"):
        for node_name, node_output in chunk.items():
            # Extraer transacciones y bugs del output para el frontend
            new_txs = node_output.get("transactions", [])
            new_bugs = node_output.get("bugs", [])
            spent = node_output.get("spent_usdc", 0.0)
            report = node_output.get("report")

            yield {
                "type": "on_chain_end",
                "node": node_name,
                "data": {
                    "transactions": _serialize_list(new_txs),
                    "bugs": _serialize_list(new_bugs),
                    "spent_usdc": spent,
                    "report": _report_to_dict(report) if report else None,
                },
            }


def _serialize_list(items: list) -> list:
    """Serializa una lista de dataclasses o dicts a lista de dicts."""
    result = []
    for item in items:
        if hasattr(item, "to_dict"):
            result.append(item.to_dict())
        elif isinstance(item, dict):
            result.append(item)
    return result


def _report_to_dict(report) -> dict:
    """Serializa AuditReport a dict para JSON."""
    if report is None:
        return {}
    return {
        "audit_id": report.audit_id,
        "url": report.url,
        "bugs_found": report.bugs_found,
        "bugs_verified": report.bugs_verified,
        "bugs_by_severity": report.bugs_by_severity,
        "total_spent_usdc": report.total_spent_usdc,
        "total_transactions": report.total_transactions,
        "total_pages": report.total_pages,
        "bugs": report.bugs,
        "transactions": report.transactions,
    }


# ── CLI rapido para testear ───────────────────────────────────

if __name__ == "__main__":
    import json

    async def main():
        print("QAMesh — Iniciando auditoria de prueba...\n")
        result = await run_audit(
            url="http://localhost:3001",   # demo_app
            budget_usdc=1.0,
            payment_mode=PaymentMode.MOCK,
        )
        report = result.get("report")
        if report:
            print(f"Auditoria completada: {report.bugs_verified} bugs verificados")
            print(f"Costo total: ${report.total_spent_usdc:.4f} USDC")
            print(f"Transacciones: {report.total_transactions}")
        else:
            print("Error:", result.get("error"))

    asyncio.run(main())
