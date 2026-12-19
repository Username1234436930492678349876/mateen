<div dir="rtl">

# التثبيت

[English](INSTALLATION.md)

## المتطلبات

| العنصر | الحد الأدنى | الموصى به أو المختبَر |
|---|---|---|
| نظام التشغيل | ويندوز 10 أو 11 لتشغيل السكربتات. على لينكس وmacOS يمكن تشغيل الخادم من المصدر. | ويندوز 11 |
| بايثون | 3.10 | 3.13 أو 3.14 |
| بطاقة الرسوميات | لا حاجة إليها مع المعالج ونموذج `small` | بطاقة NVIDIA بذاكرة رسومية 4 غيغابايت على الأقل وتعريف حديث يدعم CUDA 12 |
| الذاكرة ومساحة القرص | 8 غيغابايت ذاكرة ونحو 3 غيغابايت على القرص | 16 غيغابايت ذاكرة ونحو 4 غيغابايت على القرص |
| المتصفح | Chrome أو Edge مع دعم AudioWorklet | |
| تطبيق أندرويد | Flutter 3.27 فأحدث وAndroid SDK لبناء التطبيق | |

## ويندوز

</div>

```powershell
git clone https://github.com/Username1234436930492678349876/mateen.git; cd mateen
Set-ExecutionPolicy -Scope Process Bypass
scripts\setup.ps1                 # -NoGpu to skip CUDA wheels, -Python "py -3.13" to choose Python
scripts\download-model.ps1        # or -Model small for CPU-only
scripts\start-backend.ps1 -Offline   # -Device cpu -Model small | -Lan | -Port N | -NoEngine
```

<div dir="rtl">

افتح <http://127.0.0.1:8765/>. لتشغيل جميع الفحوص استخدم `scripts\run-tests.ps1`، أو أضف `-SkipFlutter` لتجاوز فحوص التطبيق.

## لينكس وmacOS (تشغيل الخادم من المصدر)

</div>

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements.txt          # + backend/requirements-gpu.txt on NVIDIA/Linux
cd backend && python -m mateen_server --model small --device cpu
```

<div dir="rtl">

يُنزل النموذج إلى `./models` عند التشغيل الأول. يمكنك استخدام `--offline` بعد ذلك.

## الإعدادات

استخدم خيارات سطر الأوامر أو متغيرات البيئة `MATEEN_*`. يمكنك وضع المتغيرات في ملف `.env` في جذر المستودع. انظر [`.env.example`](../.env.example).

## تطبيق أندرويد

</div>

```powershell
scripts\start-backend.ps1 -Lan    # prints LAN address + access token; allow Python on *Private* networks only
scripts\build-android.ps1         # generates android/, patches the manifest, runs tests, builds a debug APK
```

<div dir="rtl">

ثبّت ملف APK، ثم افتح **الاتصال بالخادم** وأدخل العنوان ورمز الوصول اللذين طبعهما السكربت.
يجب أن يتصل الهاتف والحاسوب بشبكة واي فاي موثوقة واحدة. لم يُختبر التطبيق بعد على هاتف فعلي.

## إزالة التثبيت

احذف مجلد المشروع. يُحفظ سجلك في `userdata/` والنماذج في `models/`. لا يُثبّت شيء على مستوى النظام.

</div>
