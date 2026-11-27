"""Connects to the local AgroSense generator's HTTP and SSE interface."""
import json
import threading
import urllib.error
import urllib.request


class SimulatorClient:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")
        self.session_id = None
        self.stop_event = threading.Event()
        self.response = None

    def connect(self):
        self.stop_event.clear()

    def pump(self, on_reading, on_error, on_complete=None, on_stopped=None, on_session=None):
        terminal_event = False
        try:
            request=urllib.request.Request(self.base_url+"/api/stream",headers={"Accept":"text/event-stream"})
            self.response=urllib.request.urlopen(request,timeout=10)
            sock=getattr(getattr(getattr(self.response,"fp",None),"raw",None),"_sock",None)
            if sock:
                sock.settimeout(1.5)
            event_name = "message"
            while not self.stop_event.is_set():
                try:
                    line=self.response.readline()
                except TimeoutError:
                    continue
                if not line:
                    break
                if line.startswith(b"event:"):
                    event_name = line[6:].strip().decode("ascii", errors="ignore")
                elif line.startswith(b"data: "):
                    try:
                        payload = json.loads(line[6:].decode("utf-8"))
                        if event_name == "complete":
                            terminal_event = True
                            reason = payload.get("reason", "completed")
                            if reason == "stopped":
                                if on_stopped: on_stopped()
                            elif on_complete:
                                on_complete()
                            break
                        if event_name == "session":
                            if on_session: on_session(payload)
                            event_name = "message"
                            continue
                        on_reading(payload)
                    except (ValueError, UnicodeDecodeError):
                        pass
                    event_name = "message"
            if not terminal_event and not self.stop_event.is_set():
                on_error("El generador cerró el flujo sin enviar un evento de finalización.")
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            if not self.stop_event.is_set(): on_error(str(exc))
        finally:
            if self.response:
                try: self.response.close()
                except OSError: pass

    def stop(self):
        self.stop_event.set()
        if self.response:
            try: self.response.close()
            except OSError: pass
        self.response=None
