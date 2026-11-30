import hashlib
import hmac

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.gateway import create_gateway


@pytest.mark.parametrize(
    "path,port",
    [
        ("/webhooks/monyfriend", 8001),
        ("/webhooks/monyfriend/", 8001),
        ("/webhooks/whatsapp", 8000),
        ("/webhooks/monyfriend-other", 8000),
        ("/", 8000),
        ("/api/example", 8000),
    ],
)
def test_callbacks_and_other_app_routes_are_separate(path, port):
    seen = []

    def upstream(request):
        seen.append(request)
        return httpx.Response(200, stream=httpx.ByteStream(b"challenge"))

    with TestClient(create_gateway(httpx.MockTransport(upstream))) as client:
        response = client.get(path + "?hub.challenge=hello%2Bworld&hub.mode=subscribe")
    assert response.text == "challenge"
    assert len(seen) == 1 and seen[0].url.port == port
    assert seen[0].url.path == path
    assert seen[0].url.params["hub.challenge"] == "hello+world"


@pytest.mark.parametrize("path,port", [("/webhooks/monyfriend", 8001), ("/webhooks/whatsapp", 8000)])
def test_signed_webhooks_are_forwarded_verbatim(path, port):
    body = b'{"object":"whatsapp_business_account", "entry": []}'
    signature = "sha256=" + hmac.new(b"test-secret", body, hashlib.sha256).hexdigest()

    def upstream(request):
        assert request.url.port == port
        assert request.method == "POST" and request.content == body
        assert request.headers["X-Hub-Signature-256"] == signature
        return httpx.Response(
            202, stream=httpx.ByteStream(b'{"received":true}'), headers={"content-type": "application/json"}
        )

    with TestClient(create_gateway(httpx.MockTransport(upstream))) as client:
        response = client.post(path, content=body, headers={"X-Hub-Signature-256": signature})
    assert response.status_code == 202 and response.json() == {"received": True}


def test_unavailable_upstream_does_not_fall_back_to_other_project():
    seen = []

    def unavailable(request):
        seen.append(request.url.port)
        raise httpx.ConnectError("Offline", request=request)

    with TestClient(create_gateway(httpx.MockTransport(unavailable))) as client:
        response = client.get("/webhooks/monyfriend")
    assert response.status_code == 502 and seen == [8001]


def test_settings_report_the_dedicated_monyfriend_callback(client):
    from backend.app.db import SessionLocal
    from backend.app.security import store_setting

    with SessionLocal() as db:
        store_setting(db, "public_base_url", "https://example.ngrok-free.dev")
        db.commit()
    assert (
        client.get("/api/settings").json()["callback_url"]
        == "https://example.ngrok-free.dev/webhooks/monyfriend"
    )
