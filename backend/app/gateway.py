"""Share the ngrok origin without sending the two projects each other's webhooks.

Only /webhooks/monyfriend is sent to Money Friend on 8001. All other paths
continue to the existing chatbot on 8000, including /webhooks/whatsapp.
"""

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Response
from starlette.background import BackgroundTask
from starlette.responses import StreamingResponse

from .config import WHATSAPP_WEBHOOK_PATH

HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}


def forwarded_headers(headers):
    blocked = HOP_HEADERS | {
        name.strip().lower() for name in headers.get("connection", "").split(",") if name.strip()
    }
    return [(name, value) for name, value in headers.raw if name.decode().lower() not in blocked]


def create_gateway(transport=None):
    @asynccontextmanager
    async def lifespan(app):
        async with httpx.AsyncClient(transport=transport, timeout=30, follow_redirects=False) as client:
            app.state.upstream = client
            yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
    async def forward(request: Request, path: str):
        port = 8001 if request.url.path.rstrip("/") == WHATSAPP_WEBHOOK_PATH else 8000
        raw_path = request.scope["raw_path"].decode("ascii")
        query = request.scope["query_string"].decode("ascii")
        url = f"http://127.0.0.1:{port}{raw_path}" + ("?" + query if query else "")
        client = request.app.state.upstream
        outgoing = client.build_request(
            request.method, url, headers=forwarded_headers(request.headers), content=request.stream()
        )
        try:
            upstream = await client.send(outgoing, stream=True)
        except httpx.RequestError:
            return Response("Upstream service unavailable", status_code=502)
        response = StreamingResponse(
            upstream.aiter_raw(),
            status_code=upstream.status_code,
            background=BackgroundTask(upstream.aclose),
        )
        response.raw_headers = forwarded_headers(upstream.headers)
        return response

    return app


app = create_gateway()
