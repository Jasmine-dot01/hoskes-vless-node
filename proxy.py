#!/usr/bin/env python3
"""Tiny front door for the xray VLESS+WS container.

Listens on $XHOSTD_HTTP_PORT (the platform's public HTTP port):
- GET / with no Upgrade header -> 200, satisfies the platform health check.
- Anything else (the WebSocket handshake) -> raw TCP relay to xray on
  127.0.0.1:10000, forwarding the bytes already read, then piping both ways.
"""
import os
import socket
import threading

LISTEN_PORT = int(os.environ.get("XHOSTD_HTTP_PORT") or os.environ.get("PORT") or "8080")
XRAY_HOST = "127.0.0.1"
XRAY_PORT = 10000
MAX_HEADER_BYTES = 65536


def relay(src, dst):
    try:
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def handle(conn):
    try:
        conn.settimeout(15)
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = conn.recv(4096)
            if not chunk:
                return
            buf += chunk
            if len(buf) > MAX_HEADER_BYTES:
                return
        head, _, _ = buf.partition(b"\r\n\r\n")
        lines = head.decode("iso-8859-1", "replace").split("\r\n")
        request_line = lines[0] if lines else ""
        headers = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()
        parts = request_line.split(" ")
        method = parts[0] if parts else ""
        path = parts[1] if len(parts) > 1 else ""
        if method == "GET" and path == "/" and "upgrade" not in headers:
            body = b"ok"
            conn.sendall(
                b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 2\r\n"
                b"Connection: close\r\n\r\n" + body
            )
            return
        upstream = socket.create_connection((XRAY_HOST, XRAY_PORT), timeout=15)
        upstream.sendall(buf)
        t = threading.Thread(target=relay, args=(conn, upstream), daemon=True)
        t.start()
        relay(upstream, conn)
        t.join(timeout=2)
    except OSError:
        pass
    finally:
        try:
            conn.close()
        except OSError:
            pass


def main():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", LISTEN_PORT))
    srv.listen(128)
    print(f"proxy listening on 0.0.0.0:{LISTEN_PORT}, upstream {XRAY_HOST}:{XRAY_PORT}", flush=True)
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=handle, args=(conn,), daemon=True).start()


if __name__ == "__main__":
    main()
