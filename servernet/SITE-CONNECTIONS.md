# اتصال هاست و سایت در استودیو

در [اتصال‌ها](https://studio.servernet.cloud/#connectors) گزینهٔ «اتصال سایت» را بزنید. برای هر سایت یک حساب با کمترین سطح دسترسی لازم بسازید. اطلاعات ورود را فقط در فرم اتصال وارد کنید. رمز در چت، نشانی سایت یا نام اتصال جایی ندارد.

| روش | اطلاعات مورد نیاز | دامنهٔ ویرایش |
| --- | --- | --- |
| وردپرس | دامنه و پوشهٔ نصب در صورت نیاز، نام کاربری و رمز برنامه از بخش کاربران و شناسنامه | متن برگه‌ها و نوشته‌های منتشرشده و بدون رمز، با دسترسی ویرایش آن حساب |
| Web Disk سی‌پنل | نام سرور با گواهی معتبر، حساب اختصاصی Web Disk در پوشهٔ سایت و رمز آن | فایل HTML یا CSS موجود در پوشهٔ اختصاصی |
| SFTP | نام هاست، پوشهٔ سایت، حساب محدود، رمز و اثرانگشت SHA256 دریافتی از میزبان | فایل HTML یا CSS موجود در مسیر انتخابی |

## استفاده

۱. «ذخیره و آزمایش» را بزنید. پس از تأیید، «استفاده در چت» را بزنید و برگه یا مسیر فایل را انتخاب کنید. برای وردپرس گزینه‌های برگه و نوشته جدا هستند. مثلاً برای SFTP با نشانی `host.example.com/public_html`، مسیر `index.html` یا `assets/site.css` را وارد کنید.

۲. با مدل گفت‌وگوی دلخواه بنویسید «عنوان اصلی صفحه را کوتاه‌تر کن» یا برای فایل CSS بگویید «رنگ تیترها را سرمه‌ای کن». با هر پیام، بخش محدودی از متن یا مقدارهای سبک صفحه به همان مدل فرستاده می‌شود و تعرفهٔ عادی مدل برقرار است. برای صفحه‌های دارای اطلاعات شخصی یا محرمانه از این قابلیت استفاده نکنید.

۳. نام سایت، نشانی، مسیر و تمام مقدارهای قبل و بعد را بررسی کنید. فقط دکمهٔ «اعمال روی سایت» تغییر می‌دهد. پاسخ مدل به‌تنهایی تأیید انتشار نیست. پیشنهاد پس از ۱۵ دقیقه منقضی می‌شود. در صورت تأیید نتیجه، تا یک ساعت در همان نشست دکمهٔ بازگردانی در دسترس است. اگر محتوای مرجع تغییر کند باید پیشنهاد تازه بگیرید.

۴. تغییر مدل در همان چت اتصال انتخاب‌شده را نگه می‌دارد. دکمهٔ ضربدر، سایت را از پیام‌های بعدی جدا می‌کند. در گفت‌وگوی دیگر یا پس از بارگذاری دوباره، از دکمهٔ «سایت» همان اتصال ذخیره‌شده را انتخاب کنید. برای حذف کامل، در «اتصال‌ها» آن را حذف و در صورت لزوم دسترسی را در خود هاست هم لغو کنید. این کار تغییر منتشرشده یا تاریخچهٔ قبلی را پاک نمی‌کند.

## رفع اشکال

- برای وردپرس از دامنهٔ نهایی HTTPS، رمز برنامهٔ مجزا و دسترسی REST استفاده کنید. در هاست، ارسال هدر Authorization را بررسی کنید. مسیرهای تغییرمکان‌دار دنبال نمی‌شوند.
- برای Web Disk از حساب جداگانهٔ دارای دسترسی خواندن و نوشتن، پورت ۲۰۷۸ و پشتیبانی سرور از ETag قوی و نوشتن شرطی استفاده کنید.
- برای SFTP پورت ۲۲، اثرانگشت معتبر و امکان جایگزینی اتمی فایل لازم است. ریشهٔ حساب را به پوشهٔ سایت محدود کنید. از حساب مدیر سیستم استفاده نکنید.
- در صورت مبهم بودن نتیجهٔ نوشتن، نسخهٔ روی سایت را از پنل هاست بررسی کنید. نوشتن را خودکار تکرار نکنید. اگر مدل قالب قابل اجرا نداد، پیام کوتاه‌تری با یک درخواست مشخص بنویسید. هر ارسال تازه می‌تواند هزینهٔ مدل داشته باشد.

## Implementation and limits

The hosted Python application and its three customer locales live under `servernet/`. This feature reuses the existing connector vault, session checks, CSRF, Gateway and billing flow. No additional application keys or runtime dependencies are required. No Laravel or desktop package changes are needed.

- The customer selects the site and one existing resource. No remote login details enter the supplied model context. Only an opaque connector ID and resource selection accompany a normal chat request from the browser. The model sees bounded text or simple CSS fields. Customer prompts and the model's summary follow ordinary chat retention. The model could quote page text in its reply.
- Inputs are public-address checked, destination IPs are pinned, TLS verification remains enabled, and HTTP redirects and ambient proxies are disabled. The SFTP client checks the host fingerprint before password authentication and opens the SFTP subsystem only. Existing SSH key checks keep their original authentication-only behavior.
- WordPress uses port 443 and an application password. Only published pages and posts with editable unprotected content can be selected. Web Disk requires an account restricted to the site's directory on port 2078. SFTP accepts a jailed home directory or a path starting with public_html, httpdocs, www or htdocs. File names use letters, numbers, underscores or hyphens and one extension from html, htm or css. Hidden files, absolute paths and SFTP symlinks are refused.
- Only UTF-8 documents up to 256 KiB are eligible. At most 160 fields within the context budget are presented to the model. At most 12 replacements are accepted per response. Text changes preserve surrounding HTML. CSS changes support simple hex colors and numeric size or spacing declarations with matching units. No new files, arbitrary HTML, script execution, PHP, databases, plugin installation, control-panel administration or shell commands are exposed.
- A separate server-side action is required to apply, dismiss or undo. Changes are encrypted and bound to the session, account, conversation, connection, exact resource and original content. A one-time transactional claim prevents automatic retries. Writes on a connection are serialized. The service rechecks content before applying and verifies by reading it back. Web Disk requires If-Match, and SFTP uses a temporary sibling and POSIX rename. WordPress and SFTP cannot eliminate a race with external writers between the final read and write. Keep an independent backup.
- The startup schema additions are site_changes, site_limits, their indexes and cleanup triggers. Expired reviews are inaccessible and cleared on subsequent site activity. Logout clears session proposals. Removing the connection clears its proposals. Operational rollback restores the previous Python and web entry files and source URL under the release locks, then restarts only the Studio application. Retain the database, schema additions and immutable assets. Never restore an old customer database over newer sessions.
- Run the hosted pytest suite, the locked web tests and production build. With Python Playwright and a Chromium executable, run `python servernet/tools/check_site_ui.py` from the repository root, setting CHROMIUM_BIN if needed. That check serves the built application against synthetic API responses. Verify the pinned source link, health, anonymous denials, bundle hashes and existing application routes on the actual deployment.

[WordPress application passwords](https://developer.wordpress.org/advanced-administration/security/application-passwords/) · [WordPress pages API](https://developer.wordpress.org/rest-api/reference/pages/) · [cPanel Web Disk](https://docs.cpanel.net/cpanel/files/web-disk/) · [AsyncSSH API](https://asyncssh.readthedocs.io/en/latest/api.html)
