"""Script de prueba rapida: inicia demo app + corre auditoria."""
import asyncio
import http.server
import os
import threading

DEMO_DIR = os.path.join(os.path.dirname(__file__), "demo_app")
PORT = 3001

def start_demo_server():
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=DEMO_DIR, **kwargs)
        def end_headers(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            super().end_headers()
        def log_message(self, *args): pass

    with http.server.HTTPServer(("", PORT), Handler) as httpd:
        httpd.serve_forever()

async def main():
    # Iniciar servidor de demo en hilo secundario
    t = threading.Thread(target=start_demo_server, daemon=True)
    t.start()
    await asyncio.sleep(0.5)
    print(f"Demo app corriendo en http://localhost:{PORT}")

    from orchestrator.graph import run_audit
    from orchestrator.state import PaymentMode

    print("Iniciando auditoria con PAYMENT_MODE=mock...\n")

    result = await run_audit(
        url=f"http://localhost:{PORT}/pages/index.html",
        budget_usdc=0.5,
        payment_mode=PaymentMode.MOCK,
    )

    report = result.get("report")
    if report:
        print("=" * 50)
        print("AUDITORIA COMPLETADA")
        print("=" * 50)
        print(f"  Bugs encontrados:  {report.bugs_found}")
        print(f"  Bugs verificados:  {report.bugs_verified}")
        print(f"  Transacciones:     {report.total_transactions}")
        print(f"  Costo total:       ${report.total_spent_usdc:.4f} USDC")
        print(f"  Paginas crawleadas:{report.total_pages}")
        print(f"  Endpoints:         {report.total_endpoints}")
        if report.bugs_by_severity:
            print(f"  Por severidad:     {report.bugs_by_severity}")

        if report.bugs:
            print("\nBugs detectados:")
            for b in report.bugs[:8]:
                print(f"  [{b['severity']:8}] {b['title']}")

        if report.transactions:
            print(f"\nUltimas 5 transacciones:")
            for tx in report.transactions[-5:]:
                print(f"  {tx['action']:20} ${tx['amount_usdc']:.4f} USDC  [{tx['agent']}]  {tx['tx_hash'][:20]}...")

        print("\nTest EXITOSO")
    else:
        print("ERROR:", result.get("error"))

if __name__ == "__main__":
    asyncio.run(main())
