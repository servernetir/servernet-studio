// SPDX-License-Identifier: AGPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {resolveSite} from '../src/site-route.ts';
const hosts=[{id:'service-3',target:'shop.test'},{id:'service-4',target:'blog.test'}];
const pin={key:'service-3',domain:'shop.test'},empty={key:null,domain:null};
const run=(q:string,n=2,p=empty as {key:string|null;domain:string|null},state='ready')=>{
 const available=hosts.slice(0,n);
 return resolveSite(q,available.map(h=>({key:h.id,domain:h.target,name:'Site',kind:'hosting',status:'active',website:true})),available,[],'',null,p,state,false,'');
};
test('single and pinned site work never attach to ordinary chat',()=>{
 for (const q of ['هدر سایتم رو آبی کن','فوتر رو عوض کن','change my website header','sitem menü değiştir']) {
   assert.equal(run(q,1).task?.mode,'website',q);
   assert.equal(run(q).block,'choose');
   assert.equal(run(q,2,pin).task?.key,pin.key);
 }
 for (const q of ['سایتم رو بررسی کن','review my site','sitemi incele']) assert.equal(run(q,1).task?.mode,'inspect');
 for (const q of ['سلام','چطور سایتم را بهتر کنم','How can I change my site?','Explain how to add a header','Do not change my site','write me an email']) assert.equal(run(q,2,pin).context,false);
 assert.equal(run('یه سایت با لاراول بساز',2,pin).route?.preferred,pin.key);
});
test('unknown, ambiguous and stale destinations are blocked before inference',()=>{
 assert.equal(run('فوتر رو عوض کن',1,empty,'loading').block,'loading');
 assert.equal(run('فوتر رو عوض کن',0).block,'missing');
 assert.equal(run('فوتر رو عوض کن',1,{...pin,domain:'old.test'}).block,'changed');
 assert.equal(run('edit the header of www.blog.test',2,pin).task?.key,'service-4');
 assert.equal(run('سرویس ۴ فوتر را عوض کن',2,pin).task?.key,'service-4');
 for(const q of ['change the header on shop.test and blog.test','change the header on other.test','روی هاست ۹ سایتم رو ویرایش کن','change footer on https://shop.test.bad/','وردپرس روی other.test نصب کن'])
   assert.equal(run(q,2,pin).block,'unknown',q);
});

test('distinguish access and read-only questions from actual edits and ordinary writing',()=>{
  for (const q of ['سایتم چطوره؟','وضعیت سایتم چطوره؟','میخوام سایتمو ببینی','تغییر نده فقط سایتمو بررسی کن'])
    assert.equal(run(q,1).task?.mode,'inspect',q);
  for (const q of ['یه مقاله درباره هوش مصنوعی بنویس','یک صفحه نامه برای من بنویس','سایتمو بررسی نکن','چطور وردپرس نصب کنم؟'])
    assert.equal(run(q,1).context,false,q);
  assert.equal(run('آیا به سایتم دسترسی داری؟',1).account,pin.key);
  assert.equal(run('سایت های من رو نشون بده',2).account,'group-hosting');
});

test('no account context for non-site tasks and unrelated access questions',()=>{
 for (const q of ['Can you access the internet?','به اینترنت دسترسی داری؟','Please fix the header of my Word document','برای ایمیل من یک هدر بنویس','یک منو برای رستوران بنویس']){
   const pick=run(q,1,pin);
   assert.equal(pick.account,'',q);
   assert.equal(pick.context,false,q);
 }
});
