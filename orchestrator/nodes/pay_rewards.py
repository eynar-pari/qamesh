"""
Nodo pay_rewards — paga rewards por bugs verificados, aplica staking/slashing,
e incluye SHA256 del bug como audit trail inmutable onchain.
"""
from __future__ import annotations

import hashlib
import json

from orchestrator.payments.nanopay import get_payment_client
from orchestrator.state import AgentName, AuditState, PRICES, Transaction


async def pay_rewards(state: AuditState) -> dict:
    client = get_payment_client()
    orchestrator = state["orchestrator_wallet"]
    agent_wallets = state["agent_wallets"]
    bugs = state.get("bugs", [])
    agent_stakes = state.get("agent_stakes", {})
    bugs_found = state.get("agent_bugs_found", {})
    bugs_verified_map = state.get("agent_bugs_verified", {})

    verified_bugs = [b for b in bugs if b.verified]
    all_transactions = []
    total_rewards = 0.0

    # ── 1. Bug rewards con SHA256 como audit trail ────────────
    if verified_bugs:
        payments = []
        bug_hashes = []

        for bug in verified_bugs:
            bug_data = json.dumps({
                "id": bug.id, "title": bug.title,
                "url": bug.url, "severity": bug.severity.value,
                "description": bug.description,
            }, sort_keys=True)
            bug_hash = hashlib.sha256(bug_data.encode()).hexdigest()
            bug_hashes.append(bug_hash)

            payments.append({
                "from_wallet": orchestrator,
                "to_wallet": agent_wallets[bug.detected_by.value],
                "amount_usdc": PRICES["bug_reward"][bug.severity],
                "metadata": {
                    "action": f"bug_reward:{bug.severity.value}",
                    "agent": bug.detected_by.value,
                    "bug_id": bug.id,
                    "bug_hash": bug_hash,
                    "audit_id": state["audit_id"],
                },
            })

        results = await client.batch_pay(payments)

        for bug, result, bug_hash in zip(verified_bugs, results, bug_hashes):
            reward = PRICES["bug_reward"][bug.severity]
            bug.reward_usdc = reward
            total_rewards += reward
            all_transactions.append(Transaction(
                from_wallet=result["from"],
                to_wallet=result["to"],
                amount_usdc=reward,
                action=f"bug_reward:{bug.severity.value}",
                agent=bug.detected_by,
                tx_hash=result.get("tx_hash", ""),
                bug_id=bug.id,
                bug_hash=bug_hash,
            ))

    # ── 2. Staking / slashing por accuracy ───────────────────
    stake_txs, stake_delta = await _settle_stakes(
        client, orchestrator, agent_wallets,
        agent_stakes, bugs_found, bugs_verified_map, state["audit_id"]
    )
    all_transactions.extend(stake_txs)

    return {
        "bugs": bugs,
        "transactions": all_transactions,
        "spent_usdc": state["spent_usdc"] + total_rewards + stake_delta,
    }


async def _settle_stakes(
    client, orchestrator, agent_wallets,
    agent_stakes, bugs_found, bugs_verified, audit_id
) -> tuple[list[Transaction], float]:
    """
    Devuelve el stake a agentes con buena accuracy.
    Aplica slashing si tasa de falsos positivos supera el umbral.
    """
    if not agent_stakes:
        return [], 0.0

    fp_threshold = PRICES["fp_threshold"]
    slash_pct = PRICES["stake_slash_pct"]
    payments = []
    agents_info = []

    for agent in AgentName:
        key = agent.value
        stake = agent_stakes.get(key, 0.0)
        if stake <= 0:
            continue

        found = bugs_found.get(key, 0)
        verified = bugs_verified.get(key, 0)
        fp_rate = (found - verified) / found if found > 0 else 0.0

        if fp_rate > fp_threshold:
            returned = round(stake * (1 - slash_pct), 6)
            action = f"stake_slashed:{fp_rate:.0%}_fp"
        else:
            returned = stake
            action = "stake_returned"

        if returned > 0:
            payments.append({
                "from_wallet": agent_wallets[key],
                "to_wallet": orchestrator,
                "amount_usdc": returned,
                "metadata": {"action": action, "agent": key, "fp_rate": round(fp_rate, 3), "audit_id": audit_id},
            })
            agents_info.append((agent, returned, action))

    if not payments:
        return [], 0.0

    results = await client.batch_pay(payments)
    txs = []
    total_delta = 0.0

    for (agent, amount, action), result in zip(agents_info, results):
        txs.append(Transaction(
            from_wallet=result["from"],
            to_wallet=result["to"],
            amount_usdc=amount,
            action=action,
            agent=agent,
            tx_hash=result.get("tx_hash", ""),
        ))
        total_delta -= amount  # stake devuelto reduce costo neto

    return txs, total_delta
