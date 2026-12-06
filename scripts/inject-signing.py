#!/usr/bin/env python3
"""
inject-signing.py
يُضيف signingConfigs في android/app/build.gradle
الاستخدام: python3 scripts/inject-signing.py <ks_path> <ks_pass> <ks_alias>
"""
import sys
import re

ks_path  = sys.argv[1]
ks_pass  = sys.argv[2]
ks_alias = sys.argv[3]

gradle_path = "android/app/build.gradle"

with open(gradle_path, "r") as f:
    content = f.read()

# إذا signing موجود بالفعل، لا نُضيفه مجدداً
if "signingConfigs" in content:
    print("✓ signingConfigs موجود بالفعل")
    sys.exit(0)

signing_block = (
    "\n    signingConfigs {\n"
    "        release {\n"
    "            storeFile file('" + ks_path + "')\n"
    "            storePassword '" + ks_pass + "'\n"
    "            keyAlias '" + ks_alias + "'\n"
    "            keyPassword '" + ks_pass + "'\n"
    "        }\n"
    "    }\n"
)

# [CAP7-SIGN-GUARD] (سارٍ في الخطّ 8 كذلك — والأهمّ فيه، فقالب 8 غيّر الصياغة
# إلى namespace = و compileSdk = بعلامة مساواة.)
# كان هذا السطر content.replace("    buildTypes {", ...)
# يعتمد على أربع مسافات بالضبط. أي تغيير في محاذاة قالب Capacitor — وهو
# ما تفعله كل ترقية — يجعل الإدراج لا يحدث إطلاقاً، بينما يطبع السكربت
# رسالة النجاح ويخرج بالرمز 0. النتيجة حزمة إصدار **غير موقّعة** لا
# تُكتشف إلا عند رفعها إلى Google Play. الآن: مطابقة لا تبالي بالمحاذاة،
# ثم تحقّق صريح من أن الإدراجين حدثا فعلاً، وإلا أُوقِف البناء.

# ① إدراج كتلة signingConfigs قبل buildTypes
content, n1 = re.subn(
    r'^([ \t]*)buildTypes\s*\{',
    lambda m: signing_block + m.group(1) + "buildTypes {",
    content,
    count=1,
    flags=re.M
)
if n1 != 1 or "signingConfigs" not in content:
    print("::error::لم يُعثر على كتلة buildTypes في %s — لم تُدرَج signingConfigs."
          % gradle_path)
    print("::error::الحزمة ستخرج غير موقّعة. راجع صياغة القالب أدناه:")
    sys.stdout.write(content[:1500])
    sys.exit(1)

# ② إدراج signingConfig داخل buildTypes > release
content, n2 = re.subn(
    r'(buildTypes\s*\{[^}]*?release\s*\{)',
    r'\1\n            signingConfig signingConfigs.release',
    content,
    count=1,
    flags=re.DOTALL
)
if n2 != 1 or "signingConfig signingConfigs.release" not in content:
    print("::error::لم يُعثر على buildTypes > release — لم يُربَط signingConfig.")
    print("::error::الحزمة ستخرج غير موقّعة. راجع صياغة القالب أدناه:")
    sys.stdout.write(content[:1500])
    sys.exit(1)

with open(gradle_path, "w") as f:
    f.write(content)

# ③ التحقّق النهائي من الملف على القرص لا من المتغيّر في الذاكرة
with open(gradle_path) as f:
    on_disk = f.read()
for needle in ("signingConfigs", "storeFile file(",
               "signingConfig signingConfigs.release"):
    if needle not in on_disk:
        print("::error::%s غائب من build.gradle بعد الكتابة" % needle)
        sys.exit(1)

print("✓ signing config مُضاف ومُتحقَّق منه في build.gradle")
