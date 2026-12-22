#!/usr/bin/env python3
"""Local OpenAI-compatible shim: OpenClaw -> 127.0.0.1 -> TeleAI via registered connector.
The real TeleAI key stays in the Secure Vault (custom.teleai); this shim only
attaches the surrogate through dynamic_credentials. No key in files or env.
Usage: teleai_shim.py [port]  (default 18787)
"""
import json, sys, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused")

def teleai_chat(payload):
    payload = dict(payload)
    payload["model"] = "Xing4.1-Preview"
    payload.pop("stream", None)
    payload.pop("stream_options", None)
    payload.setdefault("max_tokens", 2048)
    if payload.get("max_tokens", 0) < 1024:
        payload["max_tokens"] = 2048
    req = urllib.request.Request(
        "https://api-maas.teleai.com.cn/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    add_surrogate_to_request(req, "custom.teleai", allowed_hosts=["api-maas.teleai.com.cn"])
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=180) as r:
        return read_json_response(r)

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path.rstrip("/").endswith("/models"):
            self._json(200, {"object": "list", "data": [
                {"id": "Xing4.1-Preview", "object": "model", "owned_by": "teleai"}]})
        else:
            self._json(200, {"ok": True, "service": "teleai-shim"})
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(n) or b"{}")
        except Exception as e:
            return self._json(400, {"error": {"message": str(e)}})
        stream = bool(payload.get("stream"))
        try:
            out = teleai_chat(payload)
        except urllib.error.HTTPError as e:
            return self._json(e.code, {"error": {"message": e.read().decode(errors="replace")[:500]}})
        except Exception as e:
            return self._json(502, {"error": {"message": str(e)[:500]}})
        if not stream:
            return self._json(200, out)
        # Convert to SSE chunks for streaming clients, forwarding
        # tool_calls incrementally (dropping them breaks agent exec).
        choice = (out.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        content = msg.get("content") or ""
        tool_calls = msg.get("tool_calls") or []
        finish = choice.get("finish_reason") or ("tool_calls" if tool_calls else "stop")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        def chunk(delta, finish_reason=None):
            c = {"id": out.get("id", "chatcmpl-shim"), "object": "chat.completion.chunk",
                 "created": out.get("created", 0), "model": "Xing4.1-Preview",
                 "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}]}
            self.wfile.write(("data: " + json.dumps(c, ensure_ascii=False) + "\n\n").encode())
        chunk({"role": "assistant", "content": ""})
        for i in range(0, len(content), 200):
            chunk({"content": content[i:i+200]})
        for idx, tc in enumerate(tool_calls):
            fn = tc.get("function") or {}
            args = fn.get("arguments") or ""
            if not isinstance(args, str):
                args = json.dumps(args, ensure_ascii=False)
            # First fragment carries id/type/name; then stream arguments.
            chunk({"tool_calls": [{"index": idx, "id": tc.get("id") or f"call_{idx}",
                                   "type": tc.get("type") or "function",
                                   "function": {"name": fn.get("name") or "",
                                                "arguments": ""}}]})
            for i in range(0, len(args), 200):
                chunk({"tool_calls": [{"index": idx,
                                       "function": {"arguments": args[i:i+200]}}]})
        chunk({}, finish)
        self.wfile.write(b"data: [DONE]\n\n")

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 18787
    print(f"teleai-shim on 127.0.0.1:{port}", flush=True)
    HTTPServer(("127.0.0.1", port), H).serve_forever()
