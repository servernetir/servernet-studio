# SPDX-License-Identifier: AGPL-3.0-only
"""Bale is a one-time delivery channel. Only the existing console grants access."""

import hashlib
import re

import httpx
from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse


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

    @app.post("/auth/bale/embedded", response_class = HTMLResponse)
    @app.post("/auth/bale")
    async def launch(request: Request):
        embedded = request.url.path == "/auth/bale/embedded"
        # The main Mini App is registered on the original apex. Inline
        # buttons may use the cloud apex. No subdomain wildcard or opaque origin.
        allowed = ("https://servernet.cloud", "https://servernet.ir") if embedded else (settings.console,)
        if request.headers.get("origin") not in allowed:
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
        if embedded:
            # This document alone can be framed by Bale. It never sets or consumes
            # the regular Studio login cookie, even in a first-party WebView.
            html = (settings.assets / "index.html").read_text(encoding = "utf-8")
            if '<head>' not in html or not re.fullmatch(r"[A-Za-z0-9_-]{43}", cookie):
                raise HTTPException(503, "Studio is unavailable.")
            meta = f'<meta name="studio-bale" content="{cookie}" data-draft="{int(bool(draft))}">'
            request.state.bale_frame = True
            return HTMLResponse(html.replace("<head>", "<head>" + meta, 1))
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
                # Bucket the console throttle by active grant, not the shared Studio IP.
                headers = {"Authorization": "Bearer " + proof["digest"]},
                timeout = 8,
            )
            return reply.status_code == 200 and reply.json().get("active") is True
        except (httpx.HTTPError, ValueError, AttributeError):
            return False

    async def authorize(request):
        embedded = request.headers.get("x-studio-bale")
        if embedded is not None and (not re.fullmatch(r"[a-zA-Z0-9_-]{43}", embedded)
                                     or not request.url.path.startswith("/api/")):
            return False
        cookie = embedded or request.cookies.get(settings.cookie)
        if not cookie or not request.url.path.startswith("/api/"):
            return None
        session = hashlib.sha256(cookie.encode()).hexdigest()
        with store.connect() as db:
            link = db.execute("SELECT binding FROM bale_sessions WHERE session=?", (session,)).fetchone()
        if not link:
            return False if embedded else None
        if request.url.path == "/api/logout":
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
