"""Local private browser runner. Start with python scripts/local_radar.py."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import threading
import webbrowser
from functools import partial
from india_collect import run_scan
from package_pages import main as package
ROOT=Path(__file__).resolve().parents[1]
HOST="127.0.0.1"; PORT=8765
ORIGIN=f"http://{HOST}:{PORT}"
lock=threading.Lock()
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ROOT/"_site"),**kw)
    def end_headers(self):
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Cache-Control","no-store")
        super().end_headers()
    def do_GET(self):
        if self.headers.get("Host")!=f"{HOST}:{PORT}": self.send_error(403); return
        if self.path=="/api/health":
            self.send_response(200);self.send_header("Content-Type","application/json");self.end_headers();self.wfile.write(b'{"local":true}');return
        super().do_GET()
    def do_POST(self):
        if self.path!="/api/search" or self.headers.get("Host")!=f"{HOST}:{PORT}" or self.headers.get("Origin")!=ORIGIN or self.headers.get("X-Radar-Request")!="1":
            self.send_error(403);return
        if not lock.acquire(blocking=False): self.send_error(409,"Search already running");return
        try:
            data=run_scan(); package()
            payload=json.dumps(data).encode()
            self.send_response(200);self.send_header("Content-Type","application/json");self.end_headers();self.wfile.write(payload)
        except Exception as e:
            self.send_error(500,"Search failed; previous records retained")
        finally: lock.release()
if __name__=="__main__":
    package()
    server=ThreadingHTTPServer((HOST,PORT),Handler)
    print("Career Radar private local runner:",ORIGIN)
    webbrowser.open(ORIGIN)
    server.serve_forever()
