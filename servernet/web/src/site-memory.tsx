// SPDX-License-Identifier: AGPL-3.0-only
import {useCallback, useId, useLayoutEffect, useMemo, useRef, useState} from 'react';
import {Bookmark, BookmarkCheck, ChevronDown, Globe, RefreshCw, X} from 'lucide-react';
import type {Locale} from './copy';
import type {Site} from './sites';
import './site-memory.css';

type Pin = {key:string|null; domain:string|null; note:string};
type State = 'idle'|'loading'|'ready'|'error';
const empty: Pin = {key:null, domain:null, note:''};
const endpoint = '/api/site-memory';

function readPin(data: Pin): Pin {
  if (data.key === null && data.domain === null && data.note === '') return empty;
  if (typeof data.key !== 'string' || !/^service-[1-9][0-9]{0,17}$/.test(data.key)
    || typeof data.domain !== 'string' || !data.domain || typeof data.note !== 'string'
    || Array.from(data.note).length > 500) throw new Error('Invalid memory response');
  return {key:data.key, domain:data.domain, note:data.note};
}

export function useSiteMemory(signed:boolean, csrf:string, projectId:string|null, enabled:boolean) {
  // Identity changes synchronously, before any old request can update the new conversation.
  const scope = useMemo(() => ({}), [signed, csrf, projectId, enabled]);
  const active = signed && !!csrf && enabled;
  const [version, reload] = useState(0);
  const [result, set] = useState<{scope:object; state:State; pin:Pin}>();
  const pending = useRef<AbortController|null>(null);
  const current = useRef<object|null>(null);
  useLayoutEffect(() => {
    if (!active) {
      set(undefined);
      return;
    }
    const controller = new AbortController();
    current.current = scope;
    pending.current = controller;
    set({scope, state:'loading', pin:empty});
    const url = endpoint + (projectId === null ? '' : '?project_id=' + encodeURIComponent(projectId));
    fetch(url, {cache:'no-store', signal:controller.signal, redirect:'error'})
      .then(async response => {
        if (!response.ok) throw new Error();
        const pin = readPin(await response.json());
        if (!controller.signal.aborted) set({scope, state:'ready', pin});
      }).catch(() => {
        if (!controller.signal.aborted) set({scope, state:'error', pin:empty});
      });
    return () => {
      current.current = null;
      pending.current?.abort();
      pending.current = null;
    };
  }, [scope, active, projectId, version]);

  const save = useCallback(async (key:string|null, domain:string|null, note:string) => {
    if (!active || current.current !== scope) throw new Error('Scope changed');
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    const value = key === null ? empty : readPin({key, domain, note:note.trim()});
    const response = await fetch(endpoint, {method:'POST', cache:'no-store', redirect:'error',
      headers:{'Content-Type':'application/json','X-CSRF-Token':csrf}, signal:controller.signal,
      body:JSON.stringify({project_id:projectId, ...value})});
    if (!response.ok) throw new Error(String(response.status));
    const pin = response.status === 204 ? value : readPin(await response.json());
    if (controller.signal.aborted || current.current !== scope || pin.key !== value.key || pin.domain !== value.domain)
      throw new Error('Site changed');
    set({scope, state:'ready', pin});
  }, [scope, active, csrf, projectId]);
  const refresh = useCallback(() => reload(n => n + 1), []);
  const state:State = !active ? 'idle' : result?.scope === scope ? result.state : 'loading';
  return {pin:state === 'ready' ? result!.pin : empty, state, save, refresh};
}

const copy = {
  fa:{
    linked:'اتصال خودکار، بدون رمز', choose:'سایت این گفت‌وگو', sites:'انتخاب از بین {n} سایت',
    memory:'حافظهٔ سایت', saved:'در حافظه', close:'بستن', retry:'تلاش دوباره', unavailable:'حافظه در دسترس نیست',
    project:'فقط برای گفت‌وگوهای این پروژه', personal:'فقط برای گفت‌وگوهای خارج از پروژه‌ها',
    target:'سایت پیش‌فرض', pick:'یک سایت انتخاب کنید', note:'ترجیحات شما (اختیاری)',
    example:'مثلاً متن‌ها فارسی و لحن صمیمی باشد. رنگ اصلی برند سبز است.',
    help:'این یادداشت فقط برای کار روی همین سایت به مدل فرستاده می‌شود. رمز یا کلید دسترسی ننویسید.',
    save:'ذخیره در حافظه', clear:'پاک کردن حافظه', failed:'ذخیره تأیید نشد. دوباره تلاش کنید.',
    sensitive:'اطلاعات حساس را از یادداشت حذف کنید.', replace:'با ذخیره، سایت و یادداشت پیشین جایگزین می‌شوند.',
  },
  en:{
    linked:'Auto-linked, no password needed', choose:'Site for this chat', sites:'Choose from {n} sites',
    memory:'Site memory', saved:'Remembered', close:'Close', retry:'Try again', unavailable:'Memory unavailable',
    project:'Only for chats in this project', personal:'Only for chats outside projects',
    target:'Default website', pick:'Choose a website', note:'Preferences (optional)',
    example:'Use a friendly tone and our brand green for primary buttons.',
    help:'The model gets this note only for work on this site. Leave out passwords and access keys.',
    save:'Save to memory', clear:'Clear memory', failed:'Could not confirm the change. Try again.',
    sensitive:'Remove sensitive information from your note.', replace:'Saving will replace the previous site and note.',
  },
  tr:{
    linked:'Şifresiz otomatik bağlantı', choose:'Bu sohbetin sitesi', sites:'{n} site arasından seç',
    memory:'Site hafızası', saved:'Kayıtlı', close:'Kapat', retry:'Tekrar dene', unavailable:'Hafızaya erişilemiyor',
    project:'Yalnızca bu projedeki sohbetler için', personal:'Yalnızca proje dışındaki sohbetler için',
    target:'Varsayılan site', pick:'Bir site seçin', note:'Tercihleriniz (isteğe bağlı)',
    example:'Samimi bir dil kullan. Ana düğmeler markamızın yeşil tonunda olsun.',
    help:'Bu not modele yalnızca bu sitedeki işler için gönderilir. Şifre veya erişim anahtarı yazmayın.',
    save:'Hafızaya kaydet', clear:'Hafızayı temizle', failed:'Değişiklik doğrulanamadı. Tekrar deneyin.',
    sensitive:'Hassas bilgileri nottan kaldırın.', replace:'Kaydettiğinizde önceki site ve not değiştirilecek.',
  },
};

type Props = {
  locale:Locale; memory:ReturnType<typeof useSiteMemory>; hosts:Site[]; current?:string|null;
  choose:(key:string)=>void; disabled:boolean; project:boolean;
};

export function SiteMemory(props:Props) {
  const {locale,memory,hosts,current,choose,disabled} = props;
  const [editor, edit] = useState<{save:typeof memory.save}|null>(null);
  const t = copy[locale];
  const saved = hosts.find(host => host.id === memory.pin.key && host.target === memory.pin.domain);
  const active = hosts.find(host => host.id === current) ?? saved ?? (hosts.length === 1 ? hosts[0] : undefined);
  const title = active?.target ?? t.sites.replace('{n}', new Intl.NumberFormat(locale).format(hosts.length));
  if (!hosts.length) return null;
  return <div className="sn-site-bar">
    <label className="sn-site-picker" title={title + ' · ' + t.linked}>
      <span className="sn-site-dot" aria-hidden="true"/>
      <bdi dir={active?'ltr':'auto'}>{title}</bdi>
      <ChevronDown size={14} aria-hidden="true"/>
      <select className="sn-site-select" aria-label={t.choose} disabled={disabled}
        value={active?.id ?? ''} onChange={event => choose(event.target.value)}>
        {!active && <option value="" disabled>{title}</option>}
        {hosts.map(h => <option key={h.id} value={h.id} dir="ltr">{h.target}</option>)}
      </select>
    </label>
    <span className="sn-site-link">{t.linked}</span>
    {memory.state === 'error'
      ? <button className="sn-site-retry" type="button" disabled={disabled} onClick={memory.refresh}
          aria-label={t.unavailable + ' · ' + t.retry} title={t.unavailable}><RefreshCw size={14}/>{t.retry}</button>
      : <button className="sn-site-memory" type="button" aria-haspopup="dialog" disabled={disabled || memory.state !== 'ready'}
          title={saved ? t.saved + ' · ' + saved.target : t.memory} onClick={() => edit({save:memory.save})}>
          {saved ? <BookmarkCheck size={15} aria-label={t.saved}/> : <Bookmark size={15} aria-hidden="true"/>}{t.memory}
        </button>}
    {editor?.save === memory.save && memory.state === 'ready' && !disabled &&
      <Editor {...props} initial={saved ?? active} close={() => edit(null)}/>}
  </div>;
}

function Editor({locale,memory,hosts,initial,choose,project,close}:Props & {initial?:Site;close:()=>void}) {
  const t = copy[locale], title = useId(), help = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const [site, setSite] = useState(initial);
  const [note, setNote] = useState(initial?.id === memory.pin.key && initial?.target === memory.pin.domain ? memory.pin.note : '');
  const [saving, setSaving] = useState(false);
  const [error,setError] = useState('');
  const valid = !!site && hosts.some(h => h.id === site.id && h.target === site.target);
  useLayoutEffect(() => {
    const node = dialog.current!;
    node.showModal();
    return () => node.close();
  }, []);
  async function submit(clear:boolean) {
    if (saving || (!clear && !valid)) return;
    setSaving(true);
    setError('');
    try {
      if (clear) await memory.save(null,null,'');
      else await memory.save(site!.id,site!.target,note);
      if (!dialog.current?.open) return;
      close();
      if (!clear) choose(site!.id);
    } catch (reason) {
      setError(reason instanceof Error && reason.message === '422' ? t.sensitive : t.failed);
      setSaving(false);
    }
  }
  return <dialog className="sn-site-dialog" aria-labelledby={title} ref={dialog} aria-busy={saving}
    onCancel={event => {event.preventDefault(); if (!saving) close();}}>
    <header>
      <span className="sn-site-emblem"><Globe size={20}/></span>
      <div><h2 id={title}>{t.memory}</h2><p>{project?t.project:t.personal}</p></div>
      <button type="button" aria-label={t.close} onClick={close} disabled={saving}><X size={18}/></button>
    </header>
    <label>{t.target}
      <select className="sn-site-target" value={valid ? site!.id : ''} disabled={saving} onChange={event => {
        const next = hosts.find(h => h.id === event.target.value);
        setSite(next);
        setNote(next && next.id === memory.pin.key && next.target === memory.pin.domain ? memory.pin.note : '');
        setError('');
      }}>
        <option value="" disabled>{t.pick}</option>
        {hosts.map(h => <option key={h.id} value={h.id} dir="ltr">{h.target}</option>)}
      </select>
    </label>
    <label><span>{t.note}<small dir="ltr">{note.length} / 500</small></span>
      <textarea className="sn-site-note" value={note} rows={3} dir="auto" maxLength={500} autoComplete="off"
        placeholder={t.example} aria-describedby={help} disabled={!valid || saving} onChange={e => setNote(e.target.value)}/>
    </label>
    <p id={help}>{t.help}</p>
    {memory.pin.key && memory.pin.key !== site?.id && <p className="sn-site-replace">{t.replace}</p>}
    {error && <p role="alert">{error}</p>}
    <footer>
      {memory.pin.key && <button className="sn-site-clear" type="button" disabled={saving} onClick={() => void submit(true)}>{t.clear}</button>}
      <button className="sn-site-save" type="button" disabled={!valid || saving} onClick={() => void submit(false)}>
        <BookmarkCheck size={16}/>{t.save}
      </button>
    </footer>
  </dialog>;
}
