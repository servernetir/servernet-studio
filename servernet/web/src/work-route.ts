// SPDX-License-Identifier: AGPL-3.0-only
type Item={key:string;kind:string;website?:boolean;domain?:string;name:string};

const vpsHint=(q:string)=>/\bvps\b|سرور(?!نت)|وردپرس روی سرور/.test(q);
export function requestWork(text:string,items:Item[],selected:string){
 const q=text.toLowerCase().replace(/ي/g,'ی').replace(/ك/g,'ک').replace(/[\u200c\s]+/g,' ')
  .replace(/[۰-۹]/g,c=>String(c.charCodeAt(0)-1776));
 if(!q.trim()||/آموزش|چطور|چگونه|مثال|\b(tutorial|how to|example|nasıl)\b/.test(q))return;
 const attached=items.find(i=>i.key===selected);
 const file=laravelFiles(text)[0];
 const existing=!!file||(/لاراول|\blaravel\b/.test(q)&&/نصب شده|نصب شد|موجود|فعلی|قبلی|سایتم|پروژه ام|تغییر|اصلاح|ویرایش|آپدیت|به روز|فایل|توسعه بده|already|installed|existing|current|modify|update|edit|change|mevcut|düzenle/.test(q));
 const wp=/ورد ?پرس|wordpress|\bwp\b/.test(q)||/افزونه|plugin|eklenti/.test(q)&&/نصب|install|kur/.test(q)&&!vpsHint(q);
 const reverse=/\bptr\b|\brdns\b|معکوس|reverse dns/.test(q);
 const dns=!reverse&&/رکورد|دی ان اس|\bdns\b|\brecords?\b|kayıt/.test(q);
 const vps=reverse||/اسنپ شات|snapshot|سرور(?!نت)|مجازی|\bvps\b|sunucu/.test(q);
 if(+wp + +dns + +vps > 1)return;
 const command=/دستور|فرمان|\b(nginx|apache2|php[0-9.]*-fpm|redis-server|mariadb|vmstat|lsblk|systemctl)\b|آپ ?تایم|فضای (خالی|دیسک)|وضعیت دیسک|میزان رم|\b(uptime|uname|nproc|systemctl|df|free -[mh]|command|disk space|komut)\b/.test(q);
 const operate=reverse||command||/اسنپ|پشتیبان|بک ?آپ|snapshot|backup|yedek|ری ?استارت|ری ?بوت|خاموش|روشن|راه اندازی مجدد|مصرف|ترافیک|منابع|نمودار|پردازنده|\b(reboot|power|restart|reload|start|stop|shutdown|cpu|ram|traffic|metrics|turn on|turn off|kapat|başlat|bellek)\b/.test(q);
 const mode=existing&&!wp&&!dns?'laravel':wp?'wordpress':dns||attached?.kind==='dns'?'dns':operate&&(vps||attached?.kind==='vps'||command&&!attached)?'vps':
  attached?.kind==='hosting'&&/نوشته|افزونه|برگه|پست|پوسته|\bplugin|blog post/.test(q)?'wordpress':null;
 if(!mode)return;
 const hostMode=mode==='wordpress'||mode==='laravel';
 const possible=items.filter(i=>hostMode?i.kind==='hosting'&&i.website:i.kind===mode);
 const id=q.match(/(?:هاست|سرویس|سرور|service|hosting|vps|server)\s*#?\s*([1-9]\d*)\b/)?.[1];
 const words=q.split(/[^a-z0-9.-]/).map(s=>s.replace(/\.$/,''));
 const exact=possible.filter(i=>words.includes((i.domain||i.name).toLowerCase()));
 const mine=/سایتم|هاستم|من|خودم|سرورم|وردپرسم|دامنه م|دامنم|\bmy\b|sunucum|sitem/.test(q);
 if(!attached&&!id&&!exact.length&&!mine&&!operate&&!file&&!/کن|بساز|بده|ایجاد|ویرایش|\b(add|delete|list|update|create|edit|show|install|ekle|sil)\b/.test(q))return;
 const unknown=words.some(w=>/^[a-z0-9.-]+\.[a-z]{2,}$/.test(w))&&!exact.length;
 if(!attached&&!id&&unknown&&mode!=='vps'&&!file)return {mode,key:'',kind:mode==='dns'?'dns':'hosting'};
 const matches=possible.filter(i=>(!selected||i.key===selected)&&(!id||i.key==='service-'+id)&&(!exact.length||exact.includes(i)));
 if(matches.length!==1)return {mode, key:'',kind:hostMode?'hosting':mode};
 return {mode,key:matches[0].key,kind:matches[0].kind};
}

export const wantsProject=(text:string)=>/لاراول|\blaravel\b/i.test(text)&&
 /پروژه|چند ?صفحه|کدنویسی|برنامه نویسی|کنترلر|مدل داده|دیتابیس|پایگاه داده|پنل|توسعه|محاسبه|فروشگاه|\b(project|app|controller|database|custom|blade|crud|dashboard|proje|uygulama)\b/i.test(text);

export function laravelFiles(message:string){
 const matches=message.replace(/\x60/g," ").matchAll(/(?:^|[\s"'(])((?:routes\/(?:web|api)\.php|app\/(?:[A-Za-z0-9_-]+\/){0,5}[A-Za-z0-9_-]+\.php|resources\/views\/(?:[A-Za-z0-9_-]+\/){0,5}[A-Za-z0-9_-]+\.blade\.php|resources\/css\/(?:[A-Za-z0-9_-]+\/){0,5}[A-Za-z0-9_-]+\.css|resources\/js\/(?:[A-Za-z0-9_-]+\/){0,5}[A-Za-z0-9_-]+\.(?:js|ts|vue)))(?=$|[\s"'),،.?!؟])/g);
 return Array.from(new Set(Array.from(matches,m=>m[1])));
}
export function laravelFile(message:string){
 const paths=laravelFiles(message);
 return paths.length===1?paths[0]:'';
}
