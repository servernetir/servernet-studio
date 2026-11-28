// SPDX-License-Identifier: AGPL-3.0-only
import assert from 'node:assert/strict';
import test from 'node:test';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {createServer} from 'vite';

test('pilot tab is opt-in and the separate ad card labels sponsorship in each locale', async () => {
  const server = await createServer({server:{middlewareMode:true,ws:false}, appType:'custom'});
  try {
    const {SponsorCard, adsTitle} = await server.ssrLoadModule('/src/ads.tsx');
    const {WorkspaceSidebar} = await server.ssrLoadModule('/src/workspace.tsx');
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
