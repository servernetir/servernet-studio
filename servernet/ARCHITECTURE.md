# معماری ServerNet Studio

مرورگر مشتری → backend اختصاصی ServerNet Studio → AI Gateway سرورنت → مدل فعال.

## حساب و ورود

ورود و ثبت‌نام روی کنسول سرورنت انجام می‌شود. Studio رمز/OTP دریافت نمی‌کند.
GET `/auth/start?lang=fa&method=account` یک state و verifier سمت سرور می‌سازد. روش‌های account، google و register همگی از `/login/studio` مرکزی می‌گذرند؛ نشست کنسول معتبر مستقیم به مجوز می‌رود و مهمان با حفظ مقصد داخلی به ورود، GoogleController فعلی یا ثبت‌نام فعلی هدایت می‌شود. ثبت‌نام جدید و ورود دومرحله‌ای همان قواعد سایت را دارند. Google OAuth client/callback تازه‌ای ساخته نمی‌شود. مهلت تراکنش PKCE و cookie مرورگر یک ساعت است تا ثبت‌نام تکمیل شود؛ code صادرشده همچنان فقط۶۰ثانیه معتبر است. کنسول در `/account/studio/authorize` با نشست و تأیید مشتری code۶۰ثانیه‌ای صادر می‌کند. backend با client secret، PKCE S256 و callback دقیق آن را با کلید کوتاه‌عمر همان مشتری تعویض می‌کند. state به cookie موقت همان مرورگر متصل است و code/flow بازپخش نمی‌شوند.
کلید AI رمز‌شده در backend نگهداری می‌شود؛ مرورگر فقط cookie HttpOnly/host-only/Secure و CSRF token نشست خودش را دارد. کلیدهای تأمین‌کنندگان همچنان در Gateway هستند.

## صورتحساب و مرز داده

- پروژه و کلید Studio در کنسول ساخته می‌شود و مجوزهای خواندن کاتالوگ، چت، خواندن کیف پول و تولید رسانه دارد. نشست‌های پیشین برای دریافت مجوز رسانه دوباره تأیید می‌شوند.
- موجودی از `GET /v1/studio/account` و سرویس فعلی Wallet خوانده می‌شود؛ واحد تومان `IRT` است. کسر و تسویهٔ مدل فقط در `AiCaller` است. در Studio هیچ ledger یا ماندهٔ مالی مستقل نوشته نمی‌شود.
- شناسهٔ مشتری فقط از exchange معتبر می‌آید. گفتگوها و فراخوانی‌ها با همان شناسه محدود می‌شوند. customer_id ورودی مرورگر مسیر مالکیت نیست.
- شارژ در `/account/topup` و مدیریت AI در `/account/ai` کنسول است. مقدار توکن مصرفی مستقل از مبلغ است.
- هر ارسال یک شناسهٔ پایدار و fingerprint دارد؛ یک درخواست موفق فقط بازپخش می‌شود. timeout، قطع stream و نبود رویداد نهایی صورتحساب به state نامشخص منجر می‌شوند و خودکار دوباره ارسال نمی‌شوند. گفتگو با درخواست نامشخص تا بررسی بسته می‌ماند.
- frontend فقط eventهای delta/done/error ساخت‌یافته دریافت می‌کند و متن پیام با React به صورت امن نمایش داده می‌شود. کلید و secret وارد build مرورگر نمی‌شوند.
- تنظیم تاریخچه تعداد نوبت‌های قبلی را برای ورودی مدل تعیین می‌کند. پیش‌فرض ۱۲ و دامنهٔ تنظیم ۰ تا ۳۲ است. صفر یعنی پیام فعلی و دستورهای پروژه ارسال می‌شوند و متن گفتگوهای قبلی در ورودی قرار نمی‌گیرد. محدودیت مدل هم اعمال می‌شود. تاریخچهٔ ثبت‌شده و محاسبهٔ مصرف در Gateway حفظ می‌شوند.
- هر پروژه به حساب و گفتگوهای خودش محدود است. گزینهٔ اشتراک، زمینه را فقط از پروژه‌هایی وارد می‌کند که صاحب حساب اشتراک را برای آن‌ها هم فعال کرده است. دستور هر پروژه در همان پروژه استفاده می‌شود.

## انتشار و قابلیت‌ها

ServerNet Ads در نسخهٔ خصوصی و بدون برداشت، فقط از عبارت‌های صریح Free Chat و با رضایت بیننده برای نمایش کارت مستقل استفاده می‌کند. قرارداد استقرار، آزمون و مسیر نسخهٔ پولی: [پایلوت Ads](ADS-PILOT.md).

ورودی ابری مشتری از backend محلی upstream جداست. اتصال SSH فقط برقراری نشست و احراز هویت را بررسی می‌کند و کانال اجرا یا shell باز نمی‌کند. مسیرهای مدیر و مدل محلی در این ورودی ارائه نمی‌شوند. source موتور برای workerهای آینده حفظ است. Desktop اصلی در این مرحله سفیدبرچسب نشده است.
متن، لوگو و assetهای معمول رابط مشتری فقط ServerNet هستند؛ فونت فارسی از نصب موجود IRANSans با سه وزن local سرو می‌شود. اعلان‌های حقوقی در سورس و `/legal` هستند.
مدل‌های رسانه‌ای دارای قرارداد فعال Gateway با فرم مبتنی بر همان schema در گفتگو باز می‌شوند. برآورد رزرو فقط‌خواندنی است. تأیید کاربر سقف رزرو را به Gateway می‌فرستد. دریافت نتیجه با شناسهٔ هم‌ارزی و کنترل مالکیت انجام می‌شود. فایل‌های محلی خروجی هفت روز نگهداری می‌شوند.
نمایش مبلغ فارسی با IRT و انگلیسی و ترکی با نرخ نمایش EUR همان Gateway است. ثبت مالی همان کیف پول IRT را مصرف می‌کند.
Free Chat بعد از پیکربندی کلید OpenRouter روی Gateway ظاهر می‌شود و به مسیر ثابت رایگان و سهمیهٔ روزانه محدود است.
افزونهٔ Chrome با اجازهٔ کاربر تصویر تب را در پیش‌نویس قرار می‌دهد و در زمان ارسال، مدل تصویری آن را دریافت می‌کند. MCP از مسیر احرازشدهٔ Gateway فهرست فقط‌خواندنی مدل‌ها را ارائه می‌کند.

سمت کنسول با PR [323](https://github.com/servernetir/server/pull/323) در develop ادغام شده است و feature تا پذیرش خصوصی خاموش می‌ماند. نصب زنده و تست هزینه‌دار انجام نشده‌اند. [راهنمای راه‌اندازی و حدود پذیرش](WHITE_LABEL.md).

## اتصال‌های حساب

[اتصال هاست و سایت](SITE-CONNECTIONS.md) برای ویرایش متن وردپرس، HTML و مقدارهای محدود CSS با پیش‌نمایش، تأیید و بازگردانی از اتصال‌های قبلی جداست. مدل فقط پیشنهاد تغییر می‌دهد. اجرای آن در سرویس استودیو انجام می‌شود.

اتصال‌ها برای هر حساب مستقل‌اند. اعتبارنامه در پایگاه Studio رمز می‌شود و تنها همان حساب امکان مشاهدهٔ مشخصات، بررسی اتصال و حذف را دارد. اعتبارنامه در پاسخ API، تاریخچهٔ گفت‌وگو یا ورودی مدل قرار نمی‌گیرد. بررسی با اقدام مستقیم کاربر انجام می‌شود و محدودیت زمان و تکرار دارد.
فهرست اتصال‌ها صفحه‌بندی می‌شود و هر حساب می‌تواند چندین سرور SSH و HTTPS ثبت کند. Chrome و MCP در همین صفحه ارائه می‌شوند.

- **لینوکس با SSH** از میزبان عمومی روی پورت ۲۲، کلید اختصاصی و اثرانگشت SHA256 کلید میزبان استفاده می‌کند. اثرانگشت پیش از ارسال درخواست احراز هویت بررسی می‌شود.
- **توکن HTTPS** در پورت ۴۴۳ به `GET /healthz` ارسال می‌شود. این مسیر باید بدون توکن پاسخ `401` یا `403` و با توکن درست پاسخ `2xx` بدهد. هر دو درخواست به یک نشانی عمومی و با تأیید گواهی TLS فرستاده می‌شوند. تغییر مسیر دنبال نمی‌شود.
- **Gmail** پس از تنظیم OAuth مستقل فعال می‌شود و با تأیید کاربر تعداد پیام‌های خوانده‌نشده صندوق ورودی را می‌خواند. تنظیم callback و مجوز در [راهنمای cPanel](CPANEL.md) آمده است.

## کلاینت نصب‌شده

`servernet/desktop` کلاینت مستقل Electron است که فقط origin ثابت Studio را با renderer ایزوله و بدون Node بارگیری می‌کند. رابط محلی فقط ایجاد، وضعیت، تأیید اقدام و بستن پنجرهٔ مرورگر همراه را صدا می‌زند. پنجرهٔ همراه کوکی جدا و موقت دارد و کلیک و تایپ در origin تأییدشده با اجازهٔ مستقیم کاربر انجام می‌شود. لینک‌های کنسول در مرورگر سیستم باز می‌شوند.

برنامه verifier تصادفی را در main process نگه می‌دارد و فقط challenge را به `/auth/desktop/start` می‌فرستد. کاربر کد هشت‌رقمی/حرفی برنامه را در مرورگر خودش وارد می‌کند؛ CSRF، پنج تلاش، عمر یک‌ساعته و PKCE از اتصال بدون تأیید جلوگیری می‌کنند. همان ورود/گوگل/ثبت‌نام کنسول انجام می‌شود. مرورگر نشست برنامه را دریافت نمی‌کند؛ main process با verifier خود cookie یک‌بارمصرف را از `/auth/desktop/poll` می‌گیرد و HttpOnly/Secure/host-only نصب می‌کند. claim پس از تأیید۶۰ثانیه مهلت دارد. خروج از همان endpoint مرکزی revoke موجود می‌گذرد.

به‌روزرسانی از feed ثابت HTTPS سرورنت، با اقدام کاربر و بررسی امضای نصب‌کننده انجام می‌شود؛ دانلود و نصب خودکار فعال نیست. feed و دانلود عمومی هنوز منتشر نشده‌اند. `builder.cjs` انتشار امضاشده را الزامی می‌کند؛ `builder.test.cjs` فقط بستهٔ TEST بدون امضا تولید می‌کند.

## تبلیغات استودیو

[راهنمای راه‌اندازی و کنترل تبلیغات](ADS-PILOT.md) شامل مسیر عمومی، محدودیت نمایش در وب، بازبینی و نحوهٔ بازگشت است. این قابلیت به دفتر مالی دسترسی ندارد.

## Customer work review

* The session's current resource revision and panel ownership checks remain authoritative. A Linux guest worker advertising protocol 2 enables additional fixed diagnostics and named systemd operations. Start, restart and reload require a service-specific confirmation and an active state check.
* Existing Laravel projects support a reviewed patch of up to eight named files under application code, routes, Blade views, CSS and JavaScript. The browser asks before sharing source. The panel checks versions including missing paths and saves a private backup. A one-use undo checks the entire batch before restoring. This does not roll back database writes or compile frontend assets.
* A customer plugin ZIP is selected only at confirmation. Studio verifies a browser-supplied digest, then the panel and target recheck the package. A single directory is required. The maximum is 4 MiB compressed, 24 MiB expanded and 1,500 entries. Only use trusted plugins. Installed plugins remain inactive. Do not send plugin bytes or hosting credentials to a model.

### Conversational site edits

A website request is scoped to one owned, enabled hosting service. Resolve its current engine on that account before consulting the selected model. The same chat request supports bounded source discovery for static HTML/CSS and existing Laravel sites, plus public WordPress page selection and versioned content edits. Matching Studio landings become a new private draft only when the owner, service, domain and active deployment match. Unknown launchers stop discovery.

Review applies a fixed patch to the panel-provided versions. The model cannot select another account, read a missing path or call a tool directly. One-time confirmation and the existing 15-minute file undo remain in effect. Planning a change does not modify the site.

For ordinary streaming models, cap site discovery and landing design responses at 4096 tokens. Explicit custom builds retain 8192. Show the cap in the composer. If the provider cuts a response short, record settled usage once and discard the incomplete proposal. Free Chat retains its separate panel limits.
