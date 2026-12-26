// SPDX-License-Identifier: AGPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {requestWork,wantsProject,laravelFile,laravelFiles} from '../src/work-route.ts';
const hosting={key:'service-1',kind:'hosting',website:true,name:'host',domain:'shop.test'};
const dns={key:'dns-2',kind:'dns',name:'shop.test'};
const vps={key:'service-3',kind:'vps',name:'server'};
const all=[hosting,dns,vps];
test('route only to the named service and correct type',()=>{
 assert.equal(requestWork('وردپرس shop.test رو بررسی کن',all,'')?.key,hosting.key);
 assert.equal(requestWork('رکورد A دامنه shop.test را اضافه کن',all,'')?.key,dns.key);
 assert.equal(requestWork('سرور ۳ رو خاموش کن',all,'')?.key,vps.key);
 assert.equal(requestWork('restart my VPS',[...all,{...vps,key:'service-4'}],'')?.key,'');
 assert.equal(requestWork('how to restart a VPS',all,''),undefined);
 assert.ok(wantsProject('یک پروژه لاراول برام بساز'));
 assert.ok(!wantsProject('لاراول نصب کن'));
});
test('guest commands and existing Laravel files route independently of new project creation',()=>{
 for (const q of ['روی VPS من دستور uptime رو اجرا کن','df -h / روی سرور من اجرا کن','check disk space on my VPS'])
  assert.equal(requestWork(q,all,'')?.mode,'vps');
 assert.equal(requestWork('پروژه لاراول موجود رو ویرایش کن',all,'')?.mode,'laravel');
 assert.equal(requestWork('یک سایت تازه با لاراول بساز',all,''),undefined);
 assert.equal(requestWork('روی وردپرسم افزونه classic-editor نصب کن',all,'')?.mode,'wordpress');
 assert.equal(laravelFile('در فایل app/Http/Controllers/Workshop.php تغییر بده'),'app/Http/Controllers/Workshop.php');
 assert.equal(laravelFile('Edit resources/views/home.blade.php'),'resources/views/home.blade.php');
 assert.equal(laravelFile('routes/web.php and routes/api.php'),'');
 assert.equal(laravelFile('../routes/web.php'),'');
});

test('batch paths, ZIP plugins and service operations',()=>{
 const message='در لاراول routes/web.php و resources/js/app.ts و resources/css/site.css و routes/web.php را اصلاح کن';
 assert.deepEqual(laravelFiles(message),['routes/web.php','resources/js/app.ts','resources/css/site.css']);
 assert.deepEqual(laravelFiles('app/../.env ../resources/css/a.css /app/a.php'),[]);
 assert.equal(requestWork(message,all,'')?.key,hosting.key);
 assert.equal(requestWork('افزونه ZIP وردپرس را نصب کن',all,'')?.mode,'wordpress');
 assert.equal(requestWork('systemctl restart nginx',all,'')?.key,vps.key);
});

test('natural edits discover the actual site, never guess a different service',()=>{
 const both=[...all,{...hosting,key:'service-5',domain:'blog.test'}];
 for(const q of ['رنگ فوتر سایتم رو آبی کن','تو صفحه اصلی سایتم یه دکمه تماس بذار','صفحه خدمات را بساز','به سایتم فرم تماس اضافه کن','در وردپرس برگه درباره ما را ویرایش کن','اینجای سایتمو میخوام اینجوری کنم','change the footer on my website','sitem menü değiştir'])
  assert.deepEqual(requestWork(q,all,''),{mode:'website',key:hosting.key,kind:'hosting'},q);
 assert.equal(requestWork('فوتر رو عوض کن',both,'')?.key,'');
 assert.equal(requestWork('رنگ فوتر https://www.shop.test رو عوض کن',both,'')?.key,hosting.key);
 assert.equal(requestWork('رنگ فوتر blog.test رو عوض کن',both,hosting.key)?.key,'');
 assert.equal(requestWork('فوتر other.test رو عوض کن',both,hosting.key)?.key,'');
 assert.equal(requestWork('تغییر نده فقط توضیح بده چطور منو رو عوض کنم',all,''),undefined);
 assert.equal(requestWork('یه سایت با لاراول طراحی کن',all,''),undefined);
 assert.equal(requestWork('یه فروشگاه آنلاین بساز',all,''),undefined);
 assert.equal(requestWork('وردپرس افزونه نصب کن',all,'')?.mode,'wordpress');
 assert.ok(wantsProject('یه فروشگاه آنلاین بساز'));
});
test('store builds and existing shop edits stay separate',()=>{
 assert.ok(wantsProject('یه فروشگاه بساز'));
 assert.equal(requestWork('یه فروشگاه درست کن',all,''),undefined);
 assert.equal(requestWork('قیمت فروشگاهم رو تغییر بده',all,'')?.mode,'website');
});
