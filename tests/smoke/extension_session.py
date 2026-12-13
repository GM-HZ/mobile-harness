"""Deterministic Chat Completions peer for the dedicated HarmonyOS emulator."""
from contextlib import contextmanager, ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import runpy
import threading
import time
import uuid

agent = runpy.run_path(str(Path(__file__).with_name("emulator-agent-continuation.py")))
support = agent["support"]


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        if self.path != "/mobile-page":
            return self.send_error(404)
        body = ("<h1>" + self.server.page_marker + "</h1>").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        names = {item["function"]["name"] for item in request.get("tools", [])}
        messages = request["messages"]
        last = messages[-1]
        finish = "stop"
        delta = {"role": "assistant", "content": "Done."}
        if names and last["role"] == "user":
            self.server.tools = names
            # Retain counts only. Never persist prompts or tool arguments.
            self.server.local_contexts = sum(
                json.dumps(message.get("content"), ensure_ascii=False).count("鸿蒙本机的 DSH Host")
                for message in messages if message["role"] in ("system", "developer", "user")
            )
            self.server.inventory_description = any(
                tool["function"]["name"] == "load_workspace_dependencies" and
                "inventory only" in tool["function"].get("description", "") for tool in request.get("tools", [])
            )
            name, args = self.server.expected
            if name in names:
                finish = "tool_calls"
                delta = {"role": "assistant", "tool_calls": [{
                    "index": 0, "id": "call_" + uuid.uuid4().hex, "type": "function",
                    "function": {"name": name, "arguments": json.dumps(args)},
                }]}
        if last["role"] == "tool":
            self.server.returned = last["content"]
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for part, reason in ((delta, None), ({}, finish)):
            chunk = {"id": "extension-probe", "object": "chat.completion.chunk", "created": 1,
                     "model": request["model"], "choices": [{"index": 0, "delta": part, "finish_reason": reason}]}
            self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
        self.wfile.write(b"data: [DONE]\n\n")


class Session:
    def __init__(self, device, peer, sid):
        self.device, self.peer, self.sid = device, peer, sid

    def catalog(self):
        rows = self.device.rpc("skills/list", {"request": {"sessionId": self.sid}})["skills"]
        return {row["name"]: row for row in rows}

    def invoke(self, name, args, marker):
        self.peer.expected = name, args
        self.peer.returned = ""
        self.peer.tools = set()
        calls, results, _ = agent["prompt"](self.device, self.sid, "Invoke the requested fixture tool once.")
        assert name in self.peer.tools, f"{name} missing from the model's tools"
        assert len(calls) == 1 and calls[0]["name"] == name and json.loads(calls[0]["arguments"]) == args
        assert len(results) == 1 and results[0]["toolCallId"] == calls[0]["callId"]
        body = agent["toolkit"]["texts"](results)
        assert marker in body and marker in self.peer.returned, f"{name} result did not reach the session and model"
        return body

    def withdrawn(self, *names, timeout=0):
        # Settings returns before MCP has finished disposing its live transports.
        start = time.monotonic()
        remaining = []
        while True:
            self.peer.expected = None, {}
            self.peer.tools = set()
            calls, _, _ = agent["prompt"](self.device, self.sid, "Check the remaining tools.")
            assert not calls and "skill" in self.peer.tools
            stale = set(names).intersection(self.peer.tools)
            remaining.append(len(stale))
            if not stale:
                return remaining
            if time.monotonic() - start >= timeout:
                raise AssertionError(f"Tools still advertised after disposal: {sorted(stale)}")
            time.sleep(.4)


@contextmanager
def local_session(device, folder, port=19747):
    assert device.hdc("shell", "param get const.product.model") == "emulator"
    model = "mh-test-" + uuid.uuid4().hex[:10]
    ref = "MH_FIXTURE_" + uuid.uuid4().hex.upper()
    ns = "llm-pi-ai"

    def settings():
        return next(r for r in device.rpc("settings/describe", {})["namespaces"] if r["ns"] == ns)

    def remove_provider():
        row = settings()
        section = row.get("user", {})
        assert section.get("providers", {}).pop(model) == provider
        if not section["providers"] and "providers" not in saved:
            del section["providers"]
        device.rpc("settings/replace", {"ns": ns, "section": section, "expectedRevision": row["revision"]})
        assert settings().get("user", {}) == saved

    def remove_ref():
        device.rpc("credentials/unset", {"ref": ref})
        assert not device.rpc("credentials/describe", {"refs": [ref]})[ref]["configured"]

    with ExitStack() as cleanup:
        peer = cleanup.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Peer))
        peer.page_marker = uuid.uuid4().hex
        peer.expected = None, {}
        threading.Thread(target=peer.serve_forever, daemon=True).start()
        cleanup.callback(peer.shutdown)
        reverse = (f"tcp:{port}", f"tcp:{peer.server_port}")
        assert "Forwardport result:OK" in device.hdc("rport", *reverse)
        cleanup.callback(device.hdc, "fport", "rm", *reverse)
        before = settings()
        saved = before.get("user", {})
        provider = {
            "displayName": "Extension test", "apiKeyEnv": ref, "api": "openai-completions",
            "baseURL": f"http://127.0.0.1:{port}/v1",
            "models": [{"id": model, "name": model, "contextWindow": 65536, "maxTokens": 2048}],
        }
        device.rpc("settings/update", {"ns": ns, "patch": {"providers": {model: provider}},
                                       "expectedRevision": before["revision"]})
        cleanup.callback(remove_provider)
        device.rpc("credentials/set", {"ref": ref, "value": "loopback-fixture"})
        cleanup.callback(remove_ref)
        registration = device.rpc("workspace/create", {"request": {"path": support["WORKSPACE"] + "/" + folder}})
        assert registration["created"]
        workspace = registration["workspace"]["workspaceId"]
        cleanup.callback(device.rpc, "workspace/delete", {"request": {"workspaceId": workspace}})
        sid = device.rpc("session/create", {"request": {"workspaceId": workspace}})["sessionId"]
        cleanup.callback(device.rpc, "workspace/archiveSession", {"request": {"sessionId": sid}})
        device.rpc("session/selectModel", {"request": {"sessionId": sid, "provider": model, "model": model}})
        yield Session(device, peer, sid)
