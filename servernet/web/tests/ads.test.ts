// SPDX-License-Identifier: AGPL-3.0-only
import assert from 'node:assert/strict';
import test from 'node:test';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {createServer} from 'vite';

test('pilot tab is opt-in and the separate ad card labels sponsorship in each locale', async () => {
  const server = await createServer({server:{middlewareMode:true,ws:false}, appType:'custom'});
  try {
    const {SponsorCard, adsTitle, sum, csvCell} = await server.ssrLoadModule('/src/ads.tsx');
    const {WorkspaceSidebar} = await server.ssrLoadModule('/src/workspace.tsx');
    assert.equal(csvCell(' =SUM(2,2)'), '"\' =SUM(2,2)"');
    assert.equal(csvCell('one"two'), '"one""two"');
    assert.deepEqual(sum([{impressions:4,clicks:1,simulated_irt:200},{impressions:6,clicks:1,simulated_irt:200}]),{impressions:10,clicks:2,cost:400,ctr:20});
    const {AdsEntry}=await server.ssrLoadModule('/src/ads-entry.tsx');
    for(const lang of ['fa','en','tr','ar','az','fr','ru']){
      Object.defineProperty(globalThis,'location',{configurable:true,value:{pathname:'/ads',search:'?lang='+lang}});
      try {
        const html=renderToStaticMarkup(React.createElement(AdsEntry,{locale:'en',error:''}));
        assert.ok(html.includes('lang="'+lang+'"')&&html.includes('type="range"')&&!html.includes('undefined'));
      } finally {Reflect.deleteProperty(globalThis,'location');}
    }
    const item = {sponsor:'<script>', copy:'Pilot GPU ad', cta:'GPU', destination:'https://servernet.cloud/gpu', receipt:'1'.repeat(32)};
    for (const [locale,label] of Object.entries({fa:'تبلیغ • اسپانسر', en:'Ad · Sponsored', tr:'Reklam · Sponsorlu'})) {
      const card = renderToStaticMarkup(React.createElement(SponsorCard,{ad:item,locale,csrf:'not-rendered'}));
      assert.ok(card.startsWith('<aside'));
      assert.ok(card.includes(label));
      assert.ok(card.includes('rel="sponsored noopener noreferrer"'));
      assert.ok(card.includes('&lt;script&gt;'));
      assert.ok(!card.includes(item.receipt) && !card.includes('not-rendered'));
      const props={brand:null,installControl:null,locale,view:'chat',open:false,collapsed:false,chats:[],active:'',account:null,busy:false,
        withinProject:false,close:()=>{},navigate:()=>{},fresh:()=>{},openChat:()=>{},refreshBalance:()=>{},logout:()=>{}};
      assert.ok(renderToStaticMarkup(React.createElement(WorkspaceSidebar,{...props,adsPilot:true})).includes(adsTitle[locale]));
      assert.ok(!renderToStaticMarkup(React.createElement(WorkspaceSidebar,{...props,adsPilot:false})).includes(adsTitle[locale]));
    }
  } finally {await server.close();}
});

test('Persian reports and schedules use the same Tehran day across Nowruz',async()=>{
  const server=await createServer({server:{middlewareMode:true,ws:false},appType:'custom'});
  try{
    const {shamsi,monthGrid,tehran,epoch,PersianPicker}=await server.ssrLoadModule('/src/jalali-picker.tsx');
    assert.equal(shamsi('2025-03-20'),'۱۴۰۳/۱۲/۳۰');
    assert.equal(shamsi('2025-03-21'),'۱۴۰۴/۰۱/۰۱');
    assert.equal(monthGrid('2025-03-01').days.length,30);
    assert.equal(monthGrid('2026-03-07').days.length,29);
    const spring=monthGrid('2026-03-21');
    assert.equal(spring.days.length,31);
    assert.equal(spring.blanks,0);
    assert.equal(spring.next,'2026-04-21');
    assert.equal(epoch('2026-03-21',0,1)*1000,Date.parse('2026-03-20T20:31:00Z'));
    assert.deepEqual(tehran(Date.parse('2026-03-20T20:31:00Z')),{date:'2026-03-21',h:0,m:1});
    const form=renderToStaticMarkup(React.createElement(PersianPicker,{label:'شروع',name:'starts',initial:epoch('2026-03-21',0,1),today:'2026-03-21'}));
    assert.ok(form.includes('۱۴۰۵/۰۱/۰۱')&&form.includes('۰۰:۰۱')&&form.includes('فروردین')&&form.includes('ساعت تهران'));
    assert.ok(!form.includes('type="date'));
  }finally{await server.close();}
});
