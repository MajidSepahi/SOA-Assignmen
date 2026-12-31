# رزرو گروهی اتاق مطالعه

این نمونهٔ آموزشی سه بخش مستقل دارد. فایل XML برای اجرای آزمایش روی WSO2 است. گذرگاه پایتون از معماری Synapse الهام گرفته و از طریق MCP با دو فرایند تقویم و اتاق‌ها حرف می‌زند. حالت مدل زبانی دو عامل با نقش و پیام سیستمی جدا روی یک مدل محلی اجرا می‌کند. برای اجرای برنامهٔ پایتون نیازی به روشن بودن WSO2 نیست.

## ۱. اجرای سریع

پایتون ۳٫۱۲ پیشنهاد می‌شود. از پوشه‌ای که فایل `main.py` در آن است اجرا کنید. بار اول نصب بسته‌ها اینترنت می‌خواهد. کلید API لازم نیست.

**ویندوز، در PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --people 4 --trace run.local.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**لینوکس یا macOS**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py --people 4 --trace run.local.json
.venv/bin/python -m unittest discover -s tests -v
```

در دستورهای بعدی به جای `python` از همان پایتون محیط مجازی بالا استفاده کنید. اگر در ویندوز دستور `py` ندارید و `python --version` نسخهٔ ۳٫۱۲ را نشان می‌دهد، دستور اول را با `python -m venv .venv` اجرا کنید.

| درخواست در حالت قاعده‌محور | نتیجهٔ مورد انتظار |
| --- | --- |
| `python main.py --people 4` | ساعت ۹ رد می‌شود، ساعت ۱۱ اتاق Cedar تأیید می‌شود. |
| `python main.py --people 4 --preference latest` | ساعت ۱۴ اتاق Maple |
| `python main.py --people 9` | هیچ اتاقی ظرفیت ندارد. هیچ رزروی ثبت نمی‌شود. |
| `python main.py --people 0` | خطای اعتبارسنجی |

بدون `--model` تصمیم‌ها طبق قواعد قطعی گرفته می‌شوند. هر دو سرور در هر دو حالت واقعی‌اند. داده‌ها برای یک روز فرضی و در حافظهٔ فرایندهای سرور هستند. هر بار که برنامه پایان می‌یابد، دو سرور بسته می‌شوند و اجرای بعدی از ابتدا شروع می‌شود.

## ۲. بازتولید اجرای واقعی دو عامل زبانی

۱. از [انتشار b6500 پروژهٔ llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b6500) بستهٔ سازگار را دریافت و کامل استخراج کنید. برای ویندوز معمولی ۶۴ بیتی فایل `llama-b6500-bin-win-cpu-x64.zip` و برای لینوکس اینتل / AMD فایل `llama-b6500-bin-ubuntu-x64.zip` مناسب است. کتابخانه‌های کنار فایل اجرایی را نگه دارید.

۲. فایل [Qwen3-0.6B-Q8_0.gguf](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/main/Qwen3-0.6B-Q8_0.gguf) با حجم حدود ۶۱۰ مگابایت را بگیرید. مدل و پوشهٔ سرور را بیرون از پروژه نگه دارید. مشخصات و مجوز مدل در [صفحهٔ مدل](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF) آمده است.

۳. مسیر دو فایل را در دستور زیر مطابق دستگاه عوض کنید. برنامه خودش سرور را روی پورت ۸۰۸۸ اجرا می‌کند و پس از اتمام آن را می‌بندد.

```powershell
.\.venv\Scripts\python.exe with_model.py --server "C:\models\llama-server.exe" --weights "C:\models\Qwen3-0.6B-Q8_0.gguf" --id demo-04 --trace model.local.json
```

```bash
.venv/bin/python with_model.py --server "$HOME/models/llama-server" --weights "$HOME/models/Qwen3-0.6B-Q8_0.gguf" --id demo-04 --trace model.local.json
```

اگر سرور سازگار با OpenAI را خودتان با نام مدل `Qwen3-0.6B` روی همان پورت راه انداخته‌اید، فقط این فرمان را اجرا کنید.

```bash
python main.py --model Qwen3-0.6B --port 8088 --trace model.local.json
```

نتیجهٔ ثبت‌شدهٔ اجرای محلی در [گزارش پیام‌ها](evidence/llm.json) موجود است. سه پاسخ مدل به ترتیب 09:00، 11:00 و Cedar بود. اجرای مدل روی دستگاه دیگر می‌تواند انتخاب متفاوتی داشته باشد. خروجی خارج از فهرست مجاز خطا می‌دهد. خطای مدل به اجرای خودکار قواعد منجر نمی‌شود.

## ۳. معماری و مسیر داده

- [گذرگاه پیام](bus.py) توابع ساخت پیام، کنترل ورودی، تغییر نام فیلد، مسیریابی، فراخوانی ابزار، قالب‌بندی خروجی و بازگرداندن خطا را دارد. مشخصات مقصدها در REGISTRY است. یک شناسه در تمام پیام‌های یک درخواست تکرار می‌شود.
- [عامل‌ها](agents.py) برای حداکثر سه دور پیشنهاد و پاسخ ردوبدل می‌کنند. عامل تقویم گزینه‌ها را با ساعات آزاد گروه اشتراک می‌گیرد. عامل اتاق درخواست را با فهرست اتاق‌های دارای ظرفیت تطبیق می‌دهد. مدل فقط از میان گزینه‌های عرضه‌شده انتخاب می‌کند. کد مسئول اجرای ابزار و بررسی اعتبار خروجی است.
- [سرور تقویم](servers/calendar_mcp.py) دو ابزار free_slots و add_event دارد. [سرور اتاق](servers/rooms_mcp.py) ابزارهای availability، reserve و release را ارائه می‌کند. گذرگاه هر دو سرور را با Python SDK و stdio شروع می‌کند، با initialize مذاکره می‌کند و با list_tools وجود ابزارها را می‌سنجد.
- درخواست تکراری با همان شناسه و ورودی در ابزار reserve رزرو دیگری نمی‌سازد. اگر تقویم پس از رزرو، تداخل صریح اعلام کند، ابزار release رزرو را پس می‌گیرد. اگر پاسخ عملیات نوشتن به‌موقع نرسد، وضعیت نامعلوم است. برای کاربرد عملی ذخیره‌سازی ماندگار، کنترل هم‌زمانی و بررسی وضعیت تراکنش لازم است.

## ۴. بازتولید آزمایش WSO2

نسخه‌های آزمایشگاهی را روی محیط محلی ایزوله اجرا کنید و پورت‌ها را در اینترنت منتشر نکنید. این دو آزمایش مستقل‌اند. [راهنمای راه‌اندازی EI](https://wso2docs.atlassian.net/wiki/spaces/EI660/pages/6520949/Running%2Bthe%2BProduct) و [پورت‌های MI](https://mi.docs.wso2.com/en/4.4.0/install-and-setup/setup/reference/default-product-ports/) مبنای کار هستند.

| بسته | جاوا در این آزمایش | فایل اجرا از ریشهٔ بسته | پورت |
| --- | --- | --- | --- |
| [WSO2 EI 6.6.0](https://github.com/wso2/product-ei/releases/tag/v6.6.0) با پروفایل ESB | JDK 8 | `bin/integrator.sh` یا `bin\integrator.bat` | 8280 |
| [WSO2 MI 4.4.0](https://github.com/wso2/product-integrator-mi/releases/tag/v4.4.0) | JDK 21 | `bin/micro-integrator.sh` یا `bin\micro-integrator.bat` | 8290 |

۱. بستهٔ ZIP انتخابی را استخراج کنید. در همان ترمینال JAVA_HOME را روی پوشهٔ JDK مناسب بگذارید و `bin` آن را ابتدای PATH قرار دهید. با `java -version` بررسی کنید.

۲. در ریشهٔ بسته مسیر زیر را ایجاد کنید و فایل [StudyRoomAPI.xml](wso2/StudyRoomAPI.xml) را داخل آن کپی کنید.

```text
repository/deployment/server/synapse-configs/default/api/
```

۳. در ریشهٔ بسته فرمان ستون اجرا را بزنید. در لینوکس قبل از مسیر `sh` و در PowerShell قبل از مسیر `.\` بگذارید. پس از پیام راه‌اندازی، فرمان متناسب را در ترمینال دوم اجرا کنید. روی ویندوز می‌توانید از `curl.exe` استفاده کنید.

```bash
curl -i http://127.0.0.1:8280/study/health
curl -i http://127.0.0.1:8290/study/health
```

۴. انتظار می‌رود پاسخ HTTP 200 با بدنهٔ `{"service":"study-room","status":"ready"}` برگردد. با Ctrl+C سرور را ببندید. شواهد در [EI](evidence/ei.txt) و [MI](evidence/mi.txt) قرار دارد. پاسخ سلامت فقط استقرار API و پردازش پیام را آزمایش می‌کند. گردش رزرو در بخش پایتون آزمایش شده است.

## ۵. منابع و شواهد

[مرور فارسی سه ESB و منابع اصلی](docs/ESB-notes.pdf) ، [مخازن و آمار](evidence/repositories.json) ، [آزمون‌های نسخهٔ پایه](evidence/tests.txt) ، [اجرای بدون ظرفیت](evidence/no-capacity.json) ، [مرجع پیکربندی Synapse](https://synapse.apache.org/userguide/config.html) ، [سرورهای مرجع MCP](https://github.com/modelcontextprotocol/servers) و [نسخهٔ SDK](https://github.com/modelcontextprotocol/python-sdk/tree/v1.29.0).

فرمان `python make_zip.py` از کد، آزمون‌ها، مستندات و شواهد، یک فایل `SOA-final.zip` در پوشهٔ پروژه می‌سازد. فهرست فایل‌های مجاز در ابتدای اسکریپت است. پوشهٔ محیط مجازی، مخزن گیت، فایل‌های شخصی و وزن مدل به بسته نمی‌روند.
