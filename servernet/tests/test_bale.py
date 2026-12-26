# SPDX-License-Identifier: AGPL-3.0-only
import asyncio
import hashlib
import json

import httpx
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from servernet.hosted.app import Settings, create_app


def test_signed_bale_handoff_previews_once_and_revocation_stops_session(tmp_path):
    settings = Settings(
        origin = "https://studio.servernet.test",
        client_secret = "x" * 44, encryption_key = Fernet.generate_key().decode(),
        database = tmp_path / "studio.db",
        source_url = "https://github.com/servernetir/servernet-studio", testing = True,
    )
    used = []
    active = [True]
    draft = "صفحه تماس سایتم را بساز"

    def remote(request):
        data = json.loads(request.content)
        assert data["client_secret"] == settings.client_secret
        if request.url.path == "/api/studio/bale/exchange":
            if data["ticket"] in used:
                return httpx.Response(403)
            used.append(data["ticket"])
            return httpx.Response(200, json = {
                "customer": {"id": "543", "name": "Test user"},
                "access_token": "test-only-grant", "link": "f" * 32,
                "expires_in": 7200, "draft": draft,
            })
        assert request.url.path == "/api/studio/bale/check"
        assert data["digest"] == hashlib.sha256(b"test-only-grant").hexdigest()
        assert data["subject"] == "543" and data["link"] == "f" * 32
        return httpx.Response(200, json = {"active": active[0]})

    client = httpx.AsyncClient(transport = httpx.MockTransport(remote))
    app = create_app(settings, client)
    with TestClient(app, base_url = settings.origin, follow_redirects = False) as browser:
        target, form = "/auth/bale", {"ticket": "a" * 64}
        origin = {"Origin": settings.console}
        assert browser.post(target, data = form).status_code == 403
        assert browser.post(target, data = dict(form, subject = "123"), headers = origin).status_code == 400
        assert browser.post(target, json = form, headers = origin).status_code == 400
        assert not used
        response = browser.post(target, data = form, headers = origin)
        assert response.status_code == 303 and response.headers["location"] == "/#bale"
        assert "HttpOnly" in response.headers["set-cookie"] and "Max-Age=1800" in response.headers["set-cookie"]
        assert "test-only-grant" not in str(response.headers)
        assert browser.post(target, data = form, headers = origin).status_code == 401
        session = browser.get("/api/session").json()
        assert session["name"] == "Test user" and "draft" not in session
        path = "/api/bale/draft"
        assert browser.post(path).status_code == 403
        headers = {"origin": settings.origin, "x-csrf-token": session["csrf"]}
        assert browser.post(path, headers = headers).json()["draft"] == draft
        assert browser.post(path, headers = headers).json()["draft"] == ""
        active[0] = False
        assert browser.get("/api/session").status_code == 401
        assert browser.get("/api/conversations").status_code == 401
        assert browser.post(path, headers = headers).status_code == 401
    asyncio.run(client.aclose())
