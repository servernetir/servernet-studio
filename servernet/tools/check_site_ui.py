# SPDX-License-Identifier: AGPL-3.0-only
"""Run against the production build with Playwright, Chromium and offline HTTP fixtures."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

DIST = Path(os.environ.get("STUDIO_TEST_DIST", Path(__file__).parent.parent / "web/dist")).resolve()
ORIGIN = "https://studio.servernet.test"
ACCOUNT = dict(customer=dict(name="Site tester"), wallet=dict(available=900, reserved=0),
               ai=dict(spent_month=0, prompt_tokens_month=0, completion_tokens_month=0))
ID = "a" * 32
CID = "b" * 32
CHANGE = "c" * 32
PASSWORD = "fixture1" * 3


def exercise(browser, lang, width, kind):
    page = browser.new_page(viewport={"width": width, "height": 820})
    page.set_default_timeout(10000)
    page.add_init_script(f"if(self===top)localStorage.setItem('servernet.studio.language', '{lang}');"
                         f"if(self===top)localStorage.setItem('servernet.studio.theme', '{'light' if width > 600 else 'dark'}')")
    errors, requests, records = [], [], []
    vps = dict(key="service-41", kind="vps", name="Example VPS", status="active", power="running", actions=["reboot"])
    managed = dict(key="service-32", kind="hosting", name="Example hosting", domain="shop.example",
                   status="active", website=True)
    page.on("pageerror", lambda e: errors.append(str(e)))
    target = {"wordpress": "www.example.com", "webdisk": "disk.example.com",
              "sftp": "host.example.com/public_html"}[kind]
    resource = "pages/5" if kind == "wordpress" else "index.html"
    label = {"fa": "فروشگاه من", "tr": "Mağazam", "en": "My store"}[lang]

    def respond(route):
        req = route.request
        url = urlsplit(req.url)
        path = url.path
        assert url.netloc == "studio.servernet.test"
        if path in ("/", "/servernet.svg") or path.startswith("/assets/index-"):
            file = DIST / ("index.html" if path == "/" else path[1:])
            assert file.is_relative_to(DIST)
            return route.fulfill(path=file)
        if not path.startswith("/api/"):
            return route.fulfill(status=404)
        requests.append(path)
        if req.method != "GET":
            assert req.headers.get("x-csrf-token") == "fixture"
        if path != "/api/connectors":
            assert PASSWORD not in (req.post_data or "")
        if path == "/api/connectors" and req.method == "POST":
            body = req.post_data_json
            assert body["kind"] == kind and body["secret"] == PASSWORD and body["target"] == target
            records.append(dict(name=label, target=target, id=ID, kind=kind, status="saved", last_checked_at=None))
            return route.fulfill(status=201, json=records[0])
        if path == f"/api/connectors/{ID}/check":
            records[0].update(status="connected", last_checked_at=1798084800)
            return route.fulfill(json=records[0])
        if path == "/api/conversations" and req.method == "POST":
            return route.fulfill(json=dict(id=CID, title="Chat"))
        draft = dict(id=CHANGE,brand="Atelier",state="draft")
        prefix = f"/api/publications/{CHANGE}/"
        if path == prefix+"preview":
            return route.fulfill(content_type="text/html", body="<h1>Atelier</h1>")
        if path == "/api/chat":
            body = req.post_data_json
            if "build" in body:
                assert body["build"] == {"lang":lang, "host":managed["key"]} and body["site_domain"] == managed["domain"] and "site" not in body and "resource" not in body
                return route.fulfill(content_type="text/event-stream",
                                     body="event: done\ndata: "+json.dumps(dict(text="Laravel",build=draft))+"\n\n")
            if "resource" in body:
                assert body["resource"] == vps["key"] and "site" not in body
                return route.fulfill(content_type="text/event-stream",body='event: done\ndata: {"text":"Running"}\n\n')
            assert body["site"] == dict(connector=ID, resource=resource)
            assert body["model"] == "z-model"
            assert target not in req.post_data and label not in req.post_data
            card = dict(id=CHANGE, name=label, connector=ID, target=target, resource=resource, state="review",
                        edits=[dict(label="h1", before="Our tools", after="Tools for your website")])
            return route.fulfill(content_type="text/event-stream",
                                 body="event: done\ndata: " + json.dumps({"text": "OK", "proposal": card}) + "\n\n")
        routes = {
            prefix+"prepare": dict(approval=CID,target="shop.example",files=["index.html"]),
            prefix+"publish": draft | dict(state="live",target="shop.example"),
            prefix+"undo": draft | dict(state="restored",target="shop.example"),
            prefix+"inbox": dict(pin=PASSWORD),
            "/api/site-memory": {"key":None, "domain":None, "note":""},
            "/api/resources": {"items": [vps, managed, dict(key="domain-42", name="shop.example", kind="domain", status="active")]},
            "/api/resources/service-41": vps, "/api/resources/service-32": managed,
            "/api/resources/service-41/prepare/reboot": {"approval": CID, "action": "reboot", "item": vps},
            f"/api/resource-approvals/{CID}/confirm": {"accepted": True},
            "/api/session": {"csrf": "fixture"}, "/api/account": ACCOUNT, "/api/projects": [],
            "/api/preferences": {"history_turns": 12}, "/api/conversations": [],
            "/api/models": {"data": [{"id": "a-model"}, {"id": "z-model"}]},
            "/api/connectors": {"available": ["ssh", "https_token", kind], "data": records},
            f"/api/sites/{ID}/list": {"items": [{"title": "Home", "resource": "pages/5"}], "more": False},
            f"/api/site-changes/{CHANGE}/apply": {"state": "applied"},
            f"/api/site-changes/{CHANGE}/undo": {"state": "undone"},
        }
        assert path in routes, path
        return route.fulfill(json=routes[path])

    def check(stage):
        assert page.locator("html").get_attribute("dir") == ("rtl" if lang == "fa" else "ltr")
        overflow = page.evaluate("""() => [...document.querySelectorAll(
            'html,.site-modal,.site-promo,.connection-fields,.site-review,.connections-view,.composer,.site-chip,.site-edit,.resource-catalog,.rs-row,.rs-confirm,.rs-search,.laravel,.laravel-row'
            )].filter(e => e.clientWidth>0 && e.scrollWidth > e.clientWidth+2).map(e => [e.className,e.clientWidth,e.scrollWidth])""")
        assert not overflow, (lang, width, stage, overflow)
        if os.environ.get("STUDIO_SHOTS"):
            page.screenshot(path=f"{os.environ['STUDIO_SHOTS']}/{lang}-{width}-{stage}.png")
        assert not errors, errors

    page.route("**/*", respond)
    page.goto(ORIGIN + "/#connectors")
    page.locator('[data-resource=service-41]').click()
    page.locator('[data-action=reboot]').click()
    page.locator('.rs-confirm').wait_for()
    check('profile')
    assert not any('/confirm' in p for p in requests)
    page.locator('.rs-confirm .catalog-primary').click()
    page.locator('.resource-dialog .rs-linked').wait_for()
    assert requests.count(f"/api/resource-approvals/{CID}/confirm") == 1
    page.keyboard.press('Escape')
    page.locator('[data-resource=service-32]').click()
    page.locator('.rs-edit').click()
    assert page.locator('.site-modal select').first.input_value() == "service-32"
    assert page.locator('.site-modal input').input_value() == "index.html"
    page.keyboard.press('Escape')
    page.locator(".site-promo button").click()
    page.locator(".site-methods button").nth(["wordpress","webdisk","sftp"].index(kind)).click()
    page.fill("[name=name]", label)
    page.fill("[name=target]", target)
    page.fill("[name=username]", "site@example.com" if kind == "webdisk" else "editor")
    page.fill("[name=secret]", PASSWORD)
    if kind == "sftp":
        page.fill("[name=pin]", "SHA256:" + "A" * 43)
    check("connect")
    page.locator(".site-modal button[type=submit]").click()
    page.locator(".connection-row .catalog-primary").wait_for()
    check("saved")
    assert PASSWORD not in page.content()
    page.locator(".connection-row .catalog-primary").click()
    if kind == "wordpress":
        page.locator(".site-modal select[required]").select_option("pages/5")
    check("attach")
    page.locator(".site-modal footer .catalog-primary").click()
    page.locator(".site-chip").wait_for()
    page.locator(".model-trigger").click()
    page.locator(".model-picker-option").last.click()
    assert resource in page.locator(".site-chip").inner_text()
    page.locator(".composer textarea").fill("Improve the headline")
    page.locator(".composer .send").click()
    page.locator(".site-review .catalog-primary").wait_for()
    assert not any("/apply" in path for path in requests)
    check("review")
    page.locator(".site-review .catalog-primary").click()
    page.locator(".site-review[data-state=applied] button").click()
    page.locator(".site-review[data-state=undone]").wait_for()
    assert requests.count(f"/api/site-changes/{CHANGE}/apply") == 1
    assert requests.count(f"/api/site-changes/{CHANGE}/undo") == 1
    page.locator(".site-chip button").last.click()
    page.locator(".site-launch").click()
    page.locator(".site-modal select").first.select_option(ID)
    assert page.locator(".site-modal select").first.input_value() == ID and not errors
    page.keyboard.press('Escape')
    page.locator('.composer textarea').fill({'fa':'وضعیت سرورم چیه؟','tr':'Sunucum ne durumda?','en':'Check my VPS'}[lang])
    page.locator('.resource-chip').wait_for()
    page.locator('.composer .send').click()
    page.get_by_text('Running',exact=True).first.wait_for()
    page.locator('.rs-follow button').first.wait_for()
    page.locator('.composer textarea').fill('Write an example Python program')
    assert not page.locator('.resource-chip').count()
    check('attached')
    assert requests.count('/api/chat') == 2
    page.locator('.composer textarea').fill({'fa':'یه سایت میخوام با لاراول بساز','en':'Build me a Laravel site','tr':'Laravel sitesi yap'}[lang])
    page.locator('.build-chip').wait_for()
    page.locator('.composer .send').click()
    page.locator('.laravel .inspect').click()
    page.locator('.laravel .commit').wait_for()
    assert page.locator('.laravel iframe').get_attribute('sandbox') == ''
    assert not any(path.endswith('/publish') for path in requests)
    frame = page.frame_locator(".laravel iframe")
    frame.locator("h1").wait_for()
    assert frame.locator("h1").evaluate("() => {try{void localStorage.length; return false}catch(e){return e.name==='SecurityError'}}")
    check('preview')
    page.locator('.laravel .commit').click()
    page.locator('.laravel .inbox').click()
    page.locator('.laravel code').wait_for()
    check('published')
    page.locator('.laravel .restore').click()
    assert not any('/publications/' in path and path.endswith('/undo') for path in requests)
    page.locator('.laravel .commit').click()
    page.locator('.laravel[data-state=restored]').wait_for()
    assert len([p for p in requests if p.endswith('/publish')]) == 1
    assert "shop.example" not in page.evaluate("JSON.stringify([localStorage,sessionStorage])")
    assert PASSWORD not in page.evaluate("JSON.stringify([localStorage,sessionStorage])")
    page.close()
    print("ok", lang, width, kind, flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_BIN"), headless=True)
        for locale, kind in zip(("fa", "en", "tr"), ("wordpress", "webdisk", "sftp")):
            for width in (360, 1366):
                exercise(browser, locale, width, kind)
        from check_site_memory import exercise_site_memory
        exercise_site_memory(browser)
        browser.close()
