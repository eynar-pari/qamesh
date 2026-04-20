"""
Nodo aggregate_bugs — consolida resultados y redistribuye budget dinamicamente.
Agentes con mas bugs reciben bonus; agentes con 0 bugs devuelven parte del fondo.
"""
from __future__ import annotations

from orchestrator.payments.nanopay import get_payment_client
from orchestrator.state import AgentName, AgentStatus, AuditState, PRICES, Transaction

BONUS_THRESHOLD = 5     # bugs minimos para recibir bonus
BONUS_AMOUNT = 0.0005   # USDC extra para agentes de alto rendimiento
REFUND_AMOUNT = 0.00005 # USDC devuelto por agentes con 0 bugs


async def aggregate_bugs(state: AuditState) -> dict:
    """
    1. Marca todos los agentes como DONE
    2. Redistribuye budget: bonus a productivos, refund de improductivos
    """
    agent_status = {
        **state.get("agent_status", {}),
        **{agent.value: AgentStatus.DONE for agent in AgentName},
    }

    bugs = state.get("bugs", [])
    client = get_payment_client()
    orchestrator = state["orchestrator_wallet"]
    agent_wallets = state["agent_wallets"]
    audit_id = state["audit_id"]

    bugs_per_agent = {a.value: 0 for a in AgentName}
    for bug in bugs:
        bugs_per_agent[bug.detected_by.value] = bugs_per_agent.get(bug.detected_by.value, 0) + 1

    bonus_payments, refund_payments = [], []
    bonus_agents, refund_agents = [], []

    for agent in AgentName:
        key = agent.value
        count = bugs_per_agent.get(key, 0)
        wallet = agent_wallets.get(key, "")
        if not wallet:
            continue
        if count >= BONUS_THRESHOLD:
            bonus_payments.append({
                "from_wallet": orchestrator,
                "to_wallet": wallet,
                "amount_usdc": BONUS_AMOUNT,
                "metadata": {"action": "budget_bonus", "agent": key, "bugs_found": count, "audit_id": audit_id},
            })
            bonus_agents.append(agent)
        elif count == 0:
            refund_payments.append({
                "from_wallet": wallet,
                "to_wallet": orchestrator,
                "amount_usdc": REFUND_AMOUNT,
                "metadata": {"action": "budget_refund", "agent": key, "audit_id": audit_id},
            })
            refund_agents.append(agent)

    all_txs = []
    spent_delta = 0.0

    if bonus_payments:
        results = await client.batch_pay(bonus_payments)
        for agent, result in zip(bonus_agents, results):
            all_txs.append(Transaction(
                from_wallet=result["from"], to_wallet=result["to"],
                amount_usdc=BONUS_AMOUNT, action="budget_bonus",
                agent=agent, tx_hash=result.get("tx_hash", ""),
            ))
        spent_delta += BONUS_AMOUNT * len(bonus_payments)

    if refund_payments:
        try:
            results = await client.batch_pay(refund_payments)
            for agent, result in zip(refund_agents, results):
                all_txs.append(Transaction(
                    from_wallet=result["from"], to_wallet=result["to"],
                    amount_usdc=REFUND_AMOUNT, action="budget_refund",
                    agent=agent, tx_hash=result.get("tx_hash", ""),
                ))
            spent_delta -= REFUND_AMOUNT * len(refund_payments)
        except Exception:
            pass

    output: dict = {"agent_status": agent_status}
    if all_txs:
        output["transactions"] = all_txs
        output["spent_usdc"] = spent_delta
    return output
