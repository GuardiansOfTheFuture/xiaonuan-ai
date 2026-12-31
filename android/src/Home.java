package com.xiaonuan.companion;

import android.app.Activity;
import android.content.res.Configuration;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.*;
import android.widget.FrameLayout;
import java.io.IOException;

public final class Home extends Activity {
    private static final String HOST = "appassets.androidplatform.net";
    private WebView view;
    private FrameLayout frame;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        frame = new FrameLayout(this);
        view = new WebView(this);
        frame.addView(view, new FrameLayout.LayoutParams(-1, -1));
        if (Build.VERSION.SDK_INT >= 35) {
            // The frame owns both system and IME insets. Let the layout viewport
            // resize once instead of applying the bottom inset in both layers.
            frame.setOnApplyWindowInsetsListener((v, insets) -> {
                android.graphics.Insets safe = insets.getInsets(
                    WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout()
                    | WindowInsets.Type.ime());
                v.setPadding(safe.left, safe.top, safe.right, safe.bottom);
                return WindowInsets.CONSUMED;
            });
        }
        updateBars(isNight());
        WebSettings opt = view.getSettings();
        opt.setAllowFileAccess(false);
        opt.setAllowContentAccess(false);
        opt.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        opt.setJavaScriptEnabled(true);
        opt.setDomStorageEnabled(true);
        view.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                return true;
            }
            @Override public void onPageFinished(WebView v, String url) {
                if (("https://" + HOST + "/index.html").equals(url)) syncTheme();
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                if (!HOST.equals(r.getUrl().getHost())) return null;
                String path = r.getUrl().getPath();
                if (path != null && path.matches("/[a-z]+[.](html|js|css|png|webp)")) {
                    String mime = path.endsWith(".js") ? "application/javascript" : path.endsWith(".png")
                            ? "image/png" : path.endsWith(".webp") ? "image/webp"
                            : path.endsWith(".css") ? "text/css" : "text/html";
                    try {
                        return new WebResourceResponse(mime, "UTF-8", getAssets().open(path.substring(1)));
                    } catch (IOException ignored) {}
                }
                return new WebResourceResponse("text/plain", "UTF-8", null);
            }
        });
        // Only local pages can load. The title changes with theme, with no
        // JavaScript-to-native bridge or access to account or conversation data.
        view.setWebChromeClient(new WebChromeClient(){
            @Override public void onReceivedTitle(WebView v, String title) {
                if (("https://" + HOST + "/index.html").equals(v.getUrl())) {
                    updateBars("小暖 · 深色".equals(title));
                }
            }
        });
        setContentView(frame);
        view.loadUrl("https://" + HOST + "/index.html");
    }

    private boolean isNight() {
        return (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
            == Configuration.UI_MODE_NIGHT_YES;
    }

    private void updateBars(boolean dark) {
        int surface = dark ? 0xff121518 : 0xffffffff;
        frame.setBackgroundColor(surface);
        view.setBackgroundColor(surface);
        getWindow().getDecorView().setSystemUiVisibility(dark ? 0 :
            View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        if (Build.VERSION.SDK_INT < 35) {
            getWindow().setStatusBarColor(surface);
            getWindow().setNavigationBarColor(surface);
        }
    }

    private void syncTheme() {
        view.evaluateJavascript("window.nativeNight=" + isNight() +
            ";if(typeof paintTheme==='function')paintTheme()", null);
    }

    @Override public void onConfigurationChanged(Configuration config) {
        super.onConfigurationChanged(config);
        syncTheme();
    }

    @Override public void onBackPressed() {
        view.evaluateJavascript("window.backPage && window.backPage()", value -> {
            if (!"true".equals(value)) moveTaskToBack(true);
        });
    }

    @Override protected void onDestroy() {
        frame.removeView(view);
        view.destroy();
        super.onDestroy();
    }
}
