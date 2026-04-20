"""
Mock payment system para desarrollo local.
Simula Circle Nanopayments sin blockchain real.
Activo cuando PAYMENT_MODE=mock en .env
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime
from typing import Any


class MockWallet:
    def __init__(self, address: str, balance: float = 0.0):
        self.address = address
        self.balance = balance
        self.history: list[dict] = []


class MockNanopayClient:
    """
    Implementa la misma interfaz que NanopayClient (real).
    Todas las operaciones son locales e instantaneas.
    """

    def __init__(self):
        self._wallets: dict[str, MockWallet] = {}
        self._transactions: list[dict] = []

    # ── Wallets ───────────────────────────────────────────────

    async def create_wallet(self, label: str = "") -> str:
        """Genera una wallet mock con address tipo 0x..."""
        address = "0xMOCK_" + uuid.uuid4().hex[:16].upper()
        self._wallets[address] = MockWallet(address=address, balance=0.0)
        return address

    async def fund_wallet(self, address: str, amount_usdc: float) -> str:
        """Deposita USDC en una wallet (simula faucet o deposito del dev)."""
        if address not in self._wallets:
            self._wallets[address] = MockWallet(address=address)
        self._wallets[address].balance += amount_usdc
        tx_hash = "0xFUND_" + uuid.uuid4().hex[:32].upper()
        self._record_tx(
            from_wallet="0xFAUCET",
            to_wallet=address,
            amount=amount_usdc,
            action="fund",
            tx_hash=tx_hash,
        )
        return tx_hash

    async def get_balance(self, address: str) -> float:
        """Retorna el balance actual de una wallet."""
        if address not in self._wallets:
            return 0.0
        return self._wallets[address].balance

    # ── Pagos ─────────────────────────────────────────────────

    async def pay(
        self,
        from_wallet: str,
        to_wallet: str,
        amount_usdc: float,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Ejecuta un micro-pago entre wallets.
        Retorna el mismo formato que Circle Nanopayments real.
        """
        # Asegurar que ambas wallets existen
        for addr in (from_wallet, to_wallet):
            if addr not in self._wallets:
                self._wallets[addr] = MockWallet(address=addr)

        sender = self._wallets[from_wallet]

        if sender.balance < amount_usdc:
            raise ValueError(
                f"Balance insuficiente: {sender.balance:.6f} USDC "
                f"(requiere {amount_usdc:.6f} USDC)"
            )

        # Transferencia
        sender.balance -= amount_usdc
        self._wallets[to_wallet].balance += amount_usdc

        tx_hash = "0xTX_" + uuid.uuid4().hex[:32].upper()
        tx = self._record_tx(
            from_wallet=from_wallet,
            to_wallet=to_wallet,
            amount=amount_usdc,
            action=metadata.get("action", "transfer") if metadata else "transfer",
            tx_hash=tx_hash,
            metadata=metadata or {},
        )

        # Simula latencia minima de red (~10ms)
        await asyncio.sleep(0.01)

        return {
            "tx_hash": tx_hash,
            "from": from_wallet,
            "to": to_wallet,
            "amount_usdc": amount_usdc,
            "status": "confirmed",
            "block": "mock",
            "timestamp": tx["timestamp"],
            "metadata": metadata or {},
        }

    async def batch_pay(
        self,
        payments: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Ejecuta multiples pagos en paralelo."""
        results = await asyncio.gather(
            *[
                self.pay(
                    from_wallet=p["from_wallet"],
                    to_wallet=p["to_wallet"],
                    amount_usdc=p["amount_usdc"],
                    metadata=p.get("metadata"),
                )
                for p in payments
            ]
        )
        return list(results)

    # ── Historial ─────────────────────────────────────────────

    async def get_transaction_history(
        self, wallet: str, limit: int = 100
    ) -> list[dict[str, Any]]:
        """Retorna el historial de txs de una wallet."""
        txs = [
            tx
            for tx in self._transactions
            if tx["from"] == wallet or tx["to"] == wallet
        ]
        return txs[-limit:]

    def get_all_transactions(self) -> list[dict[str, Any]]:
        return list(self._transactions)

    def get_stats(self) -> dict[str, Any]:
        total = sum(tx["amount_usdc"] for tx in self._transactions if tx["action"] != "fund")
        return {
            "total_transactions": len(self._transactions),
            "total_volume_usdc": round(total, 6),
            "wallets": len(self._wallets),
        }

    # ── Interno ───────────────────────────────────────────────

    def _record_tx(
        self,
        from_wallet: str,
        to_wallet: str,
        amount: float,
        action: str,
        tx_hash: str,
        metadata: dict | None = None,
    ) -> dict:
        tx = {
            "tx_hash": tx_hash,
            "from": from_wallet,
            "to": to_wallet,
            "amount_usdc": amount,
            "action": action,
            "status": "confirmed",
            "timestamp": datetime.utcnow().isoformat(),
            "metadata": metadata or {},
        }
        self._transactions.append(tx)

        for addr in (from_wallet, to_wallet):
            if addr in self._wallets:
                self._wallets[addr].history.append(tx)

        return tx
