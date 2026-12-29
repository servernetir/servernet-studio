# SPDX-License-Identifier: AGPL-3.0-only
"""A user-selected site and short preference. A saved pin never grants access."""
from __future__ import annotations

import json
import re
import time

from cryptography.fernet import InvalidToken
from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .projects import ProjectId


class Preference(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    project_id: ProjectId | None = None
    key: str | None = Field(pattern=r"^service-[1-9][0-9]{0,17}$")
    domain: str | None = Field(default=None, min_length=1, max_length=253)
    note: str = Field(default="", max_length=500)


EMPTY = {"key": None, "domain": None, "note": ""}
SENSITIVE = re.compile(
    r"-----BEGIN [^-]*PRIVATE KEY|\b(?:Bearer|Basic)\s+[A-Za-z0-9_./+=-]{8,}"
    r"|://[^/\s:@]+:[^/\s@]+@|\b(?:sk-|github_pat_|gh[pousr]_|xox[baprs]-)[\w-]{8,}"
    r"|(?:password|passwd|api[ _-]?key|secret|token|authorization|cookie|رمز(?: عبور)?|"
    r"گذرواژه|توکن|کلید خصوصی|şifre|parola|anahtar)[\"']?\s*[:=]"
    r"|[\x00-\x08\x0b\x0c\x0e-\x1f]",
    re.I,
)


def matches(pin, card, revision):
    return (
        isinstance(revision, str) and bool(revision.strip()) and pin["revision"] == revision
        and card.get("kind") == "hosting" and card.get("status") == "active"
        and card.get("website") is True and card.get("key") == pin["key"]
        and card.get("domain") == pin["domain"]
    )


class SiteMemory:
    def __init__(self, resources):
        self.resources = resources
        self.store = resources.store
        with self.store.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS studio_site_memory(
                subject TEXT NOT NULL, scope TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(subject, scope))""")

    def scope(self, db, row, project):
        if not db.execute("SELECT 1 FROM sessions WHERE id=? AND subject=? AND expires>?",
                          (row["id"], row["subject"], int(time.time()))).fetchone():
            raise HTTPException(401, "Session expired.")
        if project is not None:
            self.store.projects.owned(db, row["subject"], project)
        return row["subject"], project or ""

    def load(self, db, owner):
        record = db.execute("SELECT payload FROM studio_site_memory WHERE subject=? AND scope=?", owner).fetchone()
        if not record:
            return None
        try:
            entry = json.loads(self.store.decrypt(record["payload"]))
            if entry["owner"] == list(owner):
                return entry["pin"]
        except (InvalidToken, ValueError, KeyError, TypeError):
            pass
        return None

    async def get(self, row, project):
        with self.store.connect() as db:
            pin = self.load(db, self.scope(db, row, project))
        if not pin:
            return EMPTY
        try:
            card, revision = await self.resources.detail(row, pin["key"])
        except HTTPException as error:
            if error.status_code in (403, 404, 409):
                return EMPTY
            raise
        if not matches(pin, card, revision):
            return EMPTY
        # A concurrent clear or logout during the request must take effect.
        with self.store.connect() as db:
            if self.load(db, self.scope(db, row, project)) != pin:
                return EMPTY
        return {key: pin[key] for key in EMPTY}

    async def save(self, row, preference):
        project = preference.project_id
        if preference.key is None:
            with self.store.connect() as db:
                db.execute("DELETE FROM studio_site_memory WHERE subject=? AND scope=?", self.scope(db, row, project))
            return EMPTY
        if not preference.domain or SENSITIVE.search(preference.note):
            raise HTTPException(422, "Choose a site and enter only non-sensitive preferences.")
        with self.store.connect() as db:
            self.scope(db, row, project)
        card, revision = await self.resources.detail(row, preference.key)
        pin = dict(key=preference.key, domain=preference.domain, note=preference.note.strip(), revision=revision)
        if not matches(pin, card, revision):
            raise HTTPException(409, "Refresh the available websites.")
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            owner = self.scope(db, row, project)
            payload = self.store.encrypt(json.dumps(dict(owner=owner, pin=pin)))
            db.execute("""INSERT INTO studio_site_memory(subject,scope,payload) VALUES(?,?,?)
                          ON CONFLICT(subject,scope) DO UPDATE SET payload=excluded.payload""", (*owner, payload))
        return {key: pin[key] for key in EMPTY}

    def guidance(self, row, conversation_id, validated_card):
        """Only for a live, server-verified detail card with its revision attached."""
        with self.store.connect() as db:
            db.execute("BEGIN")
            chat = db.execute("""SELECT p.project_id FROM conversations c
                LEFT JOIN studio_conversation_projects p ON p.conversation=c.id AND p.subject=c.subject
                WHERE c.subject=? AND c.id=?""", (row["subject"], conversation_id)).fetchone()
            if not chat:
                return ""
            try:
                pin = self.load(db, self.scope(db, row, chat["project_id"]))
            except HTTPException:
                return ""
        if pin and matches(pin, validated_card, validated_card.get("revision")):
            return pin["note"]
        return ""


def install_site_memory(app, resources, authenticated):
    memory = SiteMemory(resources)

    @app.get("/api/site-memory")
    async def read(request: Request, project_id: ProjectId | None = None):
        return await memory.get(authenticated(request), project_id)

    @app.post("/api/site-memory")
    async def write(request: Request):
        row = authenticated(request, True)
        # Do not echo submitted notes in validation errors.
        try:
            preference = Preference.model_validate(await request.json())
        except (ValueError, RecursionError):
            raise HTTPException(422, "Invalid site preference.") from None
        return await memory.save(row, preference)

    return memory
