// SPDX-License-Identifier: AGPL-3.0-only
import assert from 'node:assert/strict';
import test from 'node:test';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {createServer} from 'vite';

test('advertiser link is scoped to an enabled web session and fixed console origin', async () => {
  const server = await createServer({server: {middlewareMode: true, ws: false}, appType: 'custom'});
  try {
    const {WorkspaceSidebar} = await server.ssrLoadModule('/src/workspace.tsx');
    for (const locale of ['fa', 'en', 'tr']) {
      const prefix = locale === 'fa' ? '' : '/' + locale;
      const url = 'https://console.servernet.cloud' + prefix + '/account/studio/chatgpt-ads';
      const render = (flag: unknown, web: boolean, pilot = false) => renderToStaticMarkup(
        React.createElement(WorkspaceSidebar, {
          locale, view: 'chat', chats: [], adsPilot: pilot, hostedWeb: web,
          account: {
            customer: {name: 'Demo'}, wallet: {available: 0, reserved: 0},
            display: {native: false, eur_rate_irt: null, chatgpt_ads: flag},
          },
        }),
      );
      for (const invalid of [undefined, false, 1, 'true', 'https://example.org']) {
        assert.ok(!render(invalid, true, true).includes('chatgpt-ads'));
      }
      assert.ok(!render(true, false).includes('chatgpt-ads'));
      for (const pilot of [true, false]) {
        const html = render(true, true, pilot);
        assert.ok(html.includes('href="' + url + '" target="_blank" rel="noopener noreferrer"'));
        assert.ok(html.includes('ChatGPT'));
      }
    }
  } finally { await server.close(); }
});
