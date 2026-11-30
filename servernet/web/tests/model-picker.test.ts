// SPDX-License-Identifier: AGPL-3.0-only
import assert from 'node:assert/strict';
import test from 'node:test';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {createServer} from 'vite';
import {readModels, supportsStudio} from '../src/catalog.ts';
import {movePickerCursor, pickerMatches} from '../src/model-picker-state.ts';

const models = readModels({data: [
  {id: 'or-gpt-4.1-mini', name: 'OpenAI GPT-4.1 Mini', owned_by: 'OpenAI', category: 'chat'},
  {id: 'di-gpt-4.1-mini', name: 'GPT 4.1 Mini', category: 'chat'},
  {id: 'google/gemini-3-pro', name: 'Google Gemini 3 Pro', provider: 'Google', category: 'chat'},
  {id: 'model-image', name: 'Image 2', category: 'image', studio: {native_access: true, fields: [{name: 'prompt', type: 'string', required: true}]}},
  {id: 'model-embed', name: 'Embed', category: 'embedding'},
]}).filter(supportsStudio);
const ids = (query: string) => pickerMatches(models, query).map(model => model.id);

test('model picker filters names, exact variants and available public provider attributes', () => {
  assert.deepEqual(ids('GPT 4.1 MINI'), ['di-gpt-4.1-mini','or-gpt-4.1-mini']);
  assert.deepEqual(ids('  or-gpt-4.1-mini '), ['or-gpt-4.1-mini']);
  assert.deepEqual(ids('openai'), ['or-gpt-4.1-mini']);
  assert.deepEqual(ids('gemini google'), ['google/gemini-3-pro']);
  assert.deepEqual(ids('GPT ۴.۱ mını'), ['di-gpt-4.1-mini','or-gpt-4.1-mini']);
  assert.deepEqual(ids('gpt ٤.١'), ['di-gpt-4.1-mini','or-gpt-4.1-mini']);
  assert.deepEqual(ids('image'), ['model-image']);
  assert.deepEqual(ids('embed'), []);
  assert.deepEqual(ids('  '), models.map(model => model.id));
  assert.deepEqual(ids('not-a-model'), []);
  const localized = readModels({data: [{id: 'local-model', name: 'مدل کیفی', category: 'chat'}]});
  assert.deepEqual(pickerMatches(localized, 'كيفي').map(model => model.id), ['local-model']);
});

test('keyboard cursor wraps and never alters the current billable model or model IDs', () => {
  const original = models.map(model => model.id);
  const matches = pickerMatches(models, 'gpt');
  const [first,last] = matches.map(model => model.id);
  assert.equal(movePickerCursor(matches, null, 'next'), first);
  assert.equal(movePickerCursor(matches, null, 'previous'), last);
  assert.equal(movePickerCursor(matches, first, 'next'), last);
  assert.equal(movePickerCursor(matches, last, 'next'), first);
  assert.equal(movePickerCursor(matches, first, 'previous'), last);
  assert.equal(movePickerCursor(matches, last, 'first'), first);
  assert.equal(movePickerCursor(matches, first, 'last'), last);
  assert.equal(movePickerCursor([], first, 'next'), null);
  assert.equal(movePickerCursor(matches, 'filtered-out-id', 'next'), first);
  assert.deepEqual(models.map(model => model.id), original);
});

test('closed model picker exposes the selected variant and disabled state in every Studio locale', async () => {
  const server = await createServer({server: {middlewareMode: true, hmr: false, ws: false}, appType: 'custom'});
  try {
    const {ModelPicker} = await server.ssrLoadModule('/src/model-picker.tsx');
    const {copy} = await server.ssrLoadModule('/src/copy.ts');
    const {inferenceCopy} = await server.ssrLoadModule('/src/inference-copy.ts');
    for (const locale of ['en', 'fa', 'tr']) {
      const props = {locale, models, value: 'or-gpt-4.1-mini', onChange: () => assert.fail('Rendering must not select a model')};
      const html = renderToStaticMarkup(React.createElement(ModelPicker, props));
      assert.ok(html.includes('aria-haspopup="listbox"'));
      assert.ok(html.includes('aria-expanded="false"'));
      assert.ok(html.includes(`aria-label="${inferenceCopy[locale].model}: GPT 4.1 Mini, or-gpt-4.1-mini"`));
      assert.ok(!html.includes('<select'));
      assert.ok(!html.includes('role="combobox"'));
      assert.ok(!html.includes('disabled=""'));
      assert.ok(renderToStaticMarkup(React.createElement(ModelPicker, {...props, disabled: true})).includes('disabled=""'));
      const empty = renderToStaticMarkup(React.createElement(ModelPicker, {...props, models: [], value: ''}));
      assert.ok(empty.includes('disabled=""'));
      assert.ok(empty.includes(copy[locale].noModels));
    }
  } finally { await server.close(); }
});
