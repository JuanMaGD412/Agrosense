import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .config import config_from_payload
from .service import AgroSenseService

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
service = AgroSenseService()


class RequestHandler(BaseHTTPRequestHandler):
    server_version = "AgroSense/1.0"

    def log_message(self, fmt, *args):
        print(f"[{self.log_date_time_string()}] {fmt % args}")

    def _json(self, data, status=200, headers=None):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        size = int(self.headers.get("Content-Length", "0"))
        if size > 1_000_000:
            raise ValueError("El cuerpo supera el límite de 1 MB.")
        return json.loads(self.rfile.read(size) or b"{}")

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/stream":
            return self._stream()
        if parsed.path == "/api/health":
            return self._json({"status": "ok", "app": "AgroSense"})
        relative = "index.html" if parsed.path == "/" else parsed.path.lstrip("/")
        target = (STATIC / relative).resolve()
        if STATIC.resolve() not in target.parents or not target.is_file():
            return self._json({"error": "No encontrado"}, 404)
        data = target.read_bytes()
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or target.suffix == ".js":
            content_type += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        try:
            payload = self._body()
            route = urlparse(self.path).path
            if route == "/api/generate":
                config = config_from_payload(payload)
                result = service.generate_json(config)
                return self._json(result, headers={"Content-Disposition": 'attachment; filename="agrosense_datos.json"'})
            if route == "/api/live/start":
                config = config_from_payload(payload)
                speed = max(250, min(10000, int(payload.get("speed_ms", 1500))))
                session_id = service.start_session(config, speed)
                return self._json({"session_id": session_id, "status": "running"})
            if route == "/api/live/stop":
                stopped = service.stop_session(str(payload.get("session_id", "")))
                return self._json({"status": "stopped" if stopped else "not_found"})
            if route == "/api/ingest":
                return self._json({"reading": service.ingest(payload), "status": "accepted"}, 202)
            return self._json({"error": "Ruta no encontrada"}, 404)
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return self._json({"error": str(exc)}, 400)

    def _stream(self):
        queue, initial = service.subscribe()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        try:
            for item in initial:
                if item.get("_event") in {"session", "complete"}:
                    self.wfile.write(f"event: {item['_event']}\ndata: {json.dumps(item, ensure_ascii=False)}\n\n".encode("utf-8"))
                    if item.get("_event") == "complete":
                        self.wfile.flush()
                        return
                    continue
                self.wfile.write(f"data: {json.dumps(item, ensure_ascii=False)}\n\n".encode("utf-8"))
            while True:
                if queue:
                    item = queue.popleft()
                    if item.get("_event") in {"session", "complete"}:
                        self.wfile.write(f"event: {item['_event']}\ndata: {json.dumps(item, ensure_ascii=False)}\n\n".encode("utf-8"))
                        self.wfile.flush()
                        if item.get("_event") == "complete":
                            return
                        continue
                    self.wfile.write(f"data: {json.dumps(item, ensure_ascii=False)}\n\n".encode("utf-8"))
                    self.wfile.flush()
                else:
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
                    self.server._stream_wakeup.wait(0.8)
                    self.server._stream_wakeup.clear()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            service.unsubscribe(queue)


class AgroSenseHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    _stream_wakeup = __import__("threading").Event()


def run(host="127.0.0.1", port=8000):
    server = AgroSenseHTTPServer((host, port), RequestHandler)
    print(f"AgroSense disponible en http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrando AgroSense...")
    finally:
        server.server_close()
