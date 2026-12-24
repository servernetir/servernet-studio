// SPDX-License-Identifier: AGPL-3.0-only
import {useEffect, useLayoutEffect, useRef, useState, type ReactNode} from 'react';
import {Check, Globe, Plus, ShieldCheck, Undo2, X} from 'lucide-react';
import type {Locale} from './copy';
import {connectorCopy} from './connector-copy';
import {siteCopy} from './site-copy';
import './sites.css';

const kinds = ['wordpress', 'webdisk', 'sftp'] as const;
export type SiteKind = typeof kinds[number];
export type Site = {id:string; kind:SiteKind; name:string; target:string};
export type Attachment = Site & {resource:string; title:string};
type State = 'review'|'checking'|'applied'|'undone'|'stale'|'expired'|'failed'|'unknown'|'dismissed';
export type Proposal = {id:string; connector:string; name:string; target:string; resource:string; state:State;
  edits:{label:string; before:string; after:string}[]};
type Item = {resource:string; title:string};
export function isSite(entry:{kind:string; id:string; name:string; target:string}):entry is Site {
  return kinds.some(kind=>kind===entry.kind);
}

function Modal({title, close, children, locked=false}:{title:string;close:()=>void;children:ReactNode;locked?:boolean}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(()=>{
    const dialog = ref.current!;
    dialog.showModal();
    return ()=>dialog.close();
  },[]);
  return <dialog className="site-modal" ref={ref} aria-labelledby="site-dialog-title"
    onCancel={event=>{event.preventDefault(); if(!locked)close();}}>
    <header><Globe size={20}/><h2 id="site-dialog-title">{title}</h2>
      <button type="button" className="icon-button" disabled={locked} aria-label={connectorCopy[document.documentElement.lang as Locale]?.cancel ?? 'Close'} onClick={close}><X size={19}/></button>
    </header>
    {children}
  </dialog>;
}

export function SiteConnect({locale, pending, save, error, close}:{locale:Locale;pending:boolean;
  save:(payload:object)=>void;error?:string;close:()=>void}) {
  const t=siteCopy[locale], c=connectorCopy[locale];
  const [kind, setKind]=useState<SiteKind>('wordpress');
  return <Modal title={t.add} close={close} locked={pending}>
    <form autoComplete="off" onSubmit={event=>{
      event.preventDefault();
      const fields=new FormData(event.currentTarget);
      const value=(key:string)=>String(fields.get(key)??'').trim();
      save({kind, name:value('name'), target:value('target'), username:value('username'), secret:fields.get('secret'),
        ...(kind==='sftp'?{host_key_sha256:value('pin')}:{})});
    }}>
      <div className="site-methods" role="group" aria-label={t.type}>
        {kinds.map(k=><button type="button" key={k} disabled={pending} aria-pressed={kind===k} onClick={()=>setKind(k)}>{t[k]}</button>)}
      </div>
      <p>{kind==='wordpress'?t.wpHelp:kind==='sftp'?t.sftpHelp:t.diskHelp}</p>
      <div className="connection-fields" key={kind}>
        <label>{c.name}<input required name="name" maxLength={80} dir="auto" autoFocus/></label>
        <label>{t.host}<input name="target" dir="ltr" required placeholder={kind==='sftp'?'host.example.com/public_html':kind==='webdisk'?'host.example.com':'example.com'} spellCheck={false} maxLength={260}/></label>
        <label>{t.username}<input name="username" required dir="ltr" maxLength={100} spellCheck={false} autoCapitalize="off" placeholder={kind==='webdisk'?'studio@example.com':''}/></label>
        <label>{kind==='wordpress'?t.appPassword:t.password}<input type="password" dir="ltr" required name="secret" autoComplete="new-password" minLength={8} maxLength={512}/></label>
        {kind==='sftp'&&<label className="connection-wide">{c.fingerprint}
          <input required name="pin" dir="ltr" placeholder="SHA256:…" spellCheck={false} maxLength={56}/>
          <small>{c.fingerprintHint}</small>
        </label>}
      </div>
      <p className="site-safety"><ShieldCheck size={18}/>{t.secure}</p>
      {error&&<p role="alert">{error}</p>}
      <footer>
        <button type="button" className="secondary-button" disabled={pending} onClick={close}>{c.cancel}</button>
        <button type="submit" className="secondary-button catalog-primary" disabled={pending}>{pending?c.checking:t.save}</button>
      </footer>
    </form>
  </Modal>;
}

function WordPressPicker({site, locale, csrf, choose}:{site:Site;locale:Locale;csrf:string;choose:(item:Item|null)=>void}) {
  const t=siteCopy[locale], c=connectorCopy[locale];
  const [collection,setCollection]=useState('pages');
  const [page,setPage]=useState(1);
  const [list,setList]=useState<{items:Item[];more:boolean}|null>(null);
  const [error,setError]=useState(false);
  const [selected,setSelected]=useState('');
  function reset(){
    choose(null); setSelected(''); setList(null); setError(false);
  }
  useEffect(()=>{
    const controller=new AbortController();
    fetch('/api/sites/'+encodeURIComponent(site.id)+'/list?collection='+collection+'&page='+page,{
      method:'POST',headers:{'X-CSRF-Token':csrf},signal:controller.signal,
    }).then(response=>{if(!response.ok)throw Error();return response.json();})
      .then(data=>{if(!controller.signal.aborted)setList(data);})
      .catch(()=>{if(!controller.signal.aborted)setError(true);});
    return ()=>controller.abort();
  },[site.id,csrf,collection,page]);
  return <>
    <div className="site-methods">
      {(['pages','posts'] as const).map(k=><button type="button" key={k} aria-pressed={collection===k} onClick={()=>{
        if(collection===k)return;
        reset(); setCollection(k); setPage(1);
      }}>{t[k]}</button>)}
    </div>
    {error?<p role="alert">{t.error}</p>:!list?<p role="status">{c.loading}</p>:list.items.length?
      <label>{t.item}<select required value={selected} onChange={event=>{
        setSelected(event.target.value); choose(list.items.find(i=>i.resource===event.target.value)??null);
      }}>
        <option value="">{t.select}</option>
        {list.items.map(item=><option key={item.resource} value={item.resource}>{item.title} · {item.resource}</option>)}
      </select></label>:<p>{t.noPages}</p>}
    {(page>1||list?.more)&&<div className="connection-actions">
      <button type="button" className="secondary-button" disabled={page===1} onClick={()=>{reset();setPage(page-1);}}>{t.prev}</button>
      <button type="button" className="secondary-button" disabled={!list?.more} onClick={()=>{reset();setPage(page+1);}}>{t.next}</button>
    </div>}
  </>;
}

export function SiteChooser({initial, managed, locale, csrf, attach, manage, close}:{initial:Site|null;managed:Site[];locale:Locale;csrf:string;
  attach:(site:Attachment)=>void;manage:()=>void;close:()=>void}) {
  const t=siteCopy[locale], c=connectorCopy[locale];
  const [sites,setSites]=useState<Site[]>(initial?[initial]:[]);
  const [site,setSite]=useState<Site|null>(initial);
  const [item,setItem]=useState<Item|null>(null);
  const [file,setFile]=useState('index.html');
  const [loading,setLoading]=useState(!initial);
  const [error,setError]=useState(false);
  useEffect(()=>{
    if(initial)return;
    const controller=new AbortController();
    async function load(){
      const available:Site[]=[];
      let url='/api/connectors';
      do {
        const response=await fetch(url,{signal:controller.signal});
        if(!response.ok)throw Error();
        const data=await response.json();
        for(const entry of data.data)if(entry.status==="connected"&&isSite(entry))available.push(entry);
        url=data.next_cursor?'/api/connectors?before='+encodeURIComponent(data.next_cursor):'';
      } while(url&&!controller.signal.aborted);
      if(!controller.signal.aborted){setSites(available);setLoading(false);}
    }
    load().catch(()=>{if(!controller.signal.aborted){setError(true);setLoading(false);}});
    return ()=>controller.abort();
  },[initial]);
  const wordpress=site?.kind==='wordpress';
  const valid=wordpress?!!item:/^(?:[A-Za-z0-9_-]{1,64}\/){0,6}[A-Za-z0-9_-]{1,100}\.(?:html?|css)$/.test(file.trim());
  return <Modal title={t.select} close={close}>
    {loading?<p role="status">{c.loading}</p>:error?<p role="alert">{c.error}</p>:sites.length===0&&managed.length===0?<p>{t.empty}</p>:
      <div className="connection-fields">
        <label>{t.site}<select value={site?.id??''} onChange={event=>{
          setSite(sites.find(s=>s.id===event.target.value)??null); setItem(null); setFile('index.html');
        }}>
          <option value="">—</option>
          {[...(!initial?managed:[]),...sites].map(s=><option key={s.id} value={s.id}>{s.name} · {s.target} · {s.id.startsWith('service-')?'ServerNet cPanel':t[s.kind]}</option>)}
        </select></label>
        {site&&(wordpress?<WordPressPicker key={site.id} site={site} locale={locale} csrf={csrf} choose={setItem}/>:
          <label>{t.file}<input dir="ltr" maxLength={240} value={file} onChange={event=>setFile(event.target.value)} required spellCheck={false}/>
            <small>{t.ready}</small></label>)}
      </div>}
    {site&&<p className="site-safety"><ShieldCheck size={18}/>{t.consent}</p>}
    <footer><button type="button" className="secondary-button" onClick={manage}>{t.manage}</button>
      <button type="button" disabled={!site||!valid} className="secondary-button catalog-primary"
        onClick={()=>{if(site&&valid)attach({...site,...(wordpress?item!:{resource:file.trim(),title:file.trim()})});}}>
        <Plus size={16}/>{t.choose}
      </button>
    </footer>
  </Modal>;
}

export function WebsiteReview({value,locale,csrf,update}:{value:Proposal;locale:Locale;csrf:string;update:(state:State)=>void}) {
  const t=siteCopy[locale];
  const inFlight=useRef(false);
  async function act(action:'apply'|'undo'|'dismiss'){
    if(inFlight.current)return;
    inFlight.current=true;
    update('checking');
    try{
      const response=await fetch('/api/site-changes/'+encodeURIComponent(value.id)+'/'+action,{method:'POST',headers:{'X-CSRF-Token':csrf}});
      if(!response.ok){
        update(response.status===409?'stale':response.status===404?'expired':response.status>=500?'unknown':'failed');
        return;
      }
      update((await response.json()).state);
    }catch{update('unknown');}
    finally{inFlight.current=false;}
  }
  const state=value.state;
  return <section className="site-review" data-state={state} aria-label={t.changed}>
    <header><Globe size={19}/><strong>{state==='review'?t.review:t.changed}</strong><bdi>{value.name}</bdi></header>
    <div dir="ltr" className="site-path">{value.target} · {value.resource}</div>
    {state==='review'&&<>
      {value.edits.map((edit,i)=><div className="site-edit" key={i}>
        <small dir="ltr">{edit.label}</small>
        <div><span>{t.before}</span> <bdi dir="auto">{edit.before}</bdi></div>
        <div><span>{t.after}</span> <bdi dir="auto">{edit.after}</bdi></div>
      </div>)}
      <p>{t.expires}</p>
      <footer>
        <button type="button" onClick={()=>void act('dismiss')} className="secondary-button">{t.dismiss}</button>
        <button type="button" onClick={()=>void act('apply')} className="secondary-button catalog-primary"><Check size={16}/>{t.apply}</button>
      </footer>
    </>}
    {state!=='review'&&<p role="status">{t[state]}</p>}
    {state==='applied'&&<button type="button" className="secondary-button" onClick={()=>void act('undo')}><Undo2 size={16}/>{t.undo}</button>}
  </section>;
}
