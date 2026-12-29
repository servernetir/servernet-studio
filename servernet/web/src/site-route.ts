// SPDX-License-Identifier: AGPL-3.0-only
import {requestWork} from './work-route.ts';
import {websiteRoute} from './website-route.ts';

type Host = {id:string; target:string};
type Target = {key:string|null; domain:string|null};
type Version = {id:string; target?:string; preferred?:string; state:string};
type Item = {key:string; kind:string; name:string; status:string; domain?:string; website?:boolean};
type Block = 'choose'|'missing'|'unknown'|'loading'|'unavailable'|'changed';
const domain = (name:string) => name.toLowerCase().replace(/^www\./,'').replace(/\.$/,'');
const normalize = (text:string) => text.toLowerCase().replace(/ي/g,'ی').replace(/ك/g,'ک')
  .replace(/[۰-۹]/g,c=>String(c.charCodeAt(0)-1776)).replace(/[٠-٩]/g,c=>String(c.charCodeAt(0)-1632))
  .replace(/[\u200c\s]+/g,' ').trim();
const mentionsSite = /سایت|فروشگاهم|ورد ?پرس|هاستم|وبلاگم|لاراول|\b(site|website|homepage|wordpress|laravel|my store|my entire store|my shop|web site|sitem|sitemi|sitesi|hostingim)\b/;
const surface = /هدر|فوتر|صفحه اصلی|سربرگ|پاورقی|دکمه|منو|بنر|ناوبری|فرم تماس|\b(header|footer|home page|menu|hero|banner|contact form|menü|ana sayfa)\b/;
const inspect = /چه شکلی|چطوره|چطور است|باز کن|نشون بده|نمایش بده|بررسی|ایراد|مشکل|تحلیل|ارزیابی|بازبینی|مشاهده|چه وضع|چک کن|نگاه کن|نگاهی|نگاه بنداز|ببین|بخوان|بخون|پیشنهاد|نظرت|چه کاری|چه چیزی|چه چیزایی|محتواش چیه|\b(audit|analy[sz]e|inspect|review|assess|check|look at|read|evaluate|suggest|incele|kontrol et|analiz et)\b/;
const change = /تغییر بده|تغییرش بده|درست کن|بهتر کن|اصلاح کن|بهینه کن|رفع کن|بذار|بگذار|اضافه کن|ویرایش کن|جایگزین کن|طراحی کن|بازطراحی|بساز|(?:رنگ|سایز|اندازه|فونت|بزرگ|کوچک|کوچیک|آبی|قرمز|سبز|تیره|روشن|واکنش گرا|ریسپانسیو|مدرن|زیبا|حرفه ای|راست چین|شکیل|قشنگ|جذاب|موبایل|سریع|روان|درشت|بولد|پررنگ).{0,55}(?:کن|بشه|باشه)|\b(fix|improve|change|update|edit|add|replace|make|redesign|optimize|düzenle|değiştir|ekle|iyileştir)\b/;
const negative = /نکن|نمی ?خوا|تغییر نده|دست نزن|نذار|نساز|نخون|نخوان|بدون دسترسی|وصل نشو|فقط توضیح|آموزش|چطور|چگونه|مثال|راهنمایی|\b(how|example|explain|tutorial|do not|don't|never|yapma|nasıl|kurma)\b/;
const competing = /دی ان اس|رکورد|سرور(?!نت)|دامنه ام|میزبانی من|\b(vps|dns|record|rdns|sunucu|gpu)\b/;
const fileExt = /\.(html?|css|js|ts|vue|php|png|jpg|webp|svg|md|json|txt|zip|pdf|env)$/;
const forbiddenPath = /(?:^|[\s/])(?:\.env\b|wp-config\.php|\.ssh\b|\.\.\/)/;

export function resolveSite(text:string, items:Item[], hosts:Host[], versions:Version[], attached:string,
  focus:Target|null, pin:Target, state:string, pendingPin:boolean, builder:string) {
  const q = normalize(text);
  const target = focus ?? (pin.key ? pin : null);
  const remembered = target && hosts.find(h=>h.id===target.key && h.target===target.domain);
  const manual = attached && hosts.find(h=>h.id===attached);
  const home = manual || remembered || (!target && hosts.length===1 ? hosts[0] : undefined);
  const current = home?.id || '';
  const fallback = {current, account:'', block:undefined as Block|undefined, context:false, skip:false,
    task:undefined as ReturnType<typeof requestWork>, route:undefined as ReturnType<typeof websiteRoute>};
  if (!q) return fallback;
  const safe = items.filter(i=>i.kind!=='hosting' || hosts.some(h=>h.id===i.key));
  const task = requestWork(text,safe,attached);
  if (!builder && (task?.mode==='dns' || task?.mode==='vps' || competing.test(q)))
    return {...fallback,task};
  const viewOnly = inspect.test(q) && /تغییر نده|دست نزن|فقط بررسی|چطوره|چطور است|read only|without changes/.test(q)
    && !/بررسی نکن|نخون|نخوان|بدون دسترسی|وصل نشو|نمی ?خوا|don't|do not/.test(q);
  if (!builder && ((negative.test(q) && !viewOnly) || forbiddenPath.test(q))) return {...fallback,skip:true};
  const hostsInText = [...new Set((q.match(/[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z][a-z0-9-]{1,62}\b/g) || [])
    .filter(x=>!fileExt.test(x)).map(domain))];
  const ids = [...new Set([...q.matchAll(/(?:هاست|سرویس|hosting|service)\s*#?\s*([1-9]\d*)\b/g)].map(m=>'service-'+m[1]))];
  const named = !!(ids.length || hostsInText.length);
  const eligible = hosts.filter(h=>(!ids.length||ids.includes(h.id)) && (!hostsInText.length||hostsInText.includes(domain(h.target))));
  // A domain in the current request outranks a remembered preference. Never silently redirect a miss.
  const chosen = named ? (eligible.length===1 ? eligible[0] : undefined) : home;
  const key = chosen?.id || '';
  const canFollow = !!focus && /همون|همین|اینم|اونم|اینو|اونو|رنگش|اندازه ش|بزرگتر|کوچیکتر|ادامه بده|مدرن تر|زیباتر|\b(it|that|same|this too|renk)\b/.test(q);
  const about = mentionsSite.test(q) || surface.test(q) || hostsInText.length>0 || canFollow;
  const nonWeb = /ایمیل|نامه|ورد(?: |$)|رستوران|کافه|سند|رزومه|مقاله|پاورپوینت|فاکتور|اکسل|کاغذ|\b(word|documents?|e-?mail|resume|invoice|restaurant|pdf|spreadsheet|excel|powerpoint|e-posta|belge|restoran)\b/.test(q);
  if (!builder && !named && !mentionsSite.test(q) && nonWeb && !attached) return {...fallback,skip:true};
  if (!builder && !named && mentionsSite.test(q) && /دسترسی داری|دسترسی دارید|وصل شو|وصل هستی|سایت های من|سایت هام|کدوم سایتا|can you access|connect to my|my websites|are my sites connected/.test(q)) {
    if (state!=='ready') return {...fallback,block:state==='loading'?'loading' as const:'unavailable' as const};
    return {...fallback, account:/سایت های من|سایت هام|my websites|my sites/.test(q)?'group-hosting':current || 'group-hosting'};
  }
  if (!builder && !about && !focus && !attached && !named && task?.mode==='website'
      && !/صفحه (?:تماس|خدمات|درباره|محصول|فرود)|برگه|صفحات|سئو|وبلاگ|فروشگاه|landing page|contact page|services page|web page/.test(q))
    return {...fallback,skip:true};
  const review = about && inspect.test(q) && (viewOnly || !change.test(q)) && !/نصب|افزونه|پلاگین|\bplugin\b/.test(q);
  const route = websiteRoute(text, hosts, key, versions);
  const continuation = route?.previous && versions.some(v=>v.id===route.previous && v.state==='draft');
  const build = !!builder || !review && !!route && (!task || !!continuation || !!route.file);
  const edit = about && change.test(q) && !build;
  if (!task && !review && !edit && !build) return fallback;
  const result = {...fallback,current:key,context:true};
  const hasScope = !!(target||manual);
  const draftOnly = build && !named && !hasScope && (!hosts.length || !!continuation);
  if (state==='loading' || (!named && !manual && !focus && pendingPin)) return {...result,block:'loading' as const};
  if (state!=='ready' && !draftOnly) return {...result,block:'unavailable' as const};
  if (named && (!eligible.length || hostsInText.length>1 || ids.length>1 || manual && manual.id!==key))
    return {...result,block:'unknown' as const};
  if (!named && target && !remembered && !manual) return {...result,block:'changed' as const};
  if (!key && !draftOnly) return {...result,block:(!hosts.length?'missing':'choose') as Block};
  if (build) return {...result,route:route && {...route,preferred:route.preferred || key || undefined}};
  const mode = review ? 'inspect' : task?.mode ?? 'website';
  return {...result,task:{mode,key,kind:'hosting'}};
}
