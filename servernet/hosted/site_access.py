# SPDX-License-Identifier: AGPL-3.0-only
"""Customer website transports. No model-selected URLs, shell or general file API."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import re
import secrets
import stat
from contextlib import asynccontextmanager
from dataclasses import dataclass

import asyncssh
import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field


SITE_KINDS = ("wordpress", "webdisk", "sftp")
PORTS = dict(wordpress=443, webdisk=2078, sftp=22)
FOLDER = r"[A-Za-z0-9_-]{1,64}"
FILES = re.compile(rf"(?:{FOLDER}/){{0,6}}[A-Za-z0-9_-]{{1,100}}\.(?:html?|css)")
WP_RESOURCE = re.compile(r"(pages|posts)/([1-9][0-9]{0,11})")
MAX_FILE = 256 * 1024
MAX_REPLY = 1024 * 1024


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    connector: str = Field(pattern=r"^([a-f0-9]{32}|service-[1-9][0-9]{0,17})$")
    resource: str = Field(min_length=1, max_length=240)


def site_values(form, name):
    from . import connectors

    user, password = form.username, form.secret.get_secret_value()
    if not user or not re.fullmatch(r"[a-zA-Z0-9_.@+-]{1,100}", user):
        raise ValueError
    if not password.strip() or len(password) > 512 or any(ord(c) < 32 for c in password):
        raise ValueError
    host = form.target.strip().removeprefix("https://").rstrip("/")
    host, _, folder = host.partition("/")
    host = connectors.public_host(host)
    if folder and not re.fullmatch(rf"{FOLDER}(?:/{FOLDER}){{0,4}}", folder):
        raise ValueError
    if form.kind == "sftp":
        if user.lower() in ("root", "administrator") or not form.host_key_sha256:
            raise ValueError
        if folder and folder.split("/")[0] not in ("www", "public_html", "httpdocs", "htdocs"):
            raise ValueError
    elif form.host_key_sha256 or ":" in host:
        raise ValueError
    if form.kind == "wordpress":
        password = password.replace(" ", "")
        if not re.fullmatch("[a-zA-Z0-9]{24}", password):
            raise ValueError
    if form.kind == "webdisk" and (folder or "@" not in user):
        raise ValueError
    port = PORTS[form.kind]
    if form.port not in (None, port):
        raise ValueError
    return dict(kind=form.kind, name=name, target=host + ("/" + folder if folder else ""),
                username=user, port=port, secret=json.dumps(dict(password=password, pin=form.host_key_sha256)))


@dataclass(frozen=True)
class Document:
    text: str
    etag: str = ""

    @property
    def digest(self):
        return hashlib.sha256(self.text.encode()).hexdigest()


def validate_resource(kind, resource):
    if not (WP_RESOURCE if kind == "wordpress" else FILES).fullmatch(resource):
        raise HTTPException(422, "Choose an existing page or supported site file.")


def conflict():
    raise HTTPException(409, "The website changed. Review a new proposal.")


class Website:
    def __init__(self, row, secret, saved):
        self.kind, self.user = row["kind"], row["username"]
        self.host, _, self.folder = row["target"].partition("/")
        self.port = PORTS[self.kind]
        credentials = json.loads(secret)
        self.password, self.pin = credentials["password"], credentials["pin"]
        self.auth = base64.b64encode(f"{self.user}:{self.password}".encode()).decode()
        self.saved = saved

    def guard(self):
        if not self.saved():
            raise HTTPException(404, "Connection removed.")

    def clean(self, value):
        if not isinstance(value, str) or any(
            x in value for x in (self.password, self.auth, "-----BEGIN ", "<?", "\x00")
        ):
            raise ValueError
        if self.kind == "wordpress" and self.password in re.sub(r"\s", "", value):
            raise ValueError
        if len(value.encode()) > MAX_FILE:
            raise ValueError
        return value

    async def request(self, method, path, *, headers=None, body=None, expected=(200,)):
        # Pin the TCP address, retaining the original TLS SNI and Host. No redirect or proxy.
        authority = self.host if self.port == 443 else f"{self.host}:{self.port}"
        address = f"[{self.address}]" if self.address.version == 6 else str(self.address)
        base = "/" + self.folder if self.folder else ""
        if self.kind == "wordpress":
            base += "/wp-json/wp/v2"
        url = f"https://{address}:{self.port}{base}/{path}"
        self.guard()
        async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=7) as client:
            async with client.stream(
                method, url, headers={"Host": authority, "Authorization": "Basic " + self.auth,
                                      "Accept-Encoding": "identity", **(headers or {})},
                extensions={"sni_hostname": self.host}, content=body,
            ) as response:
                if response.status_code in (409, 412):
                    conflict()
                if response.status_code not in expected or response.headers.get("content-encoding", "identity") != "identity":
                    raise ValueError
                data = bytearray()
                async for part in response.aiter_raw():
                    if len(data) + len(part) > MAX_REPLY:
                        raise ValueError
                    data.extend(part)
                return bytes(data), response.headers.get("etag", "")

    async def check(self):
        if self.kind == "sftp":
            await self.sftp_dir()
        elif self.kind == "webdisk":
            await self.request("PROPFIND", "", headers={"Depth": "0"}, expected=(207,))
        else:
            data, _ = await self.request("GET", "users/me?_fields=id")
            if type(json.loads(data).get("id")) is not int:
                raise ValueError
        return True

    async def pages(self, collection, page):
        if self.kind != "wordpress" or collection not in ("pages", "posts"):
            raise ValueError
        data, _ = await self.request(
            "GET", f"{collection}?context=edit&status=publish&per_page=50&page={page}&_fields=id,title,content.protected"
        )
        records = json.loads(data)
        if not isinstance(records, list) or len(records) > 50:
            raise ValueError
        return {"more": len(records) == 50, "items": [
            {"resource": f"{collection}/{item['id']}", "title": self.clean(item["title"]["raw"])[:110]}
            for item in records
            if type(item.get("id")) is int and item.get("content", {}).get("protected") is False
        ]}

    async def sftp_dir(self, resource=""):
        path = "."
        folders = ([self.folder] if self.folder else []) + resource.split("/")[:-1]
        for folder in filter(None, "/".join(folders).split("/")):
            path += "/" + folder
            if not stat.S_ISDIR((await self.files.lstat(path)).permissions or 0):
                raise ValueError
        if not stat.S_ISDIR((await self.files.stat(path)).permissions or 0):
            raise ValueError
        return path

    async def sftp_file(self, resource):
        path = await self.sftp_dir(resource) + "/" + resource.rsplit("/", 1)[-1]
        info = await self.files.lstat(path)
        if not stat.S_ISREG(info.permissions or 0) or info.size is None or info.size > MAX_FILE:
            raise ValueError
        return path, info

    async def read(self, resource):
        validate_resource(self.kind, resource)
        self.guard()
        if self.kind == "sftp":
            path, info = await self.sftp_file(resource)
            async with self.files.open(path, "rb") as stream:
                raw = await stream.read(MAX_FILE + 1)
            if len(raw) != info.size:
                conflict()
            return Document(self.clean(raw.decode()))
        if self.kind == "webdisk":
            raw, tag = await self.request("GET", resource)
            if not re.fullmatch(r'"[!-~]{1,160}"', tag) or '"' in tag[1:-1]:
                raise ValueError
            return Document(self.clean(raw.decode()), tag)
        raw, _ = await self.request("GET", resource + "?context=edit&_fields=id,status,content")
        item = json.loads(raw)
        if (str(item["id"]) != resource.split("/")[1] or item["status"] != "publish"
                or item["content"]["protected"] is not False):
            raise ValueError
        return Document(self.clean(item["content"]["raw"]))

    async def write(self, resource, before, text):
        validate_resource(self.kind, resource)
        self.clean(text)
        self.guard()
        if self.kind == "wordpress":
            raw, _ = await self.request("POST", resource + "?_fields=id",
                                        headers={"Content-Type": "application/json"},
                                        body=json.dumps({"content": text}, ensure_ascii=False).encode())
            if str(json.loads(raw)["id"]) != resource.split("/")[1]:
                raise ValueError
        elif self.kind == "webdisk":
            mime = "text/css" if resource.endswith(".css") else "text/html"
            await self.request("PUT", resource, headers={"If-Match": before.etag, "Content-Type": mime + "; charset=utf-8"},
                               body=text.encode(), expected=(200, 204))
        else:
            path, info = await self.sftp_file(resource)
            temp = path.rsplit("/", 1)[0] + "/.studio-" + secrets.token_hex(16) + ".tmp"
            created = False
            try:
                async with self.files.open(temp, "xb", attrs=asyncssh.SFTPAttrs(permissions=0o600)) as stream:
                    created = True
                    await stream.write(text.encode())
                await self.files.chmod(temp, info.permissions & 0o666)
                if (await self.read(resource)).digest != before.digest:
                    conflict()
                self.guard()
                await self.files.posix_rename(temp, path)
                created = False
            finally:
                if created:
                    await self.files.remove(temp)
        if (await self.read(resource)).text != text:
            raise HTTPException(502, "Cannot verify the published content. Check the site before retrying.")


class PasswordClient(asyncssh.SSHClient):
    def __init__(self, site):
        self.site = site
        self.offered = False

    def validate_host_public_key(self, host, addr, port, key):
        return secrets.compare_digest(key.get_fingerprint("sha256"), self.site.pin)

    def password_auth_requested(self):
        if self.offered or not self.site.saved():
            return None
        self.offered = True
        return self.site.password


@asynccontextmanager
async def access(row, secret, saved):
    from . import connectors
    try:
        async with asyncio.timeout(18):
            site = Website(row, secret, saved)
            site.address = await connectors.resolve_public_address(site.host, site.port)
            site.guard()
            if site.kind != "sftp":
                yield site
                return
            auth = PasswordClient(site)
            with await connectors.connect_public_address(site.address, site.port) as sock:
                async with asyncssh.connect(
                    site.host, port=site.port, sock=sock, config=None, username=site.user,
                    client_keys=[], client_certs=[], agent_path=None, pkcs11_provider=None,
                    preferred_auth="password", public_key_auth=False, password_auth=True,
                    kbdint_auth=False, host_based_auth=False, known_hosts=((), (), ()),
                    client_factory=lambda: auth, server_host_key_algs=connectors.HOST_KEY_ALGORITHMS,
                    x509_trusted_certs=None, gss_kex=False, gss_auth=False, compression_algs=None,
                ) as connection:
                    if not auth.offered:
                        raise ValueError
                    async with connection.start_sftp_client() as files:
                        site.files = files
                        yield site
    except HTTPException:
        raise
    except (ValueError, KeyError, TypeError, AttributeError, OSError, RecursionError, httpx.HTTPError, asyncssh.Error):
        raise HTTPException(502, "Could not verify website access or content.") from None
