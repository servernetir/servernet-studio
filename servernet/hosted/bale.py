# SPDX-License-Identifier: AGPL-3.0-only
"""Bale is a one-time delivery channel. Only the existing console grants access."""

import hashlib
import re

import httpx
from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse


def install_bale(app, settings, store, client, authenticated):
    with store.connect() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS bale_sessions("
            "session TEXT PRIMARY KEY, binding TEXT NOT NULL, draft TEXT)"
        )
        db.execute(
            "CREATE TRIGGER IF NOT EXISTS bale_cleanup AFTER DELETE ON sessions "
            "BEGIN DELETE FROM bale_sessions WHERE session=old.id; END"
        )

    @app.post("/auth/bale")
    async def launch(request: Request):
        if request.headers.get("origin") != settings.console:
            raise HTTPException(403, "Launch from ServerNet.")
        content_type = request.headers.get("content-type", "").split(";")[0]
        data = await request.body()
        if content_type != "application/x-www-form-urlencoded" or not re.fullmatch(
            rb"ticket=[0-9a-f]{64}", data
        ):
            raise HTTPException(400, "Invalid Studio launch.")
        try:
            result = await client.post(
                settings.console + "/api/studio/bale/exchange",
                json = {"client_secret": settings.client_secret, "ticket": data[7:].decode()},
            )
            result.raise_for_status()
            payload = result.json()
            draft, binding = payload["draft"], payload["link"]
            if not re.fullmatch(r"[a-f0-9]{32}", binding) or not isinstance(draft, str) or len(draft) > 1000:
                raise ValueError("Invalid launch.")
            payload["expires_in"] = min(1800, int(payload["expires_in"]))
            cookie, ttl = store.create_session(payload)
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            raise HTTPException(401, "ورود انجام نشد. مینی‌اپ را ببند و دوباره از بله باز کن.") from None

        with store.connect() as db:
            db.execute(
                "INSERT INTO bale_sessions VALUES(?,?,?)",
                (hashlib.sha256(cookie.encode()).hexdigest(), binding, store.encrypt(draft) if draft else None),
            )
        response = RedirectResponse("/#bale" if draft else "/", 303)
        response.set_cookie(
            settings.cookie, cookie, max_age = ttl, secure = not settings.testing,
            httponly = True, samesite = "lax", path = "/",
        )
        return response

    @app.post("/api/bale/draft")
    async def take_draft(request: Request):
        row = authenticated(request, True)
        with store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            draft = db.execute("SELECT draft FROM bale_sessions WHERE session=?", (row["id"],)).fetchone()
            if not draft or not draft[0]:
                return {"draft": ""}
            text = store.decrypt(draft[0])
            db.execute("UPDATE bale_sessions SET draft=NULL WHERE session=?", (row["id"],))
        return {"draft": text}

    async def check(proof, event = None):
        try:
            reply = await client.post(
                settings.console + "/api/studio/bale/check",
                json = dict(proof, client_secret = settings.client_secret, event = event),
                timeout = 8,
            )
            return reply.status_code == 200 and reply.json().get("active") is True
        except (httpx.HTTPError, ValueError, AttributeError):
            return False

    async def authorize(request):
        cookie = request.cookies.get(settings.cookie)
        if not cookie or not request.url.path.startswith("/api/") or request.url.path == "/api/logout":
            return None
        session = hashlib.sha256(cookie.encode()).hexdigest()
        with store.connect() as db:
            link = db.execute("SELECT binding FROM bale_sessions WHERE session=?", (session,)).fetchone()
        if not link:
            return None
        try:
            row = store.session(cookie)
        except HTTPException:
            return False
        proof = {
            "subject": row["subject"],
            "link": link[0],
            "digest": hashlib.sha256(store.decrypt(row["token"]).encode()).hexdigest(),
        }
        if not await check(proof):
            return False
        return proof

    async def notify(request, response, proof):
        if proof and request.method == "POST" and response.status_code == 200:
            match = re.fullmatch(
                r"/api/(?:publications/[a-f0-9]{32}/(publish)|(work)/[a-f0-9]{32}/confirm)",
                request.url.path,
            )
            if match:
                await check(proof, match[1] or match[2])

    return authorize, notify
