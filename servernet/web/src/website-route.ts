// SPDX-License-Identifier: AGPL-3.0-only
type Host={id:string;target:string};
type Version={id:string;target?:string;preferred?:string;state:string};
const normalize=(text:string)=>text.toLowerCase().replace(/ي/g,'ی').replace(/ك/g,'ک')
 .replace(/[\u200c\s]+/g,' ').replace(/[۰-۹]/g,c=>String(c.charCodeAt(0)-1776)).trim();

export function websiteRoute(text:string, hosts:Host[], selected:string, versions:Version[]){
 const q=normalize(text);
 if(!q||/چطور|آموزش|چگونه|نساز|نمی ?خوا|نکن|تغییر نده|نصب نش|نمی شه|راهنمایی|توضیح بده|\b(how|tutorial|don't|do not|never|explain|nasıl|yapma|kurma)\b/.test(q))return;
 const build=/سایت|لاراول|فروشگاه اینترنتی|فروشگاه آنلاین|لندینگ|\b(laravel|web ?site|site|sitesi|landing page|online store)\b/.test(q)
  && (/توسعه بده|برنامه نویسی کن|کدنویسی کن|بساز|برام طراحی|طراحی کن|ایجاد کن|راه اندازی کن|پیاده کن|\b(build|make|create|design|develop|generate|yap|kur|oluştur|tasarla)\b/.test(q)
   || (/لاراول|\blaravel\b/.test(q)&&/نصب کن|نصبش کن|نصب بشه|\binstall\b/.test(q)));
 const edit=/سایتم.*(?:اینجوری|اینطوری|این شکلی|می ?خوام.*کنم)|تغییر|عوض کن|ویرایش|اصلاح کن|اضافه کن|جایگزین کن|حذف کن|رنگ.*کن|بزرگ کن|کوچیک کن|\b(edit|change|replace|update|revise|değiştir|düzenle)\b/.test(q);
 const file=text.trim().match(/(?:^|\s)([a-z0-9_-]+\.(?:html?|css))(?=\s|$|[،؟?!])/i)?.[1];
 const domains=[...new Set((q.match(/[a-z0-9-]+(?:\.[a-z0-9-]+)+/g)||[]).filter(s=>!/\.(html?|css)$/.test(s)))];
 const id=q.match(/(?:#|هاست\s+|سرویس\s+|hosting\s+)([1-9]\d*)\b/)?.[1];
 const candidates=hosts.filter(h=>(!selected||h.id===selected)&&(!id||h.id==='service-'+id)
   &&(!domains.length||(domains.length===1&&h.target.toLowerCase().replace(/^www\./,'')===domains[0].replace(/^www\./,''))));
 const host=candidates.length===1?candidates[0]:undefined;
 const explicit=!!(selected||id||domains.length);
 const version=versions.filter(v=>(v.state==='live'||v.state==='draft')&&(!explicit||host&&(v.target===host.target||v.preferred===host.id))).at(-1);
 if(edit&&!build){
   if(version&&/پروژه|لاراول|کنترلر|blade|controller|laravel/i.test(q)&&!/وردپرس|wordpress/.test(q))return {previous:version.id,preferred:host?.id||version.preferred};
   if(/\.php|\.js\b|\.env|وردپرس|wordpress|(?:^|\s)\S*\/\S+\.(html?|css)/.test(q))return;
   if(!file&&/سایت|صفحه|تیتر|رنگ|دکمه|لوگو|عنوان|فونت|هدر|فوتر|site|page|heading|color|button|logo|header|footer|renk/.test(q)&&version&&!/سایت دیگه|سایت جدید|another site/.test(q))
     return {previous:version.id,preferred:version.target?hosts.find(h=>h.target===version.target)?.id||'':version.preferred??host?.id??''};
   if(host&&file&&!versions.some(v=>v.target===host.target&&v.state==='live')&&(file||/صفحه اصلی|صفحه اول|سایتم|my (website|site)|homepage|ana sayfa/.test(q))
      &&(explicit||!!file&&/\bmy\b/.test(q)||/سایتم|سایت من|هاستم|my (website|site|homepage)|sitem/.test(q))
      &&!/\S+\/\S+|وردپرس|wordpress|\.php|\.js\b|\.env/.test(q))
     return {file,host:host.id};
   return;
 }
 if(build||(!edit&&/سایت|لاراول|فروشگاه اینترنتی|فروشگاه آنلاین|لندینگ|\b(laravel|web ?site|site|sitesi|landing page|online store)\b/.test(q)
     &&/می ?خوام|می ?خواهم|\b(want|istiyorum)\b/.test(q)))
   return {preferred:host?.id||(explicit?'':undefined)};
}
