"""Nodo fund_agents — envia el pago inicial y stake a cada sub-agente."""
from __future__ import annotations

from orchestrator.payments.nanopay import get_payment_client
from orchestrator.state import AgentName, AgentStatus, AuditState, PRICES, Transaction


async def fund_agents(state: AuditState) -> dict:
    """
    1. Envia PRICES['agent_start'] USDC a cada agente (fondo operacional)
    2. Envia PRICES['agent_stake'] USDC como stake (garantia de calidad)
       El stake se devuelve al final si el agente tiene baja tasa de FP,
       o se recorta (slashing) si supera el umbral de falsos positivos.
    """
    client = get_payment_client()
    orchestrator = state["orchestrator_wallet"]
    agent_wallets = state["agent_wallets"]

    # Pagos operacionales (agent_start)
    start_payments = [
        {
            "from_wallet": orchestrator,
            "to_wallet": agent_wallets[agent.value],
            "amount_usdc": PRICES["agent_start"],
            "metadata": {"action": "agent_start", "agent": agent.value, "audit_id": state["audit_id"]},
        }
        for agent in AgentName
    ]

    # Pagos de stake (garantia de calidad)
    stake_payments = [
        {
            "from_wallet": orchestrator,
            "to_wallet": agent_wallets[agent.value],
            "amount_usdc": PRICES["agent_stake"],
            "metadata": {"action": "agent_stake", "agent": agent.value, "audit_id": state["audit_id"]},
        }
        for agent in AgentName
    ]

    all_payments = start_payments + stake_payments
    results = await client.batch_pay(all_payments)

    start_results = results[:len(AgentName)]
    stake_results = results[len(AgentName):]

    transactions = [
        Transaction(
            from_wallet=r["from"],
            to_wallet=r["to"],
            amount_usdc=r["amount_usdc"],
            action=r["metadata"]["action"],
            agent=AgentName(next(a for a in AgentName if agent_wallets[a.value] == r["to"])),
            tx_hash=r.get("tx_hash", ""),
        )
        for r in results
    ]

    agent_stakes = {agent.value: PRICES["agent_stake"] for agent in AgentName}
    spent = (PRICES["agent_start"] + PRICES["agent_stake"]) * len(AgentName)
    agent_status = {agent.value: AgentStatus.RUNNING for agent in AgentName}

    return {
        "transactions": transactions,
        "spent_usdc": state["spent_usdc"] + spent,
        "agent_status": agent_status,
        "agent_stakes": agent_stakes,
    }
