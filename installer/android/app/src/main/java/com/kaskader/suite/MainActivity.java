package com.kaskader.suite;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.webkit.*;
import android.widget.TextView;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

public final class MainActivity extends Activity {
    private WebView web;
    private ValueCallback<Uri[]> picker;
    private static synchronized String start(Activity activity) {
        if (!Python.isStarted()) Python.start(new AndroidPlatform(activity.getApplicationContext()));
        return Python.getInstance().getModule("mobile").callAttr("start",
                activity.getFilesDir().getAbsolutePath()).toString();
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        TextView loading = new TextView(this);
        loading.setText("Kaskader · Pregătim spațiul local…");
        loading.setGravity(Gravity.CENTER);
        setContentView(loading);
        new Thread(() -> {
            try {
                String[] setup = start(this).split(" ");
                runOnUiThread(() -> { if (!isDestroyed()) open(setup[0], setup[1]); });
            } catch (Exception error) {
                android.util.Log.e("KaskaderSuite", "Local startup failed", error);
                runOnUiThread(() -> loading.setText("Pornirea a eșuat. Repornește aplicația."));
            }
        }).start();
    }
    private void open(String origin, String ticket) {
        web = new WebView(this);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                Uri uri = req.getUrl();
                if (uri.toString().startsWith(origin + "/")) return false;
                if ("https".equals(uri.getScheme()) && req.isForMainFrame() && req.hasGesture()) {
                    try { startActivity(new Intent(Intent.ACTION_VIEW, uri)); }
                    catch (android.content.ActivityNotFoundException ignored) {}
                }
                return true;
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
                if (req.getUrl().toString().startsWith(origin + "/")) return null;
                return new WebResourceResponse("text/plain", "UTF-8", new java.io.ByteArrayInputStream(new byte[0]));
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (picker != null) return false;
                picker = callback;
                startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                    .addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), 42);
                return true;
            }
        });
        setContentView(web);
        CookieManager.getInstance().setCookie(origin, "suite_ticket=" + ticket +
            "; Path=/; HttpOnly; SameSite=Strict", ok -> {
            if (ok && !isDestroyed()) web.loadUrl(origin + "/market/");
        });
    }
    @Override protected void onActivityResult(int code, int result, Intent data) {
        super.onActivityResult(code, result, data);
        if (code == 42 && picker != null) {
            picker.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result, data));
            picker = null;
        }
    }
    @Override public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }
    @Override protected void onDestroy() {
        if (picker != null) picker.onReceiveValue(null);
        if (web != null) web.destroy();
        super.onDestroy();
    }
}
