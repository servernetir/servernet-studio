// SPDX-License-Identifier: AGPL-3.0-only
import {labels} from './work';
import {useState} from 'react';
import {PanelsTopLeft,ExternalLink} from 'lucide-react';
import type {Locale} from './copy';
import {managedSites,type Catalog} from './resources';
import './publications.css';

export type Draft={id:string;state:'draft'|'check'|'live'|'restored';brand:string;target?:string;preferred?:string;files?:Record<string,string>};
type Plan={target:string;files:string[];approval:string};
export const publishing={
 fa:{start:'ساخت سایت لاراول',tip:'سایت و بخش‌های آن را توصیف کن…',mode:'طراحی لاراول · اول پیش‌نمایش',draft:'پیش‌نویس',live:'منتشر شد',restored:'بازگردانی شد',
  check:'نتیجه قطعی نیست. پیش از هر اقدام دیگری، دامنه و فایل‌ها را در پنل بررسی کن.',open:'نمایش بزرگ',edit:'اصلاح با چت',choose:'انتخاب دامنه',
  none:'برای انتشار، هاست فعال cPanel با PHP 8.3 یا بالاتر، SQLite، ZIP و HTTPS لازم است.',prepare:'بررسی هاست',post:'تأیید و انتشار',cancel:'انصراف',
  warn:'صفحهٔ اصلی این دامنه جایگزین می‌شود. فایل‌های زیر پیش از جایگزینی بیرون از پوشهٔ عمومی نگهداری می‌شوند.',
  add:'صفحهٔ اصلی جدید روی این دامنه منتشر می‌شود.',undo:'بازگردانی',restore:'نسخهٔ فعلی از صفحهٔ اصلی کنار برود و وضعیت قبل برگردد؟ پیام‌ها حفظ می‌شوند.',
  inbox:'صندوق پیام‌ها',key:'نمایش کد ورود صندوق',wait:'در حال بررسی دامنه و فایل‌ها…',failed:'این مرحله تکمیل نشد. سازگاری هاست، دامنه و وضعیت اتصال به پنل را بررسی کن.',
  safe:'فرم تماس فقط پس از انتشار کار می‌کند. هاست تا تأیید شما تغییری نمی‌کند.',note:'محتوا، قیمت‌ها و اطلاعات تماس را پیش از انتشار بررسی کن.'},
 en:{start:'Build a Laravel site',tip:'Describe your website and sections…',mode:'Laravel · preview first',draft:'Draft',live:'Published',restored:'Restored',
  check:'Outcome unknown. Check the site and panel files before doing anything else.',open:'Full preview',edit:'Revise in chat',choose:'Choose domain',
  none:'Publishing requires active cPanel hosting with PHP 8.3+, SQLite, ZIP and HTTPS.',prepare:'Check hosting',post:'Confirm and publish',cancel:'Cancel',
  warn:'This will replace the homepage. The following files will be backed up outside the public directory.',
  add:'This will publish a new homepage on this domain.',undo:'Restore',restore:'Restore the previous homepage? Messages will be kept.',
  inbox:'Inbox',key:'Reveal inbox code',wait:'Checking domain and files…',failed:'Step incomplete. Check hosting compatibility, domain and panel connection.',
  safe:'The contact form activates after publication. Hosting changes require your confirmation.',note:'Review copy, prices and contact details before publishing.'},
 tr:{start:'Laravel sitesi oluştur',tip:'Sitenizi ve bölümleri anlatın…',mode:'Laravel · önce önizleme',draft:'Taslak',live:'Yayında',restored:'Geri yüklendi',
  check:'Sonuç belirsiz. Devam etmeden önce siteyi ve panel dosyalarını kontrol edin.',open:'Tam önizleme',edit:'Sohbette düzenle',choose:'Alan adı seçin',
  none:'Yayın için PHP 8.3+, SQLite, ZIP ve HTTPS destekli aktif cPanel barındırma gerekir.',prepare:'Barındırmayı denetle',post:'Onayla ve yayınla',cancel:'İptal',
  warn:'Ana sayfa değişecek. Şu dosyalar web dizininin dışında yedeklenecek.',
  add:'Bu alan adında yeni bir ana sayfa yayınlanacak.',undo:'Geri yükle',restore:'Önceki ana sayfa geri yüklensin mi? Mesajlar korunacak.',
  inbox:'Mesajlar',key:'Giriş kodunu göster',wait:'Alan adı ve dosyalar denetleniyor…',failed:'İşlem tamamlanmadı. Alan adı, sunucu ve panel bağlantısını kontrol edin.',
  safe:'İletişim formu yayından sonra çalışır. Onay vermeden sunucuda değişiklik yapılmaz.',note:'Yayın öncesi içeriği, fiyatları ve iletişim bilgilerini kontrol edin.'}
};

export function Publication({draft:d,locale,catalog,csrf,change,revise,disabled}:{draft:Draft;locale:Locale;catalog:Catalog;csrf:string;
  change:(next:Draft)=>void;revise:()=>void;disabled:boolean}){
 const l=labels[locale],[reviewed,review]=useState(false);
 const t=publishing[locale],hosts=managedSites(catalog.items);
 const [selected,select]=useState(''),[plan,setPlan]=useState<Plan|null>(null),[busy,setBusy]=useState(false);
 const [restore,setRestore]=useState(false),[pin,setPin]=useState(''),[error,setError]=useState(false);
 const key=hosts.find(h=>h.id===(selected||d.preferred))?.id||(!selected&&d.preferred===undefined&&hosts.length===1?hosts[0].id:'');
 const path='/api/publications/'+d.id+'/';
 const url='https://'+d.target+'/';
 async function run(action:'prepare'|'publish'|'undo'|'inbox'){
  if(busy||disabled)return;
  setBusy(true);setError(false);
  try{
   const response=await fetch(path+action,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},
    body:JSON.stringify(action==='prepare'?{key}:action==='publish'?{approval:plan?.approval,...(d.files?{reviewed}:{})}:{})});
   if(!response.ok)throw Error();
   const data=await response.json();
   if(action==='prepare'){setPlan(data);review(false);}
   else if(action==='inbox')setPin(data.pin);
   else {change(data);setPlan(null);setPin('');setRestore(false);if(data.state==='draft')setError(true);}
  }catch{
   setError(true);setPlan(null);setRestore(false);
   if(action==='publish'||action==='undo')change({...d,state:'check'});
  }finally{setBusy(false);}
 }
 return <section className="laravel" data-state={d.state}>
  <header><PanelsTopLeft size={18}/><strong dir="auto">{d.brand}</strong><small>Laravel 13 · {d.state==='check'?'…':t[d.state]}</small></header>
  {d.files&&<><p>{l.preview}</p><a href={path+'source'}>{l.code} ↓ ZIP</a>
   {Object.entries(d.files).map(([name,code])=><details key={name}><summary dir="ltr">{name}</summary><pre dir="ltr">{code}</pre></details>)}</>}
  <iframe sandbox="" loading="lazy" title={d.brand} src={path+'preview'}/>
  <div className="laravel-row"><a href={path+'preview'} target="_blank" rel="noopener noreferrer">{t.open} <ExternalLink size={14}/></a>
   <button className="secondary-button revise" disabled={disabled||busy} onClick={revise}>{t.edit}</button></div>
  {d.state==='draft'&&!plan&&<><p>{hosts.length?t.safe:t.none}</p>
   {hosts.length>0&&<div className="laravel-row"><select dir="ltr" aria-label={t.choose} disabled={disabled||busy} value={key} onChange={e=>select(e.target.value)}>
    {(!key||hosts.length!==1)&&<option value="">{t.choose}</option>}
    {hosts.map(h=><option key={h.id} value={h.id}>{h.target} · #{h.id.slice(8)}</option>)}</select>
   <button className="catalog-primary inspect" disabled={!key||disabled||busy} onClick={()=>run('prepare')}>{t.prepare}</button></div>}</>}
  {d.state==='live'&&<><div className="laravel-row"><a dir="ltr" href={url} target="_blank" rel="noopener noreferrer">{d.target} ↗</a>
   {!d.files&&<><a href={url+'?inbox=1'} target="_blank" rel="noopener noreferrer">{t.inbox}</a>
   <button className="secondary-button inbox" disabled={busy||disabled} onClick={()=>pin?setPin(''):run('inbox')}>{t.key}</button></>}
   <button className="secondary-button restore" disabled={busy||disabled} onClick={()=>setRestore(true)}>{t.undo}</button></div>
   {pin&&<code dir="ltr">{pin}</code>}</>}
  {(plan||restore)&&<div className="rs-confirm"><strong dir="ltr">{plan?.target||d.target}</strong>
   <p>{restore?t.restore:plan?.files.length?t.warn:t.add}</p>
   {plan&&<><bdi>{plan.files.join(' · ')}</bdi><p>{t.note}</p></>}
   {plan&&d.files&&<label><input type="checkbox" checked={reviewed} onChange={e=>review(e.target.checked)}/> {l.review}</label>}
   <div className="laravel-row"><button className="secondary-button" disabled={busy} onClick={()=>{setRestore(false);setPlan(null);}}>{t.cancel}</button>
    <button className="catalog-primary commit" disabled={disabled||busy||(!restore&&!!d.files&&!reviewed)} onClick={()=>run(restore?'undo':'publish')}>{restore?t.undo:t.post}</button></div></div>}
  {busy&&<p role="status">{t.wait}</p>}
  {(error||d.state==='check')&&<p role="alert">{d.state==='check'?t.check:t.failed}</p>}
 </section>;
}
