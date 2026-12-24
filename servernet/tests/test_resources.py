# SPDX-License-Identifier: AGPL-3.0-only
"""Separate fake panel from fake model transport. Never hit a real service or billing account."""
import base64
import hashlib
import hmac
import json

import httpx
import pytest

from test_hosted import setup, login, new_chat

VPS = dict(key="service-41", kind="vps", name="Example VPS", status="active", power="running", actions=["reboot"],
           revision="test-revision", root_password_enc="secret-canary", provider="internal-host")
HOST = dict(key="service-32", kind="hosting", name="Store", domain="shop.example", website=True,
            status="active", revision="test-revision")
DOMAIN = dict(key="domain-1", kind="domain", name="shop.example", status="expired", owner_handle="secret-canary")


@pytest.fixture
def panel(setup):
    app, browser, calls, mode, settings = setup
    header, chat = new_chat(setup)
    log, nonces = [], set()
    state = {"doc": "<h1>Old</h1>", "status": 200, "subject": "customer-1"}

    def remote(req):
        ts, nonce = req.headers["x-studio-time"], req.headers["x-studio-nonce"]
        fingerprint = hashlib.sha256(b"fake-servernet-key").hexdigest()
        signed = f"studio-resources-v1\n{ts}\n{nonce}\n{fingerprint}\n".encode() + req.content
        assert hmac.compare_digest(req.headers["x-studio-proof"], hmac.digest(settings.client_secret.encode(), signed, "sha256").hex())
        assert nonce not in nonces
        nonces.add(nonce)
        data = json.loads(req.content)
        assert data["subject"] == "customer-1"
        log.append(data)
        if state["status"] != 200:
            return httpx.Response(state["status"], json={"debug": "secret-canary"})
        op = data["op"]
        if op == "list":
            payload = {"items": [VPS, HOST, DOMAIN]}
        elif op == "detail":
            item = next(i for i in [VPS, HOST, DOMAIN] if i["key"] == data["key"])
            payload = {"item": item | {"revision": state.get("revision", "test-revision")}}
        else:
            assert data["revision"] == "test-revision"
            if op == "power":
                assert data["action"] == "reboot" and data["key"] == VPS["key"]
                payload = {"accepted": True}
            elif op == "read":
                payload = {"file": base64.b64encode(state["doc"].encode()).decode()}
            else:
                assert op == "write" and data["file"] == "index.html"
                assert hashlib.sha256(state["doc"].encode()).hexdigest() == data["before"]
                state["doc"] = base64.b64decode(data["content"]).decode()
                payload = {"saved": True}
        return httpx.Response(200, json=dict(subject=state["subject"], **payload))

    mode["resources"] = remote
    return header, chat, state, log


def test_catalog_is_automatic_scoped_and_has_no_raw_model_tools(setup, panel):
    _, browser, calls, _, _ = setup
    headers, chat, state, log = panel
    result = browser.get("/api/resources")
    assert result.status_code == 200 and len(result.json()["items"]) == 3
    assert "secret-canary" not in result.text and "internal-host" not in result.text and "revision" not in result.text
    assert browser.get("/api/resources/wrong-key").status_code == 404
    assert browser.post("/api/chat", json=chat, headers=headers).status_code == 200
    assert [r["op"] for r in log] == ["list"] and b"shop.example" not in calls[-1].content
    state["subject"] = "customer-2"
    assert browser.get("/api/resources").status_code == 502
    state["status"] = 403
    assert browser.get("/api/resources").status_code == 403
    browser.cookies.clear()
    assert browser.get("/api/resources").status_code == 401


@pytest.mark.parametrize("model", ["studio-free-chat", "sn-chat", "another-chat"])
@pytest.mark.parametrize("resource", ["service-41", "group-compute", "group-domain", "group-all"])
def test_profile_chat_model_minimization(setup, panel, model, resource):
    _, browser, calls, mode, _ = setup
    headers, chat, state, log = panel
    mode["text"] = '{"op":"power","action":"off"}'
    body = chat | dict(model=model, resource=resource)
    assert browser.post("/api/chat", headers=headers, json=body).status_code == 200
    prompt = json.loads(calls[-1].content)["messages"][-1]["content"]
    assert ("shop.example" in prompt) == (resource in ("group-domain", "group-all"))
    assert ("Example VPS" in prompt) == (resource != "group-domain")
    assert not any(v in prompt for v in ("fake-servernet-key", "test-revision", "internal-host", "secret-canary"))
    assert browser.post("/api/chat", headers=headers, json=body).status_code == 200
    assert len(log) == 1 and log[0]["op"] in ("list", "detail")


def test_power_requires_csrf_bound_one_time_approval_and_never_retries(setup, panel):
    app, browser, _, _, settings = setup
    headers, _, state, log = panel
    prepare = "/api/resources/service-41/prepare/"
    assert browser.post(prepare+"reboot").status_code == 403
    assert browser.post(prepare+"delete", headers=headers).status_code == 422
    assert browser.post(prepare+"off", headers=headers).status_code == 409
    draft = browser.post(prepare+"reboot", headers=headers).json()
    assert "revision" not in draft["item"] and not any(r["op"]=="power" for r in log)
    confirm = "/api/resource-approvals/"+draft["approval"]+"/confirm"
    assert browser.post(confirm).status_code == 403
    cookie = browser.cookies.get(settings.cookie)
    other = login(setup, "customer-2")
    assert browser.post(confirm, headers=other).status_code == 409
    other = login(setup)
    assert browser.post(confirm, headers=other).status_code == 409
    browser.cookies.set(settings.cookie, cookie)
    assert browser.post(confirm, headers=headers, json={"action": "off"}).json()["accepted"]
    assert browser.post(confirm, headers=headers).status_code == 409
    assert [r["op"] for r in log].count("power") == 1
    draft = browser.post(prepare+"reboot", headers=headers).json()
    state["status"] = 503
    confirm = "/api/resource-approvals/"+draft["approval"]+"/confirm"
    assert browser.post(confirm, headers=headers).status_code == 502
    assert browser.post(confirm, headers=headers).status_code == 409


@pytest.mark.parametrize("changed", ["moved", "current", "expired"])
def test_file_review_no_saved_login_and_revalidate_before_write(setup, panel, changed):
    app, browser, calls, mode, settings = setup
    headers, chat, state, log = panel
    chat.update(site={"connector":HOST["key"],"resource":"index.html"})
    mode["text"] = json.dumps({"reply":"Review","edits":[{"id":0,"value":"New"}]})
    assert browser.post("/api/chat",headers=headers,json=chat|{"resource":"group-all"}).status_code==422
    r = browser.post("/api/chat",headers=headers,json=chat)
    proposal = json.loads(r.text.split("data: ")[1])["proposal"]
    assert "test-revision" not in r.text and b"shop.example" not in calls[-1].content
    assert browser.get("/api/connectors").json()["data"] == []
    assert browser.get("/api/conversations/"+chat["conversation_id"]).json()["site_changes"] == [proposal]
    path = "/api/site-changes/"+proposal["id"]
    if changed == "current":
        assert browser.post(path+"/apply",headers=headers).json()["state"]=="applied"
        assert state["doc"]=="<h1>New</h1>"
        assert browser.post(path+"/undo",headers=headers).json()["state"]=="undone"
    else:
        if changed == "moved":
            state["revision"] = "reassigned"
        else:
            state["status"] = 404
        assert browser.post(path+"/apply",headers=headers).status_code in (409,404)
        assert not any(i["op"] == "write" for i in log)
    assert state["doc"] == "<h1>Old</h1>"
