# SPDX-License-Identifier: AGPL-3.0-only
"""Separate fake panel from fake model transport. Never hit a real service or billing account."""
import base64
import hashlib
import hmac
import json

import httpx
import pytest

from test_hosted import setup, login, new_chat

VPS = dict(key="service-41", kind="vps", name="Example VPS", status="active", power="running", actions=["reboot"],commands=["uptime","df -h /","systemctl restart nginx"],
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
        elif op == "detail" and data["key"] == "dns-44":
            payload = {"item":dict(key="dns-44",kind="dns",name="dns.example",status="active")}
        elif op == "dns_list":
            payload = dict(revision="test-revision",domain="dns.example",records=[dict(id=10,type="A",name="www",content="192.0.2.1")])
        elif op == "detail":
            item = next(i for i in [VPS, HOST, DOMAIN] if i["key"] == data["key"])
            payload = {"item": item | {"revision": state.get("revision", "test-revision")}}
        else:
            assert data["revision"] == "test-revision"
            if op=="laravel_read" and data["change"]["action"]=="discover":
                payload=dict(accepted=True,engine=state.get("engine","static"),paths=["index.html","style.css"])
            elif op=="laravel_read" and data["change"]["action"]=="inspect" and "index.html" in data["change"]["files"]:
                paths=data["change"]["files"]
                payload=dict(accepted=True,engine="static",files={p:state["doc"] if p=="index.html" else "body{}" for p in paths},
                             versions={p:"f"*64 for p in paths})
            elif op=="laravel_read" and data["change"]["action"]=="inspect":
                paths=data["change"]["files"]
                payload=dict(accepted=True,files={p:("<?php // old" if p=="routes/web.php" else None) for p in paths},
                             versions={p:"f"*64 for p in paths})
            elif op=="laravel_apply" and data["change"]["action"] in ("patch","undo_patch"):
                payload=dict(accepted=True,versions={p:"e"*64 for p in data["change"]["versions"]},
                             backup=data["operation"],restored=data["change"]["action"]=="undo_patch")
            elif op=="wp_archive":
                assert req.headers["x-studio-archive"]=="1"
                payload=dict(accepted=True,installed=dict(slug="workshop",release="1.0",active=False))
            elif op=="laravel_read":
                payload=dict(accepted=True,file="routes/web.php",source="<?php // old",version="f"*64)
            elif op=="laravel_apply":
                payload=dict(accepted=True,file="routes/web.php",version="e"*64,backup=data["operation"],
                             restored=data["change"]["action"]=="restore")
            elif op=="wp_apply" and data["change"]["action"]=="install":
                payload=dict(accepted=True,installed=dict(slug="classic-editor",release="1.0",active=False))
            elif op=="vps_apply" and data["change"]["action"]=="exec":
                payload=dict(accepted=True,output="up 2 days",exit=0)
            elif op=="vps_read":
                payload={"snapshots":[{"code":"abc123","label":"nightly"}]}
            elif op in ("wp_apply","dns_apply","vps_apply"):
                payload = {"accepted":True, "inventory":{"posts":[],"version":"fake"}}
            elif op == "build_check":
                assert data["key"] == HOST["key"]
                payload = dict(plan="sealed",files=["index.html"],domain="shop.example")
            elif op == "build_publish":
                assert data["plan"] == "sealed" and data["operation"] == log[-2]["operation"]
                state["manifest"] = json.loads(base64.b64decode(data["manifest"]))
                payload = dict(published=True, receipt="server-only")
            elif op == "build_undo":
                assert data["receipt"] == "server-only"
                payload = dict(restored=True)
            elif op == "power":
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


DESIGN = dict(lang="fa", brand="خانه", title="تعریف ما", intro="سلام", label="هنر", about="درباره",
              action="تماس", section="دسته‌ها", items=[dict(title="صندلی", detail="<script>alert(1)</script>")])


@pytest.mark.parametrize("model", ["studio-free-chat", "sn-chat", "third-chat"])
def test_signed_laravel_publication(setup, panel, model):
    _, browser, calls, mode, _ = setup
    header, chat, state, log = panel
    mode["text"] = json.dumps(DESIGN, ensure_ascii=False)
    body = chat | dict(model=model, build=dict(lang="fa"))
    response = browser.post("/api/chat", json=body, headers=header)
    assert response.status_code == 200 and not log and '"build":' in response.text
    assert "shop.example" not in str(calls[-1].content)
    info = browser.get("/api/conversations/"+chat["conversation_id"]).json()
    draft = info["builds"][0]
    assert draft["state"] == "draft"
    path = "/api/publications/"+draft["id"]
    preview = browser.get(path+"/preview")
    assert preview.status_code == 200 and 'dir="rtl"' in preview.text and '<script>' not in preview.text
    assert 'sandbox' in preview.headers["content-security-policy"] and "form-action 'none'" in preview.headers["content-security-policy"]
    assert browser.post(path+"/prepare",json=dict(key=HOST["key"])).status_code == 403
    assert browser.post(path+"/prepare",headers=header,json=dict(key=VPS["key"])).status_code == 404
    plan = browser.post(path+"/prepare",headers=header,json=dict(key=HOST["key"])).json()
    assert plan["target"] == "shop.example" and plan["files"] == ["index.html"]
    assert browser.post(path+"/publish",headers=header,json=dict(approval="0"*32)).status_code == 409
    action = dict(approval=plan["approval"])
    assert browser.post(path+"/publish",headers=header,json=action | dict(key="service-41")).status_code == 422
    assert not any(i["op"]=="build_publish" for i in log)
    live = browser.post(path+"/publish",headers=header,json=action)
    assert live.json()["state"] == "live" and "server-only" not in live.text
    assert browser.post(path+"/publish",headers=header,json=action).status_code == 409
    access = browser.post(path+"/inbox",headers=header).json()["pin"]
    assert state["manifest"]["owner"] == hashlib.sha256(access.encode()).hexdigest()
    assert state["manifest"]["page"].replace("<form ",'<form inert ') == preview.text
    assert access not in browser.get("/api/conversations/"+chat["conversation_id"]).text
    assert browser.post(path+"/undo",headers=header).json()["state"] == "restored"
    assert browser.post(path+"/undo",headers=header).status_code == 409
    assert browser.post(path+"/inbox",headers=header).status_code == 409
    assert browser.post("/api/chat", json=body, headers=header).status_code == 200
    assert len([i for i in log if i["op"]=="build_publish"]) == 1
    browser.cookies.clear()
    assert browser.get(path+"/preview").status_code == 401


@pytest.mark.parametrize("bad", [dict(php="secret-canary"),dict(color='url(secret-canary)'),dict(title="<?php secret-canary"),dict(items=[])])
def test_bad_publication_is_never_executed_or_echoed(setup, panel, bad):
    _, browser, calls, mode, _ = setup
    header, chat, state, log = panel
    mode["text"] = json.dumps(DESIGN | bad)
    body = chat | dict(build=dict(lang="fa"))
    for extra in [dict(resource=HOST["key"]),dict(build=dict(lang="fa",host="evil"))]:
        assert browser.post("/api/chat", json=body|extra, headers=header).status_code == 422
    response = browser.post("/api/chat", json=body, headers=header)
    assert 'build_invalid' in response.text and 'secret-canary' not in response.text and not log
    assert not browser.get("/api/conversations/"+chat["conversation_id"]).json().get("builds")


@pytest.mark.parametrize("kind,key,change,op",[
    ("dns","dns-44",{"action":"delete","id":10},"dns_apply"),
    ("vps","service-41",{"action":"reboot"},"power"),
    ("wordpress","service-32",{"action":"inventory"},"wp_apply"),
    ("wordpress","service-32",{"action":"create","title":"demo","type":"page"},"wp_apply"),
])
def test_managed_work(setup,panel,kind,key,change,op):
    _,browser,calls,mode,_=setup
    h,chat,state,log=panel
    mode["text"]=json.dumps({"change":change})
    r=browser.post("/api/chat",json=chat|dict(resource=key,work=kind),headers=h)
    plan=json.loads(r.text.split("data: ")[1])["work"]
    assert plan["key"]==key and not any(x["op"]==op for x in log)
    assert b"secret-canary" not in calls[-1].content
    url="/api/work/"+plan["id"]+"/confirm"
    assert browser.post(url).status_code==403
    assert browser.post(url,headers=h).json()["accepted"]
    assert browser.post(url,headers=h).status_code==409
    assert log[-1]["op"]==op and log[-1]["key"]==key
    assert len([r for r in log if r["op"]==op])==1


@pytest.mark.parametrize("mode,key,action",[
    ("dns","dns-44",{"action":"delete","id":55}),
    ("vps","service-41",{"action":"reboot","key":"service-777"}),
    ("wordpress","service-32",{"action":"edit","id":1,"title":"oops"}),
    ("wordpress","service-32",{"action":"shell"}),
])
def test_forbidden_work(setup,panel,mode,key,action):
    _,browser,_,mock,_=setup
    h,chat,state,log=panel
    mock["text"]=json.dumps({"change":action})
    r=browser.post("/api/chat",json=chat|dict(resource=key,work=mode),headers=h)
    assert r.status_code==200 and '"work":' not in r.text and all(x['op'] in ('detail','dns_list') for x in log)


def test_custom_project_requires_code_review(setup,panel):
    _,browser,_,mode,_=setup
    h,chat,state,log=panel
    files={"routes/web.php":"<?php // route","resources/views/home.blade.php":"<main>demo</main>"}
    mode["text"]=json.dumps(dict(brand="example",title="demo",preview="<main>demo</main>",files=files))
    r=browser.post("/api/chat",json=chat|dict(build=dict(lang="en",custom=True)),headers=h)
    draft=json.loads(r.text.split("data: ")[1])["build"]
    assert draft['files']==files
    path="/api/publications/"+draft["id"]
    assert browser.get(path+"/source").content.startswith(b"PK")
    a=browser.post(path+"/prepare",json=dict(key=HOST["key"]),headers=h).json()["approval"]
    assert browser.post(path+"/publish",json=dict(approval=a),headers=h).status_code==409
    assert browser.post(path+"/publish",json=dict(approval=a,reviewed=True),headers=h).json()["state"]=="live"
    assert state["manifest"]["project"]==files
    browser.cookies.clear()
    assert browser.get(path+"/source").status_code==401


@pytest.mark.parametrize("path",["../index.php",".env","app/../../file.php","public/test.php","vendor/app.php"])
def test_project_paths(path):
    from servernet.hosted.project_code import project
    with pytest.raises(ValueError):
        project(json.dumps(dict(brand="a",title="b",preview="x",files={"routes/web.php":"<?php",path:"<?php"})),"en")


def test_snapshot_scope_and_typed_review(setup,panel):
    _,browser,_,mode,_=setup
    h,chat,state,log=panel
    mode["text"]=json.dumps({"change":{"action":"restore_snapshot","code":"abc123"}})
    r=browser.post("/api/chat",json=chat|dict(message="restore nightly snapshot",resource="service-41",work="vps"),headers=h)
    proposal=json.loads(r.text.split("data: ")[1])["work"]
    assert proposal["before"]["label"]=="nightly"
    path="/api/work/"+proposal["id"]+"/confirm"
    assert browser.post(path,headers=h).status_code==409
    assert browser.post(path,headers=h|{"X-Studio-Confirmation":"DELETE service-2"}).status_code==409
    assert not any(i["op"]=="vps_apply" for i in log)
    yes=h|{"X-Studio-Confirmation":"DELETE service-41"}
    assert browser.post(path,headers=yes).status_code==200
    assert browser.post(path,headers=yes).status_code==409
    assert log[-1]["op"]=="vps_apply"


@pytest.mark.parametrize("kind,action",[
    ("wordpress",{"action":"install","slug":"classic-editor"}),
    ("vps",{"action":"exec","command":"uptime"}),
    ("laravel",{"action":"write","source":"<?php // updated"}),
])
def test_guest_site_and_plugin_confirm_once(setup,panel,kind,action):
    _,browser,_,mode,_=setup
    h,chat,state,log=panel
    mode["text"]=json.dumps(action)
    body=chat|dict(message="edit routes/web.php",resource=VPS["key"] if kind=="vps" else HOST["key"],work=kind)
    if kind=="laravel":
        body.update(laravel_file="routes/web.php")
    plan=json.loads(browser.post("/api/chat",json=body,headers=h).text.split("data: ")[1])["work"]
    path="/api/work/"+plan["id"]+"/confirm"
    assert not any(i["op"].endswith("_apply") for i in log)
    if kind=="laravel":
        assert browser.post(path,headers=h).status_code==409
        h=h|{"X-Studio-Confirmation":"REVIEWED"}
        assert plan["before"]=={"source":"<?php // old"}
    r=browser.post(path,headers=h)
    assert r.status_code==200 and browser.post(path,headers=h).status_code==409
    if kind=="laravel":
        assert log[-1]["change"]["version"]=="f"*64
        undo="/api/work/"+r.json()["undo"]+"/confirm"
        assert browser.post(undo,headers=h).json()["restored"]
        assert log[-1]["change"]["version"]=="e"*64 and log[-1]["change"]["backup"]==plan["id"]
        assert browser.post(undo,headers=h).status_code==409
    elif kind=="vps":
        assert r.json()["output"]=="up 2 days"
    else:
        assert not r.json()["installed"]["active"]


@pytest.mark.parametrize("kind,action",[
    ("wordpress",{"action":"install","slug":"../x"}),
    ("wordpress",{"action":"install","slug":"https://bad.example/x.zip"}),
    ("wordpress",{"action":"install","slug":"valid","url":"x"}),
    ("vps",{"action":"exec","command":"uptime; ls"}),
    ("vps",{"action":"exec","command":"uptime","args":[]}),
    ("laravel",{"action":"write","source":"<?php // new","file":"app/Other.php"}),
    ("laravel",{"action":"write","source":"<?php // new"}),
])
def test_reject_unbound_work(kind,action):
    from servernet.hosted.work import validate
    with pytest.raises(ValueError):
        validate(kind,action,{"commands":["uptime"]})


@pytest.mark.parametrize("path",["../.env","app/../../index.php","vendor/app.php","config/app.php","app/NotNamed.php"])
def test_source_exclusion(setup,panel,path):
    _,browser,_,_,_=setup
    h,chat,_,log=panel
    body=chat|dict(resource=HOST["key"],work="laravel",laravel_file=path,message="edit routes/web.php")
    assert browser.post("/api/chat",headers=h,json=body).status_code==422
    assert all(i["op"]=="detail" for i in log)


def _proposal(setup,panel,kind,action,**kw):
    _,browser,_,mode,_=setup
    h,chat,_,_=panel
    mode["text"]=json.dumps({"change":action})
    body=chat|dict(message="edit routes/web.php and resources/js/custom.ts",resource=VPS["key"] if kind=="vps" else HOST["key"],work=kind,**kw)
    result=browser.post("/api/chat",json=body,headers=h)
    proposal=json.loads(result.text.split("data: ")[1])["work"]
    return "/api/work/"+proposal["id"]+"/confirm",proposal


def test_multiple_files_and_group_undo(setup,panel):
    _,browser,_,_,_=setup
    h,_,_,log=panel
    files={"routes/web.php":"<?php // new","resources/js/custom.ts":"let x=2"}
    path,plan=_proposal(setup,panel,"laravel",dict(action="patch",files=files),laravel_files=list(files))
    assert plan["before"]["files"]=={"routes/web.php":"<?php // old","resources/js/custom.ts":None}
    assert browser.post(path,headers=h).status_code==409
    h=h|{"X-Studio-Confirmation":"REVIEWED"}
    out=browser.post(path,headers=h).json()
    assert out["paths"]==list(files)
    undo="/api/work/"+out["undo"]+"/confirm"
    assert browser.post(undo,headers=h).json()["restored"]
    assert log[-1]["change"]==dict(action="undo_patch",versions={p:"e"*64 for p in files},backup=plan["id"])
    assert browser.post(undo,headers=h).status_code==409


def test_service_restart_bound_to_target(setup,panel):
    _,browser,_,_,_=setup
    h,_,_,log=panel
    path,_=_proposal(setup,panel,"vps",dict(action="exec",command="systemctl restart nginx"))
    for text in ("","SERVICE service-42","REVIEWED"):
        assert browser.post(path,headers=h|{"X-Studio-Confirmation":text}).status_code==409
    assert not any(i["op"]=="vps_apply" for i in log)
    yes=h|{"X-Studio-Confirmation":"SERVICE service-41"}
    assert browser.post(path,headers=yes).status_code==200
    assert browser.post(path,headers=yes).status_code==409


def _plugin(extra=None):
    import io,zipfile
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w") as archive:
        archive.writestr("workshop/workshop.php","<?php\n/* Plugin Name: Workshop */")
        if extra:
            archive.writestr(extra,"test")
    return buf.getvalue()


def test_archive_upload_only_at_review(setup,panel):
    _,browser,_,_,_=setup
    h,_,_,log=panel
    path,_=_proposal(setup,panel,"wordpress",dict(action="install_zip"))
    blob=_plugin()
    assert browser.post(path,headers=h,content=blob).status_code==409
    yes=h|{"X-Studio-Confirmation":"UPLOAD "+hashlib.sha256(blob).hexdigest(),"Content-Type":"application/zip"}
    assert browser.post(path,headers=yes,content=blob+b"x").status_code==409
    assert not any(i["op"]=="wp_archive" for i in log)
    assert browser.post(path,headers=yes,content=blob).json()["installed"]["active"] is False
    assert base64.b64decode(log[-1]["archive"])==blob
    assert browser.post(path,headers=yes,content=blob).status_code==409


@pytest.mark.parametrize("name",["workshop/../x","workshop/.user.ini","second/a.php","workshop/tmp.zip","workshop/WORKSHOP.php"])
def test_archive_path_and_type_checks(name):
    from servernet.hosted.work import plugin_upload
    from fastapi import HTTPException
    blob=_plugin(name)
    with pytest.raises(HTTPException) as problem:
        plugin_upload(blob,"UPLOAD "+hashlib.sha256(blob).hexdigest())
    assert problem.value.status_code==422

def test_website_discovery_with_review_and_undo(setup,panel):
    _,browser,_,mode,_=setup
    h,chat,_,log=panel
    mode["text"]=json.dumps({"change":{"action":"revise","edits":[dict(file="index.html",find="Old",replace="New")]}})
    body=chat|dict(message="تیتر سایتم را تغییر بده",resource=HOST["key"],work="website",lang="fa")
    out=browser.post("/api/chat",json=body,headers=h)
    proposal=json.loads(out.text.split("data: ")[1])["work"]
    assert proposal["engine"]=="static"
    assert proposal["change"]["files"]=={"index.html":"<h1>New</h1>"}
    assert [i["change"]["action"] for i in log if "change" in i]==["discover","inspect"]
    path="/api/work/"+proposal["id"]+"/confirm"
    assert browser.post(path,headers=h).status_code==409
    hdr=h|{"X-Studio-Confirmation":"REVIEWED"}
    accepted=browser.post(path,headers=hdr).json()
    assert browser.post(path,headers=hdr).status_code==409
    assert browser.post("/api/work/"+accepted["undo"]+"/confirm",headers=hdr).json()["restored"]


def test_unknown_site_engine_never_guesses_index(setup,panel):
    _,browser,_,_,_=setup
    h,chat,state,log=panel
    state["engine"]="unknown"
    out=browser.post("/api/chat",json=chat|dict(resource=HOST["key"],work="website"),headers=h)
    assert out.status_code==409
    assert log[-1]["change"]==dict(action="discover")

@pytest.mark.parametrize("reason",["length","content_filter"])
def test_cutoff_cannot_create_review_even_if_prefix_is_valid(setup,panel,reason):
    _,browser,calls,mode,_=setup
    h,chat,_,log=panel
    mode.update(text=json.dumps(DESIGN),finish_reason=reason)
    body=chat|dict(build=dict(lang="fa"))
    response=browser.post("/api/chat",json=body,headers=h)
    result=json.loads(response.text.split("data: ")[1])
    assert json.loads(calls[-1].content)["max_tokens"]==4096
    assert "build" not in result and "کامل نکرد" in result["text"] and not log
    assert result["charge_irt"]==37
    before=len(calls)
    assert browser.post("/api/chat",json=body,headers=h).status_code==200
    assert len(calls)==before


def test_inspection_is_read_only_scoped_and_followups_keep_target(setup,panel):
    app,browser,calls,mode,_=setup
    h,chat,state,log=panel
    note='Blue headings. Prefer short sentences.'
    pin=dict(key=HOST["key"],domain=HOST["domain"],note=note)
    assert browser.post("/api/site-memory",headers=h,json=pin).json()==pin
    mode['text']=json.dumps({"change":{"action":"revise","edits":[dict(file="index.html",find="Old",replace="New")]}})
    body=chat|dict(message="سایتم رو بررسی کن",work="inspect",resource=HOST["key"],site_domain=HOST["domain"])
    out=browser.post("/api/chat",json=body,headers=h)
    assert out.status_code==200 and '"work":' not in out.text
    final=json.loads(calls[-1].content)["messages"][-1]["content"]
    assert note in final and "Old" in final and "read-only" in final
    assert [i['change']['action'] for i in log if 'change' in i]==['discover','inspect']
    assert state['doc']=='<h1>Old</h1>'
    with app.state.store.connect() as db:
        assert not db.execute("SELECT id FROM work_plans").fetchall()
    detail=browser.get('/api/conversations/'+body['conversation_id']).json()
    assert detail["site_ref"]==dict(key=HOST["key"],domain=HOST["domain"])
    assert note not in json.dumps(detail)
    before=len(calls)
    assert browser.post('/api/chat',json=body,headers=h).status_code==200
    assert len(calls)==before
    unrelated=browser.post('/api/conversations',headers=h).json()['id']
    assert browser.post('/api/chat',headers=h,json=chat|dict(conversation_id=unrelated,request_id='b'*32)).status_code==200
    assert note not in calls[-1].content.decode() and HOST['domain'] not in calls[-1].content.decode()


@pytest.mark.parametrize('work', ['inspect','website','build'])
def test_domain_switch_stops_before_sharing_or_billing(setup,panel,work):
    _,browser,calls,_,_=setup
    h,chat,state,log=panel
    target=dict(build=dict(host=HOST['key'],lang='en')) if work=='build' else dict(resource=HOST["key"],work=work)
    out=browser.post('/api/chat',headers=h,json=chat|target|dict(site_domain='unknown.example'))
    assert out.status_code==409 and [i['op'] for i in log]==['detail']
    assert not any(c.url.path.endswith('/chat/completions') for c in calls)


def test_pinned_design_brief_used_for_build_without_publishing(setup,panel):
    _,browser,calls,mode,_=setup
    h,chat,state,log=panel
    pin=dict(key=HOST["key"],domain=HOST["domain"],note="Soft blue palette")
    assert browser.post('/api/site-memory',json=pin,headers=h).status_code==200
    mode['text']=json.dumps(DESIGN)
    body=chat|dict(build=dict(lang="en",host=HOST["key"]),site_domain=HOST["domain"])
    assert browser.post('/api/chat',headers=h,json=body).status_code==200
    assert pin["note"] in json.loads(calls[-1].content)["messages"][-1]["content"]
    assert all(i['op']=='detail' for i in log)
