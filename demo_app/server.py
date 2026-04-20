"""
Servidor HTTP simple para la demo_app buggy.
Corre en http://localhost:3001
Uso: python server.py
"""
import http.server
import os

PORT = 3001
DIRECTORY = os.path.dirname(os.path.abspath(__file__))


class DemoHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def end_headers(self):
        # Sin headers de seguridad — intencionalmente para que AgentSEC los detecte
        # NO agregar: Content-Security-Policy, HSTS, X-Frame-Options, etc.
        self.send_header("Access-Control-Allow-Origin", "*")  # CORS permisivo
        super().end_headers()

    def log_message(self, format, *args):
        pass  # silenciar logs del servidor


if __name__ == "__main__":
    os.chdir(DIRECTORY)
    with http.server.HTTPServer(("", PORT), DemoHandler) as httpd:
        print(f"Demo app corriendo en http://localhost:{PORT}")
        print(f"Paginas disponibles:")
        print(f"  http://localhost:{PORT}/pages/index.html")
        print(f"  http://localhost:{PORT}/pages/login.html")
        print(f"  http://localhost:{PORT}/pages/products.html")
        print(f"  http://localhost:{PORT}/pages/checkout.html")
        print(f"\nBugs intencionalmente plantados: 25+")
        print(f"Presiona Ctrl+C para detener.\n")
        httpd.serve_forever()
