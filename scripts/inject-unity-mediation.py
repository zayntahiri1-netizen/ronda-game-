#!/usr/bin/env python3
"""
inject-unity-mediation.py
يُضيف محوّل توسّط Unity Ads إلى app/build.gradle.
الاستخدام: python3 scripts/inject-unity-mediation.py

لماذا سكربت حقنٍ ولا ملفّ في المستودع:
  مجلّد android/ مولَّدٌ بالكامل — فهو في .gitignore، وينشئه
  «npx cap add android» من الصفر في كلّ بناء. فأيّ تعديلٍ على
  app/build.gradle يُكتب هنا لا هناك، وإلا ضاع عند أوّل بناء.

لماذا هذه النسخة بالذات:
  سجلّ تغييرات المحوّل الرسميّ يقول إنّ 4.20.0.1 «بُني واختُبر» مع
  Google Mobile Ads SDK 25.4.0 — وهي النسخة التي يثبّتها
  [CAP8-ADS-PIN] في build-android.yml. والمحوّل يجرّ معه
  com.unity3d.ads:unity-ads:4.20.0 تبعيّةً انتقاليّة، فلا داعي
  لإضافتها يدويّاً ولا لتثبيتها نسخةً ثانية (ذلك يُنتج تعارضاً).

ما لا يفعله هذا السكربت:
  لا يُفعّل Unity وحده. التوسّط يحتاج ضبطاً في لوحة AdMob:
  مجموعة توسّط لكلّ وحدة، فيها Unity Ads مع Game ID ومعرّف الموضع.
  دون ذلك يبقى المحوّل حِملاً ميّتاً في الحزمة ولا يُزايد أحد.
"""
import re, sys, os

APP_GRADLE = "android/app/build.gradle"

# محوّل توسّط Unity — يُطابق GMA 25.4.0 المثبّتة في الـCI
ADAPTER_KEY     = "com.google.ads.mediation:unity"
ADAPTER_VERSION = "4.20.0.1"
# ومكتبة Unity نفسها، مثبّتةً صراحةً لا موروثةً انتقاليّاً:
# دليل Google يُدرج الاثنتين، والتثبيت الصريح يمنع انزلاق النسخة
# تحت أقدام قياسات R8 — المنطق نفسه الذي من أجله ثُبّتت 25.4.0.
UNITY_KEY       = "com.unity3d.ads:unity-ads"
UNITY_VERSION   = "4.20.0"

if not os.path.exists(APP_GRADLE):
    print("::error::%s غير موجود — شغّل «npx cap add android» أولاً" % APP_GRADLE)
    sys.exit(1)

with open(APP_GRADLE, "r") as f:
    app = f.read()

if ADAPTER_KEY in app:
    print("✓ محوّل Unity موجود مسبقاً — لا تكرار")
    sys.exit(0)

block = (
    "\n    // ── [UNITY-MEDIATION] محوّل Unity Ads داخل مزاد AdMob ──\n"
    "    // يُزايد Unity على كلّ طلب إعلانٍ إلى جانب شبكة AdMob نفسها،\n"
    "    // فيرتفع سعر الألف المؤثّر دون تغيير سطرٍ واحد في JavaScript:\n"
    "    // التوسّط شفّافٌ تماماً لشفرة التطبيق.\n"
    "    // النسختان متطابقتان قصداً: سجلّ المحوّل يقول إنّ 4.20.0.1\n"
    "    // بُني واختُبر مع GMA 25.4.0 و Unity Ads 4.20.0.\n"
    "    implementation '%s:%s'\n"
    "    implementation '%s:%s'\n"
    % (ADAPTER_KEY, ADAPTER_VERSION, UNITY_KEY, UNITY_VERSION)
)

# الإدراج في أوّل كتلة dependencies — وهي كتلة الوحدة في app/build.gradle
new_app, n = re.subn(r"(dependencies\s*\{)", r"\1" + block.replace("\\", "\\\\"), app, count=1)

if n != 1:
    print("::error::لم يُعثر على كتلة dependencies في %s — لم يُضَف محوّل Unity" % APP_GRADLE)
    sys.exit(1)

with open(APP_GRADLE, "w") as f:
    f.write(new_app)

# تحقّقٌ من القرص لا من الذاكرة — السبب نفسه الذي من أجله شُدّد inject-signing.py:
# كتابةٌ تفشل بصمت تُنتج حزمةً بلا توسّط، ولا يظهر ذلك إلا في تقارير الإيرادات بعد أسابيع.
with open(APP_GRADLE, "r") as f:
    on_disk = f.read()

for key, ver in ((ADAPTER_KEY, ADAPTER_VERSION), (UNITY_KEY, UNITY_VERSION)):
    if ("%s:%s" % (key, ver)) not in on_disk:
        print("::error::فشل التحقّق — %s غير موجود في %s بعد الكتابة" % (key, APP_GRADLE))
        sys.exit(1)

print("✓ App build.gradle: أُضيف %s:%s" % (ADAPTER_KEY, ADAPTER_VERSION))
print("✓ App build.gradle: أُضيف %s:%s" % (UNITY_KEY, UNITY_VERSION))
print("⚠ تذكير: المحوّل لا يعمل حتى تُنشئ مجموعة توسّط في لوحة AdMob")
