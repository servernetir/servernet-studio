// SPDX-License-Identifier: AGPL-3.0-only
// Copyright 2026 ServerNet contributors
import {useId, useRef, useState} from 'react';
import {CalendarDays, ChevronLeft, ChevronRight, X} from 'lucide-react';

const months='فروردین اردیبهشت خرداد تیر مرداد شهریور مهر آبان آذر دی بهمن اسفند'.split(' ');
const weekdays=['شنبه','یکشنبه','دوشنبه','سه‌شنبه','چهارشنبه','پنجشنبه','جمعه'];
const fa=(n:number,width=1)=>String(n).padStart(width,'0').replace(/[0-9]/g,s=>'۰۱۲۳۴۵۶۷۸۹'[+s]);
const calendar=new Intl.DateTimeFormat('en-US-u-ca-persian-nu-latn',{timeZone:'UTC',year:'numeric',month:'numeric',day:'numeric'});
const local=new Intl.DateTimeFormat('en-GB-u-ca-gregory-nu-latn',{timeZone:'Asia/Tehran',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
const fields=(format:Intl.DateTimeFormat,ms:number)=>Object.fromEntries(format.formatToParts(ms).map(p=>[p.type,p.value]));
const midnight=(iso:string)=>Date.parse(iso+'T00:00:00Z');
const isoDay=(ms:number)=>new Date(ms).toISOString().slice(0,10);
const shift=(day:string,n:number)=>isoDay(midnight(day)+86400000*n);
export function parts(iso:string){
  const {year,month,day}=fields(calendar,midnight(iso));
  return {year:+year,month:+month,day:+day};
}
export function shamsi(iso:string){
  const {year,month,day}=parts(iso);
  return fa(year)+'/'+fa(month,2)+'/'+fa(day,2);
}
export function tehran(ms:number){
  const {year,month,day,hour,minute}=fields(local,ms);
  return {date:year+'-'+month+'-'+day,h:+hour,m:+minute};
}
// Convert wall time with the platform's Tehran timezone rules, regardless of device zone.
export function epoch(iso:string,h:number,m:number){
  const want=midnight(iso)+(h*60+m)*60000;
  let ms=want;
  for(let n=0;n<3;n++){
    const wall=tehran(ms);
    if(wall.date===iso&&wall.h===h&&wall.m===m)return ms/1000;
    ms+=want-midnight(wall.date)-(wall.h*60+wall.m)*60000;
  }
  return null;
}
const first=(iso:string)=>shift(iso,1-parts(iso).day);
export function monthGrid(iso:string){
  const start=first(iso), next=first(shift(start,32)), last=shift(next,-1);
  const blanks=(new Date(midnight(start)).getUTCDay()+1)%7;
  return {start,next,last,blanks,days:Array.from({length:parts(last).day},(_,i)=>shift(start,i))};
}
function monthFor(year:number,month:number){
  // The middle of each Persian month is unambiguous across leap years.
  return first(isoDay(Date.UTC(year+621,2+month,6)));
}
type Props={label:string;today:string;min?:string;max?:string}&(
  {name:'starts'|'ends';initial?:number|null;value?:never;onChange?:never}|
  {name?:never;initial?:never;value:string;onChange:(day:string)=>void}
);
export function PersianPicker({label,name,initial,value,onChange,today,min,max}:Props){
  const ref=useRef<HTMLDialogElement>(null), id=useId();
  const [stamp,save]=useState(initial??null);
  const saved=stamp?tehran(stamp*1000):null;
  const [date,setDate]=useState(today), [view,viewMonth]=useState(today);
  const [h,hour]=useState(0),[m,minute]=useState(0);
  const selected=saved?.date||value;
  const lower=min||'1970-01-01', upper=max||'2100-01-01';
  const grid=monthGrid(view),{month,year}=parts(grid.start);
  const ymin=parts(lower).year,ymax=parts(upper).year;
  const allowed=(iso:string)=>iso>=lower&&iso<=upper;
  const within=(iso:string)=>iso<lower?lower:iso>upper?upper:iso;
  function show(){
    const base=within(selected||today),now=tehran(Date.now());
    setDate(base);viewMonth(base);hour(saved?.h??now.h);minute(saved?.m??now.m);
    ref.current?.showModal();
  }
  function select(iso:string){
    setDate(iso); viewMonth(iso);
  }
  function apply(){
    if(!allowed(date))return;
    if(name)save(epoch(date,h,m));else onChange?.(date);
    ref.current?.close();
  }
  const seconds=name?epoch(date,h,m):null;
  const clock=(n:number,set:(value:number)=>void,size:number,title:string)=>
    <select aria-label={title} value={n} onChange={e=>set(+e.target.value)}>
      {Array.from({length:size},(_,i)=><option key={i} value={i}>{fa(i,2)}</option>)}
    </select>;
  return <div className="jp-field" dir="rtl">
    <span id={id}>{label}</span>
    {name&&<input type="hidden" name={name} value={stamp??''}/>}
    <button type="button" className="jp-trigger" aria-haspopup="dialog" aria-labelledby={id+' '+id+'-value'} onClick={show}>
      <CalendarDays size={16}/><span id={id+'-value'}>{selected?<bdi dir="ltr">{shamsi(selected)}{saved?'  ·  '+fa(saved.h,2)+':'+fa(saved.m,2):''}</bdi>:'انتخاب تاریخ و ساعت'}</span>
    </button>
    <dialog ref={ref} className="jp-dialog" aria-label={label} onCancel={e=>e.stopPropagation()}>
      <div className="sa-row"><strong>{label}</strong>
        <button type="button" aria-label="بستن تقویم" onClick={()=>ref.current?.close()}><X size={16}/></button>
      </div>
      <div className="jp-nav">
        <button type="button" aria-label="ماه قبل" disabled={grid.start<=lower} onClick={()=>viewMonth(shift(grid.start,-1))}><ChevronRight size={18}/></button>
        <select aria-label="ماه" value={month} onChange={e=>viewMonth(within(monthFor(year,+e.target.value)))}>
          {months.map((s,i)=><option key={s} value={i+1} disabled={monthFor(year,i+1)>upper||monthFor(year,i+2)<=lower}>{s}</option>)}
        </select>
        <select aria-label="سال" value={year} onChange={e=>viewMonth(within(monthFor(+e.target.value,month)))}>
          {Array.from({length:ymax-ymin+1},(_,i)=>ymin+i).map(y=><option key={y} value={y}>{fa(y)}</option>)}
        </select>
        <button type="button" aria-label="ماه بعد" disabled={grid.last>=upper} onClick={()=>viewMonth(grid.next)}><ChevronLeft size={18}/></button>
      </div>
      <div className="jp-grid">
        {weekdays.map(s=><small key={s} title={s}>{s[0]}</small>)}
        {Array.from({length:grid.blanks},(_,i)=><span key={i}/>)}
        {grid.days.map((iso,i)=><button type="button" key={iso} aria-pressed={iso===date} aria-current={iso===today?'date':undefined}
          aria-label={fa(i+1)+' '+months[month-1]+' '+fa(year)} disabled={!allowed(iso)} onClick={()=>select(iso)}>{fa(i+1)}</button>)}
      </div>
      {name&&<div className="sa-row jp-clock"><span>ساعت تهران</span>
        <div dir="ltr">{clock(h,hour,24,'ساعت')} : {clock(m,minute,60,'دقیقه')}</div></div>}
      <div className="sa-row jp-actions">
        <button type="button" disabled={!allowed(today)} onClick={()=>select(today)}>امروز</button>
        {name&&<button type="button" onClick={()=>{save(null);ref.current?.close();}}>پاک کردن</button>}
        <button type="button" className="sa-primary" disabled={!allowed(date)||(!!name&&(seconds===null||seconds<=0||seconds>4102444800))} onClick={apply}>
          ثبت <bdi dir="ltr">{shamsi(date)}</bdi>
        </button>
      </div>
    </dialog>
  </div>;
}
