"""
AgentUI — Navega la app con Playwright y detecta bugs de interfaz.
Cobra $0.0001 USDC por pagina crawleada.
"""
from __future__ import annotations

import asyncio
import base64
from urllib.parse import urljoin, urlparse

from playwright.async_api import async_playwright, Page, Browser

from orchestrator.payments.nanopay import get_payment_client
from orchestrator.state import (
    AgentName, AuditState, Bug, BugSeverity, BugType, PRICES, Transaction,
)

MAX_PAGES = 50
MAX_DEPTH = 3


async def agent_ui_node(state: AuditState) -> dict:
    """Nodo LangGraph: ejecuta el AgentUI y retorna bugs + transacciones."""
    agent = AgentName.UI
    wallet = state["agent_wallets"][agent.value]
    orchestrator = state["orchestrator_wallet"]
    client = get_payment_client()

    bugs: list[Bug] = []
    transactions: list[Transaction] = []
    pages_crawled: list[str] = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        visited: set[str] = set()

        await _crawl(
            browser=browser,
            url=state["url"],
            base_url=state["url"],
            visited=visited,
            depth=0,
            bugs=bugs,
            transactions=transactions,
            pages_crawled=pages_crawled,
            client=client,
            orchestrator=orchestrator,
            agent_wallet=wallet,
            agent=agent,
            audit_id=state["audit_id"],
            budget_remaining=state["budget_usdc"] - state["spent_usdc"],
        )

        await browser.close()

    spent = PRICES["page_crawl"] * len(pages_crawled)

    return {
        "bugs": bugs,
        "transactions": transactions,
        "pages_crawled": pages_crawled,
        "spent_usdc": state["spent_usdc"] + spent,
    }


async def _crawl(
    browser: Browser,
    url: str,
    base_url: str,
    visited: set[str],
    depth: int,
    bugs: list[Bug],
    transactions: list[Transaction],
    pages_crawled: list[str],
    client,
    orchestrator: str,
    agent_wallet: str,
    agent: AgentName,
    audit_id: str,
    budget_remaining: float,
) -> None:
    """Crawl recursivo limitado a MAX_PAGES y MAX_DEPTH."""
    if (
        url in visited
        or len(pages_crawled) >= MAX_PAGES
        or depth > MAX_DEPTH
        or budget_remaining <= 0
    ):
        return

    visited.add(url)

    page = await browser.new_page()
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=15_000)
        await page.wait_for_timeout(500)

        # ── Pago por pagina crawleada ───────────────────────
        result = await client.pay(
            from_wallet=orchestrator,
            to_wallet=agent_wallet,
            amount_usdc=PRICES["page_crawl"],
            metadata={"action": "page_crawl", "agent": agent.value, "url": url, "audit_id": audit_id},
        )
        transactions.append(Transaction(
            from_wallet=orchestrator,
            to_wallet=agent_wallet,
            amount_usdc=PRICES["page_crawl"],
            action="page_crawl",
            agent=agent,
            tx_hash=result.get("tx_hash", ""),
        ))
        pages_crawled.append(url)
        budget_remaining -= PRICES["page_crawl"]

        # ── Deteccion de bugs ───────────────────────────────
        page_bugs = await _detect_bugs(page, url, agent)
        bugs.extend(page_bugs)

        # ── Descubrir links internos ────────────────────────
        links = await page.eval_on_selector_all(
            "a[href]",
            "els => els.map(e => e.href)",
        )
        internal = _filter_internal(links, base_url)

        await page.close()

        # Crawl recursivo
        for link in internal:
            await _crawl(
                browser=browser,
                url=link,
                base_url=base_url,
                visited=visited,
                depth=depth + 1,
                bugs=bugs,
                transactions=transactions,
                pages_crawled=pages_crawled,
                client=client,
                orchestrator=orchestrator,
                agent_wallet=agent_wallet,
                agent=agent,
                audit_id=audit_id,
                budget_remaining=budget_remaining,
            )

    except Exception as exc:
        await page.close()
        bugs.append(Bug(
            type=BugType.UI,
            severity=BugSeverity.MEDIUM,
            title="Pagina no carga",
            description=f"Error al cargar {url}: {exc}",
            url=url,
            detected_by=agent,
            confidence=0.95,
        ))


async def _detect_bugs(page: Page, url: str, agent: AgentName) -> list[Bug]:
    """Detecta bugs de UI en la pagina actual."""
    bugs: list[Bug] = []

    # 1. Links rotos (404)
    broken = await _check_broken_links(page, url)
    bugs.extend(broken)

    # 2. Imagenes sin alt
    missing_alt = await page.eval_on_selector_all(
        "img:not([alt])",
        "els => els.map(e => e.src)",
    )
    for src in missing_alt[:5]:
        bugs.append(Bug(
            type=BugType.UI,
            severity=BugSeverity.LOW,
            title="Imagen sin atributo alt",
            description=f"La imagen {src} no tiene atributo alt (accesibilidad)",
            url=url,
            element=f"img[src='{src[:60]}']",
            detected_by=agent,
            confidence=0.99,
        ))

    # 3. Formularios sin action ni method
    bad_forms = await page.eval_on_selector_all(
        "form:not([action])",
        "els => els.length",
    )
    if bad_forms:
        bugs.append(Bug(
            type=BugType.UI,
            severity=BugSeverity.MEDIUM,
            title="Formulario sin action definido",
            description=f"Se encontraron {bad_forms} formularios sin atributo action en {url}",
            url=url,
            element="form:not([action])",
            detected_by=agent,
            confidence=0.90,
        ))

    # 4. Errores de consola JavaScript
    console_errors: list[str] = []

    def on_console(msg):
        if msg.type == "error":
            console_errors.append(msg.text)

    page.on("console", on_console)
    await page.wait_for_timeout(200)

    for err in console_errors[:3]:
        bugs.append(Bug(
            type=BugType.UI,
            severity=BugSeverity.MEDIUM,
            title="Error de consola JavaScript",
            description=err[:300],
            url=url,
            detected_by=agent,
            confidence=0.85,
        ))

    # 5. Screenshot si hay bugs criticos
    if any(b.severity == BugSeverity.CRITICAL for b in bugs):
        screenshot = await page.screenshot(full_page=True)
        b64 = base64.b64encode(screenshot).decode()
        for b in bugs:
            if b.severity == BugSeverity.CRITICAL:
                b.screenshot_b64 = b64

    return bugs


async def _check_broken_links(page: Page, url: str) -> list[Bug]:
    """Verifica si los links de la pagina retornan 404."""
    import httpx

    links = await page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
    bugs = []

    async with httpx.AsyncClient(follow_redirects=True, timeout=5) as http:
        tasks = [_check_link(http, link) for link in links[:20]]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    for link, status in zip(links[:20], results):
        if isinstance(status, int) and status == 404:
            bugs.append(Bug(
                type=BugType.UI,
                severity=BugSeverity.MEDIUM,
                title="Link roto (404)",
                description=f"El link {link} retorna 404",
                url=url,
                element=f"a[href='{link[:60]}']",
                detected_by=AgentName.UI,
                confidence=0.98,
            ))

    return bugs


async def _check_link(client, url: str) -> int:
    try:
        resp = await client.head(url)
        return resp.status_code
    except Exception:
        return 0


def _filter_internal(links: list[str], base_url: str) -> list[str]:
    """Filtra solo links del mismo dominio."""
    base = urlparse(base_url)
    result = []
    for link in links:
        try:
            parsed = urlparse(link)
            if parsed.netloc == base.netloc and parsed.scheme in ("http", "https"):
                result.append(link)
        except Exception:
            pass
    return list(set(result))
