// SPDX-License-Identifier: AGPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {requestWork,wantsProject} from '../src/work-route.ts';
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