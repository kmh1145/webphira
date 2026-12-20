"""Phira Web local static server.

Serves the `web` directory with correct MIME types (notably application/wasm)
and no-cache headers, then opens the default browser.

Usage: python serve.py [port]
"""
import base64
import http.server
import json
import mimetypes
import os
import queue
import re
import secrets
import select
import socket
import socketserver
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser

mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("audio/ogg", ".ogg")
mimetypes.add_type("audio/mpeg", ".mp3")
mimetypes.add_type("font/ttf", ".ttf")
mimetypes.add_type("font/otf", ".otf")
mimetypes.add_type("application/json", ".json")
mimetypes.add_type("text/javascript", ".js")


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        # 明确告诉浏览器/下载管理器：这些资源是页面内联使用的，不是附件下载。
        # 这是防止 IDM 等工具拦截 .wasm/.ogg/.ttf 的关键。
        self.send_header("Content-Disposition", "inline")
        self.send_header("X-Content-Type-Options", "nosniff")
        path = self.path.split("?")[0]
        if path in ("/", "/index.html", "/sw.js", "/precache.json"):
            self.send_header("Cache-Control", "no-cache")
        elif path.startswith("/__proxy"):
            self.send_header("Cache-Control", "no-store")
        else:
            self.send_header("Cache-Control", "public, max-age=604800")
        super().end_headers()

    def guess_type(self, path):
        # 确保 wasm / 音频 / 字体使用正确的 MIME，避免被当成 octet-stream 下载
        lower = path.lower()
        if lower.endswith(".wasm"):
            return "application/wasm"
        if lower.endswith(".ogg"):
            return "audio/ogg"
        if lower.endswith(".ttf"):
            return "font/ttf"
        if lower.endswith(".otf"):
            return "font/otf"
        return super().guess_type(path)

    def _serve_res(self, head_only):
        """无扩展名资源出口：/__res?p=assets/button.ogg

        下载管理器通常按 URL 扩展名 / MIME 判定是否拦截。这里用无扩展名路径
        并返回 text/plain + inline，让 IDM 等工具不再把游戏资源当文件下载。
        浏览器通过 XHR/fetch 拿到的仍是原始字节。
        """
        from urllib.parse import parse_qs, unquote, urlparse

        parsed = urlparse(self.path)
        if parsed.path != "/__res":
            return False

        rel = unquote(parse_qs(parsed.query).get("p", [""])[0]).lstrip("/")
        root = os.path.realpath(self.directory)
        full = os.path.realpath(os.path.join(root, rel))
        if not (full == root or full.startswith(root + os.sep)):
            self.send_error(403)
            return True
        if not os.path.isfile(full):
            self.send_error(404)
            return True

        with open(full, "rb") as f:
            data = f.read()

        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if not head_only:
            self.wfile.write(data)
        return True

    def do_GET(self):
        if self._serve_proxy(False):
            return
        if self._serve_res(False):
            return
        super().do_GET()

    def do_HEAD(self):
        if self._serve_proxy(True):
            return
        if self._serve_res(True):
            return
        super().do_HEAD()

    def do_POST(self):
        if self._serve_mp():
            return
        if self._serve_proxy(False):
            return
        self.send_error(405)

    # ---- 多人联机 HTTP 隧道（/__mp/*）----
    # 浏览器开不了 TCP，phira-mp 是 TCP 二进制帧协议，这里用三个端点桥接：
    #   POST /__mp/open    登记目标 host:port，返回 sid
    #   POST /__mp/send    上行字节入队，由隧道请求写入 TCP
    #   POST /__mp/tunnel  body 是初始帧（版本+认证）；本请求内建 TCP 连接，
    #                      下行字节以 SSE（data: <base64>）流式吐回。
    # 隧道被切断后前端会自动重连并重放初始帧（等价重新认证，phira-mp
    # 服务端原生支持同 token 短时重连顶替），所以单条隧道限时即可。
    _mp_sessions = {}
    _mp_lock = threading.Lock()

    def _mp_allowed(self, host):
        host = host.lower()
        return (
            host == "phira.cn" or host.endswith(".phira.cn")
            or host == "phira.moe" or host.endswith(".phira.moe")
            or host == "5wyxi.com" or host.endswith(".5wyxi.com")
        )

    def _mp_json(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _serve_mp(self):
        from urllib.parse import parse_qs, urlparse

        parsed = urlparse(self.path)
        if not parsed.path.startswith("/__mp/"):
            return False
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        sid = parse_qs(parsed.query).get("sid", [""])[0]

        if parsed.path == "/__mp/open":
            try:
                addr = json.loads(body or b"{}").get("addr", "")
                host, _, port_s = addr.rpartition(":")
                port = int(port_s)
            except Exception:  # noqa: BLE001
                self._mp_json(400, {"error": "bad addr"})
                return True
            # 只允许连 Phira 官方联机服务器，避免变成任意 TCP 代理
            if not host or not (1 <= port <= 65535) or not self._mp_allowed(host):
                self._mp_json(403, {"error": "mp host not allowed"})
                return True
            # 官方联机服务器（mp2.phira.cn 等）从境外连不上（疑似只放行
            # 境内 IP），改连本机自建的 phira-mp-server；账号鉴权仍走官方 API。
            if host.lower() in ("mp2.phira.cn", "mp.phira.cn"):
                host, port = "127.0.0.1", 12346
            sid = secrets.token_hex(16)
            with self._mp_lock:
                # 清理过期会话，防止无限堆积
                now = time.time()
                for k in [k for k, v in self._mp_sessions.items() if now - v["seen"] > 600]:
                    del self._mp_sessions[k]
                self._mp_sessions[sid] = {
                    "host": host, "port": port, "queue": queue.Queue(),
                    "gen": 0, "seen": now,
                }
            self._mp_json(200, {"sid": sid})
            return True

        with self._mp_lock:
            sess = self._mp_sessions.get(sid)
        if sess is None:
            self._mp_json(404, {"error": "no session"})
            return True
        sess["seen"] = time.time()

        if parsed.path == "/__mp/send":
            if body:
                sess["queue"].put(body)
            self._mp_json(200, {"ok": True})
            return True

        if parsed.path == "/__mp/close":
            with self._mp_lock:
                self._mp_sessions.pop(sid, None)
            sess["gen"] += 1
            self._mp_json(200, {"ok": True})
            return True

        if parsed.path == "/__mp/tunnel":
            sess["gen"] += 1
            gen = sess["gen"]
            try:
                sock = socket.create_connection((sess["host"], sess["port"]), timeout=10)
            except Exception as err:  # noqa: BLE001
                self._mp_json(502, {"error": str(err)})
                return True
            sock.setblocking(False)
            try:
                # phira-mp 协议：TCP 连接后先发 1 字节协议版本，之后才是帧。
                # web 客户端的初始帧不含版本字节，由网关补上。
                sock.setblocking(True)
                sock.sendall(b"\x01" + body)
                sock.setblocking(False)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Accel-Buffering", "no")
                self.end_headers()
                deadline = time.time() + 120
                last_beat = time.time()
                while time.time() < deadline and sess["gen"] == gen:
                    # 上行：队列 -> TCP
                    try:
                        while True:
                            chunk = sess["queue"].get_nowait()
                            sock.setblocking(True)
                            sock.sendall(chunk)
                            sock.setblocking(False)
                    except queue.Empty:
                        pass
                    # 下行：TCP -> SSE
                    readable, _, _ = select.select([sock], [], [], 0.05)
                    if readable:
                        data = sock.recv(65536)
                        if not data:
                            break
                        frame = b"data: " + base64.b64encode(data) + b"\n\n"
                        self.wfile.write(frame)
                        self.wfile.flush()
                        sess["seen"] = time.time()
                        last_beat = time.time()
                    elif time.time() - last_beat > 15:
                        self.wfile.write(b": hb\n\n")
                        self.wfile.flush()
                        last_beat = time.time()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                try:
                    sock.close()
                except OSError:
                    pass
            return True

        self._mp_json(404, {"error": "unknown mp endpoint"})
        return True

    def _serve_proxy(self, head_only):
        """同源代理，解决浏览器跨域（CORS）导致谱面预览/下载失败的问题。

        前端把跨域 http(s) 请求改写成 /__proxy?url=...，由本地服务器转发。
        """
        from urllib.parse import parse_qs, unquote, urlparse

        parsed = urlparse(self.path)
        if parsed.path != "/__proxy":
            return False

        target = unquote(parse_qs(parsed.query).get("url", [""])[0])
        if not re.match(r"^https?://", target, re.I):
            self.send_error(400, "invalid proxy url")
            return True
        # 只允许 Phira 官方域名，避免变成开放代理被滥用
        host = (urlparse(target).hostname or "").lower()
        allowed = (
            host == "5wyxi.com" or host.endswith(".5wyxi.com")
            or host == "phira.cn" or host.endswith(".phira.cn")
            or host == "phira.moe" or host.endswith(".phira.moe")
            or host == "phira.mivik.cn" or host == "anys.mivik.moe"
            or host == "raw.githubusercontent.com"
        )
        if not allowed:
            self.send_error(403, "proxy host not allowed")
            return True

        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None

        request = urllib.request.Request(target, data=body, method="HEAD" if head_only else self.command)
        for name in ("Authorization", "Accept", "Accept-Language", "Content-Type", "X-Requested-With", "If-Modified-Since", "If-None-Match"):
            value = self.headers.get(name)
            if value:
                request.add_header(name, value)
        # 不做压缩转发，避免客户端与浏览器重复解压
        request.add_header("Accept-Encoding", "identity")
        request.add_header("User-Agent", "PhiraWeb/1.0")

        # 需要原样转发的响应头（客户端依赖 Last-Modified 判断用户协议是否更新）
        skip_headers = {
            "connection",
            "keep-alive",
            "proxy-authenticate",
            "proxy-authorization",
            "te",
            "trailers",
            "transfer-encoding",
            "upgrade",
            "content-encoding",
            "content-length",
            "content-type",
        }

        def relay_headers(headers):
            for name, value in headers.items():
                if name.lower() not in skip_headers:
                    self.send_header(name, value)

        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data = b"" if head_only else response.read()
                self.send_response(response.status)
                relay_headers(response.headers)
                self.send_header("Content-Type", response.headers.get("Content-Type", "application/octet-stream"))
                self.send_header(
                    "Content-Length",
                    str(len(data)) if not head_only else response.headers.get("Content-Length", "0"),
                )
                self.end_headers()
                if not head_only:
                    self.wfile.write(data)
        except urllib.error.HTTPError as err:
            data = err.read() if not head_only else b""
            self.send_response(err.code)
            relay_headers(err.headers)
            self.send_header("Content-Type", err.headers.get("Content-Type", "text/plain"))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if not head_only:
                self.wfile.write(data)
        except Exception as err:  # noqa: BLE001
            self.send_error(502, str(err))
        return True

    def log_message(self, fmt, *args):
        pass


def find_port(preferred):
    candidates = [preferred] + [p for p in (8000, 8001, 8002, 8080, 8081) if p != preferred]
    for port in candidates:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.2)
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError("no free port found")


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    os.chdir(root)

    preferred = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    port = find_port(preferred)

    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", port), Handler) as httpd:
        url = f"http://localhost:{port}/"
        print(f"Phira Web: {url}")
        print("Press Ctrl+C to stop.")
        try:
            if os.environ.get("PHIRA_NO_BROWSER") != "1":
                webbrowser.open(url)
        except Exception:
            pass
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("stopped")


if __name__ == "__main__":
    main()
