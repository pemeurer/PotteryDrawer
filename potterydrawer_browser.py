"""PotteryDrawer starten:  python potterydrawer_browser.py

Startet einen kleinen lokalen Server (nur auf diesem Rechner erreichbar) und öffnet
das Zeichenprogramm – in einem eigenen Fenster, falls `pywebview` installiert ist
(pip install pywebview), sonst im Standardbrowser.
Der feste Port sorgt dafür, dass die automatische Zwischenspeicherung erhalten bleibt.
"""
import functools
import http.server
import socket
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PORTS = [8765, 8766, 8767, 8768]


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # Konsole ruhig halten
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def port_in_use(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def main() -> None:
    server = None
    for port in PORTS:
        if port_in_use(port):
            continue
        try:
            server = http.server.ThreadingHTTPServer(
                ("127.0.0.1", port), functools.partial(Handler, directory=str(ROOT)))
            break
        except OSError:
            continue
    if server is None:
        sys.exit("Kein freier Port gefunden (8765–8768). Läuft das Programm schon?")

    url = f"http://127.0.0.1:{server.server_address[1]}/index.html"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("PotteryDrawer läuft:", url)

    try:
        import webview  # type: ignore
    except ImportError:
        webbrowser.open(url)
        print("Dieses Fenster offen lassen. Beenden mit Strg+C.")
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass
    else:
        webview.create_window("PotteryDrawer", url, width=1500, height=950)
        webview.start()
    server.shutdown()


if __name__ == "__main__":
    main()
