package com.rondatahiro.myapp;

import android.app.Activity;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

import com.unity3d.ads.IUnityAdsInitializationListener;
import com.unity3d.ads.IUnityAdsLoadListener;
import com.unity3d.ads.IUnityAdsShowListener;
import com.unity3d.ads.UnityAds;
import com.unity3d.ads.UnityAdsShowOptions;
import com.unity3d.services.banners.BannerErrorInfo;
import com.unity3d.services.banners.BannerView;
import com.unity3d.services.banners.UnityBannerSize;

/**
 * UnityAdsHmsPlugin — مسار الإعلانات لأجهزة بلا خدمات Google.
 *
 * ═══ لماذا هذه الإضافة أصلاً ═══
 * مزاد AdMob يحتاج خدمات Google Play. وعلى أجهزة هواوي الحديثة لا
 * توجد، فتهبط نسبة الملء إلى حدٍّ لا يُعتدّ به. فنتجاوز المزاد كلّه
 * هناك ونطلب الإعلان من Unity مباشرةً — وUnity لا يحتاج خدمات Google.
 *
 * ═══ مبدأ السلامة ═══
 * كلُّ دالّةٍ هنا مغلّفةٌ بـtry/catch وتعود بمسارٍ آمن عند أيّ فشل.
 * والأهمّ: hasGms() وحدها هي التي تعمل على كلّ جهاز، فإن أخفقت
 * أعادت true — أي «افترض وجود Google» — فيبقى التطبيق على مساره
 * الحاليّ المُجرَّب ولا يسلك طريقاً جديداً بسبب خطأٍ في الفحص.
 * أمّا بقيّة الدوالّ فلا تُستدعى إلا على أجهزة HMS، فنطاقُ أيّ عطبٍ
 * فيها محصورٌ بأجهزةٍ إعلاناتُها معطَّلةٌ عمليّاً أصلاً.
 *
 * ═══ الربط ═══
 * الملف يُنسخ إلى android/app/src/main/java/com/rondatahiro/myapp/
 * ويُسجَّل في MainActivity عبر scripts/inject-unity-hms.py أثناء الـCI،
 * لأنّ مجلّد android/ مولَّدٌ ولا يُحفظ في المستودع.
 */
@CapacitorPlugin(name = "UnityAdsHms")
public class UnityAdsHmsPlugin extends Plugin {

    private static final String TAG = "UnityAdsHms";

    private boolean initialized = false;
    private boolean initializing = false;
    private BannerView bannerView = null;
    private FrameLayout bannerHost = null;

    // ─────────────────────────────────────────────────────────────
    //  ① فحص خدمات Google — الدالّة الوحيدة التي تعمل على كلّ جهاز
    // ─────────────────────────────────────────────────────────────
    @PluginMethod
    public void hasGms(PluginCall call) {
        boolean available = true;   // الافتراض الآمن: الإبقاء على المسار الحاليّ
        String how = "assumed";
        try {
            Class<?> c = Class.forName("com.google.android.gms.common.GoogleApiAvailability");
            Object inst = c.getMethod("getInstance").invoke(null);
            Object res = c.getMethod("isGooglePlayServicesAvailable", android.content.Context.class)
                          .invoke(inst, getContext());
            // 0 == ConnectionResult.SUCCESS
            available = (res instanceof Integer) && ((Integer) res) == 0;
            how = "checked:" + res;
        } catch (Throwable t) {
            /* الصنف غائب أو الفحص أخفق — لا نُخاطر بتحويل المسار
               بناءً على فحصٍ لم ينجح. نُبقي المسار الحاليّ. */
            available = true;
            how = "error:" + t.getClass().getSimpleName();
        }
        JSObject ret = new JSObject();
        ret.put("available", available);
        ret.put("how", how);
        call.resolve(ret);
    }

    // ─────────────────────────────────────────────────────────────
    //  ② التهيئة
    // ─────────────────────────────────────────────────────────────
    @PluginMethod
    public void initialize(final PluginCall call) {
        try {
            if (initialized) { ok(call, true, "already"); return; }
            if (initializing) { ok(call, false, "initializing"); return; }

            final String gameId = call.getString("gameId", "");
            final boolean testMode = Boolean.TRUE.equals(call.getBoolean("testMode", false));
            if (gameId == null || gameId.isEmpty()) { ok(call, false, "no-gameId"); return; }

            final Activity act = getActivity();
            if (act == null) { ok(call, false, "no-activity"); return; }

            initializing = true;
            act.runOnUiThread(new Runnable() {
                @Override public void run() {
                    try {
                        UnityAds.initialize(act.getApplicationContext(), gameId, testMode,
                            new IUnityAdsInitializationListener() {
                                @Override public void onInitializationComplete() {
                                    initialized = true; initializing = false;
                                    ok(call, true, "complete");
                                }
                                @Override public void onInitializationFailed(
                                        UnityAds.UnityAdsInitializationError error, String message) {
                                    initialized = false; initializing = false;
                                    ok(call, false, "failed:" + message);
                                }
                            });
                    } catch (Throwable t) {
                        initializing = false;
                        ok(call, false, "throw:" + t.getClass().getSimpleName());
                    }
                }
            });
        } catch (Throwable t) {
            initializing = false;
            ok(call, false, "outer:" + t.getClass().getSimpleName());
        }
    }

    // ─────────────────────────────────────────────────────────────
    //  ③ البينيّ والمكافأة — واجهة Unity واحدة للاثنين
    // ─────────────────────────────────────────────────────────────
    @PluginMethod
    public void load(final PluginCall call) {
        try {
            final String pid = call.getString("placementId", "");
            if (!initialized || pid == null || pid.isEmpty()) { ok(call, false, "not-ready"); return; }
            UnityAds.load(pid, new IUnityAdsLoadListener() {
                @Override public void onUnityAdsAdLoaded(String placementId) {
                    ok(call, true, "loaded");
                }
                @Override public void onUnityAdsFailedToLoad(String placementId,
                        UnityAds.UnityAdsLoadError error, String message) {
                    ok(call, false, "load-failed:" + message);
                }
            });
        } catch (Throwable t) { ok(call, false, "throw:" + t.getClass().getSimpleName()); }
    }

    /**
     * يعرض إعلاناً بينيّاً أو إعلان مكافأة.
     * الجواب يحمل completed=true فقط إذا أتمّ المستخدم المشاهدة —
     * وهو وحده ما يُجيز منح المكافأة. لا منح على skipped ولا على error.
     */
    @PluginMethod
    public void show(final PluginCall call) {
        try {
            final String pid = call.getString("placementId", "");
            if (!initialized || pid == null || pid.isEmpty()) { done(call, false, "not-ready"); return; }

            final Activity act = getActivity();
            if (act == null) { done(call, false, "no-activity"); return; }

            act.runOnUiThread(new Runnable() {
                @Override public void run() {
                    try {
                        UnityAds.show(act, pid, new UnityAdsShowOptions(), new IUnityAdsShowListener() {
                            @Override public void onUnityAdsShowFailure(String placementId,
                                    UnityAds.UnityAdsShowError error, String message) {
                                done(call, false, "show-failed:" + message);
                            }
                            @Override public void onUnityAdsShowStart(String placementId) { }
                            @Override public void onUnityAdsShowClick(String placementId) { }
                            @Override public void onUnityAdsShowComplete(String placementId,
                                    UnityAds.UnityAdsShowCompletionState state) {
                                boolean completed =
                                    state == UnityAds.UnityAdsShowCompletionState.COMPLETED;
                                done(call, completed, completed ? "completed" : "skipped");
                            }
                        });
                    } catch (Throwable t) { done(call, false, "throw:" + t.getClass().getSimpleName()); }
                }
            });
        } catch (Throwable t) { done(call, false, "outer:" + t.getClass().getSimpleName()); }
    }

    // ─────────────────────────────────────────────────────────────
    //  ④ البانر — عرضٌ أصليّ يُضاف فوق الـWebView
    // ─────────────────────────────────────────────────────────────
    @PluginMethod
    public void showBanner(final PluginCall call) {
        try {
            final String pid = call.getString("placementId", "");
            final String pos = call.getString("position", "BOTTOM_CENTER");
            if (!initialized || pid == null || pid.isEmpty()) { ok(call, false, "not-ready"); return; }

            final Activity act = getActivity();
            if (act == null) { ok(call, false, "no-activity"); return; }

            act.runOnUiThread(new Runnable() {
                @Override public void run() {
                    try {
                        removeBannerUi();

                        ViewGroup root = (ViewGroup) act.findViewById(android.R.id.content);
                        if (root == null) { ok(call, false, "no-root"); return; }

                        bannerHost = new FrameLayout(act);
                        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(
                                ViewGroup.LayoutParams.MATCH_PARENT,
                                ViewGroup.LayoutParams.WRAP_CONTENT);
                        lp.gravity = "TOP_CENTER".equals(pos)
                                ? (Gravity.TOP | Gravity.CENTER_HORIZONTAL)
                                : (Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
                        bannerHost.setLayoutParams(lp);
                        root.addView(bannerHost);

                        bannerView = new BannerView(act, pid, new UnityBannerSize(320, 50));
                        bannerView.setListener(new BannerView.IListener() {
                            @Override public void onBannerLoaded(BannerView b) {
                                JSObject ev = new JSObject();
                                ev.put("height", 50);
                                notifyListeners("unityBannerLoaded", ev);
                            }
                            @Override public void onBannerFailedToLoad(BannerView b, BannerErrorInfo info) {
                                /* لا إعلان = لا حجز. نُبلغ JS ليُزيل المساحة
                                   المحجوزة فوراً فلا يبقى فراغٌ أبيض. */
                                removeBannerUi();
                                notifyListeners("unityBannerFailed", new JSObject());
                            }
                            @Override public void onBannerClick(BannerView b) { }
                            @Override public void onBannerLeftApplication(BannerView b) { }
                            @Override public void onBannerShown(BannerView b) { }
                        });
                        bannerHost.addView(bannerView);
                        bannerView.load();
                        ok(call, true, "requested");
                    } catch (Throwable t) {
                        removeBannerUi();
                        ok(call, false, "throw:" + t.getClass().getSimpleName());
                    }
                }
            });
        } catch (Throwable t) { ok(call, false, "outer:" + t.getClass().getSimpleName()); }
    }

    @PluginMethod
    public void hideBanner(final PluginCall call) {
        try {
            final Activity act = getActivity();
            if (act == null) { ok(call, true, "no-activity"); return; }
            act.runOnUiThread(new Runnable() {
                @Override public void run() { removeBannerUi(); ok(call, true, "hidden"); }
            });
        } catch (Throwable t) { ok(call, false, "throw:" + t.getClass().getSimpleName()); }
    }

    /** إزالةٌ كاملة للبانر وحاويته — تُستدعى من خيط الواجهة وحده */
    private void removeBannerUi() {
        try {
            if (bannerView != null) { bannerView.destroy(); bannerView = null; }
        } catch (Throwable ignored) { bannerView = null; }
        try {
            if (bannerHost != null) {
                ViewGroup parent = (ViewGroup) bannerHost.getParent();
                if (parent != null) parent.removeView(bannerHost);
                bannerHost = null;
            }
        } catch (Throwable ignored) { bannerHost = null; }
    }

    // ─────────────────────────────────────────────────────────────
    //  مساعدات الجواب
    //  لا نستعمل call.isReleased(): توقيعها تغيّر بين إصدارات
    //  Capacitor، وحلُّ نداءٍ محلولٍ يرمي استثناءً يبتلعه catch —
    //  وهو أمتنُ عبر الإصدارات من فحصٍ قد لا يوجد.
    // ─────────────────────────────────────────────────────────────
    private void ok(PluginCall call, boolean success, String detail) {
        try {
            if (call == null) return;
            JSObject r = new JSObject();
            r.put("success", success);
            r.put("detail", detail);
            call.resolve(r);
        } catch (Throwable ignored) { }
    }

    private void done(PluginCall call, boolean completed, String detail) {
        try {
            if (call == null) return;
            JSObject r = new JSObject();
            r.put("completed", completed);
            r.put("detail", detail);
            call.resolve(r);
        } catch (Throwable ignored) { }
    }
}
