// SPDX-License-Identifier: AGPL-3.0-only
import {useState} from 'react';
import {ArrowUpRight, Check, Globe2, Megaphone, MousePointer2, ShieldCheck, Sparkles, Target} from 'lucide-react';
import type {Locale} from './copy';
import './ads-entry.css';

const languages={fa:'فارسی',en:'English',tr:'Türkçe',az:'Azərbaycanca',ar:'العربية',fr:'Français',ru:'Русский'};
type Language=keyof typeof languages;
const words:Record<Language,string[]>={
  fa:['تبلیغات در استودیو','تبلیغ شما،','در لحظهٔ انتخاب','وقتی کاربر دنبال یک سرویس مشخص است، پیشنهادتان را کنار موضوع مرتبط نشان دهید. متن گفت‌وگو خصوصی می‌ماند.','ورود و ساخت کمپین','ثبت‌نام','محاسبهٔ بودجه','بودجهٔ روزانه','تومان','هزینهٔ هر کلیک','حداکثر کلیک در روز','نسخهٔ آزمایشی، بدون کسر از کیف پول','پیش‌نمایش تعاملی','تبلیغ • اسپانسر','اجارهٔ ساعتی GPU','برای آموزش مدل، کارت گرافیک ابری را به‌اندازهٔ نیازتان اجاره کنید.','مشاهدهٔ سرورها','انتخاب موضوع','بررسی آگهی پیش از نمایش','گزارش کلیک و هزینه','استودیو','میزبانی وب','اتوماسیون','هاست لینوکس برای سایت شما','سایت خود را با میزبانی مدیریت‌شده راه‌اندازی کنید.','راه‌اندازی n8n','کارهای تکراری را با یک گردش کار خودکار انجام دهید.','بیشتر بدانید','نمایش فقط با رضایت کاربر','این عدد سقف بودجه است و تعداد کلیک را تضمین نمی‌کند.'],
  en:['Studio Ads','Reach people','as they choose','Show your offer when people explore a relevant service. Their chats stay private.','Sign in to create','Register','Budget planner','Daily budget','toman','Cost per click','Max. daily clicks','Trial · No wallet charges','Interactive preview','Ad • Sponsored','Hourly cloud GPUs','Rent only the GPU time you need to train your model.','View servers','Choose a topic','Reviewed before display','Click and cost reports','Studio','Web hosting','Automation','Linux hosting for your site','Bring your site online with managed hosting.','Launch n8n','Use automated workflows for recurring tasks.','Learn more','Viewers opt in','A budget limit, not a guarantee of clicks.'],
  tr:['Studio Reklamları','Seçim anında','görünür olun','Hizmet arayanlara konuyla ilgili teklifinizi gösterin. Sohbetler gizli kalır.','Giriş yap ve oluştur','Kaydol','Bütçe planlayıcı','Günlük bütçe','tümen','Tıklama maliyeti','Günlük azami tıklama','Deneme · Cüzdandan ücret alınmaz','Etkileşimli önizleme','Reklam • Sponsorlu','Saatlik bulut GPU','Model eğitimi için ihtiyacınız kadar GPU kiralayın.','Sunucuları gör','Konu seçin','Yayın öncesi inceleme','Tıklama ve maliyet raporları','Studio','Web barındırma','Otomasyon','Sitenize Linux hosting','Yönetilen hosting ile sitenizi yayınlayın.','n8n başlatın','Tekrarlanan işleri otomatikleştirin.','Ayrıntılar','İzleyici onayı gerekir','Bütçe sınırıdır, tıklama garantisi verilmez.'],
  az:['Studio reklamları','Seçim anında','görünün','Xidmət axtaran insanlara uyğun təklif göstərin. Söhbətlər gizli qalır.','Daxil ol və yarat','Qeydiyyat','Büdcə planı','Gündəlik büdcə','tümən','Klik qiyməti','Gündəlik maksimum klik','Sınaq · Pul çıxılmır','İnteraktiv önbaxış','Reklam • Sponsorlu','Saatlıq bulud GPU','Model təlimi üçün lazım olan qədər GPU icarəyə götürün.','Serverlərə bax','Mövzu seçin','Yayımdan əvvəl yoxlama','Klik və xərc hesabatları','Studio','Veb hostinq','Avtomatlaşdırma','Sayt üçün Linux hostinq','İdarə olunan hostinqlə saytınızı yayımlayın.','n8n başladın','Təkrarlanan işləri avtomatlaşdırın.','Ətraflı','İstifadəçi razılığı ilə','Büdcə həddidir, klik zəmanəti verilmir.'],
  ar:['إعلانات الاستوديو','اعرض إعلانك','وقت الاختيار','قدّم عرضك عندما يبحث المستخدم عن خدمة مناسبة. تبقى المحادثات خاصة.','الدخول وإنشاء حملة','التسجيل','تخطيط الميزانية','الميزانية اليومية','تومان','تكلفة النقرة','الحد اليومي للنقرات','تجربة بلا خصم من المحفظة','معاينة تفاعلية','إعلان • برعاية','معالجات رسومية بالساعة','استأجر قدر ما تحتاج لتدريب نموذجك.','عرض الخوادم','اختر الموضوع','مراجعة قبل العرض','تقارير النقرات والتكلفة','الاستوديو','استضافة الويب','الأتمتة','استضافة لينكس لموقعك','انشر موقعك باستضافة مُدارة.','تشغيل n8n','أتمت المهام المتكررة بسهولة.','معرفة المزيد','بموافقة المستخدم فقط','هذا حد للميزانية ولا يضمن عدد النقرات.'],
  fr:['Publicité Studio','Soyez visible','au bon moment','Présentez votre offre aux personnes qui explorent un service pertinent. Les conversations restent privées.','Se connecter et créer','Inscription','Simulateur de budget','Budget quotidien','tomans','Coût par clic','Clics maximum par jour','Essai sans débit du portefeuille','Aperçu interactif','Publicité • Sponsorisé','GPU cloud à l’heure','Louez le temps de calcul nécessaire à votre modèle.','Voir les serveurs','Choisir un thème','Validation avant diffusion','Rapports de clics et de coûts','Studio','Hébergement','Automatisation','Hébergement Linux','Lancez votre site avec un hébergement géré.','Lancer n8n','Automatisez vos tâches récurrentes.','En savoir plus','Avec consentement uniquement','Plafond budgétaire sans garantie de clics.'],
  ru:['Реклама в Studio','Будьте рядом','в момент выбора','Покажите предложение тем, кто ищет подходящую услугу. Переписка останется личной.','Войти и создать','Регистрация','Расчёт бюджета','Дневной бюджет','томанов','Стоимость клика','Максимум кликов в день','Пробный режим без списаний','Интерактивный просмотр','Реклама • Спонсор','Облачные GPU по часам','Арендуйте GPU для обучения модели на нужное время.','К серверам','Выберите тему','Проверка до публикации','Отчёты о кликах и расходах','Студия','Хостинг','Автоматизация','Хостинг Linux для сайта','Запустите сайт на управляемом хостинге.','Запустите n8n','Автоматизируйте повторяющиеся задачи.','Подробнее','Только с согласия пользователя','Расчёт лимита бюджета без гарантии кликов.']
};

export function AdsEntry({locale,error}:{locale:Locale;error:string}){
  const param=new URLSearchParams(location.search).get('lang')||'';
  const lang:Language=Object.hasOwn(languages,param)?param as Language:location.pathname==='/ads'?'fa':locale;
  const [topic,select]=useState(0),[amount,setAmount]=useState(60000);
  const t=words[lang],n=(value:number)=>value.toLocaleString(lang);
  const authLang=lang==='fa'||lang==='tr'?lang:'en';
  const login=(method:string)=>'/auth/start?lang='+authLang+'&method='+method;
  function remember(){try{sessionStorage.setItem('sn.return.ads','1');sessionStorage.setItem('sn.return.ads.preview',location.hash==='#ads/preview'?'1':'0');localStorage.setItem('servernet.studio.language',authLang);}catch{}}
  return <main className="sa-entry" dir={['fa','ar'].includes(lang)?'rtl':'ltr'} lang={lang}>
    <header>
      <a href="/" className="sa-brand" dir="ltr"><img src="/servernet.svg" alt=""/>ServerNet <b>Ads</b></a>
      <div><a href="/">{t[20]}</a><label><Globe2 size={16}/><select aria-label={languages[lang]} value={lang} onChange={e=>location.assign('/ads?lang='+e.target.value)}>
        {Object.entries(languages).map(([key,l])=><option key={key} value={key}>{l}</option>)}</select></label></div>
    </header>
    <div className="sa-hero">
      <section>
        <div className="sa-kicker"><Megaphone size={18}/>{t[0]}</div>
        <h1>{t[1]}<br/><em>{t[2]}</em></h1>
        <p>{t[3]}</p>
        <div className="sa-cta"><a onClick={remember} href={login('account')}>{t[4]}<ArrowUpRight size={20}/></a>
          <a onClick={remember} href={login('register')}>{t[5]}</a></div>
        <small><ShieldCheck size={17}/>{t[11]}</small>
        {error&&<p role="alert">{error}</p>}
      </section>
      <div className="sa-stage">
        <svg className="sa-orbit" viewBox="0 0 540 430" fill="none" aria-hidden="true">
          <g transform="rotate(-32 270 215)">{[0,1,2,3,4,5,6,7,8,9,10,11].map(i=><ellipse key={i} cx="270" cy="215" rx={310-5*i} ry={214-i*8} stroke="#8affdb" strokeOpacity={.12+i*.02} transform={'rotate('+(i*3)+' 270 215)'}/>)}<circle cx="270" cy="17" r="6" fill="#61f7cc"/><circle cx="147" cy="390" r="4" fill="white"/></g>
        </svg>
        <div className="sa-preview"><div><Sparkles size={16}/>{t[12]}</div>
          <div className="sa-paper" key={topic}>
            <div><img src="/servernet.svg" alt=""/><b>ServerNet</b><small>{t[13]}</small></div>
            <h2>{t[[14,23,25][topic]]}</h2><p>{t[[15,24,26][topic]]}</p>
            <span>{topic===0?t[16]:t[27]} <ArrowUpRight size={15}/></span><MousePointer2 aria-hidden="true" size={40} className="sa-pointer"/>
          </div>
          <div className="sa-options" role="group" aria-label={t[17]}>{['GPU',t[21],t[22]].map((v,i)=><button key={i} onClick={()=>select(i)} aria-pressed={i===topic}>{v}</button>)}</div>
        </div>
      </div>
    </div>
    <section className="sa-plan">
      <div><h2><Target size={19}/>{t[6]}</h2><small>{t[29]}</small></div>
      <label><span>{t[7]} <b>{n(amount)} {t[8]}</b></span><input type="range" min="200" max="200000" step="200" aria-label={t[7]} value={amount} onChange={e=>setAmount(+e.target.value)}/></label>
      <div><small>{t[9]}</small><b>{n(200)} {t[8]}</b></div>
      <div><small>{t[10]}</small><b>{n(amount/200)}</b></div>
    </section>
    <footer>{[18,28,19].map(i=><span key={i}><Check size={16}/>{t[i]}</span>)}<a href="/legal" dir="ltr">ServerNet Studio ↗</a></footer>
  </main>;
}