#!/usr/bin/env python3
"""Lab 15 -- an egress tattletale: log every attempt to leave, allow none.  PROVIDED.

    python labs/lab15/egress_log.py --port 18888          # then point a process at it:
    HTTPS_PROXY=http://127.0.0.1:18888 HTTP_PROXY=http://127.0.0.1:18888 python something.py

Any library that honours the standard proxy variables (requests, httpx, urllib,
aiohttp, litellm's clients) sends its outbound connections here first. Each one
is logged -- time, method, destination -- and refused with 403. Nothing leaves.

In the air-gapped stack it runs as the `egress` service, and every container's
HTTPS_PROXY points at it: the log is the evidence that the stack made no
external call, or the list of the calls it tried to make.

Limits, stated: a program that ignores proxy variables and opens raw sockets is
not caught here. That is what the network isolation (`internal: true`) is for.
The proxy tells you who TRIED; the isolation makes sure they could not.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time


async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, log) -> None:
    try:
        line = (await asyncio.wait_for(reader.readline(), timeout=10)).decode("latin-1").strip()
        headers = []
        while True:
            h = (await asyncio.wait_for(reader.readline(), timeout=10)).decode("latin-1").strip()
            if not h:
                break
            headers.append(h)
        method, target, *_ = (line.split() + ["", ""])[:3]
        who = writer.get_extra_info("peername")
        agent = next((h.split(":", 1)[1].strip() for h in headers if h.lower().startswith("user-agent:")), "")
        rec = {"at": time.strftime("%H:%M:%S"), "from": who[0] if who else "?", "method": method,
               "to": target, "user_agent": agent[:80]}
        print(json.dumps(rec), file=log, flush=True)
        print(f"BLOCKED  {rec['at']}  {method:<7} {target}  ({agent[:40]})", flush=True)
        writer.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
        await writer.drain()
    except (asyncio.TimeoutError, ConnectionError, ValueError):
        pass
    finally:
        writer.close()


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=18888)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--log", default="-", help="JSON lines of blocked attempts (default: stderr)")
    a = ap.parse_args()
    log = sys.stderr if a.log == "-" else open(a.log, "a", buffering=1)
    server = await asyncio.start_server(lambda r, w: handle(r, w, log), a.host, a.port)
    print(f"egress tattletale on {a.host}:{a.port}: every attempt logged, none allowed", flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
