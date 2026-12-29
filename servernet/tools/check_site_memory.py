# SPDX-License-Identifier: AGPL-3.0-only
"""Offline smoke tests for Studio managed site routing. Only synthetic requests, no changes."""
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import sync_playwright, expect
import json, mimetypes, re, os

WEB=Path(os.environ.get("STUDIO_TEST_DIST", Path(__file__).parent.parent / "web/dist")).resolve()
ASTRA="or-openaigpt-63-astra-be08f0ee0a"
URL='https://studio.invalid/'
CATALOG=[
    {'id':'alpha-chat','name':'Alpha Chat','category':'chat','vision':True},
    {'id':'studio-free-chat','name':'Free Chat','category':'chat','free':True},
    {'id':ASTRA,'name':'OpenAI: GPT-6.3 Astra','category':'chat','vision':False},
]
PROJECT='a'*32
STATIC={
    '/api/session':dict(csrf='synthetic-session'),
    '/api/account':dict(customer={'name':'Tester'},wallet={'currency':'IRT','unit':'IRT','available':5000,'reserved':0},
      ai={'spent_month':0,'prompt_tokens_month':0,'completion_tokens_month':0},display={'eur_rate_irt':100000}),
    '/api/preferences':dict(history_turns=12),
    '/api/projects':[dict(id=PROJECT,name='Demo',description='',instructions='',context_scope='project',history_turns=12)],
    '/api/connectors':{'available':['ssh','https_token','wordpress','webdisk','sftp'],'data':[]},
    '/api/models':dict(data=CATALOG),
}
SHOP=dict(key='service-41',kind='hosting',name='Host',status='active',domain='shop.test',website=True)
BLOG=dict(key='service-42',kind='hosting',name='Host blog',status='active',domain='blog.test',website=True)
VPS=dict(key='service-43',kind='vps',name='Cloud',status='active',power='running')
DNS=dict(key='dns-44',kind='dns',name='shop.test',status='active')
SINGLE=[SHOP,VPS,DNS]
BOTH=[SHOP,BLOG,VPS,DNS]
EMPTY=dict(key=None,domain=None,note='')
FA_EDIT='هدر سایتم رو آبی کن'
EN_EDIT='change my website header'
FA_INSPECT='سایتم رو بررسی کن'
DRAFT='c'*32
NO_ACTION={'site_domain','resource','site','work','build','laravel_files'}
def remembered(item):
    return dict(key=item['key'],domain=item['domain'],note='')
def test(browser, case, lang='en', mobile=False, items=SINGLE, initial=None):
    ctx=browser.new_context(viewport={'width':390,'height':844} if mobile else {'width':1440,'height':960},is_mobile=mobile,has_touch=mobile)
    ctx.add_init_script(f"if(self===top)localStorage.setItem('servernet.studio.language', '{lang}')")
    page=ctx.new_page()
    page.set_default_timeout(7000)
    errors,posted,created,requests,saved=[],[],[],[],[]
    memory=dict(initial or EMPTY)
    project_memory=dict(EMPTY)
    page.on('pageerror',lambda e: errors.append(str(e)))
    def route_handler(route):
        req=route.request; u=urlsplit(req.url); path=u.path
        if u.netloc!='studio.invalid':
            errors.append('Unexpected origin '+u.netloc)
            return route.abort()
        if path.startswith('/api/'):
            requests.append((req.method,path))
            if req.method!='GET' and req.headers.get('x-csrf-token')!='synthetic-session': errors.append('Missing CSRF '+path)
        if path in STATIC and req.method=='GET':return route.fulfill(json=STATIC[path])
        if path=='/api/resources' and req.method=='GET':return route.fulfill(json={'items':items})
        if path.startswith('/api/resources/') and req.method=='GET':
            for item in items:
                if path=='/api/resources/'+item['key']:return route.fulfill(json=item)
        if path=='/api/site-memory' and req.method in ('GET','POST'):
            scope=req.post_data_json.get('project_id') if req.method=='POST' else parse_qs(u.query).get('project_id',[None])[0]
            if scope not in (None,PROJECT):return route.fulfill(status=404,json={})
            selected=project_memory if scope==PROJECT else memory
            if case=='retry' and requests.count(('GET','/api/site-memory'))==1:return route.fulfill(status=503,json={})
            if req.method=='POST':
                body=req.post_data_json
                saved.append(body)
                if case=='conflict':return route.fulfill(status=409,json={})
                item=next((it for it in items if it['key']==body.get('key') and it.get('website') and it['status']=='active'),None)
                if not item and body.get('key'):return route.fulfill(status=422,json={})
                if item and body.get('domain')!=item['domain']:return route.fulfill(status=409,json={})
                selected.update(remembered(item) if item else EMPTY)
                if item:selected['note']=body.get('note','').strip()
            return route.fulfill(json=selected)
        if path=='/api/conversations':
            if req.method=='POST':
                conv=dict(id=f'{len(created)+1:032x}',title='Example chat',project_id=req.post_data_json['project_id'])
                created.append(conv)
                return route.fulfill(json=conv)
            key=parse_qs(u.query).get("project_id",[None])[0]
            return route.fulfill(json=[c for c in created if c['project_id']==key])
        if path=='/api/chat' and req.method=='POST':
            posted.append(req.post_data_json)
            reply=dict(text=f'processed-{len(posted)}')
            if 'build' in posted[-1]:
                reply['build']=dict(id=DRAFT,state='draft',brand='Synthetic Studio test')
            data=json.dumps(reply)
            return route.fulfill(content_type='text/event-stream',body=f'event: done\ndata: {data}\n\n')
        if path==f'/api/publications/{DRAFT}/preview' and req.method=='GET':
            return route.fulfill(content_type='text/html',body='<p>Mock preview only</p>')
        if path=='/':return route.fulfill(path=WEB/'index.html',content_type='text/html',headers={'Content-Security-Policy':"worker-src 'none'; connect-src 'self'"})
        if path.startswith('/assets/fonts/'):return route.fulfill(status=404,body='')
        if path.startswith('/assets/'):
            asset=(WEB/path[1:]).resolve()
            if WEB in asset.parents and asset.is_file():
                return route.fulfill(path=asset,content_type=mimetypes.guess_type(str(asset))[0] or 'application/octet-stream')
        if path.startswith('/api/') or path.startswith('/assets/'):errors.append('Unexpected path '+path)
        return route.fulfill(status=404,body='')
    ctx.route('**/*',route_handler)
    trigger=page.locator('button.model-trigger')
    textbox=page.locator('.composer textarea').last
    sendbutton=page.locator('.composer .send')
    def assert_model():
        expect(trigger).to_have_attribute('aria-label',re.compile(', '+re.escape(ASTRA)+'$'))
        expect(trigger).to_be_enabled()
    def sidebar(sel):
        if mobile:page.locator('.mobile-toggle').click()
        page.locator(sel).click()
    def fresh():
        sidebar('button.new-chat')
        assert_model()
        expect(textbox).to_have_value('')
    def fill(msg):
        textbox.fill(msg)
        expect(textbox).to_have_value(msg)
    def send(msg,work=None,item=None,build=False,already=False):
        if not already:fill(msg)
        n=len(posted)+1
        sendbutton.click()
        expect(page.get_by_text(f'processed-{n}',exact=True)).to_be_visible(timeout=6500)
        expect(textbox).to_be_enabled()
        assert len(posted)==n
        body=posted[-1]
        assert body['message']==msg and body['model']==ASTRA,body
        if work or build:
            assert body.get('site_domain')==item['domain'],body
        if work:
            assert body.get('resource')==item['key'] and body.get('work')==work,body
            assert 'site' not in body and 'build' not in body and body.get('lang')==lang,body
        elif build:
            assert isinstance(body.get('build'),dict) and body['build'].get('lang')==lang,body
            assert 'site' not in body and 'work' not in body,body
            assert body['build'].get('host')==item['key'],body
            expect(page.locator('.laravel[data-state="draft"] select')).to_have_value(item['key'])
            expect(page.locator('.laravel .commit')).to_have_count(0)
        else:
            assert not NO_ACTION.intersection(body),body
            assert not memory['note'] or memory['note'] not in json.dumps(body,ensure_ascii=False),body
        assert_model()
    def blocked(msg):
        fill(msg)
        n=len(posted)
        if sendbutton.is_enabled():sendbutton.click()
        page.wait_for_timeout(175)
        assert len(posted)==n and not created,posted
        expect(page.locator('.sn-site-prompt')).to_be_visible(timeout=4500)
        expect(textbox).to_have_value(msg)
    def choice(item):
        page.locator('.sn-site-select').select_option(item['key'])
        expect(page.locator('.sn-site-select')).to_have_value(item['key'])
    def open_memory():
        page.locator('.sn-site-memory').click()
        expect(page.locator('.sn-site-dialog')).to_be_visible()
    def close_memory():
        if page.locator('.sn-site-dialog').is_visible(): page.keyboard.press('Escape')
        expect(page.locator('.sn-site-dialog')).not_to_be_visible()
    def layout():
        widths=page.evaluate('''() => [...document.querySelectorAll('html,.sn-site-bar,.sn-site-dialog,.sn-site-prompt,.composer')].filter(e => e.clientWidth>0 && e.scrollWidth > e.clientWidth+3).map(e => [e.className,e.clientWidth,e.scrollWidth])''')
        assert not widths,widths
    try:
        page.goto(URL)
        assert_model()
        page.wait_for_load_state('networkidle')
        assert not posted and not created
        layout()
        if case=='edit':
            msg={'fa':FA_EDIT,'en':EN_EDIT,'tr':'sitem menü değiştir'}[lang]
            send(msg,'website',SHOP)
            fresh()
            send('What is the capital of Italy?')
        elif case=='ordinary':
            send('سلام، یک شعر بهاری بنویس')
            send('Please explain recursion using an example.')
            send('یک ایمیل کاری کوتاه بنویس')
        elif case=='account':
            for n,(msg,expected) in enumerate([('آیا به سایتم دسترسی داری؟',BLOG['key']),('سایت های من رو نشون بده','group-hosting')],1):
                fill(msg)
                sendbutton.click()
                expect(page.get_by_text(f'processed-{n}',exact=True)).to_be_visible(timeout=6500)
                expect(textbox).to_be_enabled()
                body=posted[-1]
                assert body['resource']==expected and not (NO_ACTION-{'resource'}).intersection(body),body
        elif case=='nonweb':
            send('Can you access the internet?')
            send('به اینترنت دسترسی داری؟')
            send('Please fix the header of my Word document')
            send('برای ایمیل من یک هدر بنویس')
            send('یک منو برای رستوران بنویس')
        elif case=='guide':
            send('How do I change my website header?')
            send('فقط توضیح بده چطور فوتر سایتم را عوض کنم')
            send('Do not edit my website.')
        elif case=='explicit':
            send('change the header on blog.test','website',BLOG)
            fresh()
            send('فوتر https://www.shop.test رو عوض کن','website',SHOP)
        elif case=='inspect':
            send(FA_INSPECT,'inspect',SHOP)
            send('وضعیت سایتم چطوره؟','inspect',SHOP)
            send('تغییر نده فقط سایتمو بررسی کن','inspect',SHOP)
            send('What is two plus two?')
        elif case=='build':
            send('یه سایت میخوام با لاراول بساز' if lang=='fa' else 'Build me a Laravel site',item=initial and BLOG or SHOP,build=True)
        elif case=='unknown':
            blocked('change the header on foreign.test')
        elif case=='ambiguous':
            blocked(FA_EDIT)
            layout()
            choice(BLOG)
            send(FA_EDIT,'website',BLOG,already=True)
            assert not saved,saved
        elif case=='escape':
            blocked(EN_EDIT)
            page.locator('.sn-site-plain').click()
            if not posted:send(EN_EDIT,already=True)
            else:
                assert len(posted)==1 and not NO_ACTION.intersection(posted[-1]),posted
        elif case=='retry':
            page.locator('.sn-site-retry').click()
            expect(page.locator('.sn-site-select')).to_have_value(BLOG['key'])
            send(EN_EDIT,'website',BLOG)
        elif case=='conflict':
            open_memory()
            page.locator('.sn-site-target').select_option(SHOP['key'])
            page.locator('.sn-site-note').fill('Short paragraphs')
            page.locator('.sn-site-save').click()
            expect(page.locator('.sn-site-dialog [role=alert]')).to_be_visible()
            close_memory()
            assert memory==remembered(BLOG) and len(saved)==1,saved
            fresh()
            send(EN_EDIT,'website',BLOG)
        elif case=='project':
            sidebar('.workspace-nav .nav-group:first-child .nav-link:nth-child(2)')
            page.locator('.project-card').click()
            page.locator('.project-actions .project-primary').click()
            page.wait_for_load_state('networkidle')
            blocked(FA_EDIT)
            open_memory()
            page.locator('.sn-site-target').select_option(SHOP['key'])
            page.locator('.sn-site-note').fill('Use orange titles')
            with page.expect_response(lambda r:r.url.endswith('/api/site-memory') and r.request.method=='POST'):
                page.locator('.sn-site-save').click()
            close_memory()
            assert memory==remembered(BLOG) and project_memory==dict(remembered(SHOP),note='Use orange titles'),saved
            fresh()
            send(FA_EDIT,'website',SHOP)
            assert created[-1]['project_id']==PROJECT
            sidebar('.workspace-nav .nav-group:first-child .nav-link:nth-child(1)')
            page.wait_for_load_state('networkidle')
            send(FA_EDIT,'website',BLOG)
            assert created[-1]['project_id'] is None
        elif case=='pin':
            note='Use blue headings'
            open_memory()
            layout()
            page.locator('.sn-site-target').select_option(BLOG['key'])
            page.locator('.sn-site-note').fill(note)
            with page.expect_response(lambda r:r.url.endswith('/api/site-memory') and r.request.method=='POST'):
                page.locator('.sn-site-save').click()
            close_memory()
            assert memory==dict(remembered(BLOG),note=note),memory
            fresh()
            send(FA_EDIT,'website',BLOG)
            fresh()
            send('What is two plus two?')
            fresh()
            choice(SHOP)
            send(FA_EDIT,'website',SHOP)
            fresh()
            send(FA_INSPECT,'inspect',BLOG)
            page.reload()
            assert_model()
            page.wait_for_load_state('networkidle')
            send(FA_EDIT,'website',BLOG)
            open_memory()
            expect(page.locator('.sn-site-target')).to_have_value(BLOG['key'])
            expect(page.locator('.sn-site-note')).to_have_value(note)
            with page.expect_response(lambda r:r.url.endswith('/api/site-memory') and r.request.method=='POST'):
                page.locator('.sn-site-clear').click()
            close_memory()
            assert memory==EMPTY and len(saved)==2,saved
            fresh()
            fill(FA_EDIT)
            expect(page.locator('.sn-site-prompt')).to_be_visible()
        elif case=='remembered':
            send(FA_EDIT,'website',BLOG)
            fresh()
            send('سلام')
            fresh()
            send(FA_INSPECT,'inspect',BLOG)
            fresh()
            send('change the header on shop.test','website',SHOP)
        elif case=='mixed':
            blocked('change header on shop.test and blog.test')
        elif case=='stale':
            blocked(FA_EDIT)
        elif case=='nohost':
            blocked(FA_EDIT)
        else:
            raise ValueError(case)
        assert len(set(m['request_id'] for m in posted))==len(posted)
        assert not errors,errors
        print('PASS',case,lang,'mobile' if mobile else 'desktop',flush=True)
    except Exception as exc:
        print('FAIL',case,lang,mobile,errors,posted,saved,requests[-7:],str(exc)[:475],page.locator('body').inner_text()[-650:],flush=True)
        return False
    finally:
        ctx.close()
    return True


def exercise_site_memory(browser):
    cases=[('edit','fa',True),
           ('edit','en'),
           ('edit','tr'),
           ('ordinary','fa',False,BOTH,remembered(BLOG)),
           ('explicit','en',False,BOTH),
           ('inspect','fa'),
           ('build','fa'),
           ('build','en',False,BOTH,remembered(BLOG)),
           ('unknown','en'),
           ('unknown','en',False,BOTH,remembered(BLOG)),
           ('ambiguous','fa',True,BOTH),
           ('remembered','fa',False,BOTH,remembered(BLOG)),
           ('nohost','fa',False,[VPS,DNS]),
           ('escape','en',False,BOTH),
           ('pin','en',False,BOTH),
           ('pin','fa',True,BOTH),
           ('project','en',False,BOTH,remembered(BLOG)),
           ('conflict','en',False,BOTH,remembered(BLOG)),
           ('retry','en',False,BOTH,remembered(BLOG)),
           ('guide','en',False,BOTH,remembered(BLOG)),
           ('stale','fa',True,SINGLE,remembered(BLOG)),
           ('mixed','en',False,BOTH,remembered(BLOG)),
           ('nonweb','en',False,BOTH,remembered(BLOG)),
           ('account','fa',True,BOTH,remembered(BLOG))]
    results = [test(browser, *case) for case in cases]
    print(sum(results), "of", len(results), "site routing scenarios passed", flush=True)
    assert all(results)
