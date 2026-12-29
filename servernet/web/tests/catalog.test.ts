// SPDX-License-Identifier: AGPL-3.0-only
import assert from 'node:assert/strict';
import test from 'node:test';
import {defaultChatModel, filterModels, readModels, supportsStudio} from '../src/catalog.ts';

test('shared catalogue retains input-only operations and exact variant IDs in name order', () => {
  const models = readModels({data: [
    {id:'or-z', name:'Zeta', category:'chat'},
    {id:'di-v2', name:'Vector 2', category:'embedding'},
    {id:'or-v10', name:'Vector 10', category:'embedding'},
    {id:'rank', name:'Alpha', category:'rerank'},
    {id:'di-z', name:'Zeta', category:'chat'},
  ]});
  assert.deepEqual(models.map(model => model.id), ['rank','di-v2','or-v10','di-z','or-z']);
  assert.equal(models.filter(model => model.label === 'Zeta').length, 2);
  assert.deepEqual(filterModels(models, ' VECTOR ', 'embedding').map(model => model.id), ['di-v2','or-v10']);
  assert.deepEqual(filterModels(models, 'di-v2').map(model => model.id), ['di-v2']);
  assert.equal(filterModels(models, '', 'rerank').length, 1);
  assert.equal(supportsStudio(models[0]), false);
  assert.equal(supportsStudio(models[1]), false);
  assert.equal(supportsStudio(models[3]), true);
});

test('new chats prefer the exact interactive GPT-6.3 Astra slug without reordering the picker', () => {
  const id = 'or-openaigpt-63-astra-be08f0ee0a';
  const models = readModels({data: [
    {id: 'alpha', name: 'Alpha'},
    {id: 'studio-free-chat', name: 'Free Chat', free: true},
    {id: 'or-openaigpt-63-astrabatch-1b92f7d07e', name: 'OpenAI: GPT-6.3 Astra (batch)'},
    {id, name: 'OpenAI: GPT-6.3 Astra'},
  ]});
  assert.equal(defaultChatModel(models), id);
  assert.equal(models[0].id, 'alpha');
  assert.equal(defaultChatModel(models.filter(m => m.id !== id)), 'studio-free-chat');
});

test('use only an available chat ID and never infer identity from display text', () => {
  const data = [
    {id: 'or-openaigpt-63-astra-be08f0ee0a', category: 'image' as const},
    {id: 'openai/gpt-6.3-astra:batch', name: 'OpenAI: GPT-6.3 Astra (batch)'},
    {id: 'first', name: 'Alpha'},
    {id: 'other', name: 'OpenAI: GPT-6.3 Astra'},
  ];
  assert.equal(defaultChatModel(readModels({data})), 'first');
  for (const id of ['gpt-6.3-astra', 'openai/gpt-6.3-astra']) {
    assert.equal(defaultChatModel(readModels({data: [...data, {id}]})), id);
  }
  assert.equal(defaultChatModel(readModels({data: [data[0]]})), '');
  assert.equal(defaultChatModel([]), '');
});
