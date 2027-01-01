# Copyright (c) 2027 xb (BaoHuangAI)
# SPDX-License-Identifier: LicenseRef-MITNC-1.0

"""Launch a single, local-only BaoHuangAI table."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Lock
import traceback
import webbrowser

from baohuang.table import Match

WEB = Path(__file__).resolve().parent / "web"
FILES = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
         "/app.js": ("app.js", "text/javascript"), "/crown.svg": ("crown.svg", "image/svg+xml")}


class TableHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body, mime="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (ConnectionResetError, BrokenPipeError):
            pass

    def local(self):
        return self.headers.get("Host") == self.server.address

    def do_GET(self):
        if not self.local():
            return self.reply(403, {})
        if self.path in FILES:
            name, mime = FILES[self.path]
            return self.reply(200, (WEB / name).read_bytes(), mime)
        with self.server.lock:
            if self.path == "/state":
                return self.reply(200, self.server.match.view())
            if self.path == "/archive":
                return self.reply(200, self.server.match.archive)
        self.reply(404, {})

    def do_POST(self):
        if (self.path != "/act" or not self.local()
                or self.headers.get("Origin") != "http://" + self.server.address
                or self.headers.get_content_type() != "application/json"):
            return self.reply(403, {"error": "请从本机牌桌操作"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 4096:
                return self.reply(400, {"error": "操作格式有误"})
            data = json.loads(self.rfile.read(n))
            if not isinstance(data, dict):
                return self.reply(400, {"error": "操作格式有误"})
        except (ValueError, RecursionError):
            return self.reply(400, {"error": "操作格式有误"})
        try:
            with self.server.lock:
                result = self.server.match.command(data)
            self.reply(200, result)
        except ValueError as exc:
            self.reply(400, {"error": str(exc)})
        except Exception:
            traceback.print_exc()
            self.reply(500, {"error": "运行失败，请查看启动窗口中的提示，或运行 python verify.py 检查权重。"})


def make_server(port=0, seed=None):
    server = ThreadingHTTPServer(("127.0.0.1", port), TableHandler)
    server.address = "%s:%d" % server.server_address
    server.lock = Lock()
    server.match = Match(seed)
    return server


def main():
    parser = argparse.ArgumentParser(description="在本机启动明保牌桌")
    parser.add_argument("--no-browser", action="store_true", help="只打印地址，不自动打开浏览器")
    parser.add_argument("--port", type=int, default=0, help="指定本机端口，默认自动选择")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("端口超出范围")
    try:
        import torch
        from baohuang_ai import rank_moves  # Also check NumPy before opening a browser.
    except ImportError:
        parser.error("请先运行 python -m pip install -r requirements.txt")
    torch.set_num_threads(1)
    try:
        server = make_server(args.port)
    except OSError as exc:
        parser.error(f"本机端口不可用，请省略 --port 重试。{exc}")
    with server:
        url = f"http://{server.address}/"
        print(f"保皇 AI  ·  打开 {url}   本窗口按 Ctrl+C 结束。", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n牌桌已关闭。")


if __name__ == "__main__":
    main()
