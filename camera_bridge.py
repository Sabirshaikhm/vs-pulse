"""Relay the Windows camera API and signed media over an outbound HTTPS connection."""
import argparse
import asyncio
from contextlib import suppress
from dataclasses import dataclass
from getpass import getpass
from hmac import compare_digest
import json
import os
import re
from secrets import token_urlsafe
from urllib.parse import urlsplit

import aiohttp
from aiohttp import WSMsgType, web

PREFIX = "/_vp"
PORT = 8770
LIMIT = 64 * 1024
LIVE = re.compile(r"/live-camera/[A-Za-z0-9_-]{32}(/preview)?")
MEDIA = re.compile(r"/local/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+/[01]/[0-9]{1,12}/[a-f0-9]{64}")
RECORDING = re.compile(r"/local/live_[a-f0-9]{32}/annotated/[01]/[0-9]{1,12}/[a-f0-9]{64}")
LIVE_ID = re.compile(r"live_[a-f0-9]{32}")
OPERATIONS = {
    "live_camera.start", "live_camera.frame", "live_camera.stop",
    "live_camera.history", "live_camera.report", "live_camera.alerts",
    "live_camera.acknowledge", "media.ticket",
}
RESPONSE_HEADERS = {
    "content-type", "content-length", "content-range", "accept-ranges",
    "content-disposition", "cache-control",
}
OFFLINE = "Windows camera connector is offline. Start it on the computer connected to the camera."


def allowed(method, path, payload=None):
    if not isinstance(path, str):
        return False
    if method == "GET":
        return bool(LIVE.fullmatch(path) or RECORDING.fullmatch(path))
    if method != "POST" or path.removeprefix("/") not in OPERATIONS:
        return False
    if path != "/media.ticket":
        return True
    try:
        args, kwargs = payload
        return (isinstance(args, list) and len(args) in (2, 3) and not kwargs
                and isinstance(args[0], str) and LIVE_ID.fullmatch(args[0])
                and args[1] == "annotated")
    except (TypeError, ValueError):
        return False


def safe_headers(headers):
    return {k: v for k, v in headers.items()
            if k.lower() in RESPONSE_HEADERS and isinstance(v, str)
            and "\r" not in v and "\n" not in v}


def offline_result(path):
    if path == "/live_camera.history":
        return []
    if path == "/live_camera.alerts":
        return {"items": [], "unread": 0}
    if path in {"/live_camera.report", "/media.ticket"}:
        return None
    if path == "/live_camera.stop":
        return {"ok": True}
    return {"ok": False, "state": "error", "message": OFFLINE, "service_unavailable": True}


@dataclass
class Job:
    agent: web.WebSocketResponse
    response: asyncio.Future
    done: asyncio.Event


class Gateway:
    def __init__(self, key, backend_port):
        self.auth = ("Bearer " + key).encode()
        self.enabled = bool(key)
        self.backend = f"http://127.0.0.1:{backend_port}"
        self.agent = None
        self.jobs = {}

    def authorize(self, request):
        if not self.enabled or not compare_digest(
            request.headers.get("Authorization", "").encode(), self.auth
        ):
            raise web.HTTPUnauthorized()

    async def connect(self, request):
        self.authorize(request)
        if self.agent is not None:
            raise web.HTTPConflict(text="A camera connector is already connected.")
        ws = web.WebSocketResponse(heartbeat=15, max_msg_size=LIMIT)
        self.agent = ws
        try:
            await ws.prepare(request)
            async for message in ws:
                if message.type not in {WSMsgType.PING, WSMsgType.PONG}:
                    break
        finally:
            self.agent = None
            for job in self.jobs.values():
                if job.agent is ws and not job.response.done():
                    job.response.set_result(None)
        return ws

    async def reply(self, request):
        self.authorize(request)
        job = self.jobs.get(request.match_info["job"])
        if not job or job.response.done() or job.agent is not self.agent:
            raise web.HTTPNotFound()
        ws = web.WebSocketResponse(heartbeat=15, max_msg_size=LIMIT)
        await ws.prepare(request)
        try:
            metadata = await ws.receive_json(timeout=5)
            status = int(metadata["status"])
            headers = safe_headers(metadata["headers"])
            if not 200 <= status <= 599:
                raise ValueError("Invalid response status")
            if not job.response.done():
                job.response.set_result((ws, status, headers))
                await job.done.wait()
        except (ValueError, KeyError, TypeError, TimeoutError):
            if not job.response.done():
                job.response.set_result(None)
        finally:
            await ws.close()
        return ws

    async def dispatch(self, request):
        self.authorize(request)
        operation = "/" + request.match_info["operation"]
        payload = await request.json()
        if not allowed("POST", operation, payload):
            raise web.HTTPNotFound()
        return await self.forward(request, operation, payload)

    async def camera_media(self, request):
        path = "/" + request.match_info["path"]
        if not allowed("GET", path):
            raise web.HTTPNotFound()
        return await self.forward(request, path)

    async def forward(self, request, path, payload=None):
        def offline():
            if request.method == "POST":
                return web.json_response({"result": offline_result(path)})
            return web.Response(status=503, text=OFFLINE)

        agent = self.agent
        if agent is None or agent.closed or len(self.jobs) >= 16:
            return offline()
        identifier = token_urlsafe(18)
        job = Job(agent, asyncio.get_running_loop().create_future(), asyncio.Event())
        self.jobs[identifier] = job
        try:
            try:
                await agent.send_json({
                    "job": identifier, "method": "POST" if request.method == "POST" else "GET",
                    "path": path,
                    "payload": payload, "range": request.headers.get("Range"),
                })
                received = await asyncio.wait_for(job.response, timeout=7)
            except (ConnectionError, TimeoutError):
                return offline()
            if received is None:
                return offline()
            ws, status, headers = received
            response = web.StreamResponse(status=status, headers=headers)
            await response.prepare(request)
            try:
                if request.method != "HEAD":
                    async for message in ws:
                        if message.type != WSMsgType.BINARY:
                            break
                        await response.write(message.data)
                await response.write_eof()
            except ConnectionError:
                pass
            return response
        finally:
            job.done.set()
            self.jobs.pop(identifier, None)

    async def recorded_media(self, request):
        path = "/" + request.match_info["path"]
        if not (MEDIA.fullmatch(path) or LIVE.fullmatch(path)):
            raise web.HTTPNotFound()
        headers = {"Range": request.headers["Range"]} if "Range" in request.headers else {}
        try:
            upstream = await request.app["http"].get(
                self.backend + path, headers=headers, allow_redirects=False,
            )
        except (aiohttp.ClientError, TimeoutError):
            raise web.HTTPServiceUnavailable(text="Recorded media backend is unavailable.")
        async with upstream:
            response = web.StreamResponse(status=upstream.status, headers=safe_headers(upstream.headers))
            await response.prepare(request)
            try:
                if request.method != "HEAD":
                    async for chunk in upstream.content.iter_chunked(LIMIT):
                        await response.write(chunk)
                await response.write_eof()
            except ConnectionError:
                pass
            return response


async def http_client(app):
    timeout = aiohttp.ClientTimeout(total=None, connect=4, sock_read=12)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        app["http"] = session
        yield


def make_app(key, backend_port):
    gateway = Gateway(key, backend_port)
    app = web.Application(client_max_size=LIMIT)
    app.cleanup_ctx.append(http_client)
    app.router.add_get(PREFIX + "/connect", gateway.connect, allow_head=False)
    app.router.add_get(PREFIX + "/reply/{job}", gateway.reply, allow_head=False)
    app.router.add_post("/internal/{operation}", gateway.dispatch)
    app.router.add_get(PREFIX + "/camera/{path:.*}", gateway.camera_media)
    app.router.add_get(PREFIX + "/media/{path:.*}", gateway.recorded_media)
    return app


async def answer(session, origin, auth, backend, command):
    method, path = command.get("method"), command.get("path")
    payload = command.get("payload")
    if not allowed(method, path, payload):
        return
    try:
        async with session.ws_connect(
            origin + PREFIX + "/reply/" + command["job"], headers=auth, heartbeat=15,
        ) as ws:
            headers = {}
            if method == "POST":
                headers["X-VisionPulse"] = "1"
            elif command.get("range"):
                headers["Range"] = command["range"]
            try:
                upstream = await session.request(
                    method, backend + path, headers=headers,
                    json=payload if method == "POST" else None, allow_redirects=False,
                    timeout=aiohttp.ClientTimeout(total=None, connect=4, sock_read=12),
                )
            except (aiohttp.ClientError, TimeoutError):
                if method == "POST":
                    await ws.send_json({"status": 200, "headers": {"Content-Type": "application/json"}})
                    await ws.send_bytes(json.dumps({"result": offline_result(path)}).encode())
                else:
                    await ws.send_json({"status": 503, "headers": {}})
            else:
                async with upstream:
                    await ws.send_json({"status": upstream.status,
                                        "headers": safe_headers(upstream.headers)})
                    async for chunk in upstream.content.iter_chunked(LIMIT):
                        await ws.send_bytes(chunk)
            await ws.send_str("done")
            await ws.receive(timeout=12)
    except (aiohttp.ClientError, ConnectionError, TimeoutError):
        pass


async def connect(origin, key, port):
    auth = {"Authorization": "Bearer " + key}
    backend = f"http://127.0.0.1:{port}"
    timeout = aiohttp.ClientTimeout(total=None, connect=8)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        try:
            async with session.post(backend + "/health", json=[[], {}],
                                    headers={"X-VisionPulse": "1"}, timeout=8) as response:
                response.raise_for_status()
                if json.loads(await response.content.readline()).get("result") is not True:
                    raise RuntimeError("Unexpected backend health response.")
        except (aiohttp.ClientError, TimeoutError) as error:
            raise SystemExit("Start the Windows VisionPulse backend on port " + str(port) + ".") from error

        while True:
            tasks = set()
            try:
                async with session.ws_connect(origin + PREFIX + "/connect", headers=auth, heartbeat=15) as ws:
                    print("Connected to Render. Keep this window open.", flush=True)
                    async for message in ws:
                        if message.type == WSMsgType.TEXT:
                            task = asyncio.create_task(answer(session, origin, auth, backend, message.json()))
                            tasks.add(task)
                            task.add_done_callback(tasks.discard)
            except aiohttp.WSServerHandshakeError as error:
                if error.status in {401, 403}:
                    raise SystemExit("Render rejected the camera key. Check VISIONPULSE_CAMERA_KEY.") from None
                print(f"Render connector returned HTTP {error.status}. Retrying...", flush=True)
            except (aiohttp.ClientError, ConnectionError, TimeoutError):
                print("Render connector disconnected. Retrying...", flush=True)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
            await asyncio.sleep(3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["serve", "connect"])
    parser.add_argument("--url", default="https://vs-pulse.onrender.com")
    parser.add_argument("--backend-port", type=int, default=8767)
    args = parser.parse_args()
    key = os.environ.get("VISIONPULSE_CAMERA_KEY", "").strip()
    if args.mode == "serve":
        if key and (len(key) < 32 or len(os.environ.get("VISIONPULSE_WORKSPACE_CODE", "").strip()) < 16):
            raise SystemExit("Set a camera key of at least 32 characters and a workspace code of at least 16.")
        web.run_app(make_app(key, int(os.environ.get("VISIONPULSE_PORT", "8765"))),
                    host="127.0.0.1", port=PORT, access_log=None, handler_cancellation=True)
        return
    origin = args.url.rstrip("/")
    url = urlsplit(origin)
    if (url.scheme != "https" or not url.hostname or url.username is not None
            or url.path or url.query or url.fragment):
        parser.error("--url must be the HTTPS address of your Render service")
    key = key or getpass("Paste the Render camera key: ").strip()
    if len(key) < 32:
        parser.error("The camera key must be at least 32 characters")
    with suppress(KeyboardInterrupt):
        asyncio.run(connect(origin, key, args.backend_port))


if __name__ == "__main__":
    main()
