// SPDX-License-Identifier: AGPL-3.0-only
import {useState} from 'react';
import type {Locale} from './copy';
import {resourceCopy} from './resource-copy';

export type Plan={id:string;key:string;mode:string;target:string;change:Record<string,string|number>;before?:object;billing:Record<string,string>};
export const labels={
 fa:{share:'برای این ویرایش فقط محتوای فایل زیر به مدل انتخابی ارسال می‌شود. اگر فایل حاوی اطلاعات محرمانه است، لغو کنید. ادامه می‌دهید؟',saved:'نسخهٔ جدید فایل ذخیره و بازخوانی شد. سایت را بررسی کنید.',undo:'برگرداندن نسخهٔ قبلی',restored:'نسخهٔ قبلی فایل برگشت.',official:'نصب آخرین نسخه از WordPress.org بدون فعال‌سازی. نام افزونه را بررسی کنید.',ran:'دستور داخل ماشین اجرا شد.',custom:'پروژه با کد اختصاصی',code:'فایل‌های پروژه',review:'کد را بررسی کردم. این کد به فایل‌ها و داده‌های حساب هاست دسترسی خواهد داشت. بازگردانی صفحه، تغییرات پایگاه داده را برنمی‌گرداند.',preview:'نمونهٔ ظاهری است. کد هنگام انتشار روی هاست اجرا می‌شود.',queued:'تغییر در پنل ثبت شد. انتشار DNS ممکن است زمان ببرد.',done:'عملیات وردپرس انجام شد.',wp:'ماژول موقت روی هاست همین دامنه اجرا می‌شود. فهرست سایت برای درخواست‌های بعدی تا ۱۰ دقیقه در دسترس استودیو است.',dns:'این تغییر می‌تواند روی سایت یا ایمیل اثر بگذارد. زمان کش رکوردهای هم‌نام و هم‌نوع هم ممکن است تغییر کند.',failure:'نتیجه تأیید نشد. قبل از تکرار، وضعیت را در پنل بررسی کن.'},
 en:{share:'Share the following file with the selected model for this edit? Cancel if it contains secrets.',saved:'File saved and read back. Verify the site.',undo:'Restore previous file',restored:'File restored.',official:'Install the latest version from WordPress.org without activation. Check the slug.',ran:'Command completed inside the server.',custom:'Custom project',code:'Project files',review:'I reviewed the code. It can access this hosting account’s data. Restoring the homepage does not undo database changes.',preview:'Visual mockup. Code runs on the target hosting account at publication.',queued:'Saved in the panel. DNS propagation may take time.',done:'WordPress operation completed.',wp:'A temporary task runs on this hosting account. Inventory is available to Studio for 10 minutes.',dns:'Site or email availability may change. Related records may share a new TTL.',failure:'Outcome unverified. Check the panel before retrying.'},
 tr:{share:'Bu dosya düzenleme için seçilen modele gönderilsin mi? Gizli bilgi varsa iptal edin.',saved:'Dosya kaydedildi ve doğrulandı. Siteyi kontrol edin.',undo:'Eski dosyayı geri yükle',restored:'Dosya geri yüklendi.',official:'WordPress.org üzerinden son sürüm etkinleştirilmeden kurulur. Eklenti adını kontrol edin.',ran:'Komut sunucuda tamamlandı.',custom:'Özel proje',code:'Proje dosyaları',review:'Kodu inceledim. Kod hesap verilerine erişebilir. Geri alma veritabanı değişikliklerini kapsamaz.',preview:'Görsel önizleme. Kod yayında barındırma hesabında çalışır.',queued:'Panele kaydedildi. DNS yayılımı zaman alabilir.',done:'WordPress işlemi tamamlandı.',wp:'Geçici görev bu hesapta çalışır. Liste 10 dakika Studio ile paylaşılır.',dns:'Web veya e-posta etkilenebilir. İlgili kayıtların TTL değeri değişebilir.',failure:'Sonuç doğrulanamadı. Tekrar denemeden önce paneli kontrol edin.'}
};
const show=(x:unknown)=>JSON.stringify(x,(k,v)=>k==='version'?undefined:v,2);
export function WorkPlan({plan:p,csrf,locale,close}:{plan:Plan;csrf:string;locale:Locale;close:()=>void}){
 const [state,set]=useState('ready'),[details,info]=useState('');
 const [undo,setUndo]=useState(''),[reviewed,review]=useState(false);
 const code=p.mode==='laravel',command=p.change.action==='exec';
 const [typed,type]=useState('');
 const destructive=['restore_snapshot','delete_snapshot'].includes(String(p.change.action));
 const destructiveWarning=locale==='fa'?'بازگردانی تمام داده‌های فعلی دیسک را جایگزین می‌کند. حذف نسخه برگشت‌پذیر نیست. برای ادامه عبارت زیر را وارد کنید.':locale==='tr'?'Geri yükleme diskin üzerine yazar. Silme kalıcıdır. Aşağıdaki ifadeyi yazın.':'Restore replaces disk contents. Snapshot deletion is permanent. Type the text below.';
 const t=resourceCopy[locale],l=labels[locale];
 async function run(revert=false){
  if(revert?state!=='done'||!undo:state!=='ready'||(code&&!reviewed))return;
  set('busy');
  try{
   const r=await fetch('/api/work/'+(revert?undo:p.id)+'/confirm',{method:'POST',headers:{'X-CSRF-Token':csrf,...(code?{'X-Studio-Confirmation':'REVIEWED'}:destructive?{'X-Studio-Confirmation':typed}:{})}});
   if(!r.ok)throw Error();
   const data=await r.json();if(!data.accepted)throw Error();
   setUndo(data.undo||'');
   info(data.installed?show(data.installed):command?data.output:data.inventory?show(data.inventory):data.id?'#'+data.id:'');
   set(revert?'restored':'done');
  }catch{set('error');}
 }
 const mode=p.mode;
 return <section className="laravel">
  <header><strong dir="ltr">{mode.toUpperCase()} · {p.target} · {p.key}</strong></header>
  <div className="rs-confirm">
   {p.before&&<pre dir="ltr">{code?String((p.before as {source:string}).source):show(p.before)}</pre>}
   <pre dir="ltr">{code?p.change.file+'\n'+p.change.source:show(p.change)}</pre>
   {state==='ready'&&code&&<label><input type="checkbox" checked={reviewed} onChange={e=>review(e.target.checked)}/> {l.review}</label>}
   {p.change.action==='install'&&<p>{l.official}</p>}
   {code||command?null:mode==='vps'?<><p>{t.notice} {p.billing.off_billing==='paused'?t.paused:t.continues}</p><pre dir="ltr">{show(p.billing)}</pre></>:<p>{mode==='dns'?l.dns:l.wp}</p>}
   {state==='ready'&&destructive&&<label>{destructiveWarning} <bdi dir="ltr">DELETE {p.key}</bdi><input dir="ltr" value={typed} onChange={e=>type(e.target.value)}/></label>}
   {p.change.action==='snapshot'&&<p>{locale==='fa'?'ذخیره نسخه پشتیبان ممکن است هزینه داشته باشد.':locale==='tr'?'Yedekleme ücretli olabilir.':'Snapshot storage may incur charges.'}</p>}
   {state==='ready'?<div className="laravel-row"><button type="button" className="secondary-button" onClick={close}>{t.cancel}</button>
    <button type="button" className="catalog-primary" disabled={(code&&!reviewed)||(destructive&&typed!=='DELETE '+p.key)} onClick={()=>run()}>{t.approve} · {String(p.change.action)}</button></div>:
    <p role="status">{state==='busy'?t.loading:state==='error'?l.failure:state==='restored'?l.restored:code?l.saved:command?l.ran:mode==='vps'?t.accepted:mode==='dns'?l.queued:l.done}</p>}
   {state==='done'&&undo&&<button type="button" className="secondary-button" onClick={()=>run(true)}>{l.undo}</button>}
   {details&&<pre dir="ltr">{details}</pre>}
  </div>
 </section>;
}
