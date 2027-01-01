# APK Android (WebView em Java) — protótipo

Casca WebView (RF12) que abre a interface do protótipo. **Ainda não foi compilada**: esta máquina
tem JDK 21 e `adb`, mas **não tem Android SDK nem Gradle**, e instalá-los exige download.

## Como funciona (sem expor o PC na rede)

```
Celular (WebView → http://127.0.0.1:8765)  ──USB / adb reverse──>  PC (servidor em 127.0.0.1:8765)
```

`adb reverse` faz o `127.0.0.1:8765` do celular chegar ao loopback do PC pelo cabo USB. O servidor
continua aceitando só loopback, e o `Host` enviado pelo WebView (`127.0.0.1:8765`) passa na validação.

## Segurança da casca

- Navega só na origem configurada (`BuildConfig.SERVIDOR_URL`); links para outros destinos são bloqueados.
- HTTP sem TLS permitido **apenas** para `127.0.0.1`/`localhost` (`network_security_config.xml`).
- Sem ponte JavaScript→Java, sem acesso a arquivos/conteúdo, sem backup do app, sem conteúdo misto.
- Depuração do WebView só em build debug.
- **Sem** handshake/autorização de aparelho (RF13) e **sem** assinatura de release (nenhuma credencial criada).

## Para compilar (requer instalação — não feita)

1. Instalar Android Studio (ou Android SDK command-line tools + platform 34 + build-tools) e Gradle.
2. Abrir a pasta `android/` no Android Studio (ele gera o Gradle Wrapper) ou rodar `gradle wrapper`.
3. `gradlew assembleDebug` → `app/build/outputs/apk/debug/app-debug.apk`.

## Para testar no celular

```powershell
python -I prototipo/servidor.py                 # no PC
adb reverse tcp:8765 tcp:8765                   # celular via USB, depuração ativada
adb install -r android\app\build\outputs\apk\debug\app-debug.apk
```

Para um backend hospedado no futuro (RF14): `gradlew assembleDebug -PservidorUrl=https://seu-servidor/`
(use HTTPS e remova a exceção de cleartext). O servidor também precisará aceitar esse Host/Origin.
