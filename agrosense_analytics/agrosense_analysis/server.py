import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .service import AnalyticsService

ROOT=Path(__file__).resolve().parent.parent
STATIC=ROOT/"static"
service=AnalyticsService()


class Handler(BaseHTTPRequestHandler):
    server_version="AgroSenseAnalytics/1.0"

    def log_message(self, fmt, *args):
        print(f"[{self.log_date_time_string()}] {fmt % args}")

    def send_json(self, data, status=200):
        body=json.dumps(data,ensure_ascii=False).encode("utf-8")
        self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(body)

    def body(self):
        size=int(self.headers.get("Content-Length","0"))
        if size>150_000_000: raise ValueError("El archivo supera el límite de 150 MB.")
        return json.loads(self.rfile.read(size) or b"{}")

    def do_GET(self):
        path=urlparse(self.path).path
        if path=="/api/health": return self.send_json({"status":"ok","app":"AgroSense Analytics"})
        if path=="/api/status": return self.send_json(service.status())
        if path=="/api/live/stream": return self.stream()
        relative="index.html" if path=="/" else path.lstrip("/")
        target=(STATIC/relative).resolve()
        if STATIC.resolve() not in target.parents or not target.is_file(): return self.send_json({"error":"No encontrado"},404)
        content_type=mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or target.suffix==".js": content_type+="; charset=utf-8"
        data=target.read_bytes();self.send_response(200);self.send_header("Content-Type",content_type);self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(data)

    def do_POST(self):
        try:
            payload=self.body();route=urlparse(self.path).path
            if route=="/api/analyze/json":
                rows=payload.get("readings",payload.get("data",[]))
                if not isinstance(rows,list): raise ValueError("El JSON debe contener una lista 'readings'.")
                return self.send_json(service.analyze_json(rows,int(payload.get("seed",42)),payload.get("metadata")))
            if route=="/api/analyze/live":
                return self.send_json(service.analyze_live(int(payload.get("seed",42))))
            if route=="/api/live/connect":
                url=str(payload.get("simulator_url","http://127.0.0.1:8000"))
                return self.send_json(service.connect_live(url))
            if route=="/api/live/disconnect":
                service.disconnect_live();return self.send_json({"status":"disconnected"})
            return self.send_json({"error":"Ruta no encontrada"},404)
        except (ValueError,TypeError,json.JSONDecodeError) as exc:
            return self.send_json({"error":str(exc)},400)
        except Exception as exc:
            return self.send_json({"error":f"No se pudo completar la operación: {exc}"},502)

    def stream(self):
        queue=service.subscribe()
        self.send_response(200);self.send_header("Content-Type","text/event-stream; charset=utf-8");self.send_header("Cache-Control","no-cache");self.send_header("Connection","keep-alive");self.send_header("X-Accel-Buffering","no");self.end_headers()
        try:
            while True:
                if queue:
                    event=queue.popleft();self.wfile.write(f"data: {json.dumps(event,ensure_ascii=False)}\n\n".encode("utf-8"));self.wfile.flush()
                else:
                    self.wfile.write(b": keepalive\n\n");self.wfile.flush();self.server.stream_wakeup.wait(0.7);self.server.stream_wakeup.clear()
        except (BrokenPipeError,ConnectionResetError,OSError): pass
        finally: service.unsubscribe(queue)


class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        import threading
        self.stream_wakeup=threading.Event()


def run(host="127.0.0.1",port=8100):
    server=Server((host,port),Handler)
    print(f"AgroSense Analytics disponible en http://{host}:{port}")
    print("Conecta con AgroSense Generator en http://127.0.0.1:8000 o carga un archivo JSON.")
    try: server.serve_forever()
    except KeyboardInterrupt: print("\nCerrando AgroSense Analytics...")
    finally: server.server_close()
