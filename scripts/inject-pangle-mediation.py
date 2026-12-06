#!/usr/bin/env python3
"""
inject-pangle-mediation.py
يُضيف محوّل توسّط Pangle (ByteDance) إلى app/build.gradle.
الاستخدام: python3 scripts/inject-pangle-mediation.py

لماذا سكربت حقنٍ ولا ملفٌّ في المستودع:
  مجلّد android/ مولَّدٌ بالكامل — فهو في .gitignore، وينشئه
  «npx cap add android» من الصفر في كلّ بناء. فأيّ تعديلٍ على
  app/build.gradle يُكتب هنا لا هناك، وإلا ضاع عند أوّل بناء.
  (المنطق نفسه الذي من أجله كُتب inject-unity-mediation.py.)

لماذا 8.3.0.3.0 لا 7.9.0.6.0:
  سجلّ تغييرات المحوّل الرسميّ يُصرّح بالنسخة التي «بُنيت واختُبرت»
  مع كلّ إصدارٍ من Google Mobile Ads SDK. و8.3.0.3.0 هي أحدثُ نسخةٍ
  بُنيت واختُبرت مع GMA 25.4.0 — وهي النسخة التي يثبّتها
  [CAP8-ADS-PIN] في build-android.yml، والتي يُطابقها محوّلُ Unity
  4.20.0.1 أيضاً. أمّا 8.4.0.5.0 فمبنيّةٌ على GMA 25.5.0، واختيارُها
  كان سيرفع play-services-ads إلى 25.5.0 في حلّ التبعيّات (الأعلى
  يفوز)، فيَنفكّ التثبيتُ بصمتٍ ويخرج محوّلُ Unity عن اقترانه المُجرَّب.

لماذا سطرٌ واحدٌ لا سطران (خلافاً لـUnity):
  دليلُ Google لـUnity يُدرج المحوّل ومكتبةَ Unity معاً، أمّا دليلُ
  Pangle فيُدرج المحوّل وحده: المحوّل يجرّ com.pangle.global:ads-sdk
  تبعيّةً انتقاليّةً بالنسخة المُجرَّبة معه. وتثبيتُها يدويّاً هنا
  يُخاطر بازدواج النسخ لا بمنعه.

ما لا يفعله هذا السكربت:
  لا يستدعي Pangle SDK في الشفرة، ولا يضع App ID في المانيفست —
  فمعرّفا التطبيق والموضع يُضبطان في لوحة AdMob وحدها، والمحوّل
  يتلقّاهما في ردّ الخادم مع كلّ طلب إعلان. ولا يُضيف قواعد ProGuard:
  حزمةُ Pangle تشحن قواعدها المُستهلكة داخل الـAAR فيطبّقها R8
  تلقائياً — وهو المبدأ المكتوب في android-patches/proguard-rules.pro.
"""
import re, sys, os

APP_GRADLE = "android/app/build.gradle"

# محوّل توسّط Pangle (ROW) — يُطابق GMA 25.4.0 المثبّتة في الـCI
ADAPTER_KEY     = "com.google.ads.mediation:pangle"
ADAPTER_VERSION = "8.3.0.3.0"

# النسخة التي يجب أن تبقى مثبّتةً بعد إضافة المحوّل
GMA_EXPECTED    = "25.4.0"

if not os.path.exists(APP_GRADLE):
    print("::error::%s غير موجود — شغّل «npx cap add android» أولاً" % APP_GRADLE)
    sys.exit(1)

# ── ① المستودعان اللذان يُجلب منهما المحوّل والـSDK ───────────────
#    المحوّل على Maven الخاصّ بـGoogle، وPangle SDK على Maven Central.
#    قالبُ Capacitor يُدرجهما افتراضاً — لكنّ الافتراضَ ليس تحقّقاً:
#    لو أسقط قالبٌ لاحقٌ أحدَهما لفشل البناءُ برسالةٍ غامضةٍ عن أداةٍ
#    مفقودة، لا عن مستودع. نفحص هنا فنُعطي السببَ مباشرةً.
ROOT_GRADLE = "android/build.gradle"
SETTINGS    = "android/settings.gradle"
repo_src = ""
for f in (ROOT_GRADLE, SETTINGS):
    if os.path.exists(f):
        with open(f, "r") as fh:
            repo_src += fh.read()
missing = [r for r in ("google()", "mavenCentral()") if r not in repo_src]
if missing:
    print("::error::مستودعاتٌ ناقصة في %s / %s: %s"
          % (ROOT_GRADLE, SETTINGS, " و".join(missing)))
    print("::error::محوّل Pangle على Maven الخاصّ بـGoogle، وPangle SDK على Maven Central.")
    sys.exit(1)
print("✓ المستودعان google() وmavenCentral() موجودان")


with open(APP_GRADLE, "r") as f:
    app = f.read()

if ADAPTER_KEY in app:
    print("✓ محوّل Pangle موجود مسبقاً — لا تكرار")
    sys.exit(0)

block = (
    "\n    // ── [PANGLE-MEDIATION] محوّل Pangle داخل مزاد AdMob ──\n"
    "    // يُزايد Pangle على كلّ طلب إعلانٍ إلى جانب AdMob وUnity.\n"
    "    // التوسّط شفّافٌ تماماً لشفرة JavaScript: لا سطرَ يتغيّر فيها،\n"
    "    // ومعرّفا التطبيق والموضع يُضبطان في لوحة AdMob لا هنا.\n"
    "    // 8.3.0.3.0 هي أحدثُ نسخةٍ بُنيت واختُبرت مع GMA %s —\n"
    "    // وهي النسخة التي يثبّتها [CAP8-ADS-PIN] ويُطابقها محوّل Unity.\n"
    "    implementation '%s:%s'\n"
    % (GMA_EXPECTED, ADAPTER_KEY, ADAPTER_VERSION)
)

# الإدراج في أوّل كتلة dependencies — وهي كتلة الوحدة في app/build.gradle
new_app, n = re.subn(r"(dependencies\s*\{)", r"\1" + block.replace("\\", "\\\\"), app, count=1)

if n != 1:
    print("::error::لم يُعثر على كتلة dependencies في %s — لم يُضَف محوّل Pangle" % APP_GRADLE)
    sys.exit(1)

with open(APP_GRADLE, "w") as f:
    f.write(new_app)

# تحقّقٌ من القرص لا من الذاكرة — السبب نفسه الذي من أجله شُدّد inject-signing.py:
# كتابةٌ تفشل بصمت تُنتج حزمةً بلا توسّط، ولا يظهر ذلك إلا في تقارير
# الإيرادات بعد أسابيع.
with open(APP_GRADLE, "r") as f:
    on_disk = f.read()

if ("%s:%s" % (ADAPTER_KEY, ADAPTER_VERSION)) not in on_disk:
    print("::error::فشل التحقّق — %s غير موجود في %s بعد الكتابة" % (ADAPTER_KEY, APP_GRADLE))
    sys.exit(1)

if on_disk.count(ADAPTER_KEY) != 1:
    print("::error::محوّل Pangle مكرَّر %d مرّة" % on_disk.count(ADAPTER_KEY))
    sys.exit(1)

print("✓ App build.gradle: أُضيف %s:%s" % (ADAPTER_KEY, ADAPTER_VERSION))
print("⚠ تذكير: المحوّل لا يعمل حتى تُضاف Pangle مصدرَ إعلانٍ في مجموعة")
print("  التوسّط لكلّ وحدة في لوحة AdMob، مع App ID ومعرّف الموضع.")
