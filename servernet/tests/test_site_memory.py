# SPDX-License-Identifier: AGPL-3.0-only
"""Use the existing synthetic login and an isolated mock panel."""
import json
from types import SimpleNamespace

import httpx
import pytest

from servernet.hosted.site_memory import SiteMemory
from test_hosted import login, setup


URL = "/api/site-memory"
EMPTY = dict(key=None, domain=None, note="")
PIN = dict(key="service-32", domain="shop.example", note="Keep the storefront blue.")
HOST = dict(key=PIN["key"], domain=PIN["domain"], name="Shop", status="active",
            kind="hosting", website=True, revision="test-revision")


@pytest.fixture
def panel(setup):
    state = dict(card=HOST.copy(), log=[], status=200)

    def respond(request):
        body = json.loads(request.content)
        assert body == dict(subject="customer-1", op="detail", key=PIN["key"])
        state["log"].append(body)
        return httpx.Response(state["status"], json=dict(subject=body["subject"], item=state["card"]))

    setup[3]["resources"] = respond
    return state


def test_pin_requires_session_and_csrf_and_never_uses_another_account(setup, panel):
    app, browser, _, _, _ = setup
    assert browser.get(URL).status_code == 401
    assert browser.post(URL, json=PIN).status_code == 401
    headers = login(setup)
    assert browser.post(URL, json=PIN).status_code == 403
    assert browser.get(URL).json() == EMPTY
    assert not panel["log"]
    assert browser.post(URL, headers=headers, json=PIN).json() == PIN
    with app.state.store.connect() as db:
        payload = db.execute("SELECT payload FROM studio_site_memory").fetchone()[0]
        assert all(value not in payload for value in PIN.values())
    response = browser.get(URL)
    assert response.json() == PIN and response.headers["cache-control"] == "no-store"
    assert len(panel["log"]) == 2
    login(setup, "customer-2")
    assert browser.get(URL).json() == EMPTY
    assert len(panel["log"]) == 2
    headers = login(setup)
    assert browser.get(URL).json() == PIN
    panel["status"] = 404
    assert browser.get(URL).json() == EMPTY
    assert browser.post(URL, headers=headers, json={"key": None}).json() == EMPTY
    panel["status"] = 200
    assert browser.get(URL).json() == EMPTY
    assert len(panel["log"]) == 4


def test_project_and_conversation_binding(setup, panel):
    app, browser, _, _, settings = setup
    headers = login(setup)
    store = app.state.store
    row = store.session(browser.cookies.get(settings.cookie))
    memory = SiteMemory(SimpleNamespace(store=store))
    project = browser.post("/api/projects", headers=headers, json={"name": "Shop"}).json()["id"]
    scope = dict(project_id=project)
    chat = browser.post("/api/conversations", headers=headers, json=scope).json()["id"]
    personal = browser.post("/api/conversations", headers=headers).json()["id"]
    assert browser.post(URL, headers=headers, json=PIN | scope).json() == PIN
    assert browser.get(URL, params=scope).json() == PIN
    assert browser.get(URL).json() == EMPTY
    assert memory.guidance(row, chat, HOST) == PIN["note"]
    assert memory.guidance(row, personal, HOST) == ""
    other_note = "فقط از رنگ‌های روشن استفاده کن."
    assert browser.post(URL, headers=headers, json=PIN | dict(note=other_note)).status_code == 200
    assert memory.guidance(row, personal, HOST) == other_note
    assert memory.guidance(row, chat, HOST) == PIN["note"]
    assert memory.guidance(row, "f" * 32, HOST) == ""
    assert memory.guidance(row, chat, HOST | dict(key="service-99")) == ""
    assert browser.post(URL, headers=headers, json=scope | dict(key=None)).json() == EMPTY
    assert memory.guidance(row, chat, HOST) == ""
    assert memory.guidance(row, personal, HOST) == other_note
    other = login(setup, "customer-2")
    other_row = store.session(browser.cookies.get(settings.cookie))
    assert memory.guidance(other_row, personal, HOST) == ""
    assert browser.get(URL, params=scope).status_code == 404
    assert browser.post(URL, headers=other, json=PIN | scope).status_code == 404
    assert browser.post(URL, headers=other, json=scope | dict(key=None)).status_code == 404
    assert len(panel["log"]) == 3


@pytest.mark.parametrize("change", [
    dict(status="suspended"), dict(kind="vps"), dict(website=False), dict(domain="other.example"),
    dict(revision=None), dict(revision="changed"),
])
def test_recheck_live_binding(setup, panel, change):
    app, browser, _, _, settings = setup
    headers = login(setup)
    store = app.state.store
    row = store.session(browser.cookies.get(settings.cookie))
    memory = SiteMemory(SimpleNamespace(store=store))
    chat = browser.post("/api/conversations", headers=headers).json()["id"]
    assert browser.post(URL, headers=headers, json=PIN).status_code == 200
    panel["card"].update(change)
    assert browser.get(URL).json() == EMPTY
    assert memory.guidance(row, chat, panel["card"]) == ""
    if change != dict(revision="changed"):
        assert browser.post(URL, headers=headers, json=PIN).status_code == 409


def test_bad_notes_and_fields_do_not_reach_panel_or_error_body(setup, panel):
    browser = setup[1]
    headers = login(setup)
    for bad in [
        {"note": "a" * 501}, {"note": "password=TEST-ONLY"}, {"note": "رمز عبور: TEST-ONLY"},
        {"note": "-----BEGIN PRIVATE KEY-----"}, {"note": "https://editor:TEST-ONLY@shop.example"},
        {"subject": "customer-2"}, {"key": "group-hosting"}, {"domain": None},
    ]:
        response = browser.post(URL, headers=headers, json=PIN | bad)
        assert response.status_code == 422 and bad.get("note", "TEST-ONLY") not in response.text
    assert not panel["log"]
