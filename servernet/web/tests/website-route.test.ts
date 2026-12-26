// SPDX-License-Identifier: AGPL-3.0-only
import test from 'node:test';
import assert from 'node:assert/strict';
import {websiteRoute} from '../src/website-route.ts';
const a={id:'service-1',target:'a.test'}, b={id:'service-2',target:'b.test'};
const live={id:'v1',state:'live',target:a.target};
for(const text of ['لاراول نصب کن','لاراول رو برام نصب کن','یه سایت با لاراول برام بساز','install Laravel','Laravel kur','یه سایت می‌خوام طراحی کنی'])
 test(text,()=>assert.equal(websiteRoute(text,[a,b],b.id,[])?.preferred,b.id));
for(const text of ['لاراول نصب نکن','چطور لاراول نصب کنم','how to install laravel','سایت نساز','آموزش نصب لاراول','قیمت هاست چنده؟','رمز من رو تغییر بده'])
 test(text,()=>assert.equal(websiteRoute(text,[a],'',[live]),undefined));
test('domain and id',()=>{
 assert.equal(websiteRoute('روی b.test لاراول نصب کن',[a,b],'',[])?.preferred,b.id);
 assert.equal(websiteRoute('روی هاست ۲ لاراول نصب کن',[a,b],'',[])?.preferred,b.id);
 assert.equal(websiteRoute('روی b.test لاراول نصب کن',[a],'',[])?.preferred,'');
 assert.equal(websiteRoute('روی b.test لاراول نصب کن',[a,b],a.id,[])?.preferred,'');
});
test('existing website',()=>{
 assert.equal(websiteRoute('رنگ سایتم رو تغییر بده',[a],'',[]),undefined);
 assert.equal(websiteRoute('اینجای سایتمو میخوام اینجوری کنم',[a],'',[]),undefined);
 assert.equal(websiteRoute('edit my style.css',[a],'',[])?.file,'style.css');
 assert.equal(websiteRoute('رنگ سایتم رو تغییر بده',[a,b],'',[]),undefined);
 assert.equal(websiteRoute('رنگ سایتم رو تغییر بده',[a,b],'',[live])?.previous,'v1');
 assert.equal(websiteRoute('edit my website index.php',[a],'',[]),undefined);
});
test('stores start in the builder and use the explicit destination',()=>{
 assert.equal(websiteRoute('یه فروشگاه آنلاین روی www.b.test بساز',[a,b],'',[])?.preferred,b.id);
});
test('simple Persian store request',()=>assert.equal(websiteRoute('یه فروشگاه درست کن',[a],'',[])?.preferred,a.id));
