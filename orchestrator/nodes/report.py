"""Nodo generate_report — consolida el reporte final de la auditoria."""
from __future__ import annotations

from datetime import datetime

from orchestrator.state import AuditReport, AuditState, BugSeverity


async def generate_report(state: AuditState) -> dict:
    """Genera el AuditReport final con estadisticas completas."""
    bugs = state.get("bugs", [])
    transactions = state.get("transactions", [])
    verified = [b for b in bugs if b.verified]

    bugs_by_severity = {
        BugSeverity.LOW.value: sum(1 for b in verified if b.severity == BugSeverity.LOW),
        BugSeverity.MEDIUM.value: sum(1 for b in verified if b.severity == BugSeverity.MEDIUM),
        BugSeverity.CRITICAL.value: sum(1 for b in verified if b.severity == BugSeverity.CRITICAL),
    }

    report = AuditReport(
        audit_id=state["audit_id"],
        url=state["url"],
        started_at=state.get("started_at", ""),
        finished_at=datetime.utcnow().isoformat(),
        total_pages=len(state.get("pages_crawled", [])),
        total_endpoints=len(state.get("endpoints_scanned", [])),
        bugs_found=len(bugs),
        bugs_verified=len(verified),
        bugs_by_severity=bugs_by_severity,
        total_spent_usdc=round(state.get("spent_usdc", 0.0), 6),
        total_transactions=len(transactions),
        bugs=[b.to_dict() for b in verified],
        transactions=[t.to_dict() for t in transactions],
    )

    return {"report": report}
