"""
Cliente de Circle Developer Controlled Wallets sobre Arc L1.
Activo cuando PAYMENT_MODE=real en .env
"""
from __future__ import annotations

import asyncio
import base64
import os
import uuid
from datetime import datetime
from typing import Any

import httpx


class NanopayClient:
    """
    Cliente real para Circle Developer Controlled Wallets sobre Arc L1.
    Misma interfaz que MockNanopayClient.
    """

    BLOCKCHAIN = "ARC-TESTNET"

    def __init__(self):
        self.api_key = os.getenv("CIRCLE_API_KEY", "")
        self.entity_secret = os.getenv("CIRCLE_ENTITY_SECRET", "")
        self.wallet_set_id = os.getenv("CIRCLE_WALLET_SET_ID", "")
        self.base_url = "https://api.circle.com/v1/w3s"
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        self._pubkey_cache: str | None = None
        self._usdc_token_id: str | None = None
        # address → wallet_id (Circle opera con IDs internos, no addresses)
        self._address_to_id: dict[str, str] = {}

    # ── Criptografia para Entity Secret ──────────────────────

    async def _get_public_key(self) -> str:
        if self._pubkey_cache:
            return self._pubkey_cache
        async with httpx.AsyncClient() as c:
            r = await c.get(
                f"{self.base_url}/config/entity/publicKey",
                headers=self.headers,
            )
            r.raise_for_status()
            self._pubkey_cache = r.json()["data"]["publicKey"]
        return self._pubkey_cache

    async def _make_ciphertext(self) -> str:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding

        pem = await self._get_public_key()
        secret_bytes = bytes.fromhex(self.entity_secret)
        pub_key = serialization.load_pem_public_key(pem.encode())
        encrypted = pub_key.encrypt(
            secret_bytes,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )
        return base64.b64encode(encrypted).decode()

    # ── Token ID de USDC en Arc ───────────────────────────────

    async def _get_usdc_token_id(self) -> str:
        if self._usdc_token_id:
            return self._usdc_token_id

        # Permitir override manual via env var
        hardcoded = os.getenv("CIRCLE_USDC_TOKEN_ID", "")
        if hardcoded:
            self._usdc_token_id = hardcoded
            return self._usdc_token_id

        # Intentar con el blockchain configurado, luego sin filtro
        async with httpx.AsyncClient() as c:
            for params in [{"blockchain": self.BLOCKCHAIN}, {}]:
                r = await c.get(
                    f"{self.base_url}/tokens",
                    headers=self.headers,
                    params=params,
                )
                if r.status_code != 200:
                    continue
                tokens = r.json().get("data", {}).get("tokens", [])
                # Buscar USDC en Arc, luego cualquier USDC
                for t in tokens:
                    bc = t.get("blockchain", "").upper()
                    if t.get("symbol") == "USDC" and "ARC" in bc:
                        self._usdc_token_id = t["id"]
                        return self._usdc_token_id
                for t in tokens:
                    if t.get("symbol") == "USDC":
                        self._usdc_token_id = t["id"]
                        return self._usdc_token_id

        raise ValueError(f"USDC token no encontrado. Configura CIRCLE_USDC_TOKEN_ID en .env")

    # ── Wallets ───────────────────────────────────────────────

    async def create_wallet(self, label: str = "") -> str:
        """
        Crea una wallet en Circle Dev Controlled Wallets.
        Si el label es 'orchestrator' y ORCHESTRATOR_WALLET esta en env,
        reutiliza esa wallet pre-fondeada desde el faucet.
        """
        env_key = f"{label.upper().replace('-', '_')}_WALLET"
        pre_configured = os.getenv(env_key, "")
        if pre_configured:
            if pre_configured not in self._address_to_id:
                await self._load_wallet_id(pre_configured)
            return pre_configured

        ciphertext = await self._make_ciphertext()
        async with httpx.AsyncClient(timeout=30.0) as c:
            r = await c.post(
                f"{self.base_url}/developer/wallets",
                headers=self.headers,
                json={
                    "idempotencyKey": str(uuid.uuid4()),
                    "entitySecretCiphertext": ciphertext,
                    "walletSetId": self.wallet_set_id,
                    "blockchains": [self.BLOCKCHAIN],
                    "count": 1,
                    "metadata": [{"name": label, "refId": label}],
                },
            )
            r.raise_for_status()
            wallet = r.json()["data"]["wallets"][0]
            self._address_to_id[wallet["address"]] = wallet["id"]
            return wallet["address"]

    async def fund_wallet(self, address: str, amount_usdc: float) -> str:
        """
        En modo real la wallet del orquestador debe estar pre-fondeada
        via Circle Testnet Faucet (console.circle.com/faucet).
        Esta funcion solo verifica que el balance sea suficiente.
        """
        balance = await self.get_balance(address)
        if balance < amount_usdc:
            raise ValueError(
                f"Balance insuficiente en orquestador: {balance:.4f} USDC "
                f"(necesitas {amount_usdc:.4f}). "
                f"Fondea la wallet {address} en console.circle.com/faucet"
            )
        return "pre_funded"

    async def get_balance(self, address: str) -> float:
        wallet_id = self._address_to_id.get(address)
        if not wallet_id:
            await self._load_wallet_id(address)
            wallet_id = self._address_to_id.get(address)
        if not wallet_id:
            return 0.0
        async with httpx.AsyncClient() as c:
            r = await c.get(
                f"{self.base_url}/wallets/{wallet_id}/balances",
                headers=self.headers,
            )
            r.raise_for_status()
            for token in r.json().get("data", {}).get("tokenBalances", []):
                if token.get("token", {}).get("symbol") == "USDC":
                    return float(token.get("amount", 0))
        return 0.0

    async def _load_wallet_id(self, address: str) -> None:
        async with httpx.AsyncClient() as c:
            r = await c.get(
                f"{self.base_url}/wallets",
                headers=self.headers,
                params={"address": address},
            )
            if r.status_code == 200:
                for w in r.json().get("data", {}).get("wallets", []):
                    if w.get("address") == address:
                        self._address_to_id[address] = w["id"]

    # ── Pagos ─────────────────────────────────────────────────

    async def pay(
        self,
        from_wallet: str,
        to_wallet: str,
        amount_usdc: float,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        wallet_id = self._address_to_id.get(from_wallet)
        if not wallet_id:
            await self._load_wallet_id(from_wallet)
            wallet_id = self._address_to_id.get(from_wallet)
        if not wallet_id:
            raise ValueError(f"wallet_id no encontrado para {from_wallet}")

        token_id = await self._get_usdc_token_id()
        ciphertext = await self._make_ciphertext()

        async with httpx.AsyncClient(timeout=30.0) as c:
            r = await c.post(
                f"{self.base_url}/developer/transactions/transfer",
                headers=self.headers,
                json={
                    "idempotencyKey": str(uuid.uuid4()),
                    "entitySecretCiphertext": ciphertext,
                    "walletId": wallet_id,
                    "tokenId": token_id,
                    "destinationAddress": to_wallet,
                    "amounts": [f"{amount_usdc:.6f}"],
                    "gasLimit": "100000",
                    "priorityFee": "2",
                    "maxFee": "300",
                },
            )
            if not r.is_success:
                print(f"[Circle 400] body: {r.text}")
            r.raise_for_status()
            data = r.json().get("data", {})
            return {
                "tx_hash": data.get("id", str(uuid.uuid4())),
                "from": from_wallet,
                "to": to_wallet,
                "amount_usdc": amount_usdc,
                "status": data.get("state", "INITIATED"),
                "timestamp": datetime.utcnow().isoformat(),
                "metadata": metadata or {},
            }

    async def batch_pay(self, payments: list[dict[str, Any]]) -> list[dict[str, Any]]:
        results = []
        for p in payments:
            try:
                result = await self.pay(
                    from_wallet=p["from_wallet"],
                    to_wallet=p["to_wallet"],
                    amount_usdc=p["amount_usdc"],
                    metadata=p.get("metadata"),
                )
            except Exception as exc:
                print(f"[Circle SKIP] {p['from_wallet'][:10]}→{p['to_wallet'][:10]} {p['amount_usdc']} USDC — {exc}")
                result = {
                    "tx_hash": f"failed_{uuid.uuid4().hex[:8]}",
                    "from": p["from_wallet"],
                    "to": p["to_wallet"],
                    "amount_usdc": p["amount_usdc"],
                    "status": "FAILED_GAS",
                    "timestamp": datetime.utcnow().isoformat(),
                    "metadata": p.get("metadata") or {},
                }
            results.append(result)
            await asyncio.sleep(0.5)
        return results

    async def get_transaction_history(
        self, wallet: str, limit: int = 100
    ) -> list[dict[str, Any]]:
        wallet_id = self._address_to_id.get(wallet)
        if not wallet_id:
            return []
        async with httpx.AsyncClient() as c:
            r = await c.get(
                f"{self.base_url}/transactions",
                headers=self.headers,
                params={"walletIds": wallet_id, "pageSize": limit},
            )
            r.raise_for_status()
            return r.json().get("data", {}).get("transactions", [])


# ── Factory ───────────────────────────────────────────────────

_mock_client = None
_real_client = None


def get_payment_client():
    global _mock_client, _real_client
    mode = os.getenv("PAYMENT_MODE", "mock").lower()

    if mode == "real":
        if _real_client is None:
            _real_client = NanopayClient()
        return _real_client

    from orchestrator.payments.mock_pay import MockNanopayClient
    if _mock_client is None:
        _mock_client = MockNanopayClient()
    return _mock_client


def reset_payment_client():
    global _mock_client, _real_client
    _mock_client = None
    _real_client = None
