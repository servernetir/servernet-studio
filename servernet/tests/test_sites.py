# SPDX-License-Identifier: AGPL-3.0-only
"""Disposable accounts, mock provider, in-memory HTTP fixtures and loopback SFTP only."""
import asyncio
import ipaddress
import json
import socket
from types import SimpleNamespace

import asyncssh
import httpx
import pytest
from fastapi import HTTPException

from servernet.hosted import connectors, site_access
from servernet.hosted.site_edits import Review, replace
from test_hosted import setup, login, new_chat

PASSWORD = "aBcd1234" * 3
HOST = {"kind": "wordpress", "target": "example.com/blog", "name": "Fixture",
        "username": "editor", "secret": PASSWORD}
PAGE = "<!-- wp:heading --><h2>Old name</h2><!-- /wp:heading --><p>A &amp; B</p>"
ANSWER = {"reply": "Proposed edits", "edits": [{"id": 0, "value": "سلام دنیا"}, {"id": 1, "value": "News & Events"}]}
NEW_PAGE = PAGE.replace("Old name", "سلام دنیا").replace("A &amp; B", "News &amp; Events")


@pytest.fixture
def wp(setup, monkeypatch):
    app, browser, calls, mode, settings = setup
    header, body = new_chat(setup)
    log = []
    data = {"text": PAGE, "requests": log}

    async def resolve(host, port):
        assert (host, port) == ("example.com", 443)
        return ipaddress.ip_address("93.184.216.34")

    async def request(self, method, path, **kwargs):
        self.guard()
        log.append((method, path))
        assert self.password == PASSWORD and self.folder == "blog"
        if path.startswith("users/me"):
            return b'{"id":1}', ""
        if path.startswith("pages?"):
            return b'[{"id":5,"title":{"raw":"Home"},"content":{"protected":false}}]', ""
        assert path.startswith("pages/5?")
        if method == "POST":
            payload = json.loads(kwargs["body"])
            assert set(payload) == {"content"}
            data["text"] = payload["content"]
            if data.get("timeout"):
                raise TimeoutError
            return b'{"id":5}', ""
        return json.dumps({"id": 5, "status": "publish", "content": {
            "raw": data["text"], "protected": data.get("protected", False)}}).encode(), ""

    monkeypatch.setattr(connectors, "resolve_public_address", resolve)
    monkeypatch.setattr(site_access.Website, "request", request)
    record = browser.post("/api/connectors", json=HOST, headers=header)
    assert record.status_code == 201 and PASSWORD not in record.text
    ident = record.json()["id"]
    body["site"] = {"connector": ident, "resource": "pages/5"}
    assert browser.post("/api/chat", json=body | {"request_id": "e" * 32}, headers=header).status_code == 422
    assert not calls and not log
    result = browser.post(f"/api/connectors/{ident}/check", headers=header)
    assert result.json()["status"] == "connected"
    mode["text"] = json.dumps(ANSWER)
    return header, body, data


def answer(browser, header, body):
    response = browser.post("/api/chat", json=body, headers=header)
    assert response.status_code == 200 and "event: delta" not in response.text
    assert PASSWORD not in response.text
    return json.loads(response.text.split("data: ")[1])


@pytest.mark.parametrize("model", ["studio-free-chat", "sn-chat", "another-chat"])
def test_account_chat_review_apply_and_restore(setup, wp, model):
    app, browser, calls, mode, _ = setup
    headers, body, data = wp
    body["model"] = model
    ident = body["site"]["connector"]
    page = browser.post(f"/api/sites/{ident}/list", headers=headers)
    assert page.json()["items"] == [{"resource": "pages/5", "title": "Home"}]
    result = answer(browser, headers, body)
    assert result["charge_irt"] == (0 if model == "studio-free-chat" else 37)
    assert result["text"] == ANSWER["reply"]
    assert result["proposal"]["edits"][1]["before"] == "A & B"
    path = "/api/site-changes/" + result["proposal"]["id"]
    prompt = str(json.loads(calls[-1].content))
    assert "Old name" in prompt and PASSWORD not in prompt and "example.com" not in prompt and "editor" not in prompt
    assert "<h2>" not in prompt and "wp:heading" not in prompt
    assert data["text"] == PAGE
    assert answer(browser, headers, body)["site_change"] == result["site_change"]
    assert len(calls) == 1
    with app.state.store.connect() as db:
        for table in ("calls", "messages", "site_changes", "connectors"):
            stored = str([tuple(row) for row in db.execute("SELECT * FROM " + table)])
            assert "Old name" not in stored and PASSWORD not in stored and "Events" not in stored
    conversation = "/api/conversations/" + body["conversation_id"]
    assert browser.get(conversation).json()["site_changes"] == [result["proposal"]]
    assert browser.post(path + "/apply").status_code == 403
    assert browser.post(path + "/apply", headers=headers).json()["state"] == "applied"
    assert data["text"] == NEW_PAGE
    assert browser.post(path + "/apply", headers=headers).status_code == 409
    assert browser.post(path + "/undo", headers=headers).json()["state"] == "undone"
    assert data["text"] == PAGE
    assert browser.post(path + "/undo", headers=headers).status_code == 409
    assert len([r for r in data["requests"] if r[0] == "POST"]) == 2


@pytest.mark.parametrize("case", ["other", "new-session", "removed", "expired", "stale", "timeout", "dismiss"])
def test_no_cross_account_no_stale_write_no_retries(setup, wp, case):
    app, browser, calls, _, _ = setup
    headers, body, data = wp
    card = answer(browser, headers, body)["proposal"]
    path = "/api/site-changes/" + card["id"]
    ident = card["connector"]
    if case in ("other", "new-session"):
        headers = login(setup, "customer-2" if case == "other" else "customer-1")
        if case == "other":
            assert browser.post(f"/api/sites/{ident}/list", headers=headers).status_code == 404
    elif case == "removed":
        assert browser.delete("/api/connectors/" + ident, headers=headers).status_code == 200
    elif case == "expired":
        with app.state.store.connect() as db:
            db.execute("UPDATE site_changes SET expires=0")
    elif case == "stale":
        data["text"] += "newer"
    elif case == "dismiss":
        assert browser.post(path + "/dismiss", headers=headers).status_code == 200
    else:
        data["timeout"] = True
    assert browser.post(path + "/apply", headers=headers).status_code == {"stale": 409, "timeout": 502}.get(case, 404)
    assert browser.post(path + "/apply", headers=headers).status_code in (404, 409)
    assert len([r for r in data["requests"] if r[0] == "POST"]) == int(case == "timeout")
    assert len(calls) == 1


@pytest.mark.parametrize("op", [{"id": 2, "value": "unexpected"}, {"id": -1, "value": "X"},
    {"id": 0, "value": "<script>alert(1)</script>"}, {"id": 0, "value": "[shortcode]"},
    {"id": 1, "value": "test", "path": "other.html"}, {"id": True, "value": "hi"}])
def test_untrusted_output_never_becomes_an_action(setup, wp, op):
    _, browser, _, mode, _ = setup
    headers, body, data = wp
    mode["text"] = json.dumps({"reply": "Unsafe", "edits": [op]})
    result = answer(browser, headers, body)
    assert result["site_invalid"] and "proposal" not in result and result["charge_irt"] == 37
    assert data["text"] == PAGE


def test_private_or_unsupported_content_fails_before_billing(setup, wp):
    _, browser, calls, _, _ = setup
    header, body, data = wp
    data["protected"] = True
    assert browser.post("/api/chat", json=body, headers=header).status_code == 502
    data.update(protected=False, text=PAGE + PASSWORD)
    assert browser.post("/api/chat", json=body | {"request_id": "b" * 32}, headers=header).status_code == 502
    data.update(text="<script>hidden</script><!--private--><style>body{}</style>")
    assert browser.post("/api/chat", json=body | {"request_id": "c" * 32}, headers=header).status_code == 422
    assert not calls
    assert not browser.get("/api/conversations/" + body["conversation_id"]).json()["pending"]


@pytest.mark.parametrize("path", ["../a.html", "/a.html", ".env", ".htaccess", "wp-config.php",
    "dir/%2e%2e/a.html", "x.php.html", "dir\\x.html", "docs.js", "index.html?x=1", "pages/1"])
def test_restricted_paths(path):
    with pytest.raises(HTTPException):
        site_access.validate_resource("sftp", path)


def test_only_editable_fields_and_safe_styles():
    body = SimpleNamespace(site=SimpleNamespace(resource="index.html"), model="sn-chat", message="Edit")
    doc = site_access.Document('<script>secret1</script><!--secret2--><p id="secret3">Safe</p><p>api_key=bad</p>')
    review = Review({}, body, doc)
    assert "Safe" in review.prompt and "secret" not in review.prompt and "api_key" not in review.prompt
    body.site.resource = "assets/site.css"
    doc = site_access.Document("/* body{color:#111} */ .hero { color: #fff; padding: 3px; }")
    review = Review({}, body, doc)
    assert len(review.fields) == 2 and "#111" not in review.prompt
    _, patch = review.decode(json.dumps(dict(reply="OK", edits=[dict(id=0, value="#ff0000"), dict(id=1, value="8px")])))
    result = replace(doc.text, patch)
    assert "color: #ff0000; padding: 8px" in result and replace(result, patch, True) == doc.text
    with pytest.raises(ValueError):
        review.decode(json.dumps(dict(reply="bad", edits=[dict(id=0, value="url(https://example.com)")])))


def test_webdisk_conditional_write_and_redirect_refusal(monkeypatch):
    values = connectors.ConnectorInput(**(HOST | {
        "kind": "webdisk", "target": "example.com", "username": "site@example.com"})).values()
    log = []
    current = [PAGE.encode()]

    async def transport(self, request):
        assert request.url.host == "93.184.216.34" and request.url.port == 2078
        assert request.extensions["sni_hostname"] == "example.com"
        assert request.headers["host"] == "example.com:2078" and request.headers["authorization"].startswith("Basic ")
        log.append(request.method)
        if request.url.path == "/redirect.html":
            return httpx.Response(302, headers={"Location": "https://example.org/"})
        if request.method == "PUT":
            assert request.headers["if-match"] == '"v1"'
            current[0] = request.content
            return httpx.Response(204, stream=httpx.ByteStream(b""))
        return httpx.Response(200, stream=httpx.ByteStream(current[0]), headers={"etag": '"v1"'})

    async def exercise():
        site = site_access.Website(values, values["secret"], lambda: True)
        site.address = ipaddress.ip_address("93.184.216.34")
        before = await site.read("index.html")
        await site.write("index.html", before, NEW_PAGE)
        assert current[0].decode() == NEW_PAGE
        with pytest.raises(ValueError):
            await site.read("redirect.html")
        assert log == ["GET", "PUT", "GET", "GET"]

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", transport)
    asyncio.run(exercise())


def test_real_sftp_roundtrip_checks_host_key_and_symlinks(tmp_path, monkeypatch):
    root = tmp_path / "public_html"
    root.mkdir()
    target = root / "index.html"
    target.write_text(PAGE)
    (root / "link.html").symlink_to(target)
    seen = []

    class Server(asyncssh.SSHServer):
        def begin_auth(self, username):
            return True

        def password_auth_supported(self):
            return True

        def validate_password(self, username, password):
            seen.append(username)
            return username == "editor" and password == PASSWORD

    async def exercise():
        key = asyncssh.generate_private_key("ssh-ed25519")
        async with asyncssh.create_server(Server, "127.0.0.1", 0, server_host_keys=[key],
                sftp_factory=lambda chan: asyncssh.SFTPServer(chan, chroot=str(tmp_path))) as server:
            async def resolve(host, port):
                assert (host, port) == ("example.com", 22)
                return ipaddress.ip_address("93.184.216.34")

            async def connect(address, port):
                sock = socket.socket()
                sock.setblocking(False)
                await asyncio.get_running_loop().sock_connect(sock, ("127.0.0.1", server.get_port()))
                return sock

            monkeypatch.setattr(connectors, "resolve_public_address", resolve)
            monkeypatch.setattr(connectors, "connect_public_address", connect)
            values = connectors.ConnectorInput(**(HOST | {
                "kind": "sftp", "target": "example.com/public_html",
                "host_key_sha256": key.get_fingerprint()})).values()
            with pytest.raises(HTTPException):
                async with site_access.access(values, values["secret"].replace(key.get_fingerprint(), "wrong"), lambda: True):
                    pytest.fail("untrusted key accepted")
            assert not seen
            async with site_access.access(values, values["secret"], lambda: True) as site:
                assert await site.check()
                with pytest.raises(ValueError):
                    await site.read("link.html")
                doc = await site.read("index.html")
                await site.write("index.html", doc, NEW_PAGE)
                assert target.read_text() == NEW_PAGE
            assert seen == ["editor"]
    asyncio.run(exercise())


def test_distinct_proposals_do_not_write_the_same_site_concurrently(setup, wp):
    app, browser, _, _, _ = setup
    header, body, data = wp
    first = answer(browser, header, body)["proposal"]
    second = answer(browser, header, body | {"request_id": "d" * 32})["proposal"]
    with app.state.store.connect() as db:
        db.execute("UPDATE site_changes SET state='checking' WHERE id=?", (first["id"],))
    assert browser.post("/api/site-changes/" + second["id"] + "/apply", headers=header).status_code == 409
    assert data["text"] == PAGE


def test_revoking_the_session_forgets_its_proposals_but_preserves_the_connection(setup, wp):
    app, browser, _, _, _ = setup
    header, body, _ = wp
    answer(browser, header, body)
    assert browser.post("/api/logout", headers=header).status_code == 200
    with app.state.store.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM site_changes").fetchone()[0] == 0
    login(setup)
    assert browser.get("/api/connectors").json()["data"][0]["id"] == body["site"]["connector"]
