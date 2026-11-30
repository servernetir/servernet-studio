// SPDX-License-Identifier: AGPL-3.0-only
import {useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent} from 'react';
import {Check, ChevronDown, Search, X} from 'lucide-react';
import {copy, workspaceCopy, type Locale} from './copy';
import {inferenceCopy} from './inference-copy';
import type {Model} from './catalog';
import {movePickerCursor, pickerMatches} from './model-picker-state';
import './model-picker.css';

const pickerCopy = {
  en: {choose: 'Choose a model', clear: 'Clear search'},
  fa: {choose: 'انتخاب مدل', clear: 'پاک کردن جستجو'},
  tr: {choose: 'Model seç', clear: 'Aramayı temizle'},
} satisfies Record<Locale, {choose: string; clear: string}>;

function composing(event: KeyboardEvent) {
  return event.nativeEvent.isComposing || event.keyCode === 229 || event.key === 'Process';
}

export function ModelPicker({locale, models, value, onChange, disabled = false}: {
  locale: Locale; models: readonly Model[]; value: string; onChange: (id: string) => void; disabled?: boolean;
}) {
  const t = pickerCopy[locale], w = workspaceCopy[locale], f = inferenceCopy[locale];
  const unavailable = disabled || !models.length;
  const selected = models.find(model => model.id === value);
  const label = selected?.label ?? (models.length ? t.choose : copy[locale].noModels);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const listId = useId();
  const [expanded, setExpanded] = useState(false);
  const [query, setQuery] = useState('');
  const [cursor, setCursor] = useState<string | null>(null);
  const open = expanded && !unavailable;
  const matches = useMemo(() => pickerMatches(models, query), [models, query]);
  const activeIndex = matches.findIndex(model => model.id === cursor);
  const index = activeIndex < 0 && matches.length ? 0 : activeIndex;
  const optionId = (position: number) => `${listId}-option-${position}`;

  function close(restoreFocus = false) {
    setExpanded(false);
    setQuery('');
    setCursor(null);
    if (restoreFocus) trigger.current?.focus();
  }

  function show(fromEnd = false) {
    if (unavailable) return;
    setQuery('');
    setCursor(selected?.id ?? movePickerCursor(models, null, fromEnd ? 'last' : 'first'));
    setExpanded(true);
  }

  function search(text: string) {
    setQuery(text);
    setCursor(pickerMatches(models, text)[0]?.id ?? null);
  }

  function choose(id: string) {
    if (unavailable || !models.some(model => model.id === id)) return;
    onChange(id);
    close(true);
  }

  useLayoutEffect(() => {
    if (open) input.current?.focus();
  }, [open]);

  useLayoutEffect(() => {
    if (open && index >= 0) {
      const item = list.current?.children.item(index) as HTMLElement | null;
      const scroll = list.current;
      if (item && scroll) {
        // Scroll the options only; never shift the workspace itself.
        const itemBounds = item.getBoundingClientRect(), listBounds = scroll.getBoundingClientRect();
        if (itemBounds.top < listBounds.top) scroll.scrollTop += itemBounds.top - listBounds.top;
        else if (itemBounds.bottom > listBounds.bottom) scroll.scrollTop += itemBounds.bottom - listBounds.bottom;
      }
    }
  }, [open, index, query]);

  useEffect(() => {
    if (unavailable && expanded) close();
  }, [unavailable, expanded]);

  useEffect(() => {
    if (!open) return;
    function outside(event: PointerEvent) {
      if (!root.current?.contains(event.target as Node)) close();
    }
    document.addEventListener('pointerdown', outside, true);
    return () => document.removeEventListener('pointerdown', outside, true);
  }, [open]);

  function navigate(event: KeyboardEvent<HTMLInputElement>) {
    if (composing(event)) return;
    const movement = event.key === 'ArrowDown' ? 'next' : event.key === 'ArrowUp' ? 'previous'
      : !query && event.key === 'Home' ? 'first' : !query && event.key === 'End' ? 'last' : null;
    if (movement) {
      if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
      event.preventDefault();
      setCursor(movePickerCursor(matches, matches[index]?.id ?? null, movement));
    } else if (event.key === 'Enter') {
      event.preventDefault();
      if (matches[index]) choose(matches[index].id);
    }
  }

  return <div className="model-selector" ref={root} onBlur={event => {
    if (open && event.relatedTarget && !root.current?.contains(event.relatedTarget as Node)) close();
  }} onKeyDown={event => {
    if (open && !composing(event) && event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      close(true);
    }
  }}>
    <button type="button" className="model-trigger" ref={trigger} disabled={unavailable}
      aria-label={`${f.model}: ${label}${selected ? `, ${selected.id}` : ''}`} title={selected ? `${label} · ${selected.id}` : label}
      aria-haspopup="listbox" aria-expanded={open}
      aria-controls={open ? listId : undefined} onClick={() => { if (open) close(true); else show(); }}
      onKeyDown={event => {
        if (!composing(event) && (event.key === 'ArrowDown' || event.key === 'ArrowUp')) {
          event.preventDefault();
          if (!open) show(event.key === 'ArrowUp'); else input.current?.focus();
        }
      }}>
      <span className="model-dot" aria-hidden="true"/>
      <span className="model-trigger-label" dir="auto">{label}</span>
      <ChevronDown size={15} className="model-trigger-chevron" aria-hidden="true"/>
    </button>
    {open && <div className="model-popup">
      <div className="model-picker-search">
        <Search size={16} aria-hidden="true"/>
        <input ref={input} role="combobox" type="text" value={query} dir="auto"
          aria-label={w.searchModels} placeholder={w.searchModels} aria-expanded="true" aria-autocomplete="list"
          aria-controls={listId} aria-activedescendant={index >= 0 ? optionId(index) : undefined}
          autoComplete="off" spellCheck={false} onChange={event => search(event.target.value)} onKeyDown={navigate}/>
        {query && <button type="button" className="model-search-clear" aria-label={t.clear} title={t.clear}
          onMouseDown={event => event.preventDefault()} onClick={() => {search(''); input.current?.focus();}}>
          <X size={15} aria-hidden="true"/>
        </button>}
      </div>
      <ul className="model-picker-options" role="listbox" id={listId} aria-label={f.model} ref={list}>
        {matches.map((model, position) => <li key={model.id} id={optionId(position)} role="option"
          aria-selected={model.id === value} data-active={position === index || undefined}
          className="model-picker-option" onMouseDown={event => event.preventDefault()} onClick={() => choose(model.id)}>
          <span className="model-option-text">
            <strong dir="auto">{model.label}</strong>
            <small dir="auto">{model.id}</small>
          </span>
          {model.id === value && <Check size={16} className="model-selected-check" aria-hidden="true"/>}
        </li>)}
      </ul>
      {!matches.length && <p role="status" className="model-picker-empty">{w.noResults}</p>}
    </div>}
  </div>;
}
