"""The gatekeeper: the only way out of the cage. It lets one thing through, a chat with ONE model.

A model server can do more than chat for whoever asks (Ollama would delete models or download from the internet). So nothing is passed on as it comes:
the request is read, only known fields are kept, and the model's name is written in here.

`hold()` lets Jarvis go first: a question the model is still reading is dropped and asked again after `release()`, that costs nothing.
An answer that is being written goes on beside him (user, 29 December: he talked while the texts of a site were written, and each time they began anew). With `talks: 1` it is dropped too.
The cage only sees that it takes longer.
"""
import http.client
import http.server
import json
import os
import socketserver
import threading
import time

from . import model as qwen

FIELDS = ("messages", "tools", "tool_choice", "max_tokens", "stop", "response_format")
BIGGEST = 30_000_000  # bytes of one request, pictures included
ENOUGH = "\nI have thought enough for one answer. Now I write the first piece. What does not fit comes in my next answers, piece by piece.\n"  # his own voice, where the thinking ends
WAIT = 5  # seconds between the signs of life while the model thinks


class Refused(Exception):
    pass


def clean(raw, model, think):
    """What may go to the model, made anew from what came."""
    try:
        asked = json.loads(raw)
        kept = {k: asked[k] for k in FIELDS if asked.get(k) is not None}
        for message in kept["messages"]:
            for part in message["content"] if isinstance(message.get("content"), list) else ():
                if part.get("type") == "image_url" and not str(part["image_url"]["url"]).startswith("data:image/"):
                    raise Refused("a picture must be in the request itself, never an address")
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise Refused("not a chat request") from exc
    kept["max_tokens"] = min(int(asked.get("max_tokens") or asked.get("max_completion_tokens") or 8192), 16384)
    limit = {"thinking_budget_tokens": min(qwen.SETTINGS["think_most"], kept["max_tokens"] // 2), "reasoning_budget_message": ENOUGH} if think else {}
    return {**kept, **limit, "model": model, "id_slot": int(os.environ.get("PLACE", qwen.SETTINGS["talks"] - 1)), "stream": True, "stream_options": {"include_usage": True}, "chat_template_kwargs": {"enable_thinking": bool(think)}}


class Gate(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True

    def __init__(self, path, model, address, think=False):
        self.path, self.model, self.address, self.think = path, model, address, think
        self.free = threading.Event()
        self.free.set()
        self.closed, self.asking, self.lock, self.open = False, set(), threading.Lock(), 0
        self.count = {"answers": 0, "refused": 0, "dropped": 0}
        super().__init__(path, _Door)
        os.chmod(path, 0o600)
        threading.Thread(target=self.serve_forever, daemon=True).start()
        threading.Thread(target=self._aside, daemon=True).start()

    def _aside(self):
        """This job runs in a program of its own (a test), and he is asked something: he goes first. On 27 December he waited 121 seconds behind such a job."""
        from brain import llm  # noqa: PLC0415
        held = False
        while not self.closed:
            if (now := llm.elsewhere()) != held:
                held = now
                self.hold() if held else self.release()
            time.sleep(0.2)

    def hold(self, everything=qwen.SETTINGS["talks"] < 2):
        """Jarvis needs the model now."""
        self.free.clear()
        with self.lock:
            for line in self.asking:
                if everything or not line.writing:
                    line.dropped = True
                    line.cut()

    def release(self):
        self.free.set()

    def waiting(self):
        """A question is open and the model does not work on it: it loads, cools down, waits for a game, or Jarvis has it."""
        if not self.open:
            return False
        if not self.free.is_set():
            return True
        line = http.client.HTTPConnection(self.address, timeout=0.5)
        try:
            line.request("GET", "/health")
            return line.getresponse().status != 200
        except (OSError, http.client.HTTPException):
            return True
        finally:
            line.close()

    def close(self):
        self.closed = True
        self.hold(everything=True)
        self.free.set()
        self.shutdown()
        self.server_close()
        if os.path.exists(self.path):
            os.remove(self.path)

    def handle_error(self, request, client_address):
        pass  # the cage hung up


class _Line(http.client.HTTPConnection):
    """A call to the model that can be cut from another thread, also when the answer is already coming (http.client forgets the socket then)."""
    wire, writing, dropped = None, False, False

    def connect(self):
        super().connect()
        self.wire = self.sock

    def cut(self):
        if self.wire:
            try:
                self.wire.shutdown(2)
            except OSError:
                pass


class _Door(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def address_string(self):
        return "cage"

    def log_message(self, *args):
        pass

    def refuse(self, why):
        self.server.count["refused"] += 1
        body = json.dumps({"error": {"message": f"The gatekeeper says no: {why}"}}).encode()
        self.send_response(403)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def do_GET(self):
        self.refuse("only questions to the model")

    do_PUT = do_DELETE = do_HEAD = do_PATCH = do_OPTIONS = do_GET

    def do_POST(self):
        size = self.headers.get("Content-Length", "")
        if self.path != "/v1/chat/completions" or not size.isdigit() or int(size) > BIGGEST:
            return self.refuse("only questions to the model")
        try:
            body = json.dumps(clean(self.rfile.read(int(size)), self.server.model, self.server.think)).encode()
        except Refused as exc:
            return self.refuse(str(exc))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        got, done = {}, threading.Event()
        threading.Thread(target=self._fetch, args=(body, got, done), daemon=True).start()
        while not done.wait(WAIT):
            self.wfile.write(b": still thinking\n\n")
            self.wfile.flush()
        self.wfile.write(got["answer"])

    def _fetch(self, body, got, done):
        """The whole answer, asked again as often as Jarvis took the model away."""
        gate, tries = self.server, 0
        with gate.lock:
            gate.open += 1
        try:
            while not gate.closed:
                gate.free.wait()
                line = _Line(gate.address, timeout=600)
                try:
                    if gate.address == qwen.SETTINGS["address"]:
                        qwen.ready(closed=lambda: gate.closed)  # loads it, or waits until a game is over
                    line.connect()
                    with gate.lock:
                        gate.asking.add(line)
                    if not gate.free.is_set():
                        continue  # Jarvis came in between
                    line.request("POST", "/v1/chat/completions", body, {"Content-Type": "application/json"})
                    answer = line.getresponse()
                    data = b""
                    while piece := answer.read1(65536):
                        data, line.writing = data + piece, True  # the first piece comes when the question is read
                    if not line.dropped and answer.status == 200 and b"[DONE]" in data[-40:]:
                        gate.count["answers"] += 1
                        got["answer"] = data
                        return
                    problem = data[:300].decode("utf-8", "replace")
                except (OSError, http.client.HTTPException, qwen.NoModel) as exc:
                    problem = str(exc)
                finally:
                    with gate.lock:
                        gate.asking.discard(line)
                    line.close()
                if line.dropped or not gate.free.is_set():
                    gate.count["dropped"] += 1
                    continue
                if (tries := tries + 1) >= 3:
                    break
            else:
                problem = "closed"
            got["answer"] = b"data: " + json.dumps({"error": {"message": f"The model did not answer: {problem}"}}).encode() + b"\n\n"
        finally:
            with gate.lock:
                gate.open -= 1
            got.setdefault("answer", b"")
            done.set()
