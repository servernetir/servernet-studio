// SPDX-License-Identifier: AGPL-3.0-only
import {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {ArrowUpRight, CheckCircle2, ChevronRight, Cloud, Globe, HardDrive, RefreshCw, Search, Server, ShieldCheck, X} from 'lucide-react';
import type {Locale} from './copy';
import type {Site} from './sites';
import {localizedUrl} from './workspace';
import {resourceCopy} from './resource-copy';
import './resources.css';

const kinds=['hosting','vps','gpu','server','domain','dns','n8n','other'] as const;
type Kind = typeof kinds[number];
type Action = 'on'|'off'|'reboot';
export type Resource = {key:string; kind:Kind; name:string; status:string; power?:string; observed?:string; domain?:string; due?:string;
  panel?:string; website?:boolean; actions?:Action[]; nameservers?:string[]; locked?:boolean; renew?:boolean; count?:number;
  types?:Record<string,number>; cycle?:string; off_billing?:string; hourly_irt?:number; restart_irt?:number};
type Approval={approval:string; item:Resource; action:Action};
export type Catalog = {items:Resource[]; state:'ready'|'loading'|'login'|'error'; refresh:()=>void};
type Copy = typeof resourceCopy.en;
const numberOf=(i:Resource)=>i.key.split('-')[1];
const state=(s:string|undefined,t:Copy)=>s==='off'?t.stopped:s&&['active','suspended','expired','pending','running','stopped','unknown','hourly','monthly','yearly'].includes(s)?t[s as keyof Copy]:s?.replaceAll('_',' ')||t.unknown;
const label=(i:Resource)=>i.domain||i.name;
export const managedSites=(items:Resource[]):Site[]=>items.filter(i=>i.kind==='hosting'&&i.status==='active'&&i.website===true&&i.domain)
  .map(i=>({id:i.key,name:i.name,target:i.domain!,kind:'webdisk'}));
export function resourceName(key:string,items:Resource[],locale:Locale){
  const t=resourceCopy[locale], item=items.find(i=>i.key===key);
  if(key==='group-compute')return t.server;
  return item?label(item)+' · #'+numberOf(item):key.startsWith('group-')?t[key.slice(6) as Kind|'all']:key;
}
function panel(i:Resource,locale:Locale){
  const id=numberOf(i);
  const path={hosting:'hosting',domain:'domains/'+id,dns:'dns/'+id,vps:'cloud/'+id,gpu:'cloud/'+id,server:'servers',n8n:'other',other:'other'}[i.kind];
  return localizedUrl('https://console.servernet.cloud',locale,'account/'+path);
}

// Suggest visibly before sending. Generic product questions never opt a user into sharing their account.
export function matchResource(text:string,items:Resource[]):string {
  const q=text.toLowerCase().replaceAll('\u200c',' ').replace(/[۰-۹]/g,c=>String(c.charCodeAt(0)-1776));
  if(!items.length||!q.trim())return '';
  const mine=/\b(my|mine|our|benim|hizmetlerim|sunucum|alan adım|hostingim|vps’im)\b|(?:^|\s)(?:من|خودم|حسابم|دارم|داریم|سرویسم|سرویسام|سرورم|هاستم|دامنه‌?م|دامنم|سایتم|هام|هایم|هامو|سرورام|دامنهام|هاستام|سرویسهام)(?:\s|[؟?!،.]|$)/.test(q);
  const categories:[Kind, RegExp][]=[['dns',/\bdns\b|دی ان اس|دی‌ان‌اس/],['domain',/دامنه|دامنم|\bdomains?\b|alan ad/],
    ['hosting',/هاست|سایت|\b(?:hosting|website|site)s?\b|hostingim/],['gpu',/\bgpus?\b|گرافیک/],['n8n',/n8n/],
    ['vps',/\bvps\b|مجازی/],['server',/سرور|\bservers?\b|sunucu/]];
  const kind=categories.find(([,r])=>r.test(q))?.[0];
  const id=q.match(/(?:#|شماره\s*|سرویس\s+|سرور\s+|هاست\s+|دامنه\s+|\b(?:service|server|vps|domain|hosting)\s+)([1-9]\d*)\b/)?.[1];
  const words=q.split(/[^a-z0-9.-]/).map(w=>w.replace(/\.$/,''));
  const named=items.filter(i=>(!kind||i.kind===kind||(kind==='server'&&['vps','gpu'].includes(i.kind)))&&
    (id?numberOf(i)===id:(i.domain||['dns','domain'].includes(i.kind))&&words.includes(label(i).toLowerCase())));
  if(named.length===1&&(mine||kind||/سرویس|service|شماره|وضعیت|مدیریت|تمدید|بررسی|چک کن|status|check|durum/.test(q)))return named[0].key;
  if(words.some(w=>w.includes('.')&&items.some(i=>w===label(i).toLowerCase()))&&named.length!==1)return '';
  if(id||!mine||(!kind&&!/سرویس|خدمات|services?|hizmet/.test(q)))return '';
  if(!kind)return 'group-all';
  const matches=items.filter(i=>i.kind===kind||(kind==='server'&&['vps','gpu'].includes(i.kind)));
  if(matches.length===1)return matches[0].key;
  if(kind==='server'&&matches.some(i=>i.kind!==kind))return 'group-compute';
  return 'group-'+kind;
}

export function ResourceActions({catalog,locale,source,open,edit}:{catalog:Catalog;locale:Locale;source:string;
  open:(key:string)=>void;edit:(site:Site)=>void}){
  const t=resourceCopy[locale], item=catalog.items.find(i=>i.key===source);
  const website=item&&managedSites([item])[0];
  return <section className="rs-follow">
    <span><Cloud size={16}/><bdi>{resourceName(source,catalog.items,locale)}</bdi></span>
    <button type="button" className="secondary-button" onClick={()=>open(source)}>{item?t.manage:t.select}</button>
    {website&&<button type="button" className="secondary-button" onClick={()=>edit(website)}>{t.site}</button>}
    {item&&<a href={panel(item,locale)} target="_blank" rel="noopener noreferrer">{t.panel}<ArrowUpRight size={14}/></a>}
  </section>;
}

export function useResources(signed:boolean,csrf:string):Catalog{
  const [data,set]=useState<Omit<Catalog,'refresh'>>({state:'loading',items:[]});
  const [tick,reload]=useState(0);
  useEffect(()=>{
    if(!signed){set({state:'loading',items:[]});return;}
    const ctrl=new AbortController();
    async function read(){
      try{
        const r=await fetch('/api/resources',{signal:ctrl.signal,cache:'no-store'});
        if(!r.ok)throw r.status;
        const {items}=await r.json();
        if(!Array.isArray(items))throw Error();
        if(!ctrl.signal.aborted)set({state:'ready',items});
      }catch(e){if(!ctrl.signal.aborted)set({state:e===401||e===403?'login':'error',items:[]});}
    }
    void read();
    let last=Date.now();
    const update=()=>{if(document.visibilityState==='visible'&&Date.now()-last>60000){last=Date.now();void read();}};
    document.addEventListener('visibilitychange',update);
    const timer=setInterval(update,120000);
    return ()=>{ctrl.abort();clearInterval(timer);document.removeEventListener('visibilitychange',update);};
  },[signed,csrf,tick]);
  return {...data,refresh:()=>reload(v=>v+1)};
}

export function ResourceList({locale,catalog,open,choose}:{locale:Locale;catalog:Catalog;open:(key:string)=>void;choose:(key:string)=>void}){
  const t=resourceCopy[locale];
  const [query,setQuery]=useState(''), [kind,filter]=useState<Kind|'all'>('all');
  const {items}=catalog;
  const filtered=items.filter(i=>(kind==='all'||i.kind===kind)&&[i.name, i.domain, numberOf(i),t[i.kind],i.kind].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
  return <section className="resource-catalog">
    <div className="rs-title"><Cloud size={21}/><h2>{t.title}</h2>
      <button type="button" className="icon-button" title={t.retry} aria-label={t.retry} onClick={catalog.refresh}><RefreshCw size={17}/></button>
    </div>
    {catalog.state==='loading'?<p role="status">{t.loading}</p>:catalog.state==='login'?
      <a className="secondary-button" href={'/auth/start?method=account&lang='+locale}>{t.relog}</a>:
      catalog.state==='error'?<p role="alert">{t.failed}</p>:<>
      <p className="rs-linked"><CheckCircle2 size={15}/>{t.connected} · {items.length}</p>
      <p>{t.subtitle}</p>
      {!!items.length&&<div className="rs-search">
        <label><Search size={16}/><input aria-label={t.search} value={query} onChange={e=>setQuery(e.target.value)} placeholder={t.search}/></label>
        <select aria-label={t.select} value={kind} onChange={e=>filter(e.target.value as Kind|'all')}>
          <option value="all">{t.all}</option>
          {kinds.filter(k=>items.some(i=>i.kind===k)).map(k=><option value={k} key={k}>{t[k]}</option>)}
        </select>
      </div>}
      <div className="rs-rows">
        {filtered.map(i=>{
          const Icon=i.kind==='hosting'?HardDrive:i.kind==='domain'||i.kind==='dns'?Globe:Server;
          return <button type="button" className="rs-row" data-resource={i.key} key={i.key} onClick={()=>open(i.key)}>
            <span className="model-icon"><Icon size={18}/></span>
            <span><strong><bdi>{label(i)}</bdi></strong><small>{t[i.kind]} · <bdi dir="ltr">#{numberOf(i)}</bdi>{i.domain&&' · '+i.name}</small></span>
            <span className="rs-status" data-status={i.status}>{state(i.status,t)}</span><ChevronRight size={16}/>
          </button>;
        })}
        {!filtered.length&&<p>{t.empty}</p>}
      </div>
      {!!filtered.length&&!query.trim()&&<button type="button" className="secondary-button rs-summary" onClick={()=>choose('group-'+kind)}>{t.summary}</button>}
    </>}
  </section>;
}

export function ResourceDialog({locale,csrf,catalog,initial,close,choose,edit}:{locale:Locale;csrf:string;catalog:Catalog;
  initial:string;close:()=>void;choose:(key:string)=>void;edit:(site:Site)=>void}){
  const t=resourceCopy[locale], dialog=useRef<HTMLDialogElement>(null), sending=useRef(false);
  const [key,setKey]=useState(initial.startsWith('group-')?'':initial);
  const [item,setItem]=useState<Resource|null>(null),[approval,setApproval]=useState<Approval|null>(null);
  const [error,setError]=useState(''), [pending,setPending]=useState(false),[accepted,setAccepted]=useState(false);
  const [tick,refresh]=useState(0);
  useLayoutEffect(()=>{const el=dialog.current!;el.showModal();return ()=>el.close();},[]);
  useEffect(()=>{
    setItem(null);setApproval(null);setAccepted(false);setError('');
    if(!key)return;
    const ctrl=new AbortController();
    fetch('/api/resources/'+key,{signal:ctrl.signal,cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json();})
      .then(data=>{if(!ctrl.signal.aborted&&data.key===key)setItem(data);})
      .catch(()=>{if(!ctrl.signal.aborted)setError(t.failed);});
    return ()=>ctrl.abort();
  },[key,tick,t]);
  async function power(action?:Action){
    if(sending.current||(!action&&!approval))return;
    sending.current=true;setPending(true);setError('');
    try{
      const path=action?'/api/resources/'+key+'/prepare/'+action:'/api/resource-approvals/'+approval!.approval+'/confirm';
      const r=await fetch(path,{method:'POST',headers:{'X-CSRF-Token':csrf}});
      if(!r.ok)throw Error();
      const data=await r.json();
      if(action){
        if(!data.approval||data.item.key!==key||data.action!==action)throw Error();
        setItem(data.item);setApproval(data);
      }else{
        if(!data.accepted)throw Error();
        setAccepted(true);setApproval(null);catalog.refresh();
      }
    }catch{setError(action?t.failed:t.uncertain);setApproval(null);}
    finally{sending.current=false;setPending(false);}
  }
  const money=(n:number)=>new Intl.NumberFormat(locale).format(n);
  const line=(name:string,value?:string)=>value?<div><dt>{name}</dt><dd><bdi>{value}</bdi></dd></div>:null;
  return <dialog className="site-modal resource-dialog" aria-label={t.title} ref={dialog} onCancel={e=>{e.preventDefault();if(!pending)close();}}>
    <header>{key&&<button type="button" className="secondary-button" disabled={pending} onClick={()=>setKey('')}>{t.back}</button>}
      <h2>{approval?t.confirm:key?t.manage:t.select}</h2>
      <button type="button" className="icon-button" disabled={pending} aria-label={t.close} onClick={close}><X size={18}/></button></header>
    {!key?<ResourceList locale={locale} catalog={catalog} open={setKey} choose={choose}/>:<>
      {!item&&!error&&<p role="status">{t.loading}</p>}
      {item&&<>
        <div className="rs-identity"><h2><bdi>{label(item)}</bdi></h2>
          <small>{t[item.kind]} · <bdi dir="ltr">#{numberOf(item)}</bdi>{item.domain&&' · '+item.name}</small></div>
        <dl className="rs-detail">
          {line(t.status,state(item.status,t))}{line(t.power,item.power&&state(item.power,t))}
          {line(t.observed,item.observed&&new Date(item.observed).toLocaleString(locale))}
          {line(t.due,item.due&&new Date(item.due+'T12:00:00').toLocaleDateString(locale))}
          {line(t.cycle,item.cycle&&state(item.cycle,t))}{line(t.renew,item.renew===undefined?undefined:item.renew?t.yes:t.no)}
          {line(t.locked,item.locked===undefined?undefined:item.locked?t.yes:t.no)}{line(t.ns,item.nameservers?.join(' · '))}
          {line(t.count,item.count?.toString())}{line(t.types,Object.entries(item.types??{}).map(([k,n])=>k+' '+n).join(' · '))}
          {line(t.rate,item.hourly_irt?money(item.hourly_irt):undefined)}{line(t.reserve,item.restart_irt?money(item.restart_irt):undefined)}
        </dl>
        {approval?<div className="rs-confirm">
          <strong>{t[approval.action]} · <bdi>{label(item)}</bdi> · <bdi>#{numberOf(item)}</bdi></strong>
          <p>{t.notice} {item.off_billing==='paused'?t.paused:t.continues}</p>
          <footer><button type="button" className="secondary-button" disabled={pending} onClick={()=>setApproval(null)}>{t.cancel}</button>
            <button type="button" className="secondary-button catalog-primary" disabled={pending} onClick={()=>void power()}>{t.approve} · {t[approval.action]}</button></footer>
        </div>:<>
          {accepted?<p className="rs-linked" role="status">{t.accepted}</p>:!error&&!!item.actions?.length&&
            <div className="rs-power">{item.actions.map(a=><button type="button" className="secondary-button" data-action={a} key={a} disabled={pending} onClick={()=>void power(a)}>{t[a]}</button>)}</div>}
          <p className="site-safety"><ShieldCheck size={17}/>{t.share}</p>
          {item.website&&<p>{t.fileHint}</p>}
          <footer>
            <a className="secondary-button" href={panel(item,locale)} target="_blank" rel="noopener noreferrer">{t.panel}<ArrowUpRight size={16}/></a>
            {item.website&&<button type="button" className="secondary-button rs-edit" disabled={pending} onClick={()=>edit(managedSites([item])[0])}>{t.site}</button>}
            <button type="button" className="secondary-button catalog-primary rs-choose" disabled={pending} onClick={()=>choose(key)}>{t.choose}</button>
          </footer>
        </>}
      </>}
      {error&&<p role="alert">{error}</p>}
      {!approval&&<button type="button" className="rs-reload" disabled={pending} onClick={()=>refresh(n=>n+1)}><RefreshCw size={15}/>{t.refresh}</button>}
    </>}
  </dialog>;
}
