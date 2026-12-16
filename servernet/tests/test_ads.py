# SPDX-License-Identifier: AGPL-3.0-only
import asyncio
import json
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from servernet.hosted.app import Settings, create_app

CAMPAIGN = {'name':'GPU pilot', 'daily_irt':3000, 'total_irt':3000, 'enabled':True}
AD = {'sponsor':'ServerNet', 'copy':'اجاره کارت گرافیک ابری با پرداخت ساعتی', 'cta':'اجاره GPU',
      'destination':'https://servernet.cloud/gpu', 'topic':'gpu', 'keywords':['اجاره GPU'],
      'daily_irt':3000, 'max_cpc_irt':2000}


@pytest.fixture(params=[True])
def pilot(tmp_path, request):
    captured = []
    def upstream(call):
        captured.append(call)
        assert call.url.path == '/v1/studio/free/chat'
        return httpx.Response(200,json={'text':'Unmodified assistant text','usage':{},'charge_irt':0})
    server = httpx.AsyncClient(transport=httpx.MockTransport(upstream))
    settings = Settings(origin='https://studio.servernet.test', client_secret='fake-ads-'+'x'*32,
                        encryption_key=Fernet.generate_key().decode(), database=tmp_path/'studio.db',
                        source_url='https://github.com/servernetir/servernet-studio', testing=True,
                        ads_public=request.param == "public", ads_members=frozenset({'owner','other','reader','reader-2','reader-3'}) if request.param else frozenset(),
                        ads_reviewers=frozenset({'manager','owner'}) if request.param else frozenset())
    app = create_app(settings,server)
    browsers = []
    def login(subject):
        browser = TestClient(app, base_url=settings.origin)
        browsers.append(browser)
        cookie,_ = app.state.store.create_session({'access_token':'fake-key','expires_in':60,
                                                    'customer':{'id':subject,'name':subject}})
        browser.cookies.set(settings.cookie,cookie)
        csrf = browser.get('/api/session').json()['csrf']
        browser.headers.update({'Origin':settings.origin,'X-CSRF-Token':csrf})
        return browser
    yield login, captured, app
    for browser in browsers:
        browser.close()
    asyncio.run(server.aclose())


def creative(browser, campaign=CAMPAIGN, ad=AD):
    saved = browser.post('/api/ads/campaigns', json=campaign)
    assert saved.status_code == 201, saved.text
    saved = browser.post('/api/ads/campaigns/'+saved.json()['id']+'/creatives', json=ad)
    assert saved.status_code == 201, saved.text
    return saved.json()


def review(browser, ad, decision='approved', note='', expect=204):
    response = browser.post('/api/ads/creatives/'+ad['id']+'/review',
                            json={'decision':decision,'revision':ad['revision'],'note':note})
    assert response.status_code == expect, response.text


def chat(browser, message='اجاره gpu', project=None, replay=None):
    if replay is None:
        conversation = browser.post('/api/conversations', json={'project_id':project} if project else {}).json()['id']
        replay = {'conversation_id':conversation,'request_id':uuid.uuid4().hex,'model':'studio-free-chat','message':message}
    response = browser.post('/api/chat', json=replay)
    assert response.status_code == 200, response.text
    return json.loads(response.text.split('data: ',1)[1]), replay


def test_workflow_keeps_ads_out_of_model_history_and_analytics_isolated(pilot):
    login, calls, _ = pilot
    owner, manager, reader, other = map(login, ('owner','manager','reader','other'))
    ad = creative(owner)
    assert ad['status'] == 'pending'
    review(owner, ad, expect=404)   # Reviewer cannot approve their own ad.
    review(other, ad, expect=403)
    assert other.get('/api/ads').json()['ads'] == []
    assert other.post('/api/ads/creatives/'+ad['id'], json=AD).status_code == 404
    assert manager.get('/api/ads').json()['review']['items'][0]['destination'] == AD['destination']
    review(manager, ad)
    assert reader.post('/api/ads/preference', json={'enabled':True}, headers={'Origin':'https://wrong.example'}).status_code == 403
    assert 'sponsor_card' not in chat(reader)[0]
    assert reader.post('/api/ads/preference',json={'enabled':True}).status_code == 204
    assert 'sponsor_card' not in chat(reader, 'اجاره gpu برای اطلاعات خصوصی بیمار من')[0]
    project = reader.post('/api/projects',json={'name':'Private project','instructions':'Private test instructions'}).json()['id']
    assert 'sponsor_card' not in chat(reader, project=project)[0]
    assert 'sponsor_card' not in chat(owner)[0]
    response, body = chat(reader, 'اجاره GPU؟')
    card = response['sponsor_card']
    assert response['text'] == 'Unmodified assistant text' and response['charge_irt'] == 0
    assert card['destination'] == AD['destination'] and card['copy'] == AD['copy']
    assert set(card) == {'receipt','destination','sponsor','copy','cta'}
    assert json.loads(calls[-1].content)['messages'][-1] == {'role':'user','content':'اجاره GPU؟'}
    assert 'sponsor_card' not in chat(reader, replay=body)[0]
    history = reader.get('/api/conversations/'+body['conversation_id']).json()['messages']
    assert [item['content'] for item in history] == ['اجاره GPU؟','Unmodified assistant text']
    event = {'receipt':card['receipt'],'event':'click'}
    assert other.post('/api/ads/events',json=event).status_code == 204
    assert owner.get('/api/ads').json()['ads'][0]['clicks'] == 0
    assert reader.post('/api/ads/events',json=event|{'event':'impression'}).status_code == 204
    for _ in range(2):
        assert reader.post('/api/ads/events',json=event).status_code == 204
    record = owner.get('/api/ads').json()['ads'][0]
    assert [record[k] for k in ('impressions','clicks','simulated_irt')] == [1,1,1000]
    assert 'Unmodified assistant text' not in json.dumps(record)
    assert all(call.url.path == '/v1/studio/free/chat' for call in calls)


def test_caps_second_price_and_duplicate_events_under_concurrency(pilot):
    login, _, _ = pilot
    owner, rival, manager, reader, second, third = map(login, ('owner','other','manager','reader','reader-2','reader-3'))
    winner = creative(owner, CAMPAIGN|{'daily_irt':2000,'total_irt':2000})
    loser = creative(rival, ad=AD|{'max_cpc_irt':1500})
    review(manager, winner)
    review(manager, loser)
    for b in (reader,second,third):
        b.post('/api/ads/preference',json={'enabled':True})
    cards = [chat(b)[0]['sponsor_card'] for b in (reader,second)]
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda item:item[0].post('/api/ads/events',json={'receipt':item[1]['receipt'],'event':'click'}),
                                  zip((reader,second),cards)))
    assert [r.status_code for r in responses] == [204,204]
    a = owner.get('/api/ads').json()['ads'][0]
    assert (a['clicks'],a['simulated_irt']) == (1,1500)
    assert chat(third)[0]['sponsor_card']['receipt'] not in {c['receipt'] for c in cards}
    assert rival.get('/api/ads').json()['ads'][0]['simulated_irt'] == 0


def test_edit_invalidates_prior_approval_and_expired_receipts(pilot, monkeypatch):
    login,_,_ = pilot
    owner, manager, reader = map(login, ('owner','manager','reader'))
    ad = creative(owner)
    review(manager, ad)
    reader.post('/api/ads/preference',json={'enabled':True})
    receipt = chat(reader)[0]['sponsor_card']['receipt']
    edit = owner.post('/api/ads/creatives/'+ad['id'], json=AD|{'copy':'مقایسه و اجاره کارت گرافیک ابری'}).json()
    assert edit['status'] == 'pending' and edit['revision'] == ad['revision']+1
    review(manager, ad, expect=409)
    review(manager, edit)
    assert reader.post('/api/ads/events',json={'receipt':receipt,'event':'click'}).status_code == 204
    assert owner.get('/api/ads').json()['ads'][0]['clicks'] == 0
    from servernet.hosted import ads
    ts = ads.time.time()
    monkeypatch.setattr(ads.time, 'time', lambda: ts+ads.RECEIPT_TTL+1)
    # The preview cookie expires sooner than the receipt in this fixture; renew it.
    owner, manager, reader = map(login, ('owner','manager','reader'))
    latest = chat(reader)[0]['sponsor_card']['receipt']
    assert reader.post('/api/ads/events',json={'receipt':receipt,'event':'click'}).status_code == 204
    review(manager, edit, 'rejected', 'Destination no longer accepted')
    assert reader.post('/api/ads/events',json={'receipt':latest,'event':'click'}).status_code == 204
    assert owner.get('/api/ads').json()['ads'][0]['clicks'] == 0


@pytest.mark.parametrize('bad_url',['http://example.org','https://example.org@127.0.0.1','https://example.org:8443/',
                                   'https://127.0.0.1/','https://test.local/','https://example.org/\nfoo'])
def test_destination_must_be_reviewable(pilot,bad_url):
    login,_,_ = pilot
    owner = login('owner')
    c = owner.post('/api/ads/campaigns',json=CAMPAIGN).json()['id']
    assert owner.post('/api/ads/campaigns/'+c+'/creatives',json=AD|{'destination':bad_url}).status_code == 422


@pytest.mark.parametrize('pilot',[False],indirect=True)
def test_pilot_default_off(pilot):
    login,_,app = pilot
    owner = login('owner')
    assert 'ads_pilot' not in owner.get('/api/session').json()
    assert owner.get('/api/ads').status_code == 404
    assert 'sponsor_card' not in chat(owner)[0]
    with app.state.store.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM sqlite_master WHERE name LIKE 'studio_ad_%'").fetchone()[0] == 0


def test_uninvited_cannot_access_and_drafts_do_not_serve(pilot):
    login,_,_ = pilot
    owner, manager, reader, stranger = map(login, ('owner','manager','reader','stranger'))
    ad = creative(owner, CAMPAIGN|{'enabled':False})
    review(manager,ad)
    assert stranger.get('/api/ads').status_code == 404
    assert 'ads_pilot' not in stranger.get('/api/session').json()
    reader.post('/api/ads/preference',json={'enabled':True})
    assert 'sponsor_card' not in chat(reader)[0]


def test_future_campaign_and_disabled_ad_are_not_eligible(pilot):
    login,_,_ = pilot
    owner, manager, reader = map(login, ('owner','manager','reader'))
    future = creative(owner,CAMPAIGN|{'starts':4_102_444_700})
    disabled = creative(owner)
    review(manager,future)
    review(manager,disabled)
    assert owner.post('/api/ads/creatives/'+disabled['id']+'/enabled',json={'enabled':False}).status_code == 204
    reader.post('/api/ads/preference',json={'enabled':True})
    assert 'sponsor_card' not in chat(reader)[0]


def test_desktop_does_not_receive_a_sponsor_card(pilot):
    login,_,_ = pilot
    owner, manager, reader = map(login, ('owner','manager','reader'))
    review(manager, creative(owner))
    reader.post('/api/ads/preference',json={'enabled':True})
    reader.headers['User-Agent'] = 'Mozilla/5.0 Chrome/140 Electron/35.0.0'
    assert 'sponsor_card' not in chat(reader)[0]
    reader.headers['User-Agent'] = 'Mozilla/5.0 Chrome/140'
    assert 'sponsor_card' in chat(reader)[0]


def test_opt_out_is_reflected_in_session_and_invalidates_old_receipts(pilot):
    login,_,_ = pilot
    owner, manager, reader = map(login, ('owner','manager','reader'))
    review(manager, creative(owner))
    assert reader.get('/api/session').json()['ads_opted_in'] is False
    assert reader.post('/api/ads/preference',json={'enabled':True}).status_code == 204
    assert reader.get('/api/session').json()['ads_opted_in'] is True
    old = chat(reader)[0]['sponsor_card']['receipt']
    assert reader.post('/api/ads/preference',json={'enabled':False}).status_code == 204
    assert reader.get('/api/session').json()['ads_opted_in'] is False
    assert 'sponsor_card' not in chat(reader)[0]
    assert reader.post('/api/ads/preference',json={'enabled':True}).status_code == 204
    assert reader.post('/api/ads/events',json={'event':'click','receipt':old}).status_code == 204
    stats = owner.get('/api/ads').json()['ads'][0]
    assert stats['clicks'] == stats['impressions'] == stats['simulated_irt'] == 0


def test_reviewer_can_revoke_an_approval_beyond_the_first_100(pilot):
    login,_,app = pilot
    owner, manager, reader = map(login, ('owner','manager','reader'))
    ad = creative(owner)
    with app.state.store.connect() as db:
        # Older rows represent already-reviewed ads across multiple campaigns.
        for offset in range(101):
            campaign_id, ad_id = uuid.uuid4().hex, uuid.uuid4().hex
            db.execute('INSERT INTO studio_ad_campaigns VALUES (?,?,?,?,?,?,?,?,?)',
                       (campaign_id,'owner','Approved pilot',3000,3000,None,None,1,offset))
            db.execute('''INSERT INTO studio_ads SELECT ?,?,sponsor,copy,cta,destination,topic,keywords,
                        daily_irt,max_cpc_irt,revision,'approved',enabled,note FROM studio_ads WHERE id=?''',
                       (ad_id,campaign_id,ad['id']))
    review(manager,ad)
    assert reader.get('/api/ads?review_status=approved').json()['review'] is None
    assert manager.get('/api/ads').json()['review']['items'] == []
    first = manager.get('/api/ads?review_status=approved').json()['review']
    assert first['pages'] == 3 and len(first['items']) == 50 and ad['id'] not in {a['id'] for a in first['items']}
    last = manager.get('/api/ads?review_status=approved&review_page=3').json()['review']
    assert last['page'] == 3 and ad['id'] in {a['id'] for a in last['items']}
    review(manager,ad,decision='rejected',note='Revoked from the last page')
    last = manager.get('/api/ads?review_status=approved&review_page=3').json()['review']
    assert len(last['items']) == 1 and last['items'][0]['id'] != ad['id']


def test_auction_does_not_limit_raw_rows_before_checking_eligibility(pilot):
    login,_,app = pilot
    owner, manager, reader = map(login, ('owner','manager','reader'))
    ad = creative(owner)
    review(manager, ad)
    with app.state.store.connect() as db:
        for advertiser in ('other','reader-2'):
            for _ in range(17):
                cid = uuid.uuid4().hex
                db.execute('INSERT INTO studio_ad_campaigns VALUES (?,?,?,?,?,?,?,?,?)',
                           (cid,advertiser,'Future pilot',10000,10000,4_102_444_000,None,1,1))
                for _ in range(15):
                    db.execute('''INSERT INTO studio_ads SELECT ?,?,sponsor,copy,cta,destination,topic,keywords,
                        10000,9000,revision,'approved',enabled,note FROM studio_ads WHERE id=?''',
                               (uuid.uuid4().hex,cid,ad['id']))
    reader.post('/api/ads/preference',json={'enabled':True})
    assert chat(reader)[0]['sponsor_card']['copy'] == AD['copy']


@pytest.mark.parametrize('pilot', ['public'], indirect=True)
def test_public_consent_and_reporting(pilot):
    login, calls, app = pilot
    buyer, viewer, manager, stranger = map(login, ('new-business', 'new-reader', 'manager', 'unrelated'))
    assert buyer.get('/api/ads').json()['daily_cap'] == 200000
    assert buyer.post('/api/ads/campaigns',json=CAMPAIGN | {'daily_irt':200001,'total_irt':None}).status_code == 422
    ad = creative(buyer, ad=AD | {'max_cpc_irt':200})
    review(manager, ad)
    def browse():
        return viewer.post('/api/ads/browse', json={'topic':'gpu'}).json()['card']
    assert not browse()
    viewer.post('/api/ads/preference',json={'enabled':True})
    assert viewer.post('/api/ads/browse',json={'topic':'hosting'}).json()['card'] is None
    assert viewer.post('/api/ads/browse',json={'topic':'gpu','message':'no text'}).status_code == 422
    receipt = browse()['receipt']
    assert not browse()
    for _ in range(2):
        viewer.post('/api/ads/events', json={'event':'click','receipt':receipt})
    data = buyer.get('/api/ads').json()
    assert data['daily']==[dict(day=data['today'],ad=ad['id'],campaign=ad['campaign'],
                                impressions=1,clicks=1,simulated_irt=200)]
    assert not stranger.get('/api/ads').json()['daily']
    assert not calls
    with app.state.store.connect() as db:
        db.execute('UPDATE studio_ad_daily SET simulated_irt=200000 WHERE ad=?',(ad['id'],))
    stranger.post('/api/ads/preference',json={'enabled':True})
    assert stranger.post('/api/ads/browse',json={'topic':'gpu'}).json()['card'] is None


@pytest.mark.parametrize('pilot', ['public'], indirect=True)
def test_public_fixed_price_racing_clicks(pilot):
    login, _, _ = pilot
    buyer, first, second, manager = map(login, ('new-business','first','second','manager'))
    ad = creative(buyer, CAMPAIGN|{'daily_irt':200,'total_irt':200}, AD|{'max_cpc_irt':200})
    review(manager, ad)
    receipts=[]
    for reader in [first,second]:
        reader.post('/api/ads/preference',json={'enabled':True})
        receipts.append(reader.post('/api/ads/browse',json={'topic':'gpu'}).json()['card']['receipt'])
    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(b.post, '/api/ads/events',json={'receipt':r,'event':'click'})
                for b,r in zip((first,second), receipts)]
        assert all(j.result().status_code==204 for j in jobs)
    assert buyer.get('/api/ads').json()['daily'][0]['simulated_irt']==200


@pytest.mark.parametrize('pilot', ['public'], indirect=True)
def test_reserved_inventory_separate_reporting_consent_priority_and_caps(pilot):
    from servernet.hosted.ads import HOUSE, HOUSE_CPC

    login, calls, app = pilot
    admin, viewer, buyer, other = map(login, ('manager', 'viewer', 'shop', 'another'))
    campaign, ad = uuid.uuid4().hex, uuid.uuid4().hex
    with app.state.store.connect() as db:
        db.execute('INSERT INTO studio_ad_campaigns VALUES (?,?,?,800000,NULL,NULL,NULL,1,1)',
                   (campaign, HOUSE, 'Internal'))
        db.execute("""INSERT INTO studio_ads VALUES (?,?,?,?,?,?,?,?,500000,6000,1,'pending',1,'')""",
                   (ad, campaign, 'House', 'Hardware for racks', 'View', 'https://example.org',
                    'hardware', json.dumps(['خرید سرور'])))
        db.execute('INSERT INTO studio_ad_house_targets VALUES (?,?)', (ad, '["Technology"]'))
    assert viewer.get('/api/ads').json()['campaigns'] == []
    assert viewer.get('/api/ads').json()['ads'] == []
    assert viewer.get('/api/ads').json()['review'] is None
    data = admin.get('/api/ads').json()
    assert data['campaigns'][0]['house'] and data['ads'][0]['categories'] == ['Technology']
    assert HOUSE not in json.dumps(data)
    assert admin.post('/api/ads/campaigns/'+campaign, json=CAMPAIGN).status_code == 404
    toggle = '/api/ads/house/campaigns/'+campaign+'/enabled'
    assert viewer.post(toggle, json={'enabled': False}).status_code == 403
    assert admin.post('/api/ads/creatives/'+ad+'/enabled', json={'enabled': True}).status_code == 404
    def browse(client):
        return client.post('/api/ads/browse', json={'topic':'hardware'}).json()['card']
    viewer.post('/api/ads/preference', json={'enabled': True})
    assert browse(viewer) is None
    review(admin, data['review']['items'][0])
    assert browse(other) is None
    assert admin.post(toggle, json={'enabled': False}).status_code == 204
    assert browse(viewer) is None
    assert admin.post(toggle, json={'enabled': True}).status_code == 204
    receipt = browse(viewer)['receipt']
    viewer.post('/api/ads/events', json={'receipt':receipt,'event':'click'})
    assert admin.get('/api/ads').json()['daily'][0]['simulated_irt'] == HOUSE_CPC
    assert not viewer.get('/api/ads').json()['daily']
    commercial = creative(buyer, ad=AD | {'topic':'hardware','keywords':['خرید سرور'],'max_cpc_irt':200})
    review(admin, commercial)
    other.post('/api/ads/preference', json={'enabled': True})
    assert browse(other)['sponsor'] == AD['sponsor']
    buyer.post('/api/ads/preference', json={'enabled': True})
    with app.state.store.connect() as db:
        db.execute('UPDATE studio_ad_daily SET simulated_irt=500000 WHERE ad=?', (ad,))
    assert not browse(buyer)
    assert not calls
