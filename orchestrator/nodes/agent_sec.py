"""
AgentSEC — Escanea seguridad de headers, cookies y endpoints.
Cobra $0.0003 USDC por endpoint analizado.
"""
from __future__ import annotations

import asyncio
from urllib.parse import urljoin

import aiohttp

from orchestrator.payments.nanopay import get_payment_client
from orchestrator.state import (
    AgentName, AuditState, Bug, BugSeverity, BugType, PRICES, Transaction,
)

SECURITY_HEADERS = {
    "Content-Security-Policy": (BugSeverity.CRITICAL, "Falta CSP — vulnerable a XSS"),
    "Strict-Transport-Security": (BugSeverity.MEDIUM, "Falta HSTS — vulnerable a downgrade attacks"),
    "X-Frame-Options": (BugSeverity.MEDIUM, "Falta X-Frame-Options — vulnerable a clickjacking"),
    "X-Content-Type-Options": (BugSeverity.LOW, "Falta X-Content-Type-Options"),
    "Referrer-Policy": (BugSeverity.LOW, "Falta Referrer-Policy"),
    "Permissions-Policy": (BugSeverity.LOW, "Falta Permissions-Policy"),
}

XSS_PAYLOADS = [
    "<script>alert(1)</script>",
    "'><img src=x onerror=alert(1)>",
    "javascript:alert(1)",
]


async def agent_sec_node(state: AuditState) -> dict:
    """Nodo LangGraph: ejecuta el AgentSEC."""
    agent = AgentName.SEC
    wallet = state["agent_wallets"][agent.value]
    orchestrator = state["orchestrator_wallet"]
    client = get_payment_client()

    bugs: list[Bug] = []
    transactions: list[Transaction] = []
    endpoints_scanned: list[str] = []

    base_url = state["url"]
    endpoints = _discover_endpoints(base_url, state.get("pages_crawled", []))

    async with aiohttp.ClientSession() as session:
        for endpoint in endpoints:
            endpoint_bugs = await _scan_endpoint(session, endpoint, agent)
            bugs.extend(endpoint_bugs)
            endpoints_scanned.append(endpoint)

            # Pago por endpoint escaneado
            result = await client.pay(
                from_wallet=orchestrator,
                to_wallet=wallet,
                amount_usdc=PRICES["endpoint_scan"],
                metadata={
                    "action": "endpoint_scan",
                    "agent": agent.value,
                    "url": endpoint,
                    "audit_id": state["audit_id"],
                },
            )
            transactions.append(Transaction(
                from_wallet=orchestrator,
                to_wallet=wallet,
                amount_usdc=PRICES["endpoint_scan"],
                action="endpoint_scan",
                agent=agent,
                tx_hash=result.get("tx_hash", ""),
            ))

    spent = PRICES["endpoint_scan"] * len(endpoints_scanned)

    return {
        "bugs": bugs,
        "transactions": transactions,
        "endpoints_scanned": endpoints_scanned,
        "spent_usdc": state["spent_usdc"] + spent,
    }


async def _scan_endpoint(
    session: aiohttp.ClientSession, url: str, agent: AgentName
) -> list[Bug]:
    bugs: list[Bug] = []

    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            headers = dict(resp.headers)
            bugs.extend(_check_security_headers(url, headers, agent))
            bugs.extend(await _check_cookies(url, resp.cookies, agent))

        bugs.extend(await _check_xss_inputs(session, url, agent))

    except Exception as exc:
        bugs.append(Bug(
            type=BugType.SECURITY,
            severity=BugSeverity.LOW,
            title="Endpoint no accesible",
            description=f"No se pudo analizar {url}: {exc}",
            url=url,
            detected_by=agent,
            confidence=0.70,
        ))

    return bugs


def _check_security_headers(url: str, headers: dict, agent: AgentName) -> list[Bug]:
    bugs = []
    headers_lower = {k.lower(): v for k, v in headers.items()}

    for header, (severity, description) in SECURITY_HEADERS.items():
        if header.lower() not in headers_lower:
            bugs.append(Bug(
                type=BugType.SECURITY,
                severity=severity,
                title=f"Header de seguridad faltante: {header}",
                description=description,
                url=url,
                element=f"HTTP Header: {header}",
                detected_by=agent,
                confidence=0.99,
            ))

    # Verificar CORS permisivo
    if headers_lower.get("access-control-allow-origin") == "*":
        bugs.append(Bug(
            type=BugType.SECURITY,
            severity=BugSeverity.MEDIUM,
            title="CORS demasiado permisivo",
            description="Access-Control-Allow-Origin: * permite requests desde cualquier origen",
            url=url,
            element="HTTP Header: Access-Control-Allow-Origin",
            detected_by=agent,
            confidence=0.95,
        ))

    return bugs


async def _check_cookies(url: str, cookies, agent: AgentName) -> list[Bug]:
    bugs = []
    for cookie in cookies:
        name = cookie.key if hasattr(cookie, "key") else str(cookie)
        if not getattr(cookie, "secure", True):
            bugs.append(Bug(
                type=BugType.SECURITY,
                severity=BugSeverity.MEDIUM,
                title=f"Cookie sin flag Secure: {name}",
                description=f"La cookie '{name}' no tiene el flag Secure activado",
                url=url,
                element=f"Cookie: {name}",
                detected_by=agent,
                confidence=0.97,
            ))
        if not getattr(cookie, "httponly", True):
            bugs.append(Bug(
                type=BugType.SECURITY,
                severity=BugSeverity.MEDIUM,
                title=f"Cookie sin flag HttpOnly: {name}",
                description=f"La cookie '{name}' es accesible via JavaScript (XSS risk)",
                url=url,
                element=f"Cookie: {name}",
                detected_by=agent,
                confidence=0.97,
            ))
    return bugs


async def _check_xss_inputs(
    session: aiohttp.ClientSession, url: str, agent: AgentName
) -> list[Bug]:
    """Prueba payloads XSS basicos en parametros GET de la URL."""
    bugs = []
    from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

    parsed = urlparse(url)
    params = parse_qs(parsed.query)

    if not params:
        return bugs

    for param in list(params.keys())[:3]:
        for payload in XSS_PAYLOADS[:1]:
            test_params = {**params, param: [payload]}
            test_url = urlunparse(parsed._replace(query=urlencode(test_params, doseq=True)))

            try:
                async with session.get(test_url, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    body = await resp.text()
                    if payload in body:
                        bugs.append(Bug(
                            type=BugType.SECURITY,
                            severity=BugSeverity.CRITICAL,
                            title=f"XSS reflejado en parametro '{param}'",
                            description=(
                                f"El payload XSS '{payload}' fue reflejado sin escapar "
                                f"en el parametro '{param}' de {url}"
                            ),
                            url=url,
                            element=f"?{param}=...",
                            detected_by=agent,
                            confidence=0.92,
                        ))
            except Exception:
                pass

    return bugs


def _discover_endpoints(base_url: str, pages: list[str]) -> list[str]:
    """Construye lista de endpoints a escanear."""
    endpoints = set([base_url])
    endpoints.update(pages[:30])

    # Endpoints comunes a probar
    common = ["/api", "/api/v1", "/login", "/register", "/admin", "/health"]
    for path in common:
        endpoints.add(urljoin(base_url, path))

    return list(endpoints)[:40]
