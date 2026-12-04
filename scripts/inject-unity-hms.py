#!/usr/bin/env python3
"""
inject-unity-hms.py
ينسخ إضافة Unity Ads الأصليّة إلى المشروع المولَّد ويُسجّلها في MainActivity.
الاستخدام: python3 scripts/inject-unity-hms.py

لماذا حقنٌ لا ملفٌّ في المستودع:
  android/ في .gitignore ويُولَّد من الصفر في كلّ بناء، فالملفّ
  المنسوخ يدويّاً يضيع. ومصدرُ الحقيقة هو android-patches/java/.

لماذا التسجيل في MainActivity:
  Capacitor يكتشف تلقائيّاً إضافات حزم npm فقط (عبر capacitor.plugins.json).
  أمّا إضافةٌ محلّيّةٌ في حزمة التطبيق فتحتاج registerPlugin() صريحة،
  وتُستدعى قبل super.onCreate() وإلا أقلع الجسر دونها.
"""
import os, re, shutil, sys

PKG        = "com.rondatahiro.myapp"
PKG_PATH   = PKG.replace(".", "/")
SRC_JAVA   = "android-patches/java/UnityAdsHmsPlugin.java"
DST_DIR    = "android/app/src/main/java/%s" % PKG_PATH
DST_JAVA   = "%s/UnityAdsHmsPlugin.java" % DST_DIR
MAIN_ACT   = "%s/MainActivity.java" % DST_DIR
PLUGIN_CLS = "UnityAdsHmsPlugin"


def fail(msg):
    print("::error::%s" % msg)
    sys.exit(1)


# ── ① نسخ الإضافة ────────────────────────────────────────────────
if not os.path.exists(SRC_JAVA):
    fail("%s غير موجود في المستودع" % SRC_JAVA)

if not os.path.isdir(DST_DIR):
    fail("%s غير موجود — شغّل «npx cap add android» أولاً" % DST_DIR)

shutil.copyfile(SRC_JAVA, DST_JAVA)
if not os.path.exists(DST_JAVA):
    fail("فشل نسخ الإضافة إلى %s" % DST_JAVA)
print("✓ نُسخت الإضافة → %s" % DST_JAVA)

# تحقّقٌ من المحتوى لا من وجود الملفّ وحده
with open(DST_JAVA, encoding="utf-8") as f:
    body = f.read()
for needle in ("@CapacitorPlugin(name = \"UnityAdsHms\")", "public class %s" % PLUGIN_CLS):
    if needle not in body:
        fail("الملفّ المنسوخ لا يحوي «%s»" % needle)
print("✓ المحتوى سليم (%d سطراً)" % body.count("\n"))


# ── ② تسجيل الإضافة في MainActivity ──────────────────────────────
if not os.path.exists(MAIN_ACT):
    fail("%s غير موجود" % MAIN_ACT)

with open(MAIN_ACT, encoding="utf-8") as f:
    act = f.read()

if PLUGIN_CLS in act:
    print("✓ MainActivity: الإضافة مسجَّلة مسبقاً — لا تكرار")
    sys.exit(0)

orig = act

# (أ) الجسم الفارغ: «extends BridgeActivity {}» — الشكل الذي يولّده Capacitor
empty = re.compile(r"(class\s+MainActivity\s+extends\s+BridgeActivity\s*\{)(\s*)(\})")
m = empty.search(act)
if m:
    act = act[:m.start()] + (
        "class MainActivity extends BridgeActivity {\n"
        "    @Override\n"
        "    public void onCreate(android.os.Bundle savedInstanceState) {\n"
        "        // [UNITY-HMS] قبل super: الجسر يقرأ الإضافات المسجَّلة\n"
        "        // أثناء onCreate، فتسجيلٌ بعده لا يصل إليه.\n"
        "        registerPlugin(%s.class);\n"
        "        super.onCreate(savedInstanceState);\n"
        "    }\n"
        "}" % PLUGIN_CLS
    ) + act[m.end():]
    print("✓ MainActivity: أُنشئت onCreate وسُجّلت الإضافة")
else:
    # (ب) onCreate موجودة: أدرج السطر قبل super.onCreate مباشرةً
    sup = re.compile(r"(\n\s*)(super\.onCreate\s*\()")
    m2 = sup.search(act)
    if not m2:
        fail("تعذّر تسجيل الإضافة: لا جسمَ فارغ ولا super.onCreate في MainActivity")
    indent = m2.group(1)
    act = act[:m2.start()] + indent + "registerPlugin(%s.class);" % PLUGIN_CLS + act[m2.start():]
    print("✓ MainActivity: أُدرج التسجيل قبل super.onCreate")

if act == orig:
    fail("لم يتغيّر MainActivity — لم يُسجَّل شيء")

with open(MAIN_ACT, "w", encoding="utf-8") as f:
    f.write(act)

# ── ③ تحقّقٌ من القرص ────────────────────────────────────────────
with open(MAIN_ACT, encoding="utf-8") as f:
    final = f.read()

if ("registerPlugin(%s.class)" % PLUGIN_CLS) not in final:
    fail("فشل التحقّق — التسجيل غير موجود في MainActivity بعد الكتابة")

if final.count("registerPlugin(%s.class)" % PLUGIN_CLS) != 1:
    fail("التسجيل مكرَّر %d مرّة" % final.count("registerPlugin(%s.class)" % PLUGIN_CLS))

print("✓ تحقّقٌ من القرص: التسجيل موجود مرّةً واحدة")
print("\n=== MainActivity.java بعد الحقن ===")
print(final)
