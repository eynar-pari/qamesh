"""
AgentLOGIC — Usa Claude (claude-sonnet-4-6) para razonar sobre
flujos de negocio y detectar inconsistencias logicas.
Cobra $0.001 USDC por flujo evaluado.
"""
from __future__ import annotations

import json
import os

import anthropic
from playwright.async_api import async_playwright

from orchestrator.payments.nanopay import get_payment_client
from orchestrator.state import (
    AgentName, AuditState, Bug, BugSeverity, BugType, PRICES, Transaction,
)

CLAUDE_MODEL = "claude-sonnet-4-6"

ANALYSIS_PROMPT = """Eres un agente QA experto analizando una aplicacion web.
Se te proporciona el HTML de una pagina y la URL.

Tu tarea: identificar bugs de LOGICA DE NEGOCIO. Busca:
- Formularios sin validacion visible (campos requeridos sin indicador, email sin formato, etc.)
- Flujos de checkout incompletos (sin precio, sin boton de pago, sin resumen)
- Contenido contradictorio o inconsistente
- Textos de placeholder sin reemplazar ("Lorem ipsum", "TODO", "FIXME", "[TBD]")
- Funcionalidades rotas segun el contexto de negocio
- Flujos de autenticacion con problemas logicos

Responde SOLO con un JSON valido (sin markdown) con este esquema exacto:
{
  "bugs": [
    {
      "title": "titulo corto del bug",
      "description": "descripcion detallada y accionable",
      "severity": "LOW|MEDIUM|CRITICAL",
      "element": "selector CSS o descripcion del elemento afectado",
      "confidence": 0.0
    }
  ]
}

Si no hay bugs de logica, responde: {"bugs": []}
"""


async def agent_logic_node(state: AuditState) -> dict:
    """Nodo LangGraph: ejecuta el AgentLOGIC con Claude."""
    agent = AgentName.LOGIC
    wallet = state["agent_wallets"][agent.value]
    orchestrator = state["orchestrator_wallet"]
    client = get_payment_client()

    bugs: list[Bug] = []
    transactions: list[Transaction] = []

    pages = list(set([state["url"]] + state.get("pages_crawled", [])[:8]))

    claude = anthropic.AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)

        for url in pages:
            page_bugs = await _analyze_flow(browser, url, claude, agent)
            bugs.extend(page_bugs)

            result = await client.pay(
                from_wallet=orchestrator,
                to_wallet=wallet,
                amount_usdc=PRICES["logic_eval"],
                metadata={
                    "action": "logic_eval",
                    "agent": agent.value,
                    "url": url,
                    "audit_id": state["audit_id"],
                    "bugs_found": len(page_bugs),
                },
            )
            transactions.append(Transaction(
                from_wallet=orchestrator,
                to_wallet=wallet,
                amount_usdc=PRICES["logic_eval"],
                action="logic_eval",
                agent=agent,
                tx_hash=result.get("tx_hash", ""),
            ))

        await browser.close()

    spent = PRICES["logic_eval"] * len(pages)

    return {
        "bugs": bugs,
        "transactions": transactions,
        "spent_usdc": state["spent_usdc"] + spent,
    }


async def _analyze_flow(browser, url: str, claude, agent: AgentName) -> list[Bug]:
    """Extrae HTML de la pagina y pide a Claude que analice los flujos."""
    page = await browser.new_page()
    bugs: list[Bug] = []

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=15_000)
        await page.wait_for_timeout(500)

        # Extraer HTML limpio (sin scripts ni estilos para reducir tokens)
        html = await page.evaluate("""() => {
            const clone = document.body.cloneNode(true);
            clone.querySelectorAll('script, style, svg, canvas').forEach(el => el.remove());
            return clone.innerText.slice(0, 8000);
        }""")

        if not html.strip():
            return bugs

        # Llamar a Claude
        response = await claude.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=1024,
            messages=[
                {
                    "role": "user",
                    "content": f"URL: {url}\n\nContenido de la pagina:\n{html}",
                }
            ],
            system=ANALYSIS_PROMPT,
        )

        raw = response.content[0].text.strip()

        # Parsear respuesta JSON de Claude
        data = json.loads(raw)
        severity_map = {
            "LOW": BugSeverity.LOW,
            "MEDIUM": BugSeverity.MEDIUM,
            "CRITICAL": BugSeverity.CRITICAL,
        }

        for item in data.get("bugs", []):
            bugs.append(Bug(
                type=BugType.LOGIC,
                severity=severity_map.get(item.get("severity", "LOW"), BugSeverity.LOW),
                title=item.get("title", "Bug logico detectado"),
                description=item.get("description", ""),
                url=url,
                element=item.get("element", ""),
                detected_by=agent,
                confidence=float(item.get("confidence", 0.8)),
            ))

    except json.JSONDecodeError:
        pass  # Claude retorno algo inesperado — ignorar silenciosamente
    except Exception as exc:
        bugs.append(Bug(
            type=BugType.LOGIC,
            severity=BugSeverity.LOW,
            title="Error en analisis logico",
            description=f"AgentLOGIC no pudo analizar {url}: {exc}",
            url=url,
            detected_by=agent,
            confidence=0.50,
        ))
    finally:
        await page.close()

    return bugs
