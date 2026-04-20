from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Annotated, Any, Optional, TypedDict


# ─── Enums ────────────────────────────────────────────────────────────────────

class BugSeverity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    CRITICAL = "CRITICAL"


class BugType(str, Enum):
    UI = "UI"
    SECURITY = "SECURITY"
    PERFORMANCE = "PERFORMANCE"
    LOGIC = "LOGIC"


class AgentName(str, Enum):
    UI = "agent_ui"
    SEC = "agent_sec"
    PERF = "agent_perf"
    LOGIC = "agent_logic"


class AgentStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    ERROR = "error"


class PaymentMode(str, Enum):
    MOCK = "mock"
    REAL = "real"


# ─── Precios por accion ───────────────────────────────────────────────────────

PRICES = {
    "page_crawl": 0.0001,        # AgentUI por pagina
    "endpoint_scan": 0.0003,     # AgentSEC por endpoint
    "perf_analysis": 0.0002,     # AgentPERF por pagina
    "logic_eval": 0.001,         # AgentLOGIC por flujo
    "bug_reward": {
        BugSeverity.LOW: 0.002,
        BugSeverity.MEDIUM: 0.005,
        BugSeverity.CRITICAL: 0.02,
    },
    "agent_start": 0.0001,       # fondo inicial a cada agente
    "agent_stake": 0.005,        # stake depositado por agente al inicio
    "stake_slash_pct": 0.5,      # % de stake perdido si FP rate > umbral
    "fp_threshold": 0.30,        # max tasa de falsos positivos aceptada
}


# ─── Dataclasses core ─────────────────────────────────────────────────────────

@dataclass
class Bug:
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    type: BugType = BugType.UI
    severity: BugSeverity = BugSeverity.LOW
    title: str = ""
    description: str = ""
    url: str = ""
    element: str = ""                # selector CSS o descripcion del elemento
    screenshot_b64: str = ""         # base64 PNG (vacio si no aplica)
    detected_by: AgentName = AgentName.UI
    verified: bool = False
    confidence: float = 0.0          # 0.0 - 1.0
    reward_usdc: float = 0.0
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type.value,
            "severity": self.severity.value,
            "title": self.title,
            "description": self.description,
            "url": self.url,
            "element": self.element,
            "detected_by": self.detected_by.value,
            "verified": self.verified,
            "confidence": self.confidence,
            "reward_usdc": self.reward_usdc,
            "timestamp": self.timestamp,
        }


@dataclass
class Transaction:
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:12])
    from_wallet: str = ""
    to_wallet: str = ""
    amount_usdc: float = 0.0
    action: str = ""                 # "page_crawl" | "bug_reward:CRITICAL" | etc.
    agent: AgentName = AgentName.UI
    tx_hash: str = ""                # hash onchain (vacio en modo mock)
    bug_id: str = ""                 # referencia al bug si aplica
    bug_hash: str = ""               # SHA256 del reporte — audit trail inmutable
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "from_wallet": self.from_wallet,
            "to_wallet": self.to_wallet,
            "amount_usdc": self.amount_usdc,
            "action": self.action,
            "agent": self.agent.value,
            "tx_hash": self.tx_hash,
            "bug_id": self.bug_id,
            "bug_hash": self.bug_hash,
            "timestamp": self.timestamp,
        }


@dataclass
class AuditReport:
    audit_id: str = ""
    url: str = ""
    started_at: str = ""
    finished_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    total_pages: int = 0
    total_endpoints: int = 0
    bugs_found: int = 0
    bugs_verified: int = 0
    bugs_by_severity: dict[str, int] = field(default_factory=dict)
    total_spent_usdc: float = 0.0
    total_transactions: int = 0
    bugs: list[dict] = field(default_factory=list)
    transactions: list[dict] = field(default_factory=list)


# ─── Reducers para el estado compartido ───────────────────────────────────────

def add_bugs(existing: list, new: list) -> list:
    """Reducer: agrega bugs nuevos evitando duplicados por titulo+url."""
    existing_keys = {(b.title, b.url) for b in existing}
    deduped = [b for b in new if (b.title, b.url) not in existing_keys]
    return existing + deduped


def append_transactions(existing: list, new: list) -> list:
    """Reducer: concatena transacciones."""
    return existing + new


def append_pages(existing: list, new: list) -> list:
    """Reducer: agrega paginas crawleadas sin duplicados."""
    return list(dict.fromkeys(existing + new))


def append_endpoints(existing: list, new: list) -> list:
    """Reducer: agrega endpoints escaneados sin duplicados."""
    return list(dict.fromkeys(existing + new))


def sum_spent(existing: float, new: float) -> float:
    """Reducer: acumula USDC gastado por todos los agentes."""
    return existing + new


def merge_agent_status(existing: dict, new: dict) -> dict:
    """Reducer: merge de status de agentes."""
    return {**existing, **new}


def merge_dicts(existing: dict, new: dict) -> dict:
    """Reducer: merge generico de dicts (para contadores por agente)."""
    result = dict(existing)
    for k, v in new.items():
        result[k] = result.get(k, 0) + v if isinstance(v, (int, float)) else v
    return result


# ─── Estado principal del grafo ───────────────────────────────────────────────

class AuditState(TypedDict, total=False):
    """
    Estado compartido entre todos los nodos del grafo LangGraph.
    Todos los campos que pueden ser escritos por nodos paralelos
    usan Annotated con un reducer para evitar conflictos.
    """
    # Input (solo lectura despues de initialize)
    audit_id: str
    url: str
    budget_usdc: float
    payment_mode: PaymentMode
    started_at: str

    # Wallets (solo lectura despues de initialize)
    orchestrator_wallet: str
    agent_wallets: dict

    # Progreso — usan reducers (escritos en paralelo por los 4 agentes)
    pages_crawled: Annotated[list, append_pages]
    endpoints_scanned: Annotated[list, append_endpoints]
    agent_status: Annotated[dict, merge_agent_status]

    # Resultados — usan reducers (escritos en paralelo)
    bugs: Annotated[list, add_bugs]
    transactions: Annotated[list, append_transactions]

    # Contador acumulado — reducer suma
    spent_usdc: Annotated[float, sum_spent]

    # Staking — depositado por cada agente al inicio, devuelto/slashed al final
    agent_stakes: dict                        # agent → usdc depositado como stake
    agent_bugs_found: Annotated[dict, merge_dicts]   # agent → total bugs encontrados
    agent_bugs_verified: Annotated[dict, merge_dicts] # agent → bugs verificados

    # Output (solo el nodo final escribe esto)
    report: Optional[AuditReport]
    error: Optional[str]


def initial_state(
    url: str,
    budget_usdc: float,
    payment_mode: PaymentMode = PaymentMode.MOCK,
) -> dict:
    """Crea el estado inicial para una nueva auditoria."""
    return {
        "audit_id": str(uuid.uuid4()),
        "url": url,
        "budget_usdc": budget_usdc,
        "payment_mode": payment_mode,
        "orchestrator_wallet": "",
        "agent_wallets": {},
        "pages_crawled": [],
        "endpoints_scanned": [],
        "agent_status": {agent.value: AgentStatus.PENDING for agent in AgentName},
        "bugs": [],
        "transactions": [],
        "spent_usdc": 0.0,
        "agent_stakes": {},
        "agent_bugs_found": {a.value: 0 for a in AgentName},
        "agent_bugs_verified": {a.value: 0 for a in AgentName},
        "report": None,
        "error": None,
    }
