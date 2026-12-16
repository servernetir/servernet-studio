// SPDX-License-Identifier: AGPL-3.0-only
// Copyright 2026 ServerNet contributors
import {useEffect, useRef, useState, type FormEvent} from 'react';
import type {Locale} from './copy';
import {Activity, ArrowUpRight, BadgeCheck, CalendarDays, Check, CircleDollarSign, Download, Eye, Layers3, Megaphone, MousePointerClick, Pause, Pencil, Percent, Play, Plus, RefreshCw, Search, Settings2, ShieldCheck, Wallet, X} from 'lucide-react';
import {dash} from './ads-copy';
import {PersianPicker,shamsi} from './jalali-picker';
import './ads.css';

export const adsTitle = {fa: 'تبلیغات سرورنت', en: 'ServerNet Ads', tr: 'ServerNet Reklamları'};
const strings = {
  fa: {badge:'آزمایشی', lead:'هزینهٔ کلیک‌ها آزمایشی است و از کیف پول شما کسر نمی‌شود.',
    opt:'پیشنهادهای مرتبط در استودیو و چت رایگان را ببینم', optDetail:'موضوع انتخابی یا عبارت فعلی در گفت‌وگوی رایگان بررسی می‌شود. هیچ متن یا سابقه‌ای به تبلیغ‌دهنده نمی‌رسد.',
    campaigns:'کمپین‌ها', newCampaign:'کمپین جدید', ads:'تبلیغ‌ها', newAd:'تبلیغ جدید', choose:'انتخاب کمپین', name:'نام کمپین',
    daily:'بودجه روزانه (تومان)', total:'سقف کل (اختیاری، تومان)', start:'شروع به وقت تهران', end:'پایان به وقت تهران',
    enabled:'فعال', paused:'متوقف', edit:'ویرایش', save:'ذخیره', submit:'ارسال برای بررسی', cancel:'انصراف',
    sponsor:'نام اسپانسر', copy:'متن تبلیغ (تا ۷۰ نویسه)', cta:'متن لینک (تا ۱۵ نویسه)', destination:'لینک HTTPS',
    topic:'موضوع', keywords:'کلیدواژه‌ها (حداکثر ۱۰ مورد؛ با ویرگول جدا کنید)', bid:'سقف پیشنهاد هر کلیک (تومان)',
    examples:'عبارت‌های قابل نمایش در این موضوع', preview:'پیش‌نمایش', disclosure:'تبلیغ • اسپانسر', hide:'پنهان کردن تبلیغ',
    loading:'در حال دریافت اطلاعات…', noCampaign:'برای ساخت تبلیغ، ابتدا یک کمپین بسازید.', noAds:'هنوز تبلیغی ثبت نشده است.',
    error:'عملیات انجام نشد. بودجه، تاریخ‌ها، لینک و تناسب کلیدواژه با موضوع را بررسی و دوباره تلاش کنید.', retry:'بارگذاری دوباره',
    review:'بررسی تبلیغات', note:'دلیل رد یا لغو تأیید', approve:'تأیید', reject:'رد / لغو تأیید', noReview:'تبلیغی برای بررسی وجود ندارد.',
    previous:'صفحهٔ قبل', next:'صفحهٔ بعد', page:'صفحه', desktop:'نمایش کارت تبلیغاتی در نسخهٔ مرورگر استودیو در دسترس است.',
    pending:'در انتظار بررسی', approved:'تأییدشده', rejected:'ردشده', impressions:'نمایش', clicks:'کلیک', spend:'هزینهٔ آزمایشی (تومان)',
    personal:'کمپین‌های شخصی',house:'کمپین رسمی سرورنت',bidLabel:'سقف پیشنهاد کلیک',terms:'کلیدواژه',categories:'دستهٔ مبدأ',scope:'نمایش فقط در موضوع مرتبط یا عبارت‌های تجاری مجاز است. دسته‌های مبدأ صرفاً برای مرجع نگهداری شده‌اند.',demo:'در پیش‌نمایش، نمایش و کلیک ثبت نمی‌شود.',
    topics:{hardware:'سخت‌افزار و قطعات سرور', hosting:'هاست و سرور', gpu:'پردازندهٔ گرافیکی ابری', studio:'ابزار تولید محتوا', automation:'اتوماسیون'}},
  en: {badge:'Pilot', lead:'All amounts are simulated; no wallet charges.',
    opt:'Show me sponsored offers in Studio and Free Chat', optDetail:'Only the current phrase is checked against a short list; advertisers never receive messages or history.',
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
    personal:'Personal campaigns',house:'ServerNet house campaign',bidLabel:'Max CPC',terms:'keywords',categories:'source categories',scope:'Only matching topics or approved commercial phrases are used. Original categories are kept for reference.',demo:'Previews do not count as impressions or clicks.',
    topics:{hardware:'Server hardware', hosting:'Hosting and servers', gpu:'Cloud GPU', studio:'Content creation', automation:'Automation'}},
  tr: {badge:'Pilot', lead:'Tüm tutarlar simülasyondur; cüzdandan ücret alınmaz.',
    opt:'Studio ve Ücretsiz Sohbette sponsorlu öneriler göster', optDetail:'Sadece güncel ifade kısa bir listeyle karşılaştırılır; mesaj ve geçmiş reklamverenle paylaşılmaz.',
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
    personal:'Kişisel kampanyalar',house:'ServerNet kampanyası',bidLabel:'Maksimum TBM',terms:'anahtar kelime',categories:'kaynak kategori',scope:'Yalnızca eşleşen konular veya onaylı ticari ifadeler kullanılır. Kaynak kategoriler referans içindir.',demo:'Önizlemede gösterimler ve tıklamalar sayılmaz.',
    topics:{hardware:'Sunucu donanımı', hosting:'Barındırma ve sunucular', gpu:'Bulut GPU', studio:'İçerik üretimi', automation:'Otomasyon'}},
};

type Topic = keyof typeof strings.en.topics;
type Campaign = {house?:boolean; click_irt?:number; id:string; name:string; daily_irt:number; total_irt:number|null; enabled:number; starts:number|null; ends:number|null};
type Ad = {categories?:string[]; id:string; campaign:string; campaign_name?:string; sponsor:string; copy:string; cta:string; destination:string; topic:Topic;
  keywords:string[]; daily_irt:number; max_cpc_irt:number; revision:number; status:'pending'|'approved'|'rejected'; enabled:number; note:string;
  impressions:number; clicks:number; simulated_irt:number};
type ReviewStatus = 'pending'|'approved';
type ReviewPage = {items:Ad[]; status:ReviewStatus; page:number; pages:number};
type Daily = {day:string;ad:string;campaign:string;impressions:number;clicks:number;simulated_irt:number};
type Overview = {daily:Daily[];today:string;cpc:number;daily_cap:number;campaigns:Campaign[]; ads:Ad[]; review:ReviewPage|null; opted_in:boolean; topics:Record<Topic,string[]>};
export type Sponsor = Pick<Ad,'sponsor'|'copy'|'cta'|'destination'> & {receipt:string};

export function SponsorCard({ad, locale, csrf}: {ad:Sponsor; locale:Locale; csrf:string}) {
  const t = strings[locale], node = useRef<HTMLElement>(null);
  const [hidden,setHidden] = useState(false);
  function record(event:'impression'|'click') {
    if(!ad.receipt)return;
    void fetch('/api/ads/events', {method:'POST', keepalive:true, headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},
      body:JSON.stringify({receipt:ad.receipt,event})}).catch(()=>{});
  }
  useEffect(()=>{
    if (!ad.receipt || !node.current || !('IntersectionObserver' in window) || hidden) return;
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
      {ad.receipt?<button type="button" onClick={()=>setHidden(true)}>{t.hide}</button>:<small>{t.preview}</small>}</div>
    <strong dir="auto">{ad.sponsor}</strong><p dir="auto">{ad.copy}</p>
    <a href={ad.destination} target="_blank" rel="sponsored noopener noreferrer" dir="auto"
      onClick={event=>{if(event.nativeEvent.isTrusted) record('click');}}
      onAuxClick={event=>{if(event.button===1 && event.nativeEvent.isTrusted) record('click');}}>{ad.cta} ↗ <bdi>{new URL(ad.destination).hostname}</bdi></a>
  </aside>;
}

const dateInput = (timestamp:number|null|undefined) => {
  if (!timestamp) return '';
  const date = new Date(timestamp*1000);
  return new Date(date.getTime()-date.getTimezoneOffset()*60_000).toISOString().slice(0,16);
};
const inputDate = (data:FormData, field:string) => data.get(field) ? Math.floor(new Date(String(data.get(field))).getTime()/1000) : null;


type ConsentProps={locale:Locale;csrf:string;desktop:boolean;onPreference:(enabled:boolean)=>void};
async function post(path:string,body:unknown,csrf:string) {
  const r=await fetch('/api/ads/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)});
  if(!r.ok) throw new Error(String(r.status));
  return r;
}

export function Offers({locale,csrf,onPreference,enabled}:Omit<ConsentProps,'desktop'>&{enabled:boolean}){
  const t=strings[locale],d=dash[locale];
  const [want,agree]=useState(false);
  const [offer,show]=useState<Sponsor|null|undefined>(),[busy,wait]=useState(false),[error,fail]=useState(false);
  async function pick(topic?:Topic){
    if(busy||(!enabled&&!want))return;
    wait(true);fail(false);show(undefined);
    try{
      if(!enabled||!topic){await post('preference',{enabled:!!topic},csrf);onPreference(!!topic);agree(false);}
      if(topic) show((await (await post('browse',{topic},csrf)).json()).card);
    }catch{fail(true);}finally{wait(false);}
  }
  return <details className="sa-offers"><summary>{d.discover}</summary>
    <p>{t.optDetail}</p>{!enabled&&<label className="sa-opt"><input type="checkbox" checked={want} disabled={busy} onChange={e=>agree(e.target.checked)}/>{t.opt}</label>}
    <div className="sa-tools">{(Object.keys(t.topics) as Topic[]).map(k=><button type="button" disabled={busy||(!enabled&&!want)} key={k} onClick={()=>void pick(k)}>{t.topics[k]}</button>)}
      {enabled&&<button type="button" disabled={busy} onClick={()=>void pick()}>{d.off}</button>}</div>
    {busy&&<p role="status">{t.loading}</p>}{error&&<p role="alert">{t.retry}</p>}
    {enabled&&offer&&<SponsorCard key={offer.receipt} ad={offer} locale={locale} csrf={csrf}/>}
    {offer===null&&<p role="status">{d.none}</p>}</details>;
}

const shift=(day:string,n:number)=>new Date(Date.parse(day+'T00:00:00Z')+n*86400000).toISOString().slice(0,10);
type Result={impressions:number;clicks:number;cost:number;ctr:number};
type Metric=keyof Result;
const metrics:Metric[]=['impressions','clicks','ctr','cost'];
const icons={impressions:Eye,clicks:MousePointerClick,ctr:Percent,cost:CircleDollarSign};
export function sum(rows:Daily[]):Result {
  let impressions=0,clicks=0,cost=0;
  for(const row of rows){impressions+=row.impressions; clicks+=row.clicks; cost+=row.simulated_irt;}
  return {impressions,clicks,cost,ctr:impressions?100*clicks/impressions:0};
}
export function csvCell(value:string|number){
  const raw=String(value);
  return '"'+(/^[\s\u200b-\u200f]*[=+@-]/.test(raw)?"'":"")+raw.replaceAll('"','""')+'"';
}
function Chart({series,label,format,date,empty}:{series:{day:string;v:number}[];label:string;format:(v:number)=>string;date:(day:string)=>string;empty:string}){
  const [cursor,setCursor]=useState<number|null>(null);
  const max=Math.max(1,...series.map(p=>p.v)),x=(i:number)=>series.length===1?400:10+i*780/(series.length-1),y=(v:number)=>114-v*100/max;
  const path=series.map(({v},i)=>(i?'L':'M')+x(i)+' '+y(v)).join(' ');
  const index=Math.min(cursor??series.length-1,series.length-1), point=series[index];
  if(!point)return null;
  return <div className="sa-chart" dir="ltr">
    <div className="sa-row"><span>{date(point.day)}</span><strong dir="auto">{label} · {format(point.v)}</strong></div>
    <div className="sa-plot">
      <svg viewBox="0 0 800 125" preserveAspectRatio="none" role="img" aria-label={label} onPointerMove={e=>{
        const box=e.currentTarget.getBoundingClientRect();
        setCursor(Math.max(0,Math.round((e.clientX-box.left)/box.width*(series.length-1))));
      }} onPointerLeave={()=>setCursor(null)}>
        <defs><linearGradient id="saGrad" x2="0" y2="100%"><stop stopColor="currentColor" stopOpacity=".33"/><stop offset="1" stopColor="currentColor" stopOpacity=".02"/></linearGradient></defs>
        {[14,39,64,89,114].map(n=><path key={n} d={'M10 '+n+'h780'} stroke="currentColor" strokeOpacity=".16" strokeDasharray="4 5"/>)}
        <path d={path+'L'+x(series.length-1)+' 115 L'+x(0)+' 115 Z'} fill="url(#saGrad)"/>
        <path d={path} fill="none" stroke="currentColor" strokeWidth="2.6" vectorEffect="non-scaling-stroke" strokeLinejoin="round"/>
        <path d={'M'+x(index)+' 12 V114'} stroke="currentColor" strokeOpacity=".5"/>
        <circle cx={x(index)} cy={y(point.v)} r="5" fill="currentColor" stroke="var(--surface)" strokeWidth="2"/>
      </svg>{!series.some(p=>p.v>0)&&<span dir="auto">{empty}</span>}
    </div>
    <div className="sa-row">{[...new Set([0,Math.floor(series.length/2),series.length-1])].map(i=><span key={i}>{date(series[i].day)}</span>)}</div>
  </div>;
}

export function AdsPanel({locale,csrf,desktop,onPreference,balance}:{balance?:number}&ConsentProps){
  const t=strings[locale],d=dash[locale];
  const [data,setData]=useState<Overview|null>(null),[busy,wait]=useState(false),[error,fail]=useState(''),[notice,announce]=useState('');
  const [tab,go]=useState<'campaigns'|'ads'|'setup'|'review'>(()=>typeof location!=='undefined'&&location.hash==='#ads/preview'?'ads':'campaigns'),[search,find]=useState(''),[filter,choose]=useState(''),[status,restrict]=useState('');
  const [span,range]=useState(30),[from,setFrom]=useState(''),[to,setTo]=useState(''),[metric,measure]=useState<Metric>('impressions');
  const [campaign,edit]=useState<Campaign|null|undefined>(),[creative,compose]=useState<{campaign:string;ad?:Ad}|null>(null);
  const [topic,pick]=useState<Topic>('hosting'),[phrases,mark]=useState<string[]>([]),[daily,budget]=useState(200000);
  const [preview,change]=useState({sponsor:'',copy:'',cta:'',destination:''});
  const modal=useRef<HTMLDialogElement>(null),writing=useRef(false);
  const nf=new Intl.NumberFormat(locale,{maximumFractionDigits:2}),number=(n:number)=>nf.format(n);
  const format=(k:Metric,n:number)=>number(n)+(k==='ctr'?'%':'');
  const df=new Intl.DateTimeFormat(locale==='fa'?'fa-IR-u-ca-persian':locale,{month:'short',day:'numeric',timeZone:'UTC'});
  const date=(day:string)=>df.format(new Date(day+'T00:00:00Z'));
  const time=(ts:number)=>locale==='fa'
    ?new Intl.DateTimeFormat('fa-IR-u-ca-persian',{dateStyle:'long',timeStyle:'short',timeZone:'Asia/Tehran'}).format(ts*1000)
    :new Intl.DateTimeFormat(locale,{dateStyle:'short',timeStyle:'short'}).format(ts*1000);
  const url=(s:string)=>'https://console.servernet.cloud/'+(locale==='fa'?'':locale+'/')+'account/'+s;
  const open=campaign!==undefined||!!creative;
  function close(){edit(undefined);compose(null);fail('');}
  function newCampaign(c?:Campaign){fail('');announce('');edit(c??null);budget(c?.daily_irt??data?.daily_cap??200000);}
  function newAd(id:string,a?:Ad){
    fail('');announce('');edit(undefined);compose({campaign:id,ad:a});
    pick(a?.topic??'hosting');mark(a?.keywords??[]);change({sponsor:a?.sponsor??'',copy:a?.copy??'',cta:a?.cta??'',destination:a?.destination??''});
    budget(a?.daily_irt??data?.campaigns.find(c=>c.id===id)?.daily_irt??daily);
  }
  useEffect(()=>{if(open)modal.current?.showModal();else modal.current?.close();},[open]);
  async function refresh(signal?:AbortSignal,review=data?.review?.status??'pending',page=data?.review?.page??1){
    const r=await fetch('/api/ads?review_status='+review+'&review_page='+page,{signal});
    if(!r.ok)throw new Error();
    const next:Overview=await r.json();
    if(!signal?.aborted){setData(next);onPreference(next.opted_in);}
  }
  useEffect(()=>{
    const controller=new AbortController();
    void refresh(controller.signal).catch(()=>{if(!controller.signal.aborted)fail(t.error);});
    return ()=>controller.abort();
  },[]);
  useEffect(()=>{if(notice){const id=setTimeout(()=>announce(''),3500);return ()=>clearTimeout(id);}},[notice]);
  async function reload(review?:ReviewStatus,page?:number){
    if(busy)return;
    wait(true);fail('');
    try{await refresh(undefined,review,page);}catch{fail(t.error);}finally{wait(false);}
  }
  async function write(path:string,body:unknown,done?:(id:string)=>void){
    if(writing.current||busy)return;
    writing.current=true;wait(true);fail('');announce('');
    try{
      const r=await post(path,body,csrf);
      const id=r.status===204?'':(await r.json()).id;
      done?.(id);announce(d.saved);
      try{await refresh();}catch{fail(d.retrySave);}
    }catch{fail(t.error);}finally{writing.current=false;wait(false);}
  }
  if(!data)return <section className="sn-ads">{error?<div role="alert">{error} <button onClick={()=>void reload()}>{t.retry}</button></div>:<p role="status">{t.loading}</p>}</section>;
  const {campaigns,ads,daily:rows,today,cpc,daily_cap,review}=data;
  const personal=campaigns.filter(c=>!c.house);
  const hasHouse=personal.length!==campaigns.length;
  const start=span?shift(today,1-span):from, end=span?today:to;
  const valid=!!(start&&end&&start<=end&&start>=shift(today,-365)&&end<=today);
  const selected=valid?rows.filter(r=>r.day>=start&&r.day<=end&&(!filter||r.campaign===filter)):[];
  const byDay=new Map<string,Daily[]>();
  for(const r of selected){if(!byDay.has(r.day))byDay.set(r.day,[]);byDay.get(r.day)!.push(r);}
  const series=[];if(valid)for(let day=start;day<=end;day=shift(day,1))series.push({day,...sum(byDay.get(day)??[])});
  const stats=sum(selected),spent=sum(rows.filter(r=>r.day===today&&personal.some(c=>c.id===r.campaign))).cost;
  const labels={impressions:t.impressions,clicks:t.clicks,ctr:d.ctr,cost:t.spend};
  const costs=new Map<string,number>();
  for(const entry of rows)if(entry.day===today)for(const id of [entry.campaign,entry.ad])costs.set(id,(costs.get(id)??0)+entry.simulated_irt);
  const todayCost=(id:string)=>costs.get(id)??0;
  const now=Date.now()/1000;
  function state(c:Campaign,a?:Ad){
    const price=c.click_irt??cpc;
    if(a&&a.status!=='approved')return t[a.status];
    if(!c.enabled||a&&!a.enabled)return t.paused;
    if(c.ends&&c.ends<=now)return d.ended;
    if(c.starts&&c.starts>now)return d.scheduled;
    if(!a&&!ads.some(item=>item.campaign===c.id&&item.status==='approved'&&item.enabled))return d.unlock;
    if(!a&&!ads.some(item=>item.campaign===c.id&&item.status==='approved'&&item.enabled&&todayCost(item.id)+price<=item.daily_irt))return d.limit;
    if((!c.house&&spent+price>daily_cap)||todayCost(c.id)+price>c.daily_irt||a&&todayCost(a.id)+price>a.daily_irt||
      c.total_irt&&ads.filter(v=>v.campaign===c.id).reduce((sum,v)=>sum+v.simulated_irt,0)+price>c.total_irt)return d.limit;
    return d.active;
  }
  const visible=(c:Campaign,a?:Ad)=>(!filter||c.id===filter)&&(!status||state(c,a)===status)&&[c.name,a?.sponsor,a?.copy,a?.destination].join(' ').toLowerCase().includes(search.trim().toLowerCase());
  const list:{c:Campaign;a?:Ad}[]=tab==='campaigns'?campaigns.filter(c=>visible(c)).map(c=>({c})):ads.map(a=>({a,c:campaigns.find(c=>c.id===a.campaign)!})).filter(({a,c})=>c&&visible(c,a));
  function reset(){find('');restrict('');choose('');}
  function download(){
    const out=[[d.day,d.campaign,d.ad,t.impressions,t.clicks,d.ctr+' %',t.spend],...selected.map(r=>[locale==='fa'?shamsi(r.day):r.day,campaigns.find(c=>c.id===r.campaign)?.name??'',ads.find(a=>a.id===r.ad)?.copy??'',r.impressions,r.clicks,sum([r]).ctr.toFixed(2),r.simulated_irt])];
    const blob=new Blob(['\ufeff'+out.map(row=>row.map(csvCell).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'});
    const link=document.createElement('a'); link.href=URL.createObjectURL(blob);link.download='ServerNet-Ads-'+start+'-'+end+'.csv';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),3000);
  }

  function saveCampaign(e:FormEvent<HTMLFormElement>){
    e.preventDefault();
    const f=new FormData(e.currentTarget,(e.nativeEvent as SubmitEvent).submitter);
    const timestamp=(key:string)=>locale==='fa'?(Number(f.get(key))||null):inputDate(f,key);
    const starts=timestamp('starts'),ends=timestamp('ends'),total=f.get('total')?Number(f.get('total')):null;
    if(ends&&ends<=(starts??now)){fail(d.dates);return;}
    if(total!==null&&total<daily){fail(d.budgetError);return;}
    void write('campaigns'+(campaign?'/'+campaign.id:''),{name:f.get('name'),daily_irt:daily,total_irt:total,starts,ends,enabled:f.has('enabled')},
      id=>{reset();go('campaigns');if(f.has('next'))newAd(id);else close();});
  }
  function saveAd(e:FormEvent<HTMLFormElement>){
    e.preventDefault();if(!creative)return;
    if(!phrases.length){fail(d.required);return;}
    try{const u=new URL(preview.destination);if(u.protocol!=='https:'||u.port||u.username||u.password||!u.hostname.includes('.'))throw Error();}
    catch{fail(d.destinationError);return;}
    void write(creative.ad?'creatives/'+creative.ad.id:'campaigns/'+creative.campaign+'/creatives',
      {...preview,keywords:phrases,topic,daily_irt:daily,max_cpc_irt:cpc},()=>{close();reset();go('ads');});
  }
  const dailyInput=<label>{t.daily}<input name="daily" required type="number" min={cpc} max={daily_cap} value={daily||''} onChange={e=>budget(Number(e.target.value))}/></label>;
  const forecast=<div className="sa-est"><span>{d.cpc} <b>{number(cpc)} {d.amount}</b></span><span>{d.forecast} <b>{number(Math.max(0,Math.floor(Math.min(daily,daily_cap,creative?campaigns.find(c=>c.id===creative.campaign)?.daily_irt??daily:daily)/cpc)))}</b></span></div>;
  const actions=<footer className="sa-tools">
    <button className="sa-primary" disabled={busy} type="submit">{creative?t.submit:t.save}<Check size={17}/></button>
    {campaign===null&&!creative&&<button type="submit" name="next" disabled={busy}>{d.nextStep}</button>}
    <button type="button" disabled={busy} onClick={close}>{t.cancel}</button>
  </footer>;
  const formError=error&&<div className="sa-error" role="alert">{error}</div>;
  const period=tab==='campaigns'||tab==='ads';
  const createAd=()=>personal.length?newAd((personal.find(c=>c.id===filter)??personal[0]).id):newCampaign();
  const previews=tab==='ads'?list.filter(({c})=>c.house):[];
  return <section className="sn-ads" aria-label={adsTitle[locale]}>
    <div className="sa-wrap">
      <div className="sa-row sa-top">
        <div><h1>{adsTitle[locale]}</h1><p><ShieldCheck size={15}/>{d.mark}</p></div>
        <div className="sa-tools"><button title={d.refresh} aria-label={d.refresh} disabled={busy} onClick={()=>void reload()}><RefreshCw size={17}/></button>
          <button onClick={()=>newCampaign()} disabled={busy}><Layers3 size={17}/>{t.newCampaign}</button>
          <button className="sa-primary" disabled={busy} onClick={createAd} title={personal.length?t.newAd:t.noCampaign}><Plus size={18}/>{personal.length?t.newAd:d.start}</button>
        </div>
      </div>
      <div className="sa-row sa-money">
        <div className="sa-tools"><Wallet size={19}/>{d.balance} <b>{balance===undefined?'—':number(balance)+' '+d.amount}</b>
          <a target="_blank" rel="noopener noreferrer" href={url('topup')}>{d.wallet} <ArrowUpRight size={14}/></a>
          <a target="_blank" rel="noopener noreferrer" href={url('invoices')}>{d.invoices}</a></div>
        <div className="sa-tools">{hasHouse&&<small>{t.personal}</small>}<span>{d.cpc} <b>{number(cpc)} {d.amount}</b></span><span>{d.cap} <b>{number(daily_cap)} {d.amount}</b></span></div>
      </div>
      {!open&&formError}{notice&&<div role="status" className="sa-saved"><Check size={16}/> {notice}</div>}
      <nav className="sa-tabs" aria-label={adsTitle[locale]}>
        <button aria-pressed={tab==='campaigns'} onClick={()=>{go('campaigns');reset();}}>{t.campaigns}<small>{number(campaigns.length)}</small></button>
        <button aria-pressed={tab==='ads'} onClick={()=>{go('ads');reset();}}>{t.ads}<small>{number(ads.length)}</small></button>
        {review&&<button aria-pressed={tab==='review'} onClick={()=>go('review')}><BadgeCheck size={16}/>{t.review}</button>}
        <button aria-pressed={tab==='setup'} onClick={()=>go('setup')}><Settings2 size={16}/>{d.setup}</button>
      </nav>
      {previews.length>0&&<section className="sa-inventory" aria-label={t.preview}>
        <div className="sa-row"><h2><Eye size={18}/>{t.preview} · {previews[0].c.name}</h2><small>{t.demo}</small></div>
        <div className="sa-cards">{previews.map(({a,c})=>a&&<div className="sa-house" key={a.id}>
          <div className="sa-row"><strong className="sa-tools"><Megaphone size={16}/>{t.topics[a.topic]}</strong><span className="sa-pill" data-ok={state(c,a)===d.active}>{state(c,a)}</span></div>
          <SponsorCard ad={{...a,receipt:''}} locale={locale} csrf={csrf}/>
          <div className="sa-row"><small>{d.budget} <b>{number(a.daily_irt)} {d.amount}</b></small>
            <small>{t.bidLabel} <b>{number(a.max_cpc_irt)} {d.amount}</b></small></div>
          <details><summary>{number(a.keywords.length)} {t.terms} · {number(a.categories?.length??0)} {t.categories}</summary>
            <p>{t.scope}</p><p dir="auto">{a.categories?.join(' · ')}</p>
            <p dir="auto" tabIndex={0} className="sa-terms">{a.keywords.join('، ')}</p>
          </details>
        </div>)}</div>
        <div className="sa-row"><small>{t.house} · {d.budget} <b>{number(previews[0].c.daily_irt)} {d.amount}</b></small>
          <small>{d.cpc} <b>{number(previews[0].c.click_irt??cpc)} {d.amount}</b> · {t.badge}</small></div>
      </section>}
      {period&&<>
        <div className="sa-row sa-range">
          <div className="sa-tools"><CalendarDays size={17}/>
            <select aria-label={d.range} value={span} onChange={e=>{setFrom(start);setTo(end);range(+e.target.value);}}>
              {[[1,d.today],[7,d.week],[30,d.month],[90,d.quarter],[0,d.custom]].map(([n,l])=><option key={n} value={n}>{l}</option>)}
            </select>
            {span===0?locale==='fa'?<>
              <PersianPicker label={d.from} today={today} value={from} min={shift(today,-365)} max={today} onChange={v=>{setFrom(v);if(v>to)setTo(v);}}/>
              <PersianPicker label={d.to} today={today} value={to} min={from} max={today} onChange={setTo}/>
            </>:<><label>{d.from}<input type="date" value={from} min={shift(today,-365)} max={today} onChange={e=>setFrom(e.target.value)}/></label><label>{d.to}<input type="date" value={to} min={from} max={today} onChange={e=>setTo(e.target.value)}/></label></>:<small>{date(start)} – {date(end)} · {d.tehran}</small>}
          </div>
          <div className="sa-tools">{!!campaigns.length&&<select aria-label={t.choose} value={filter} onChange={e=>choose(e.target.value)}><option value="">{d.viewAll}</option>
            {campaigns.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select>}
            <button disabled={!valid} onClick={download}><Download size={16}/>{d.export}</button>
          </div>
        </div>
        {!valid?<p role="alert">{d.rangeError}</p>:<div className="sa-board">
          <div className="sa-tiles">{metrics.map(k=>{const Icon=icons[k];return <button key={k} data-key={k} aria-pressed={metric===k} onClick={()=>measure(k)}>
            <span><Icon size={18}/>{labels[k]}</span><b dir="ltr">{format(k,stats[k])}</b></button>;})}</div>
          {campaigns.length>0&&<><Chart series={series.map(row=>({day:row.day,v:row[metric]}))} label={labels[metric]} format={n=>format(metric,n)} date={date} empty={d.empty}/>
          <details className="sa-daily"><summary>{d.dailyChart} · {d.tehran}</summary><div>{series.slice().reverse().map(x=><div key={x.day}><b>{date(x.day)}</b>{metrics.map(k=><span key={k}>{labels[k]} {format(k,x[k])}</span>)}</div>)}</div></details></>}
        </div>}
        {campaigns.length>0&&<div className="sa-row sa-range"><h2>{tab==='ads'?t.ads:t.campaigns}</h2><div className="sa-tools">
          <label className="sa-search"><Search size={16}/><input type="search" aria-label={d.find} placeholder={d.find} value={search} onChange={e=>find(e.target.value)}/></label>
          <select aria-label={d.status} value={status} onChange={e=>restrict(e.target.value)}><option value="">{d.all}</option>
            {[d.active,t.paused,d.scheduled,d.ended,d.limit,...tab==='ads'?[t.pending,t.rejected]:[d.unlock]].map(s=><option key={s}>{s}</option>)}</select>
        </div></div>}
        {!list.length?<div className="sa-empty">
          <div><Megaphone size={33}/></div>
          {!campaigns.length?<><h2>{d.welcome}</h2><p>{d.guide}</p><button className="sa-primary" onClick={()=>newCampaign()}>{d.start} <ArrowUpRight size={18}/></button></>:
            tab==='ads'&&!search&&!status?<><p>{t.noAds}</p><button onClick={createAd}>{t.newAd}</button></>:<><p>{d.noResults}</p><button onClick={reset}>{d.reset}</button></>}
        </div>:<div className="sa-list">
          {list.map(({c,a})=>{
            const item=a??c,st=state(c,a),on=!!item.enabled,current=todayCost(item.id);
            const summary=sum(selected.filter(r=>a?r.ad===a.id:r.campaign===c.id));
            return <article className="sa-item" key={item.id}>
              <div><div className="sa-tools"><strong dir="auto">{a?a.sponsor:c.name}</strong>{c.house&&<small>{t.house}</small>}<span className="sa-pill" data-ok={st===d.active}>{st}</span></div>
                {a?<><p dir="auto">{a.copy}</p><small>{c.name} · {t.topics[a.topic]} · <bdi>{new URL(a.destination).hostname}</bdi></small>
                  {a.note&&<p className="sa-error" dir="auto">{a.note}</p>}</>:<small>{number(ads.filter(v=>v.campaign===c.id).length)} {locale==='fa'?d.ad:t.ads} {c.starts&&' · '+time(c.starts)} {c.ends&&' – '+time(c.ends)}</small>}
              </div>
              <div><small>{d.spent} / {d.budget}</small><p>{number(current)} / {number(item.daily_irt)} {d.amount}</p>
                <progress value={current} max={item.daily_irt}/>{!a&&<small>{d.total} · {c.total_irt?number(c.total_irt):d.open}</small>}
              </div>
              <div className="sa-summary">{metrics.map(k=><span key={k}><small>{labels[k]}</small><b dir="ltr">{format(k,summary[k])}</b></span>)}</div>
              <div className="sa-tools">
                <button aria-label={on?d.disable:d.enable} title={on?d.disable:d.enable} disabled={busy} onClick={()=>void (c.house?write('house/'+(a?'creatives/':'campaigns/')+item.id+'/enabled',{enabled:!on}):a?write('creatives/'+a.id+'/enabled',{enabled:!on}):write('campaigns/'+c.id,{name:c.name,daily_irt:c.daily_irt,total_irt:c.total_irt,starts:c.starts,ends:c.ends,enabled:!on}))}>{on?<Pause size={15}/>:<Play size={15}/>}</button>
                {!c.house&&<button aria-label={t.edit} title={t.edit} disabled={busy} onClick={()=>a?newAd(c.id,a):newCampaign(c)}><Pencil size={15}/></button>}
                {!a&&<>{!c.house&&<button title={t.newAd} aria-label={t.newAd} onClick={()=>newAd(c.id)}><Plus size={15}/></button>}<button onClick={()=>{go('ads');reset();choose(c.id);}}>{d.details}</button></>}
              </div>
            </article>;
          })}
        </div>}
      </>}
      {tab==='setup'&&<div className="sa-block">
        <h2>{d.privacy}</h2>{desktop?<p>{t.desktop}</p>:<><label className="sa-check">
          <input type="checkbox" checked={data.opted_in} disabled={busy} onChange={e=>{const enabled=e.target.checked;void write('preference',{enabled},()=>onPreference(enabled));}}/>{t.opt}</label><p>{t.optDetail}</p></>}
        <p>{t.lead}</p><div className="sa-tools"><a href={url('tickets')} target="_blank" rel="noopener noreferrer">{d.support} ↗</a></div>
      </div>}
{tab==='review'&&review&&<section className="sa-block"><h2>{t.review}</h2>
        <div className="sa-tools">
          {(['pending','approved'] as const).map(status=><button type="button" key={status} aria-pressed={review?.status===status}
            disabled={busy} onClick={()=>void reload(status,1)}>{t[status]}</button>)}
        </div>
        {!review.items.length&&<p>{t.noReview}</p>}
        {review.items.map(a=><form key={`${a.id}:${a.revision}:${a.status}`} className="sn-ads-inner" onSubmit={e=>{
          e.preventDefault();const form=new FormData(e.currentTarget,(e.nativeEvent as SubmitEvent).submitter);
          const decision=form.get('decision'); if(!decision)return; if(decision==='rejected'&&!String(form.get('note')).trim()){fail(t.note);return;}
          void write(`creatives/${a.id}/review`,{decision,revision:a.revision,note:form.get('note')});
        }}>
          <div className="sa-row"><strong dir="auto">{a.sponsor} · {a.copy}</strong><span className="sn-ads-badge">{t[a.status]}</span></div>
          <p dir="auto">{a.campaign_name} · {a.cta} · {t.topics[a.topic]}</p>
          <details><summary>{number(a.keywords.length)} {t.terms}</summary><p dir="auto" tabIndex={0} className="sa-terms">{a.keywords.join('، ')}</p></details>
          <p className="sn-ads-destination" dir="ltr">{a.destination}</p>
          <label>{t.note}<input name="note" maxLength={200} onKeyDown={e=>{if(e.key==='Enter')e.preventDefault();}}/></label>
          <div className="sa-tools">{a.status==='pending'&&<button className="sa-primary" name="decision" value="approved" disabled={busy}>{t.approve}</button>}
            <button name="decision" value="rejected" disabled={busy}>{t.reject}</button></div>
        </form>)}
        {review.pages>1&&<div className="sa-tools" aria-label={t.page}>
          <button type="button" disabled={busy||review.page===1} onClick={()=>{const r=review;if(r)void reload(r.status,r.page-1);}}>{t.previous}</button>
          <span>{t.page} {number(review.page)} / {number(review.pages)}</span>
          <button type="button" disabled={busy||review.page===review.pages} onClick={()=>{const r=review;if(r)void reload(r.status,r.page+1);}}>{t.next}</button>
        </div>}
      </section>}

      <dialog ref={modal} className="sa-modal" aria-labelledby="sa-modal-title" onCancel={e=>{e.preventDefault();if(!busy)close();}}>
        <div className="sa-row"><h2 id="sa-modal-title">{creative?creative.ad?t.edit+' · '+d.ad:t.newAd:campaign?t.edit+' · '+d.campaign:t.newCampaign}</h2>
          <button type="button" aria-label={t.cancel} disabled={busy} onClick={close}><X size={18}/></button></div>
        {campaign!==undefined&&<form key={campaign?.id??'new'} onSubmit={saveCampaign}>
          <label>{t.name}<input name="name" autoFocus required minLength={2} maxLength={70} defaultValue={campaign?.name}/></label>
          <div className="sa-pair">{dailyInput}<label>{t.total}<input name="total" type="number" min={cpc} max={1e9} defaultValue={campaign?.total_irt??undefined}/></label></div>
          {forecast}
          <div className="sa-pair">{locale==='fa'?<>
            <PersianPicker name="starts" label={t.start} today={today} initial={campaign?.starts}/>
            <PersianPicker name="ends" label={t.end} today={today} initial={campaign?.ends}/>
          </>:<>
            <label>{t.start}<input name="starts" type="datetime-local" defaultValue={dateInput(campaign?.starts)}/></label>
            <label>{t.end}<input name="ends" type="datetime-local" defaultValue={dateInput(campaign?.ends)}/></label>
          </>}</div>
          <label className="sa-check"><input name="enabled" type="checkbox" defaultChecked={campaign?!!campaign.enabled:true}/>{t.enabled}</label>
          <small>{t.lead}</small>{formError}{actions}
        </form>}
        {creative&&<form key={creative.ad?.id??'create'} onSubmit={saveAd}>
          <div className="sa-pair"><label>{t.choose}<select disabled={!!creative.ad} value={creative.campaign} onChange={e=>{compose({campaign:e.target.value});budget(campaigns.find(c=>c.id===e.target.value)!.daily_irt);}}>
            {personal.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
            <label>{t.topic}<select value={topic} onChange={e=>{pick(e.target.value as Topic);mark([]);}}>{(Object.keys(t.topics) as Topic[]).map(k=><option key={k} value={k}>{t.topics[k]}</option>)}</select></label></div>
          <div className="sa-pair"><label>{t.sponsor}<input required maxLength={40} minLength={2} value={preview.sponsor} onChange={e=>change({...preview,sponsor:e.target.value})}/></label>
            <label>{t.cta}<input required maxLength={15} minLength={2} value={preview.cta} onChange={e=>change({...preview,cta:e.target.value})}/></label></div>
          <label>{t.copy}<input required maxLength={70} minLength={5} value={preview.copy} onChange={e=>change({...preview,copy:e.target.value})}/></label>
          <label>{t.destination}<input type="url" required maxLength={1024} dir="ltr" placeholder="https://example.com" value={preview.destination} onChange={e=>change({...preview,destination:e.target.value})}/></label>
          <div className="sn-sponsor"><small>{d.example} · {t.disclosure}</small><strong dir="auto">{preview.sponsor||t.sponsor}</strong><p dir="auto">{preview.copy||t.copy}</p>
            <bdi>{preview.cta||t.cta} ↗</bdi></div>
          <div><b>{d.pick}</b><p>{d.topicTip}</p></div>
          <div className="sa-tools sa-chips">{data.topics[topic].map(phrase=><button type="button" key={phrase} aria-pressed={phrases.includes(phrase)} onClick={()=>mark(phrases.includes(phrase)?phrases.filter(p=>p!==phrase):[...phrases,phrase])}>
            {phrases.includes(phrase)&&<Check size={14}/>}<bdi>{phrase}</bdi></button>)}</div>
          {dailyInput}{forecast}<small>{d.reviewTip} {t.lead}</small>{formError}{actions}
        </form>}
      </dialog>
    </div>
  </section>;
}
