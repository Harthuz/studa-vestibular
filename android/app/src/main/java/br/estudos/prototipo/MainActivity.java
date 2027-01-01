package br.estudos.prototipo;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/**
 * Casca WebView do protótipo (RF12). Carrega a interface servida pelo servidor do protótipo.
 *
 * PROTÓTIPO: o endereço padrão é http://127.0.0.1:8765, alcançado a partir do celular via
 * "adb reverse tcp:8765 tcp:8765" (o servidor no PC continua preso ao loopback; nada é exposto
 * na rede local). Handshake e autorização de aparelho (RF13) NÃO estão implementados.
 */
public class MainActivity extends Activity {

    private WebView webView;
    private Uri origemPermitida;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        origemPermitida = Uri.parse(BuildConfig.SERVIDOR_URL);

        webView = new WebView(this);
        setContentView(webView);

        WebSettings s = webView.getSettings();
        s.setJavaScriptEnabled(true);            // a interface é uma página JS
        s.setDomStorageEnabled(true);            // lembra o usuário/filtros (localStorage)
        s.setAllowFileAccess(false);             // sem acesso a arquivos do aparelho
        s.setAllowContentAccess(false);
        s.setGeolocationEnabled(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setSupportMultipleWindows(false);
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        // Nenhuma ponte JavaScript->Java (addJavascriptInterface) é registrada.

        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG);
        webView.setWebViewClient(new ClienteRestrito());

        if (savedInstanceState != null) {
            webView.restoreState(savedInstanceState);
        } else {
            webView.loadUrl(BuildConfig.SERVIDOR_URL);
        }
    }

    /** Só navega dentro da origem do servidor configurado; qualquer outro destino é bloqueado. */
    private boolean mesmaOrigem(Uri uri) {
        return uri != null
                && origemPermitida.getScheme().equals(uri.getScheme())
                && origemPermitida.getHost().equals(uri.getHost())
                && origemPermitida.getPort() == uri.getPort();
    }

    private class ClienteRestrito extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            return !mesmaOrigem(request.getUrl()); // true = bloqueia
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (request.isForMainFrame()) {
                String html = "<!doctype html><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
                        + "<body style='font-family:sans-serif;padding:16px'>"
                        + "<h2>Servidor do protótipo indisponível</h2>"
                        + "<p>Não foi possível abrir " + escapar(BuildConfig.SERVIDOR_URL) + ".</p>"
                        + "<ol><li>No PC, inicie: <code>python -I prototipo/servidor.py</code></li>"
                        + "<li>Com o celular conectado por USB (depuração ativada), rode no PC: "
                        + "<code>adb reverse tcp:8765 tcp:8765</code></li>"
                        + "<li>Puxe para recarregar ou reabra o app.</li></ol></body>";
                view.loadDataWithBaseURL(null, html, "text/html", "utf-8", null);
            }
        }
    }

    private static String escapar(String s) {
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;");
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        webView.saveState(outState);
    }

    @Override
    protected void onDestroy() {
        if (webView != null) {
            webView.setVisibility(View.GONE);
            webView.destroy();
        }
        super.onDestroy();
    }
}
