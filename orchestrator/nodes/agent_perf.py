"""
AgentPERF — Mide rendimiento y Web Vitals usando Playwright.
Cobra $0.0002 USDC por pagina analizada.
No depende de Lighthouse — usa la Performance API del browser.
"""
from __future__ import annotations

from playwright.async_api import async_playwright

from orchestrator.payments.nanopay import get_payment_client
from orchestrator.state import (
    AgentName, AuditState, Bug, BugSeverity, BugType, PRICES, Transaction,
)

# Umbrales de Web Vitals (Core Web Vitals 2024)
THRESHOLDS = {
    "lcp_ms": {"good": 2500, "poor": 4000},       # Largest Contentful Paint
    "cls": {"good": 0.1, "poor": 0.25},            # Cumulative Layout Shift
    "fid_ms": {"good": 100, "poor": 300},          # First Input Delay (approx)
    "fcp_ms": {"good": 1800, "poor": 3000},        # First Contentful Paint
    "ttfb_ms": {"good": 800, "poor": 1800},        # Time to First Byte
    "load_ms": {"good": 3000, "poor": 6000},       # Total load time
}


async def agent_perf_node(state: AuditState) -> dict:
    """Nodo LangGraph: ejecuta el AgentPERF."""
    agent = AgentName.PERF
    wallet = state["agent_wallets"][agent.value]
    orchestrator = state["orchestrator_wallet"]
    client = get_payment_client()

    bugs: list[Bug] = []
    transactions: list[Transaction] = []
    pages = list(set([state["url"]] + state.get("pages_crawled", [])[:10]))

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)

        for url in pages:
            page_bugs, metrics = await _analyze_page(browser, url, agent)
            bugs.extend(page_bugs)

            result = await client.pay(
                from_wallet=orchestrator,
                to_wallet=wallet,
                amount_usdc=PRICES["perf_analysis"],
                metadata={
                    "action": "perf_analysis",
                    "agent": agent.value,
                    "url": url,
                    "audit_id": state["audit_id"],
                    "metrics": metrics,
                },
            )
            transactions.append(Transaction(
                from_wallet=orchestrator,
                to_wallet=wallet,
                amount_usdc=PRICES["perf_analysis"],
                action="perf_analysis",
                agent=agent,
                tx_hash=result.get("tx_hash", ""),
            ))

        await browser.close()

    spent = PRICES["perf_analysis"] * len(pages)

    return {
        "bugs": bugs,
        "transactions": transactions,
        "spent_usdc": state["spent_usdc"] + spent,
    }


async def _analyze_page(browser, url: str, agent: AgentName) -> tuple[list[Bug], dict]:
    page = await browser.new_page()
    bugs: list[Bug] = []
    metrics: dict = {}

    try:
        # Iniciar medicion
        await page.goto(url, wait_until="networkidle", timeout=30_000)

        # Extraer metricas via Performance API del browser
        metrics = await page.evaluate("""() => {
            const nav = performance.getEntriesByType('navigation')[0];
            const paint = performance.getEntriesByType('paint');
            const fcp = paint.find(p => p.name === 'first-contentful-paint');

            // Layout Instability (CLS aproximado)
            let cls = 0;
            const observer = new PerformanceObserver(() => {});

            return {
                ttfb_ms: nav ? Math.round(nav.responseStart - nav.requestStart) : null,
                fcp_ms: fcp ? Math.round(fcp.startTime) : null,
                load_ms: nav ? Math.round(nav.loadEventEnd - nav.startTime) : null,
                dom_elements: document.querySelectorAll('*').length,
                images_count: document.querySelectorAll('img').length,
                scripts_count: document.querySelectorAll('script').length,
            };
        }""")

        # Evaluar metricas contra umbrales
        bugs.extend(_evaluate_metrics(metrics, url, agent))

        # Detectar recursos pesados
        resources = await page.evaluate("""() => {
            return performance.getEntriesByType('resource')
                .filter(r => r.transferSize > 500000)
                .map(r => ({name: r.name, size_kb: Math.round(r.transferSize / 1024)}))
                .slice(0, 5);
        }""")

        for res in resources:
            bugs.append(Bug(
                type=BugType.PERFORMANCE,
                severity=BugSeverity.MEDIUM,
                title=f"Recurso pesado: {res['size_kb']}KB",
                description=f"El recurso {res['name'][:80]} pesa {res['size_kb']}KB (recomendado < 500KB)",
                url=url,
                element=res["name"][:80],
                detected_by=agent,
                confidence=0.90,
            ))

    except Exception as exc:
        bugs.append(Bug(
            type=BugType.PERFORMANCE,
            severity=BugSeverity.LOW,
            title="No se pudo medir rendimiento",
            description=f"Error al analizar {url}: {exc}",
            url=url,
            detected_by=agent,
            confidence=0.60,
        ))
    finally:
        await page.close()

    return bugs, metrics


def _evaluate_metrics(metrics: dict, url: str, agent: AgentName) -> list[Bug]:
    bugs = []

    checks = [
        ("ttfb_ms", "TTFB (Time to First Byte)", BugSeverity.MEDIUM),
        ("fcp_ms", "FCP (First Contentful Paint)", BugSeverity.MEDIUM),
        ("load_ms", "Tiempo de carga total", BugSeverity.CRITICAL),
    ]

    for key, label, severity in checks:
        value = metrics.get(key)
        if value is None:
            continue

        threshold = THRESHOLDS.get(key)
        if not threshold:
            continue

        if value > threshold["poor"]:
            bugs.append(Bug(
                type=BugType.PERFORMANCE,
                severity=severity,
                title=f"{label} muy alto: {value}ms",
                description=(
                    f"{label} es {value}ms (poor > {threshold['poor']}ms). "
                    f"Impacta negativamente el Core Web Vitals."
                ),
                url=url,
                detected_by=agent,
                confidence=0.95,
            ))
        elif value > threshold["good"]:
            bugs.append(Bug(
                type=BugType.PERFORMANCE,
                severity=BugSeverity.LOW,
                title=f"{label} mejorable: {value}ms",
                description=f"{label} es {value}ms (recomendado < {threshold['good']}ms).",
                url=url,
                detected_by=agent,
                confidence=0.85,
            ))

    # DOM excesivo
    dom = metrics.get("dom_elements", 0)
    if dom > 1500:
        bugs.append(Bug(
            type=BugType.PERFORMANCE,
            severity=BugSeverity.MEDIUM,
            title=f"DOM excesivo: {dom} elementos",
            description=f"El DOM tiene {dom} elementos (recomendado < 1500). Impacta rendimiento de render.",
            url=url,
            detected_by=agent,
            confidence=0.88,
        ))

    return bugs
