# SPDX-License-Identifier: AGPL-3.0-only
"""Session-bound review, approval, read-back and undo for the hosted chat service."""
from __future__ import annotations

import asyncio
import html
import json
import time
import uuid
from contextlib import asynccontextmanager
from typing import Literal

from cryptography.fernet import InvalidToken
from fastapi import HTTPException, Query, Request

from .site_access import SITE_KINDS, Document, access, conflict, validate_resource
from .site_edits import Review, replace


class Sites:
    def __init__(self, store, vault, resources):
        self.resources = resources
        self.store, self.vault = store, vault
        self.slots = asyncio.Semaphore(6)
        with store.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS site_changes(
                    id TEXT PRIMARY KEY, subject TEXT NOT NULL, session_id TEXT NOT NULL,
                    conversation TEXT NOT NULL, connector TEXT NOT NULL, state TEXT NOT NULL,
                    expires INTEGER NOT NULL, patch TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS site_expiry ON site_changes(expires);
                CREATE INDEX IF NOT EXISTS site_owner ON site_changes(subject, session_id, conversation);
                CREATE TABLE IF NOT EXISTS site_limits(subject TEXT PRIMARY KEY, minute INTEGER, uses INTEGER);
                CREATE TRIGGER IF NOT EXISTS forget_site AFTER DELETE ON connectors
                    BEGIN DELETE FROM site_changes WHERE connector=old.id; END;
                CREATE TRIGGER IF NOT EXISTS forget_reviews AFTER DELETE ON sessions
                    BEGIN DELETE FROM site_changes WHERE session_id=old.id; END;
            """)

    def reserve(self, subject):
        if self.slots.locked():
            raise HTTPException(429, "Website connections are busy.")
        now = int(time.time())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM site_changes WHERE expires<=?", (now,))
            db.execute("DELETE FROM site_limits WHERE minute<?", (now // 60,))
            db.execute("""INSERT INTO site_limits VALUES(?,?,1)
                        ON CONFLICT(subject) DO UPDATE SET uses=uses+1""", (subject, now // 60))
            if db.execute("SELECT uses FROM site_limits WHERE subject=?", (subject,)).fetchone()[0] > 30:
                raise HTTPException(429, "Please wait before using the website again.")

    @asynccontextmanager
    async def open(self, owner, connector):
        subject = owner["subject"]
        if connector.startswith("service-"):
            self.reserve(subject)
            async with self.slots:
                yield await self.resources.website(owner, connector)
            return
        row = self.vault.get(subject, connector)
        if row["kind"] not in SITE_KINDS or row["status"] != "connected":
            raise HTTPException(422, "Test this website connection first.")
        self.reserve(subject)

        def saved():
            with self.store.connect() as db:
                return bool(db.execute("""SELECT 1 FROM connectors c JOIN sessions s ON s.subject=c.subject
                    WHERE c.id=? AND c.subject=? AND c.status='connected' AND s.id=? AND s.expires>?""",
                    (connector, subject, owner["id"], int(time.time()))).fetchone())

        try:
            secret = self.store.decrypt(row["secret"])
        except InvalidToken:
            raise HTTPException(422, "Reconnect this website.") from None
        async with self.slots, access(row, secret, saved) as site:
            yield row, site

    async def context(self, owner, body):
        async with self.open(owner, body.site.connector) as (row, site):
            validate_resource(row["kind"], body.site.resource)
            document = await site.read(body.site.resource)
            site.guard()
            review = Review(row, body, document)
            site.clean(review.prompt)
        with self.store.connect() as db:
            messages, sources = self.store.projects.context(
                db, owner["subject"], body.conversation_id, body.model, review.prompt
            )
        return review, messages, sources

    @staticmethod
    def card(identifier, state, patch, row):
        return dict(id=identifier, state=state, name=row["name"], target=row["target"],
                    resource=patch["resource"], connector=row["id"],
                    edits=[dict(label=c["label"], before=html.unescape(c["before"]), after=html.unescape(c["after"]))
                           for c in patch["changes"]])

    def complete(self, owner, body, result, sources, review):
        patch, card = None, None
        if review:
            try:
                result["text"], patch = review.decode(result["text"])
            except (TypeError, ValueError, RecursionError, OverflowError):
                # The gateway still completed a billable call. Never leak or execute malformed output.
                result["text"] = ""
                result["site_invalid"] = True
        if patch:
            identifier = uuid.uuid4().hex
            card = self.card(identifier, "review", patch, review.row)
            if review.row["kind"] == "managed":
                patch["managed"] = review.row

        def remember(db):
            if card and db.execute("""SELECT 1 FROM sessions s WHERE s.subject=? AND s.id=? AND s.expires>?
                AND (? OR EXISTS(SELECT 1 FROM connectors c WHERE c.subject=s.subject AND c.id=? AND c.status='connected'))""",
                (owner["subject"], owner["id"], int(time.time()), "managed" in patch, card["connector"])).fetchone():
                db.execute("INSERT INTO site_changes VALUES(?,?,?,?,?,?,?,?)", (
                    identifier, owner["subject"], owner["id"], body.conversation_id,
                    card["connector"], "review", int(time.time()) + 900, self.store.encrypt(json.dumps(patch))))
                result["site_change"] = identifier

        self.store.finish_call(owner["subject"], body, result["text"], result, sources, remember)
        if "site_change" in result:
            result["proposal"] = card

    def recent(self, owner, conversation):
        with self.store.connect() as db:
            data = db.execute("""SELECT p.id AS change_id, p.state, p.patch, c.name, c.id, c.target
                FROM site_changes p LEFT JOIN connectors c ON p.connector=c.id AND c.subject=p.subject
                WHERE p.subject=? AND p.session_id=? AND p.conversation=? AND p.expires>?
                ORDER BY p.rowid DESC LIMIT 10""",
                (owner["subject"], owner["id"], conversation, int(time.time()))).fetchall()
        cards = []
        for r in reversed(data):
            patch = json.loads(self.store.decrypt(r["patch"]))
            if r["id"] or "managed" in patch:
                cards.append(self.card(r["change_id"], r["state"], patch, patch.get("managed", r)))
        return cards

    def claim(self, owner, identifier, action):
        expected = "applied" if action == "undo" else "review"
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            record = db.execute("""SELECT p.* FROM site_changes p
                JOIN conversations c ON c.id=p.conversation AND c.subject=p.subject
                WHERE p.id=? AND p.subject=? AND p.session_id=? AND p.expires>?""",
                (identifier, owner["subject"], owner["id"], int(time.time()))).fetchone()
            if not record:
                raise HTTPException(404, "Review missing or expired.")
            if record["state"] != expected:
                conflict()
            if action == "dismiss":
                db.execute("DELETE FROM site_changes WHERE id=?", (identifier,))
                return
            # Two different proposals may refer to the same live revision. Serialize writes
            # per connection even when separate Passenger workers receive those requests.
            if db.execute("""SELECT 1 FROM site_changes
                WHERE connector=? AND state='checking' AND expires>?""",
                (record["connector"], int(time.time()))).fetchone():
                conflict()
            # Reserve exactly once before I/O, including across Passenger workers. Never retry an unknown write.
            db.execute("UPDATE site_changes SET state='checking', expires=? WHERE id=?",
                       (int(time.time()) + 90, identifier))
        return record

    async def publish(self, owner, identifier, action):
        record = self.claim(owner, identifier, action)
        if action == "dismiss":
            return {"state": "dismissed"}
        undo = action == "undo"
        state = "failed"
        try:
            patch = json.loads(self.store.decrypt(record["patch"]))
            resource = patch["resource"]
            async with self.open(owner, record["connector"]) as (row, site):
                if "managed" in patch and row != patch["managed"]:
                    conflict()
                current = await site.read(resource)
                if current.digest != patch["after" if undo else "before"]:
                    conflict()
                updated = replace(current.text, patch, undo)
                if Document(updated).digest != patch["before" if undo else "after"]:
                    conflict()
                state = "unknown"
                await site.write(resource, current, updated)
                state = "undone" if undo else "applied"
        except HTTPException as error:
            if error.status_code == 409:
                state = "stale"
            raise
        finally:
            with self.store.connect() as db:
                db.execute("""UPDATE site_changes SET state=?, expires=? WHERE id=? AND state='checking'""",
                           (state, int(time.time()) + 3600, identifier))
        return {"state": state}


def install_sites(app, store, vault, authenticated, resources):
    sites = Sites(store, vault, resources)

    @app.post("/api/sites/{connector}/list")
    async def listing(connector: str, request: Request, collection: Literal["pages", "posts"] = "pages",
                      page: int = Query(1, ge=1, le=200)):
        owner = authenticated(request, True)
        if connector.startswith("service-"):
            raise HTTPException(422, "Select a site file.")
        async with sites.open(owner, connector) as (_, site):
            return await site.pages(collection, page)

    @app.post("/api/site-changes/{identifier}/{action}")
    async def publish(identifier: str, action: Literal["apply", "undo", "dismiss"], request: Request):
        return await sites.publish(authenticated(request, True), identifier, action)

    return sites
