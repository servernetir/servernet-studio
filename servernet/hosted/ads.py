# SPDX-License-Identifier: AGPL-3.0-only
# Copyright 2026 ServerNet contributors
"""Non-billable ServerNet Ads pilot. No wallet or provider access."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import time
import unicodedata
from datetime import datetime, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, field_validator, model_validator

# Reserved internal inventory is provisioned offline, never via a customer API.
HOUSE = 'house:servernet'
HOUSE_CPC = 1_000
FIXED_CPC = 200
PUBLIC_DAILY = 200_000
MIN_BID = FIXED_CPC
MAX_BUDGET = 1_000_000_000
RECEIPT_TTL = 20 * 60
REVIEW_PAGE_SIZE = 50
TEHRAN = ZoneInfo('Asia/Tehran')
Identifier = Annotated[str, StringConstraints(pattern=r'^[a-f0-9]{32}$')]
Topic = Literal['hosting', 'gpu', 'studio', 'automation', 'hardware']
ReviewStatus = Literal['pending', 'approved']


def clean_text(value: str) -> str:
    if not value.strip() or any(unicodedata.category(c) in ('Cc', 'Cs') or
                                (unicodedata.category(c) == 'Cf' and c != '\u200c') for c in value):
        raise ValueError('Enter nonempty text without control characters.')
    return value.strip()


def normalize(value: str) -> str:
    value = unicodedata.normalize('NFKC', value).casefold().translate(str.maketrans('يكı\u200c', 'یکی '))
    value = ''.join(c for c in value if not unicodedata.category(c).startswith('M'))
    return ' '.join(re.findall(r'[^\W_]+', value))


# During the pilot, the whole utterance must be an approved commercial search
# phrase. No inference/classifier, history, response text, or broad targeting.
CONTEXTS = {normalize(phrase): topic for topic, phrases in {
    'hardware': ('خرید سرور فیزیکی', 'خرید سرور hp', 'قیمت سرور اچ پی', 'خرید قطعات سرور',
                 'خرید رم سرور', 'خرید سرور', 'خرید سرور رکمونت', 'buy server hardware', 'fiziksel sunucu satın al'),
    'hosting': ('خرید هاست', 'طراحی سایت', 'خرید هاست وردپرس', 'خرید سرور مجازی', 'اجاره سرور مجازی', 'مقایسه سرور مجازی', 'خرید هاست لینوکس',
                'buy vps', 'compare vps hosting', 'rent a cloud server', 'vps satın al', 'bulut sunucu kirala'),
    'gpu': ('اجاره gpu', 'اجاره کارت گرافیک ابری', 'اجاره سرور gpu', 'اجاره سرور گرافیکی',
            'rent a gpu', 'rent a gpu server', 'compare cloud gpu', 'gpu sunucu kirala'),
    'studio': ('ساخت تصویر با هوش مصنوعی', 'ساخت ویدیو با هوش مصنوعی', 'استودیوی هوش مصنوعی',
               'ai image generator', 'ai video generator', 'yapay zeka video oluşturucu'),
    'automation': ('خرید سرور n8n', 'هاست n8n', 'میزبانی n8n', 'خرید n8n',
                   'n8n hosting', 'buy n8n hosting', 'n8n sunucu kirala'),
}.items() for phrase in phrases}


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, str_strip_whitespace=True)


class CampaignInput(Input):
    name: str = Field(min_length=2, max_length=70)
    daily_irt: int = Field(ge=MIN_BID, le=MAX_BUDGET)
    total_irt: int | None = Field(default=None, ge=MIN_BID, le=MAX_BUDGET)
    ends: int | None = Field(default=None, ge=1, le=4_102_444_800)
    starts: int | None = Field(default=None, ge=1, le=4_102_444_800)
    enabled: bool = False

    @field_validator('name')
    @classmethod
    def name_safe(cls, value):
        return clean_text(value)

    @model_validator(mode='after')
    def limits(self):
        if self.total_irt is not None and self.total_irt < self.daily_irt:
            raise ValueError('The total budget cannot be below the daily budget.')
        if self.ends is not None and self.ends <= (self.starts or 0):
            raise ValueError('The end must be after the start.')
        return self


class AdInput(Input):
    sponsor: str = Field(min_length=2, max_length=40)
    ad_text: str = Field(min_length=5, max_length=70, alias='copy')
    cta: str = Field(min_length=2, max_length=15)
    destination: str = Field(min_length=9, max_length=1024)
    topic: Topic
    keywords: list[Annotated[str, StringConstraints(min_length=2, max_length=45)]] = Field(min_length=1, max_length=10)
    daily_irt: int = Field(ge=MIN_BID, le=MAX_BUDGET)
    max_cpc_irt: int = Field(ge=MIN_BID, le=MAX_BUDGET)

    @field_validator('sponsor', 'ad_text', 'cta')
    @classmethod
    def text_safe(cls, value):
        return clean_text(value)

    @field_validator('destination')
    @classmethod
    def https_destination(cls, value):
        if re.search(r'\s|\\|[\x00-\x1f\x7f]', value):
            raise ValueError('Enter a plain HTTPS destination URL.')
        url = HttpUrl(value)
        # A reviewed public DNS name is required. We do not fetch this URL.
        if (url.scheme != 'https' or url.username is not None or url.password is not None or url.port != 443
                or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}', url.host or '')
                or (url.host or '').endswith(('.local', '.internal', '.test', '.localhost', '.invalid', '.onion'))):
            raise ValueError('Use an HTTPS destination on a public domain, without credentials or a custom port.')
        return str(url)

    @field_validator('keywords')
    @classmethod
    def unique_keywords(cls, values):
        words = list(dict.fromkeys(normalize(clean_text(v)) for v in values))
        if any(len(word) < 2 for word in words):
            raise ValueError('Enter specific keywords.')
        return words

    @model_validator(mode='after')
    def limits(self):
        if self.max_cpc_irt > self.daily_irt:
            raise ValueError('The click bid cannot exceed the ad daily budget.')
        if not any(topic == self.topic and any(f' {k} ' in f' {phrase} ' for k in self.keywords)
                   for phrase, topic in CONTEXTS.items()):
            raise ValueError('At least one keyword must match an eligible search in this topic.')
        return self


class EnabledInput(Input):
    enabled: bool


class ReviewInput(Input):
    revision: int = Field(ge=1)
    decision: Literal['approved', 'rejected']
    note: str = Field(default='', max_length=200)

    @field_validator('note')
    @classmethod
    def note_safe(cls, value):
        return clean_text(value) if value else ''

    @model_validator(mode='after')
    def rejection_reason(self):
        if self.decision == 'rejected' and not self.note:
            raise ValueError('Explain why the ad was rejected.')
        return self


class BrowseInput(Input):
    topic: Topic


class EventInput(Input):
    receipt: Identifier
    event: Literal['impression', 'click']


class Ads:
    def __init__(self, store, settings):
        self.store, self.settings = store, settings
        with store.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS studio_ad_campaigns (
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL, name TEXT NOT NULL,
                    daily_irt INTEGER NOT NULL, total_irt INTEGER, starts INTEGER, ends INTEGER,
                    enabled INTEGER NOT NULL, created INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS studio_ad_campaigns_owner ON studio_ad_campaigns(owner, created);
                CREATE TABLE IF NOT EXISTS studio_ads (
                    id TEXT PRIMARY KEY, campaign TEXT NOT NULL, sponsor TEXT NOT NULL,
                    copy TEXT NOT NULL, cta TEXT NOT NULL, destination TEXT NOT NULL,
                    topic TEXT NOT NULL, keywords TEXT NOT NULL, daily_irt INTEGER NOT NULL,
                    max_cpc_irt INTEGER NOT NULL, revision INTEGER NOT NULL,
                    status TEXT NOT NULL, enabled INTEGER NOT NULL, note TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS studio_ads_campaign ON studio_ads(campaign);
                CREATE INDEX IF NOT EXISTS studio_ads_topic ON studio_ads(topic, status);
                CREATE TABLE IF NOT EXISTS studio_ad_reviews (
                    id INTEGER PRIMARY KEY, ad TEXT NOT NULL, revision INTEGER NOT NULL,
                    reviewer TEXT NOT NULL, decision TEXT NOT NULL, note TEXT NOT NULL, created INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS studio_ad_daily (
                    day TEXT NOT NULL, ad TEXT NOT NULL, campaign TEXT NOT NULL,
                    impressions INTEGER NOT NULL DEFAULT 0, clicks INTEGER NOT NULL DEFAULT 0,
                    simulated_irt INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(ad,day)
                );
                CREATE INDEX IF NOT EXISTS studio_ad_daily_campaign ON studio_ad_daily(campaign,day);
                CREATE TABLE IF NOT EXISTS studio_ad_house_targets (
                    ad TEXT PRIMARY KEY REFERENCES studio_ads(id), categories TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS studio_ad_audience (owner TEXT PRIMARY KEY, opted_in INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS studio_ad_receipts (
                    id TEXT PRIMARY KEY, viewer TEXT NOT NULL, request TEXT NOT NULL, day TEXT NOT NULL,
                    ad TEXT NOT NULL, revision INTEGER NOT NULL, simulated_irt INTEGER NOT NULL,
                    created INTEGER NOT NULL, expiry INTEGER NOT NULL,
                    seen INTEGER NOT NULL DEFAULT 0, clicked INTEGER NOT NULL DEFAULT 0,
                    UNIQUE(viewer, request)
                );
                CREATE INDEX IF NOT EXISTS studio_ad_receipts_expiry ON studio_ad_receipts(expiry);
                CREATE TABLE IF NOT EXISTS studio_ad_clicks (
                    day TEXT NOT NULL, viewer TEXT NOT NULL, ad TEXT NOT NULL, PRIMARY KEY(day,viewer,ad)
                );
            ''')

    @staticmethod
    def day(now):
        return datetime.fromtimestamp(now, TEHRAN).date().isoformat()

    def viewer(self, owner, day):
        return hmac.new(self.settings.client_secret.encode(), f'ads-preview:{day}:{owner}'.encode(), hashlib.sha256).hexdigest()

    def member(self, subject):
        return self.settings.ads_public or subject in self.settings.ads_members or self.reviewer(subject)

    def reviewer(self, subject):
        return subject in self.settings.ads_reviewers

    @staticmethod
    def owned_campaign(db, owner, id):
        row = db.execute('SELECT * FROM studio_ad_campaigns WHERE id=? AND owner=?', (id, owner)).fetchone()
        if row is None:
            raise HTTPException(404, 'Campaign not found.')
        return row

    @staticmethod
    def owned_ad(db, owner, id):
        row = db.execute('''SELECT a.* FROM studio_ads a JOIN studio_ad_campaigns c ON c.id=a.campaign
            WHERE a.id=? AND c.owner=?''', (id, owner)).fetchone()
        if row is None:
            raise HTTPException(404, 'Ad not found.')
        return row

    @staticmethod
    def ad_record(row):
        result = dict(row)
        result['keywords'] = json.loads(result['keywords'])
        if 'categories' in result:
            result['categories'] = json.loads(result['categories'] or '[]')
        return result

    @staticmethod
    def campaign_record(row):
        record = {k: row[k] for k in ('id', 'name', 'daily_irt', 'total_irt', 'starts', 'ends', 'enabled')}
        if row['owner'] == HOUSE:
            record.update(house=True, click_irt=HOUSE_CPC)
        return record

    def opted_in(self, owner):
        with self.store.connect() as db:
            pref = db.execute('SELECT opted_in FROM studio_ad_audience WHERE owner=?', (owner,)).fetchone()
        return bool(pref and pref[0])

    def overview(self, owner, review_status='pending', review_page=1):
        reviewer = self.reviewer(owner)
        visible = (owner, HOUSE if reviewer and self.settings.ads_public else owner)
        with self.store.connect() as db:
            db.execute('BEGIN')
            campaigns = [self.campaign_record(c) for c in db.execute(
                'SELECT * FROM studio_ad_campaigns WHERE owner IN (?,?) ORDER BY created DESC,id', visible)]
            ads = [self.ad_record(a) for a in db.execute('''SELECT a.*,t.categories,
                COALESCE(SUM(d.impressions),0) impressions, COALESCE(SUM(d.clicks),0) clicks,
                COALESCE(SUM(d.simulated_irt),0) simulated_irt
                FROM studio_ads a JOIN studio_ad_campaigns c ON c.id=a.campaign
                LEFT JOIN studio_ad_house_targets t ON t.ad=a.id
                LEFT JOIN studio_ad_daily d ON d.ad=a.id WHERE c.owner IN (?,?)
                GROUP BY a.id ORDER BY a.rowid''', visible)]
            pref = db.execute('SELECT opted_in FROM studio_ad_audience WHERE owner=?', (owner,)).fetchone()
            today = datetime.now(TEHRAN).date()
            daily = [dict(r) for r in db.execute('''SELECT d.* FROM studio_ad_daily d
                JOIN studio_ad_campaigns c ON c.id=d.campaign WHERE c.owner IN (?,?) AND d.day>=?
                ORDER BY d.day,d.ad''', (*visible, (today-timedelta(days=365)).isoformat()))]
            review = None
            if reviewer:
                source = ''' FROM studio_ads a JOIN studio_ad_campaigns c ON c.id=a.campaign
                    WHERE a.status=? AND c.owner<>?'''
                params = (review_status, owner)
                total = db.execute('SELECT COUNT(*)' + source, params).fetchone()[0]
                pages = max(1, (total + REVIEW_PAGE_SIZE - 1) // REVIEW_PAGE_SIZE)
                page = min(review_page, pages)
                rows = db.execute('SELECT a.*,c.name AS campaign_name' + source +
                                  ' ORDER BY c.created,a.id LIMIT ? OFFSET ?',
                                  (*params, REVIEW_PAGE_SIZE, (page - 1) * REVIEW_PAGE_SIZE))
                review = {'items': [self.ad_record(a) for a in rows], 'status': review_status, 'page': page, 'pages': pages}
        return {'daily': daily, 'today': today.isoformat(), 'cpc': FIXED_CPC if self.settings.ads_public else None,
                'daily_cap': PUBLIC_DAILY if self.settings.ads_public else MAX_BUDGET,
                'campaigns': campaigns, 'ads': ads, 'review': review,
                'opted_in': bool(pref and pref[0]), 'topics': {t: [p for p, topic in CONTEXTS.items() if topic == t]
                                                              for t in ('hosting', 'gpu', 'studio', 'automation', 'hardware')}}

    def campaign(self, owner, body, id=None):
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if self.settings.ads_public and body.daily_irt > PUBLIC_DAILY:
                raise HTTPException(422, 'Daily cap exceeded.')
            fields = (body.name, body.daily_irt, body.total_irt, body.starts, body.ends, body.enabled)
            if id is None:
                if db.execute('SELECT COUNT(*) FROM studio_ad_campaigns WHERE owner=?', (owner,)).fetchone()[0] >= 25:
                    raise HTTPException(409, 'Pilot campaign limit reached.')
                id = secrets.token_hex(16)
                db.execute('INSERT INTO studio_ad_campaigns VALUES (?,?,?,?,?,?,?,?,?)', (id, owner, *fields, int(time.time())))
            else:
                self.owned_campaign(db, owner, id)
                db.execute('DELETE FROM studio_ad_receipts WHERE ad IN (SELECT id FROM studio_ads WHERE campaign=?)', (id,))
                db.execute('UPDATE studio_ad_campaigns SET name=?,daily_irt=?,total_irt=?,starts=?,ends=?,enabled=? WHERE id=?', (*fields, id))
            return self.campaign_record(self.owned_campaign(db, owner, id))

    def creative(self, owner, campaign_id, body, id=None):
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if id is not None:
                current = self.owned_ad(db, owner, id)
                campaign_id = current['campaign']
            self.owned_campaign(db, owner, campaign_id)
            if self.settings.ads_public and (body.max_cpc_irt != FIXED_CPC or body.daily_irt > PUBLIC_DAILY):
                raise HTTPException(422, 'Use the fixed rate and daily cap.')
            fields = (body.sponsor, body.ad_text, body.cta, body.destination, body.topic,
                      json.dumps(body.keywords), body.daily_irt, body.max_cpc_irt)
            if id is None:
                if db.execute('SELECT COUNT(*) FROM studio_ads WHERE campaign=?', (campaign_id,)).fetchone()[0] >= 15:
                    raise HTTPException(409, 'Pilot ad limit reached.')
                id = secrets.token_hex(16)
                db.execute('INSERT INTO studio_ads VALUES (?,?,?,?,?,?,?,?,?,?,1,\'pending\',1,\'\')', (id, campaign_id, *fields))
            else:
                db.execute('''UPDATE studio_ads SET sponsor=?,copy=?,cta=?,destination=?,topic=?,keywords=?,daily_irt=?,max_cpc_irt=?,
                    revision=revision+1,status='pending',note='' WHERE id=?''', (*fields, id))
            return self.ad_record(self.owned_ad(db, owner, id))

    def toggle(self, owner, id, enabled):
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            self.owned_ad(db, owner, id)
            db.execute('DELETE FROM studio_ad_receipts WHERE ad=?', (id,))
            db.execute('UPDATE studio_ads SET enabled=? WHERE id=?', (enabled, id))

    def house_toggle(self, subject, kind, id, enabled):
        if not self.settings.ads_public or not self.reviewer(subject):
            raise HTTPException(403, 'Reviewer access is required.')
        if kind == 'creatives':
            return self.toggle(HOUSE, id, enabled)
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            self.owned_campaign(db, HOUSE, id)
            db.execute('DELETE FROM studio_ad_receipts WHERE ad IN (SELECT id FROM studio_ads WHERE campaign=?)', (id,))
            db.execute('UPDATE studio_ad_campaigns SET enabled=? WHERE id=? AND owner=?', (enabled, id, HOUSE))

    def review(self, reviewer, id, body):
        if not self.reviewer(reviewer):
            raise HTTPException(403, 'Reviewer access is required.')
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            ad = db.execute('''SELECT a.revision,a.status,c.owner FROM studio_ads a
                JOIN studio_ad_campaigns c ON c.id=a.campaign WHERE a.id=?''', (id,)).fetchone()
            if not ad or ad['owner'] == reviewer:
                raise HTTPException(404, 'Ad not found.')
            # Allow a reviewer to revoke an approval, but never approve a stale version.
            states = ('pending',) if body.decision == 'approved' else ('pending', 'approved')
            if ad['revision'] != body.revision or ad['status'] not in states:
                raise HTTPException(409, 'The ad changed. Reload before reviewing again.')
            db.execute('UPDATE studio_ads SET status=?,note=? WHERE id=?', (body.decision, body.note, id))
            db.execute('INSERT INTO studio_ad_reviews(ad,revision,reviewer,decision,note,created) VALUES(?,?,?,?,?,?)',
                       (id, body.revision, reviewer, body.decision, body.note, int(time.time())))

    def opt_in(self, owner, enabled):
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('INSERT INTO studio_ad_audience VALUES (?,?) ON CONFLICT(owner) DO UPDATE SET opted_in=excluded.opted_in',
                       (owner, enabled))
            if not enabled:
                day = self.day(int(time.time()))
                db.execute('UPDATE studio_ad_receipts SET expiry=0 WHERE day=? AND viewer=?', (day, self.viewer(owner, day)))

    def eligible(self, row, owner, now):
        return (row['owner'] != owner and row['enabled'] and row['campaign_on'] and row['status'] == 'approved'
                and (self.settings.ads_public if row['owner'] == HOUSE else self.member(row['owner']))
                and (row['starts'] is None or row['starts'] <= now) and (row['ends'] is None or row['ends'] > now))

    def affordable(self, db, row, day, price):
        if row['owner'] == HOUSE:
            if price != HOUSE_CPC or price > row['max_cpc_irt']:
                return False
        elif self.settings.ads_public:
            spent = db.execute('''SELECT COALESCE(SUM(d.simulated_irt),0) FROM studio_ad_daily d
                JOIN studio_ad_campaigns c ON c.id=d.campaign WHERE c.owner=? AND d.day=?''',
                (row['owner'], day)).fetchone()[0]
            if spent + price > PUBLIC_DAILY or price != FIXED_CPC:
                return False
        spend = db.execute('''SELECT COALESCE(SUM(simulated_irt),0),
            COALESCE(SUM(CASE WHEN day=? THEN simulated_irt END),0),
            COALESCE(SUM(CASE WHEN day=? AND ad=? THEN simulated_irt END),0)
            FROM studio_ad_daily WHERE campaign=?''', (day, day, row['id'], row['campaign'])).fetchone()
        return (spend[2]+price <= row['daily_irt'] and spend[1]+price <= row['campaign_daily']
                and (row['total_irt'] is None or spend[0]+price <= row['total_irt']))

    def offer(self, owner, conversation, request_id, message):
        if not self.member(owner) or len(message) > 90 or not re.fullmatch(r'[\w\u200c \t؟?]+', message):
            return None
        context = normalize(message)
        topic = CONTEXTS.get(context)
        if not topic:
            return None
        return self.select(owner, topic, request_id, conversation, context)

    def select(self, owner, topic, request_id, conversation=None, context=None):
        now = int(time.time())
        day = self.day(now)
        viewer = self.viewer(owner, day)
        request = hmac.new(self.settings.client_secret.encode(), f'ads-request:{viewer}:{request_id}'.encode(), hashlib.sha256).hexdigest()
        with self.store.connect() as db:
            db.execute('PRAGMA busy_timeout=200')
            db.execute('BEGIN IMMEDIATE')
            pref = db.execute('SELECT opted_in FROM studio_ad_audience WHERE owner=?', (owner,)).fetchone()
            if not pref or not pref[0] or (conversation and self.store.projects.conversation_project(db, owner, conversation)):
                return None
            db.execute('DELETE FROM studio_ad_receipts WHERE expiry<=?', (now,))
            db.execute('DELETE FROM studio_ad_clicks WHERE day<?', (day,))
            if db.execute('SELECT 1 FROM studio_ad_receipts WHERE viewer=? AND (created>? OR request=?)',
                          (viewer, now-180, request)).fetchone():
                return None
            # A limit on raw rows would allow inactive, unavailable or same-owner
            # high bidders to hide eligible ads. Iterate the ordered cursor until
            # two different eligible owners are found. Inventory is quota-bounded.
            rows = db.execute(AD_JOIN + ''' WHERE a.topic=? AND a.status='approved' AND c.enabled=1 AND a.enabled=1
                AND c.owner<>? AND (c.starts IS NULL OR c.starts<=?) AND (c.ends IS NULL OR c.ends>?)
                AND NOT EXISTS (SELECT 1 FROM studio_ad_clicks x WHERE x.viewer=? AND x.day=? AND x.ad=a.id)
                ORDER BY (c.owner=?),a.max_cpc_irt DESC,random()''', (topic, owner, now, now, viewer, day, HOUSE))
            candidates = []
            for ad in rows:
                if ((not candidates or ad['owner'] != candidates[0]['owner']) and self.eligible(ad, owner, now)
                        and (not context or any(f' {normalize(k)} ' in f' {context} ' for k in json.loads(ad['keywords'])))
                        and self.affordable(db, ad, day, HOUSE_CPC if ad['owner'] == HOUSE else ad['max_cpc_irt'])):
                    candidates.append(ad)
                    if self.settings.ads_public or len(candidates) == 2:
                        break
            if not candidates:
                return None
            winner = candidates[0]
            if self.settings.ads_public:
                # House inventory fills otherwise empty placements only.
                price = HOUSE_CPC if winner['owner'] == HOUSE else FIXED_CPC
            else:
                price = candidates[1]['max_cpc_irt'] if len(candidates) == 2 else 1000
            receipt = secrets.token_hex(16)
            db.execute('INSERT INTO studio_ad_receipts(id,viewer,request,day,ad,revision,simulated_irt,created,expiry) VALUES(?,?,?,?,?,?,?,?,?)',
                       (receipt, viewer, request, day, winner['id'], winner['revision'], price, now, now+RECEIPT_TTL))
            return {**{key: winner[key] for key in ('sponsor', 'copy', 'cta', 'destination')}, 'receipt': receipt}

    def event(self, owner, body):
        now = int(time.time())
        day = self.day(now)
        viewer = self.viewer(owner, day)
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            pref = db.execute('SELECT opted_in FROM studio_ad_audience WHERE owner=?', (owner,)).fetchone()
            receipt = db.execute('SELECT * FROM studio_ad_receipts WHERE id=? AND day=? AND viewer=? AND expiry>?',
                                 (body.receipt, day, viewer, now)).fetchone()
            if not receipt or not pref or not pref[0]:
                return
            ad = db.execute(AD_JOIN + ' WHERE a.id=?', (receipt['ad'],)).fetchone()
            if not ad or not self.eligible(ad, owner, now) or ad['revision'] != receipt['revision']:
                return
            price, clicks = 0, 0
            impression = int(not receipt['seen'])
            if body.event == 'click' and not receipt['clicked']:
                db.execute('UPDATE studio_ad_receipts SET clicked=1 WHERE id=?', (receipt['id'],))
                if self.affordable(db, ad, day, receipt['simulated_irt']) and db.execute(
                    'INSERT OR IGNORE INTO studio_ad_clicks VALUES(?,?,?)', (day, viewer, ad['id'])
                ).rowcount:
                    clicks, price = 1, receipt['simulated_irt']
            if impression or clicks:
                db.execute('UPDATE studio_ad_receipts SET seen=1 WHERE id=?', (receipt['id'],))
                db.execute('''INSERT INTO studio_ad_daily(day,ad,campaign,impressions,clicks,simulated_irt) VALUES(?,?,?,?,?,?)
                    ON CONFLICT(ad,day) DO UPDATE SET impressions=impressions+excluded.impressions,
                    clicks=clicks+excluded.clicks,simulated_irt=simulated_irt+excluded.simulated_irt''',
                           (day, ad['id'], ad['campaign'], impression, clicks, price))


AD_JOIN = '''SELECT a.*,c.owner,c.enabled AS campaign_on,c.starts,c.ends,c.total_irt,c.daily_irt AS campaign_daily
    FROM studio_ads a JOIN studio_ad_campaigns c ON c.id=a.campaign'''


def install_ads(app, settings, store, authenticated):
    if not (settings.ads_members or settings.ads_public) or not settings.ads_reviewers:
        return None
    ads = Ads(store, settings)

    def owner(request, mutate=False):
        subject = authenticated(request, mutate)['subject']
        if subject == HOUSE or not ads.member(subject):
            raise HTTPException(404, 'Ads pilot is unavailable.')
        return subject

    @app.get('/api/ads')
    def overview(request: Request, review_status: ReviewStatus = 'pending',
                 review_page: Annotated[int, Query(ge=1, le=10000)] = 1):
        return ads.overview(owner(request), review_status, review_page)

    @app.post('/api/ads/campaigns', status_code=201)
    def campaign(request: Request, body: CampaignInput):
        return ads.campaign(owner(request, True), body)

    @app.post('/api/ads/campaigns/{id}')
    def edit_campaign(id: Identifier, request: Request, body: CampaignInput):
        return ads.campaign(owner(request, True), body, id)

    @app.post('/api/ads/campaigns/{id}/creatives', status_code=201)
    def creative(id: Identifier, request: Request, body: AdInput):
        return ads.creative(owner(request, True), id, body)

    @app.post('/api/ads/creatives/{id}')
    def edit_creative(id: Identifier, request: Request, body: AdInput):
        return ads.creative(owner(request, True), None, body, id)

    @app.post('/api/ads/creatives/{id}/enabled', status_code=204)
    def toggle(id: Identifier, request: Request, body: EnabledInput):
        ads.toggle(owner(request, True), id, body.enabled)

    @app.post('/api/ads/house/{kind}/{id}/enabled', status_code=204)
    def house_toggle(kind: Literal['campaigns', 'creatives'], id: Identifier, request: Request, body: EnabledInput):
        ads.house_toggle(owner(request, True), kind, id, body.enabled)

    @app.post('/api/ads/creatives/{id}/review', status_code=204)
    def review(id: Identifier, request: Request, body: ReviewInput):
        ads.review(owner(request, True), id, body)

    @app.post('/api/ads/preference', status_code=204)
    def preference(request: Request, body: EnabledInput):
        ads.opt_in(owner(request, True), body.enabled)

    @app.post('/api/ads/browse')
    def browse(request: Request, body: BrowseInput):
        subject = owner(request, True)
        if not settings.ads_public or re.search(r'\bElectron/', request.headers.get('user-agent', ''), re.I):
            raise HTTPException(404)
        return {'card': ads.select(subject, body.topic, secrets.token_hex(16))}

    @app.post('/api/ads/events', status_code=204)
    def events(request: Request, body: EventInput):
        ads.event(owner(request, True), body)

    return ads
