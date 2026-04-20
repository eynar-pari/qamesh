"""
Nodo verify_bugs — valida la calidad de los bugs detectados.
Calcula accuracy por agente para el sistema de staking/slashing.
"""
from __future__ import annotations

from orchestrator.state import AgentName, AuditState, Bug, BugType

CONFIDENCE_THRESHOLD = 0.75


async def verify_bugs(state: AuditState) -> dict:
    bugs = state.get("bugs", [])
    verified_bugs = []

    for bug in bugs:
        if bug.type == BugType.LOGIC:
            bug.verified = await _verify_with_deepeval(bug)
        else:
            bug.verified = bug.confidence >= CONFIDENCE_THRESHOLD
        verified_bugs.append(bug)

    # Contadores por agente — alimentan staking/slashing y reputacion
    bugs_found = {a.value: 0 for a in AgentName}
    bugs_verified = {a.value: 0 for a in AgentName}

    for bug in verified_bugs:
        key = bug.detected_by.value
        bugs_found[key] = bugs_found.get(key, 0) + 1
        if bug.verified:
            bugs_verified[key] = bugs_verified.get(key, 0) + 1

    return {
        "bugs": verified_bugs,
        "agent_bugs_found": bugs_found,
        "agent_bugs_verified": bugs_verified,
    }


async def _verify_with_deepeval(bug: Bug) -> bool:
    try:
        from deepeval.metrics import GEval
        from deepeval.test_case import LLMTestCase, LLMTestCaseParams

        coherence_metric = GEval(
            name="BugCoherence",
            criteria=(
                "El reporte de bug debe identificar un problema real y especifico "
                "en la aplicacion web. Debe ser accionable y no un falso positivo."
            ),
            evaluation_params=[LLMTestCaseParams.INPUT, LLMTestCaseParams.ACTUAL_OUTPUT],
            threshold=0.7,
        )
        test_case = LLMTestCase(
            input=f"URL analizada: {bug.url}",
            actual_output=f"{bug.title}: {bug.description}",
        )
        coherence_metric.measure(test_case)
        return coherence_metric.score >= 0.7
    except Exception:
        return bug.confidence >= CONFIDENCE_THRESHOLD
