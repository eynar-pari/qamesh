"""Nodo initialize_audit — primer nodo del grafo."""
from __future__ import annotations

import os
from datetime import datetime

from orchestrator.payments.nanopay import get_payment_client
from orchestrator.state import AgentName, AuditState, PRICES


async def initialize_audit(state: AuditState) -> dict:
    """
    - Crea wallets para el orquestador y cada sub-agente
    - Deposita el budget del desarrollador en la wallet del orquestador
    - Inicializa contadores y timestamps
    """
    client = get_payment_client()

    # Crear wallet del orquestador
    orchestrator_wallet = await client.create_wallet(label="orchestrator")

    # Crear una wallet por cada agente
    agent_wallets = {}
    for agent in AgentName:
        wallet = await client.create_wallet(label=agent.value)
        agent_wallets[agent.value] = wallet

    # Depositar el budget en el orquestador (dev -> orchestrator)
    await client.fund_wallet(orchestrator_wallet, state["budget_usdc"])

    return {
        "orchestrator_wallet": orchestrator_wallet,
        "agent_wallets": agent_wallets,
        "started_at": datetime.utcnow().isoformat(),
    }
