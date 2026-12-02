// SPDX-License-Identifier: AGPL-3.0-only
// Copyright 2026 ServerNet contributors
import {useEffect, useRef, useState, type FormEvent} from 'react';
import type {Locale} from './copy';
import './ads.css';

export const adsTitle = {fa: 'تبلیغات سرورنت', en: 'ServerNet Ads', tr: 'ServerNet Reklamları'};
const strings = {
  fa: {badge:'آزمایشی', lead:'تبلیغ متنی در گفت‌وگوی رایگان استودیو. همهٔ مبالغ شبیه‌سازی می‌شوند و از کیف پول برداشتی نمی‌شود.',
    opt:'در جست‌وجوهای مرتبط گفت‌وگوی رایگان، تبلیغ آزمایشی ببینم', optDetail:'فقط عبارت فعلی با فهرستی محدود مقایسه می‌شود؛ تاریخچه و متن گفتگو در اختیار تبلیغ‌دهنده قرار نمی‌گیرد.',
    campaigns:'کمپین‌ها', newCampaign:'کمپین جدید', ads:'تبلیغ‌ها', newAd:'تبلیغ جدید', choose:'انتخاب کمپین', name:'نام کمپین',
    daily:'بودجه روزانه (تومان)', total:'سقف کل (اختیاری، تومان)', start:'شروع (ساعت دستگاه)', end:'پایان (ساعت دستگاه)',
    enabled:'فعال', paused:'متوقف', edit:'ویرایش', save:'ذخیره', submit:'ارسال برای بررسی', cancel:'انصراف',
    sponsor:'نام اسپانسر', copy:'متن تبلیغ (تا ۷۰ نویسه)', cta:'متن لینک (تا ۱۵ نویسه)', destination:'لینک HTTPS',
    topic:'موضوع', keywords:'کلیدواژه‌ها (حداکثر ۱۰ مورد؛ با ویرگول جدا کنید)', bid:'سقف پیشنهاد هر کلیک (تومان)',
    examples:'عبارت‌های قابل نمایش در این موضوع', preview:'پیش‌نمایش', disclosure:'تبلیغ • اسپانسر', hide:'پنهان کردن تبلیغ',
    loading:'در حال دریافت اطلاعات…', noCampaign:'برای ساخت تبلیغ، ابتدا یک کمپین بسازید.', noAds:'هنوز تبلیغی ثبت نشده است.',
    error:'عملیات انجام نشد. بودجه، تاریخ‌ها، لینک و تناسب کلیدواژه با موضوع را بررسی و دوباره تلاش کنید.', retry:'بارگذاری دوباره',
    review:'بررسی تبلیغات', note:'دلیل رد یا لغو تأیید', approve:'تأیید', reject:'رد / لغو تأیید', noReview:'تبلیغی برای بررسی وجود ندارد.',
    previous:'صفحهٔ قبل', next:'صفحهٔ بعد', page:'صفحه', desktop:'نمایش کارت تبلیغاتی در نسخهٔ مرورگر استودیو در دسترس است.',
    pending:'در انتظار بررسی', approved:'تأییدشده', rejected:'ردشده', impressions:'نمایش', clicks:'کلیک', spend:'هزینهٔ آزمایشی (تومان)',
    topics:{hosting:'هاست و سرور', gpu:'پردازندهٔ گرافیکی ابری', studio:'ابزار تولید محتوا', automation:'اتوماسیون'}},
  en: {badge:'Pilot', lead:'Text ads in Studio Free Chat. All amounts are simulated; no wallet charges.',
    opt:'Show me pilot ads in relevant Free Chat searches', optDetail:'Only the current phrase is checked against a short list; advertisers never receive messages or history.',
    campaigns:'Campaigns', newCampaign:'New campaign', ads:'Ads', newAd:'New ad', choose:'Choose a campaign', name:'Campaign name',
    daily:'Daily budget (toman)', total:'Total cap (optional, toman)', start:'Starts (device time)', end:'Ends (device time)',
    enabled:'Enabled', paused:'Paused', edit:'Edit', save:'Save', submit:'Submit for review', cancel:'Cancel',
    sponsor:'Sponsor name', copy:'Ad text (up to 70 characters)', cta:'Link text (up to 15 characters)', destination:'HTTPS link',
    topic:'Topic', keywords:'Keywords (up to 10, comma separated)', bid:'Maximum click bid (toman)', examples:'Eligible searches for this topic',
    preview:'Preview', disclosure:'Ad · Sponsored', hide:'Hide ad', loading:'Loading…', noCampaign:'Create a campaign before adding ads.', noAds:'No ads yet.',
    error:'Could not save or load. Check budgets, dates, destination and topic keywords, then retry.', retry:'Reload',
    review:'Ad review', note:'Reason for rejection or revocation', approve:'Approve', reject:'Reject / revoke', noReview:'No ads to review.',
    previous:'Previous page', next:'Next page', page:'Page', desktop:'Sponsored cards are available in the Studio browser app.',
    pending:'Under review', approved:'Approved', rejected:'Rejected', impressions:'Impressions', clicks:'Clicks', spend:'Simulated spend (toman)',
    topics:{hosting:'Hosting and servers', gpu:'Cloud GPU', studio:'Content creation', automation:'Automation'}},
  tr: {badge:'Pilot', lead:'Studio Ücretsiz Sohbette metin reklamları. Tüm tutarlar simülasyondur; cüzdandan ücret alınmaz.',
    opt:'İlgili Ücretsiz Sohbet aramalarında pilot reklamları göster', optDetail:'Sadece güncel ifade kısa bir listeyle karşılaştırılır; mesaj ve geçmiş reklamverenle paylaşılmaz.',
    campaigns:'Kampanyalar', newCampaign:'Yeni kampanya', ads:'Reklamlar', newAd:'Yeni reklam', choose:'Kampanya seçin', name:'Kampanya adı',
    daily:'Günlük bütçe (tümen)', total:'Toplam sınır (isteğe bağlı, tümen)', start:'Başlangıç (cihaz saati)', end:'Bitiş (cihaz saati)',
    enabled:'Etkin', paused:'Duraklatıldı', edit:'Düzenle', save:'Kaydet', submit:'İncelemeye gönder', cancel:'İptal',
    sponsor:'Sponsor adı', copy:'Reklam metni (en fazla 70 karakter)', cta:'Bağlantı metni (en fazla 15 karakter)', destination:'HTTPS bağlantısı',
    topic:'Konu', keywords:'Anahtar kelimeler (en fazla 10, virgülle ayırın)', bid:'Azami tıklama teklifi (tümen)', examples:'Bu konu için uygun aramalar',
    preview:'Önizleme', disclosure:'Reklam · Sponsorlu', hide:'Reklamı gizle', loading:'Yükleniyor…', noCampaign:'Reklam eklemeden önce kampanya oluşturun.', noAds:'Henüz reklam yok.',
    error:'İşlem başarısız. Bütçeyi, tarihleri, bağlantıyı ve anahtar kelimeleri denetleyip yeniden deneyin.', retry:'Yenile',
    review:'Reklam incelemesi', note:'Reddetme veya onayı geri alma nedeni', approve:'Onayla', reject:'Reddet / geri al', noReview:'İncelenecek reklam yok.',
    previous:'Önceki sayfa', next:'Sonraki sayfa', page:'Sayfa', desktop:'Sponsorlu kartlar Studio tarayıcı uygulamasında kullanılabilir.',
    pending:'İncelemede', approved:'Onaylandı', rejected:'Reddedildi', impressions:'Gösterim', clicks:'Tıklama', spend:'Simüle edilen harcama (tümen)',
    topics:{hosting:'Barındırma ve sunucular', gpu:'Bulut GPU', studio:'İçerik üretimi', automation:'Otomasyon'}},
};

type Topic = keyof typeof strings.en.topics;
type Campaign = {id:string; name:string; daily_irt:number; total_irt:number|null; enabled:number; starts:number|null; ends:number|null};
type Ad = {id:string; campaign:string; campaign_name?:string; sponsor:string; copy:string; cta:string; destination:string; topic:Topic;
  keywords:string[]; daily_irt:number; max_cpc_irt:number; revision:number; status:'pending'|'approved'|'rejected'; enabled:number; note:string;
  impressions:number; clicks:number; simulated_irt:number};
type ReviewStatus = 'pending'|'approved';
type ReviewPage = {items:Ad[]; status:ReviewStatus; page:number; pages:number};
type Overview = {campaigns:Campaign[]; ads:Ad[]; review:ReviewPage|null; opted_in:boolean; topics:Record<Topic,string[]>};
export type Sponsor = Pick<Ad,'sponsor'|'copy'|'cta'|'destination'> & {receipt:string};

export function SponsorCard({ad, locale, csrf}: {ad:Sponsor; locale:Locale; csrf:string}) {
  const t = strings[locale], node = useRef<HTMLElement>(null);
  const [hidden,setHidden] = useState(false);
  function record(event:'impression'|'click') {
    void fetch('/api/ads/events', {method:'POST', keepalive:true, headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},
      body:JSON.stringify({receipt:ad.receipt,event})}).catch(()=>{});
  }
  useEffect(()=>{
    if (!node.current || !('IntersectionObserver' in window) || hidden) return;
    let intersects=false, counted=false;
    function checkVisibility() {
      if (!counted && intersects && document.visibilityState==='visible') {
        counted=true;
        record('impression');
      }
    }
    const observer = new IntersectionObserver(entries=>{
      const current=entries.at(-1);
      if(current) intersects=current.isIntersecting && current.intersectionRatio>=0.5;
      checkVisibility();
    }, {threshold:0.5});
    observer.observe(node.current);
    document.addEventListener('visibilitychange',checkVisibility);
    return ()=>{observer.disconnect();document.removeEventListener('visibilitychange',checkVisibility);};
  },[ad.receipt, csrf, hidden]);
  if (hidden) return null;
  return <aside ref={node} className="sn-sponsor" aria-label={t.disclosure}>
    <div className="sn-ads-row"><span className="sn-ads-badge">{t.disclosure} · {t.badge}</span>
      <button type="button" onClick={()=>setHidden(true)}>{t.hide}</button></div>
    <strong dir="auto">{ad.sponsor}</strong><p dir="auto">{ad.copy}</p>
    <a href={ad.destination} target="_blank" rel="sponsored noopener noreferrer" dir="auto"
      onClick={event=>{if(event.nativeEvent.isTrusted) record('click');}}
      onAuxClick={event=>{if(event.button===1 && event.nativeEvent.isTrusted) record('click');}}>{ad.cta} ↗</a>
  </aside>;
}

const dateInput = (timestamp:number|null|undefined) => {
  if (!timestamp) return '';
  const date = new Date(timestamp*1000);
  return new Date(date.getTime()-date.getTimezoneOffset()*60_000).toISOString().slice(0,16);
};
const inputDate = (data:FormData, field:string) => data.get(field) ? Math.floor(new Date(String(data.get(field))).getTime()/1000) : null;

export function AdsPanel({locale,csrf,desktop,onPreference}: {locale:Locale; csrf:string; desktop:boolean; onPreference:(enabled:boolean)=>void}) {
  const t = strings[locale];
  const [data,setData] = useState<Overview|null>(null), [error,setError] = useState(false), [busy,setBusy] = useState(false);
  const [campaign,setCampaign] = useState<Campaign|null|undefined>(undefined);
  const [creative,setCreative] = useState<{campaign:string; ad?:Ad}|null>(null);
  const [topic,setTopic] = useState<Topic>('hosting');
  const [notice,setNotice] = useState('');
  const [preview,setPreview] = useState({sponsor:'',copy:'',cta:''});
  async function refresh(signal?:AbortSignal, status:ReviewStatus=data?.review?.status??'pending', page=data?.review?.page??1) {
    const response=await fetch(`/api/ads?review_status=${status}&review_page=${page}`,{signal});
    if (!response.ok) throw new Error();
    const next:Overview=await response.json();
    if (!signal?.aborted) {setData(next);onPreference(next.opted_in);}
  }
  useEffect(()=>{
    const controller=new AbortController();
    void refresh(controller.signal).catch(()=>{if(!controller.signal.aborted) setError(true);});
    return ()=>controller.abort();
  },[]);
  async function write(path:string, body:unknown, close?:()=>void) {
    if (busy) return;
    setBusy(true);setError(false);setNotice('');
    try {
      const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)});
      if (!response.ok) throw new Error();
      close?.();setNotice('✓');await refresh();
    } catch {setError(true);} finally {setBusy(false);}
  }
  async function reviewPage(status:ReviewStatus, page:number) {
    if(busy) return;
    setBusy(true);setError(false);
    try {await refresh(undefined,status,page);} catch {setError(true);} finally {setBusy(false);}
  }
  function saveCampaign(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const f=new FormData(event.currentTarget);
    void write(`/api/ads/campaigns${campaign ? '/'+campaign.id : ''}`, {
      name:f.get('name'),daily_irt:Number(f.get('daily')),total_irt:f.get('total') ? Number(f.get('total')) : null,
      starts:inputDate(f,'starts'),ends:inputDate(f,'ends'),enabled:f.has('enabled'),
    },()=>setCampaign(undefined));
  }
  function openCreative(campaign:string, ad?:Ad) {
    setTopic(ad?.topic ?? 'hosting');setPreview({sponsor:ad?.sponsor??'',copy:ad?.copy??'',cta:ad?.cta??''});setCreative({campaign,ad});
  }
  function saveCreative(event:FormEvent<HTMLFormElement>) {
    event.preventDefault(); if(!creative) return;
    const f=new FormData(event.currentTarget);
    void write(creative.ad ? '/api/ads/creatives/'+creative.ad.id : `/api/ads/campaigns/${creative.campaign}/creatives`, {
      ...preview, destination:f.get('destination'), topic, keywords:String(f.get('keywords')).split(/[,،]/).map(k=>k.trim()).filter(Boolean),
      daily_irt:Number(f.get('daily')),max_cpc_irt:Number(f.get('bid')),
    },()=>setCreative(null));
  }
  const number=(value:number)=>new Intl.NumberFormat({fa:'fa-IR',en:'en',tr:'tr-TR'}[locale]).format(value);
  const date=(value:number)=>new Intl.DateTimeFormat({fa:'fa-IR',en:'en',tr:'tr-TR'}[locale],{dateStyle:'medium',timeStyle:'short'}).format(value*1000);
  const topicOptions=Object.keys(t.topics) as Topic[];
  return <section className="sn-ads" aria-label={adsTitle[locale]}>
    <div className="sn-ads-row"><h1>{adsTitle[locale]}</h1><span className="sn-ads-badge">{t.badge}</span></div>
    <p>{t.lead}</p>
    {error && <div className="notice" role="alert">{t.error} <button type="button" onClick={()=>{setError(false);void refresh().catch(()=>setError(true));}}>{t.retry}</button></div>}
    {notice && <span role="status">{notice} {t.save}</span>}
    {!data ? !error && <p role="status">{t.loading}</p> : <>
      <div className="sn-ads-block">{desktop ? <p>{t.desktop}</p> : <>
        <label className="sn-ads-check"><input type="checkbox" checked={data.opted_in} disabled={busy}
          onChange={e=>{const enabled=e.target.checked;void write('/api/ads/preference',{enabled},()=>onPreference(enabled));}}/>{t.opt}</label>
        <p>{t.optDetail}</p></>}</div>
      <div className="sn-ads-row"><h2>{t.campaigns}</h2><button type="button" disabled={busy} onClick={()=>setCampaign(null)}>{t.newCampaign}</button></div>
      {campaign!==undefined && <form key={campaign?.id ?? 'new-campaign'} onSubmit={saveCampaign} className="sn-ads-block sn-ads-form">
        <label>{t.name}<input name="name" minLength={2} maxLength={70} required defaultValue={campaign?.name}/></label>
        <label>{t.daily}<input name="daily" type="number" min={1000} max={1e9} required defaultValue={campaign?.daily_irt ?? 300000}/></label>
        <label>{t.total}<input name="total" type="number" min={1000} max={1e9} defaultValue={campaign?.total_irt ?? undefined}/></label>
        <label>{t.start}<input name="starts" type="datetime-local" defaultValue={dateInput(campaign?.starts)}/></label>
        <label>{t.end}<input name="ends" type="datetime-local" defaultValue={dateInput(campaign?.ends)}/></label>
        <label className="sn-ads-check"><input name="enabled" type="checkbox" defaultChecked={Boolean(campaign?.enabled)}/>{t.enabled}</label>
        <div className="sn-ads-actions"><button disabled={busy}>{t.save}</button><button type="button" onClick={()=>setCampaign(undefined)}>{t.cancel}</button></div>
      </form>}
      {!data.campaigns.length && <p>{t.noCampaign}</p>}
      {data.campaigns.map(c=><section className="sn-ads-block" key={c.id} aria-label={c.name}>
        <div className="sn-ads-row"><h3 dir="auto">{c.name}</h3><span className="sn-ads-badge">{c.enabled?t.enabled:t.paused}</span></div>
        <p>{t.daily}: {number(c.daily_irt)}{c.total_irt!==null ? ` · ${t.total}: ${number(c.total_irt)}` : ''}</p>
        {(c.starts!==null||c.ends!==null)&&<p>{c.starts!==null?`${t.start}: ${date(c.starts)}`:''} {c.ends!==null?`${t.end}: ${date(c.ends)}`:''}</p>}
        <div className="sn-ads-actions"><button type="button" disabled={busy} onClick={()=>setCampaign(c)}>{t.edit}</button>
          <button type="button" disabled={busy} onClick={()=>openCreative(c.id)}>{t.newAd}</button></div>
        {creative?.campaign===c.id && <form key={creative.ad?.id ?? 'new-ad'} className="sn-ads-form sn-ads-inner" onSubmit={saveCreative}>
          <label>{t.sponsor}<input required minLength={2} maxLength={40} value={preview.sponsor} onChange={e=>setPreview({...preview,sponsor:e.target.value})}/></label>
          <label>{t.copy}<input required minLength={5} maxLength={70} value={preview.copy} onChange={e=>setPreview({...preview,copy:e.target.value})}/></label>
          <label>{t.cta}<input required minLength={2} maxLength={15} value={preview.cta} onChange={e=>setPreview({...preview,cta:e.target.value})}/></label>
          <label>{t.destination}<input name="destination" type="url" dir="ltr" required maxLength={1024} defaultValue={creative.ad?.destination}/></label>
          <label>{t.topic}<select value={topic} onChange={e=>setTopic(e.target.value as Topic)}>{topicOptions.map(key=><option key={key} value={key}>{t.topics[key]}</option>)}</select></label>
          <label>{t.keywords}<input name="keywords" required maxLength={465} defaultValue={creative.ad?.keywords.join(', ')}/></label>
          <details><summary>{t.examples}</summary><ul>{data.topics[topic].map(phrase=><li dir="auto" key={phrase}>{phrase}</li>)}</ul></details>
          <label>{t.daily}<input name="daily" type="number" min={1000} max={1e9} required defaultValue={creative.ad?.daily_irt ?? c.daily_irt}/></label>
          <label>{t.bid}<input name="bid" type="number" min={1000} max={1e9} required defaultValue={creative.ad?.max_cpc_irt ?? 2000}/></label>
          <div className="sn-sponsor"><small>{t.preview} · {t.disclosure}</small><strong dir="auto">{preview.sponsor}</strong><p dir="auto">{preview.copy}</p><span dir="auto">{preview.cta}</span></div>
          <div className="sn-ads-actions"><button disabled={busy}>{t.submit}</button><button type="button" onClick={()=>setCreative(null)}>{t.cancel}</button></div>
        </form>}
        <h4>{t.ads}</h4>
        {!data.ads.some(a=>a.campaign===c.id)&&<p>{t.noAds}</p>}
        {data.ads.filter(a=>a.campaign===c.id).map(a=><div key={a.id} className="sn-ads-inner">
          <div className="sn-ads-row"><strong dir="auto">{a.copy}</strong><span className="sn-ads-badge">{t[a.status]}</span></div>
          {a.note&&<p dir="auto">{a.note}</p>}
          <p>{t.daily}: {number(a.daily_irt)} · {t.bid}: {number(a.max_cpc_irt)}</p>
          <p>{t.impressions}: {number(a.impressions)} · {t.clicks}: {number(a.clicks)} · CTR: {a.impressions ? (100*a.clicks/a.impressions).toFixed(2) : '0'}٪ · {t.spend}: {number(a.simulated_irt)}</p>
          <div className="sn-ads-actions"><button type="button" disabled={busy} onClick={()=>openCreative(c.id,a)}>{t.edit}</button>
            <label className="sn-ads-check"><input type="checkbox" checked={Boolean(a.enabled)} disabled={busy}
              onChange={e=>void write(`/api/ads/creatives/${a.id}/enabled`,{enabled:e.target.checked})}/>{t.enabled}</label></div>
        </div>)}
      </section>)}
      {data.review&&<section className="sn-ads-block"><h2>{t.review}</h2>
        <div className="sn-ads-actions">
          {(['pending','approved'] as const).map(status=><button type="button" key={status} aria-pressed={data.review?.status===status}
            disabled={busy} onClick={()=>void reviewPage(status,1)}>{t[status]}</button>)}
        </div>
        {!data.review.items.length&&<p>{t.noReview}</p>}
        {data.review.items.map(a=><form key={`${a.id}:${a.revision}:${a.status}`} className="sn-ads-inner" onSubmit={e=>{
          e.preventDefault();const form=new FormData(e.currentTarget,(e.nativeEvent as SubmitEvent).submitter);
          const decision=form.get('decision'); if(decision==='rejected'&&!String(form.get('note')).trim()){setError(true);return;}
          void write(`/api/ads/creatives/${a.id}/review`,{decision,revision:a.revision,note:form.get('note')});
        }}>
          <div className="sn-ads-row"><strong dir="auto">{a.sponsor} · {a.copy}</strong><span className="sn-ads-badge">{t[a.status]}</span></div>
          <p dir="auto">{a.campaign_name} · {a.cta} · {t.topics[a.topic]} · {a.keywords.join('، ')}</p>
          <p className="sn-ads-destination" dir="ltr">{a.destination}</p>
          <label>{t.note}<input name="note" maxLength={200}/></label>
          <div className="sn-ads-actions">{a.status==='pending'&&<button name="decision" value="approved" disabled={busy}>{t.approve}</button>}
            <button name="decision" value="rejected" disabled={busy}>{t.reject}</button></div>
        </form>)}
        {data.review.pages>1&&<div className="sn-ads-actions" aria-label={t.page}>
          <button type="button" disabled={busy||data.review.page===1} onClick={()=>{const r=data.review;if(r)void reviewPage(r.status,r.page-1);}}>{t.previous}</button>
          <span>{t.page} {number(data.review.page)} / {number(data.review.pages)}</span>
          <button type="button" disabled={busy||data.review.page===data.review.pages} onClick={()=>{const r=data.review;if(r)void reviewPage(r.status,r.page+1);}}>{t.next}</button>
        </div>}
      </section>}
    </>}
  </section>;
}
