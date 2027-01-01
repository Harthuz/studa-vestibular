<div align="center">

# 📚 Studa

**Estudos para ENEM, Fuvest e concursos: questões, revisões, flashcards, simulados e métricas em um só lugar.**

![Status](https://img.shields.io/badge/status-em%20desenvolvimento-orange)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776ab?logo=python&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-puro-f7df1e?logo=javascript&logoColor=black)
![SQLite](https://img.shields.io/badge/SQLite-local-003b57?logo=sqlite&logoColor=white)

<img src="docs/screenshots/inicio.png" width="760" alt="Tela inicial com avisos, métricas e plano do dia">

</div>

> [!WARNING]
> **Projeto em desenvolvimento.** Hoje é um protótipo que roda só na sua máquina. A IA é **simulada**, e autenticação,
> servidor remoto e concursos ainda não existem. As escolhas técnicas são provisórias. Veja [Limitações](#limitações).

O repositório contém:

- **`prototipo/`**: protótipo local funcional (Python + SQLite + interface web em JavaScript puro);
- **`android/`**: casca Android em Java (WebView) para abrir o protótipo no celular;
- **`REQUISITOS.md`**: requisitos levantados, com o que ainda está em aberto.

## Telas

| Questão | Métricas |
|:---:|:---:|
| <img src="docs/screenshots/questao.png" width="420" alt="Questão de múltipla escolha"> | <img src="docs/screenshots/metricas.png" width="420" alt="Métricas e evolução semanal"> |
| **Calendário** | **Flashcards** |
| <img src="docs/screenshots/calendario.png" width="420" alt="Calendário de atividade"> | <img src="docs/screenshots/flashcards.png" width="420" alt="Revisão de flashcard"> |

<details>
<summary>Em tela de celular</summary>
<br>
<img src="docs/screenshots/celular.png" width="280" alt="Tela inicial em largura de celular">
</details>

<sub>Usuária, histórico e questão dos prints são fictícios.</sub>

---

## Sumário

1. [Funcionalidades](#funcionalidades)
2. [O que é real, simulado ou ausente](#o-que-é-real-simulado-ou-ausente)
3. [Arquitetura](#arquitetura)
4. [Fontes de questões (não incluídas no repositório)](#fontes-de-questões-não-incluídas-no-repositório)
5. [Como executar](#como-executar)
6. [Roteiro de teste](#roteiro-de-teste)
7. [Testes automatizados](#testes-automatizados)
8. [App Android (WebView Java)](#app-android-webview-java)
9. [Segurança](#segurança)
10. [API local](#api-local)
11. [Banco de dados](#banco-de-dados)
12. [Estrutura de pastas](#estrutura-de-pastas)
13. [Limitações](#limitações)
14. [Próximos passos](#próximos-passos)

---

## Funcionalidades

| Área | O que faz |
|---|---|
| **Estudar** | Filtra por exame, ano, matéria, situação (não respondidas/erradas) e origem; mostra a questão na íntegra com imagens; registra resposta, acerto e tempo |
| **Revisar** | Modos: misto, só erradas, respondidas mais antigas, geradas (simuladas). Inclui questões originais e "geradas" |
| **Flashcards** | Cartões frente/verso (ex.: fórmulas) com repetição espaçada em 5 caixas (1/2/4/8/16 dias — provisório) |
| **Redação** | Salva tema/texto, contagens automáticas (palavras, parágrafos, linhas) e autoavaliação 0–1000 |
| **Simulados** | "Cenário de prova real" (ENEM por dia; Fuvest 1ª fase) com cronômetro e gabarito só no fim; "curto" pelo foco |
| **Calendário** | Mapa mensal de atividade e detalhe do que foi feito em cada dia; mostra itens do plano semanal |
| **Métricas** | Geral, por exame, **por matéria**, **por tópico**, por origem, por contexto, evolução semanal, flashcards, redações, simulados |
| **Semanal** | Resumo dos últimos 7 dias, dados que seriam enviados à IA e geração de 7 dias de material |
| **Avisos periódicos** | Pede revisão, simulado e revisão semanal conforme intervalos configuráveis |
| **Ajustes** | Foco (exame-alvo + matérias), valores provisórios, fila de envio (não transmitida), troca de usuário |
| **Usuários** | Vários usuários locais com **métricas separadas** |
| **Inconsistências** | Alertas visíveis por questão e resumo na tela inicial (imagem ausente, sem gabarito etc.) |

---

## O que é real, simulado ou ausente

| Item | Situação |
|---|---|
| Questões ENEM 2009–2023 | ✅ Real — importadas do `enem-api` local (2.757 questões) |
| Questões Fuvest 2018–2024 (1ª fase) | ✅ Real — importadas do BLUEX local (629 questões; 1 ignorada sem alternativas) |
| PDFs ENEM / Fuvest | ❌ Não importados (sem extração de PDF) |
| Concursos públicos | ❌ Nenhuma fonte definida |
| IA via API | 🟣 **Simulada** — "questões geradas" são originais com alternativas embaralhadas, escolhidas por regras locais (histórico, métricas, foco, anos recentes) |
| Revisão semanal com IA | 🟣 Simulada por regras locais |
| Correção de redação | ❌ Não implementada (só contagens e autoavaliação) |
| Autenticação / handshake / autorização de aparelho | ❌ Não implementados (usuário escolhido na tela, sem senha) |
| Envio de métricas ao servidor | 🟣 Fila local (`fila_envio`) **nunca transmitida** |
| Servidor hospedado | ❌ Não existe; tudo roda em `127.0.0.1` |
| APK | 🟡 Projeto pronto, **ainda não compilado** |

---

## Arquitetura

```
┌───────────────────────────── PC ─────────────────────────────┐
│  Navegador ──► http://127.0.0.1:8765                          │
│                    │                                          │
│            prototipo/servidor.py  (http.server, só loopback)  │
│              ├─ /            → web/ (HTML, CSS, JS)           │
│              ├─ /api/...     → app/servicos.py                │
│              ├─ /img/enem/…  → enem-api-main/public (leitura) │
│              └─ /img/bluex/… → bluex_dataset/imgs  (leitura)  │
│                    │                                          │
│            SQLite  prototipo/dados/prototipo.db               │
└───────────────────────────────────────────────────────────────┘
        ▲ adb reverse tcp:8765 tcp:8765 (USB)
┌───────┴──── Celular ────┐
│  APK WebView (Java)     │
└─────────────────────────┘
```

- **Backend:** Python 3 (somente biblioteca padrão: `http.server`, `sqlite3`, `json`).
- **Frontend:** HTML/CSS/JavaScript puro, sem frameworks nem CDNs.
- **Banco:** SQLite (provisório — o requisito do banco de métricas está em aberto).
- **Android:** Java + `WebView`, sem bibliotecas extras.

---

## Fontes de questões (não incluídas no repositório)

As fontes **não são versionadas** (ver `.gitignore`): licença e integridade **não foram verificadas**.
Para rodar o protótipo, coloque-as na raiz do projeto:

| Pasta esperada | Origem | Uso |
|---|---|---|
| `enem-api-main/public/<ano>/questions/<pasta>/details.json` | ZIP do repositório público `yunger7/enem-api` | Questões ENEM 2009–2023 |
| `bluex_dataset/questions/USP/<ano>/<n>.json` e `bluex_dataset/imgs/USP/...` | Dataset BLUEX | Questões Fuvest/USP 2018–2024 |
| `Fuvest/`, PDFs na raiz | Provas oficiais | **Não usados** pelo protótipo |

O importador **não executa** nada dessas pastas: apenas lê JSON e serve imagens validadas.
Sem as pastas, o app abre normalmente, mas sem questões.

---

## Como executar

### Requisitos

- **Python 3.11+** (testado com 3.14) — nenhuma dependência externa
- **Node.js** (opcional, só para o teste de renderização segura)

### Iniciar

```powershell
python -I prototipo/servidor.py
```

Abra **http://127.0.0.1:8765**. Na primeira execução as questões são importadas (alguns segundos).

| Opção | Efeito |
|---|---|
| `--porta 9000` | Usa outra porta |
| `--banco C:\caminho\outro.db` | Usa outro arquivo de banco (útil para testes) |
| `--reimportar` | Reimporta as fontes **sem apagar** histórico, tópicos ou questões geradas |

Para começar do zero: pare o servidor e apague `prototipo/dados/prototipo.db*`.

---

## Roteiro de teste

1. Crie dois usuários e confirme que as métricas não se misturam.
2. **Estudar** → Fuvest 2018 → Q1 (com imagem) → responda.
3. Abra **ENEM 2018 Q136** (fórmulas em GIF com extensão `.latex`) e **Fuvest 2019 Q39** (alerta de imagem ausente).
4. **Gerar 3 questões (IA simulada)** → veja "Por que esta questão?".
5. **Revisar** → "Só as que errei".
6. **Flashcards** → crie um cartão de fórmula e revise.
7. **Redação** → salve um texto.
8. **Simulados** → curto; depois Fuvest 2022 prova real (Q54 sem gabarito fica fora do total).
9. **Semanal** → gerar material → confira **Calendário** e **Plano de hoje**.
10. **Métricas** e **Ajustes** (foco, valores provisórios, fila não transmitida).

---

## Testes automatizados

```powershell
python -I prototipo/testes/test_prototipo.py   # 20 testes (API, importação, segurança)
node prototipo/testes/test_seguro.js           # 10 casos (escape/renderização da interface)
```

Cobrem, entre outros: importação; imagem ponta a ponta (Fuvest 2018 Q1, ENEM, `.latex`→GIF, BMP);
resposta e métricas; separação entre usuários; IA simulada; simulado e plano semanal; persistência e
**reimportação sem perda de histórico**; casos inconsistentes do BLUEX (2019/3, 35, 39, 44, 49, 56;
2020/8; 2021/25; 2022/54); e testes **negativos** de Host, Origin, `Sec-Fetch-Site`, Content-Type,
traversal de caminhos, imagens com conteúdo falso/SVG e conteúdo malicioso de dataset.

Os testes usam **bancos temporários** e servidor em porta livre do loopback; sem rede externa.
Os testes que dependem das fontes locais são pulados se as pastas não existirem.

---

## App Android (WebView Java)

Projeto em `android/` (Gradle, `compileSdk 34`, `minSdk 26`, Java 17 — versões provisórias).

```powershell
# 1. Compilar (requer Android SDK + Gradle/Android Studio)
cd android
gradle wrapper            # ou abra a pasta no Android Studio
.\gradlew assembleDebug

# 2. Rodar no celular (USB, depuração ativada)
python -I prototipo/servidor.py
adb reverse tcp:8765 tcp:8765
adb install -r android\app\build\outputs\apk\debug\app-debug.apk
```

Endereço do servidor configurável na compilação: `.\gradlew assembleDebug -PservidorUrl=https://seu-servidor/`.

A casca navega **só** na origem configurada, permite HTTP sem TLS **apenas** para `127.0.0.1`/`localhost`,
não expõe ponte JavaScript→Java, não acessa arquivos do aparelho e não tem assinatura de release.
Detalhes em [`android/LEIAME.md`](android/LEIAME.md).

---

## Segurança

Medidas do protótipo local:

- Servidor preso a **127.0.0.1**; aceita somente `Host: 127.0.0.1:<porta>` ou `localhost:<porta>` (contra **DNS rebinding**).
- API recusa `Origin` estranha, `Sec-Fetch-Site` entre sites e `POST`/`PUT` sem `Content-Type: application/json` (contra **CSRF/cross-origin**). Sem cabeçalhos CORS.
- **CSP** restrita (`default-src 'none'`; script/estilo/imagem só `'self'`; `frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.
- **MIME explícito** para arquivos web (não depende do registro do Windows).
- Imagens apenas das duas fontes locais, com estrutura de caminho fixa, sem `..`, e **validadas pelo conteúdo** (PNG/JPEG/GIF/WebP/BMP). SVG e outros formatos são recusados.
- Todo texto de dataset é **escapado** na interface; só `![alt](/img/...)` local vira `<img>`, com `alt` escapado.
- Nenhum código das fontes é executado.

**Não há autenticação**: não exponha este servidor em rede. O modelo de acesso real (RF13) está em aberto.

---

## API local

Todas as rotas exigem o cabeçalho `X-Usuario-Id` (exceto `GET /api/estado` e `POST /api/usuarios`).
`POST`/`PUT` exigem `Content-Type: application/json`.

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/estado` | Usuários, fontes importadas, resumo de inconsistências, itens não integrados |
| POST | `/api/usuarios` | Cria usuário local `{nome}` |
| GET | `/api/catalogo` | Contagem por exame/ano/matéria/origem |
| GET | `/api/questoes?exame&ano&materia&status&origem&limite` | Lista questões |
| GET | `/api/questoes/{id}` | Questão completa (sem gabarito) com alertas |
| PUT | `/api/questoes/{id}/topico` | Define tópico manual `{topico}` |
| POST | `/api/tentativas` | Registra resposta `{questao_id, resposta, contexto, tempo_s, simulado_id?, plano_item_id?}` |
| GET | `/api/revisao?modo&limite` | Seleção para revisão |
| POST | `/api/ia/gerar` | Gera questões **simuladas** `{quantidade}` |
| GET/POST | `/api/flashcards` | Lista / cria |
| POST | `/api/flashcards/{id}/revisar` | `{acertou}` |
| DELETE | `/api/flashcards/{id}` | Exclui |
| GET/POST | `/api/redacoes` | Lista / cria |
| GET/PUT | `/api/redacoes/{id}` | Abre / atualiza |
| GET/POST | `/api/simulados` | Lista / cria `{tipo, exame, ano, dia, quantidade}` |
| GET | `/api/simulados/{id}` | Detalhe |
| POST | `/api/simulados/{id}/finalizar` | Finaliza e corrige |
| GET | `/api/metricas` | Todas as métricas do usuário |
| GET | `/api/calendario?mes=AAAA-MM` | Atividade por dia |
| GET | `/api/calendario/dia?data=AAAA-MM-DD` | Detalhe do dia |
| GET | `/api/avisos` | Pedidos periódicos |
| GET/PUT | `/api/foco` | Foco escolhido |
| GET/PUT | `/api/config` | Valores provisórios |
| GET | `/api/semanal` | Resumo semanal e payload que seria enviado à IA |
| POST | `/api/semanal/plano` | Gera 7 dias de material (simulado) |
| GET | `/api/plano?data=` | Itens do plano do dia |
| GET | `/api/fila` | Fila de envio (não transmitida) |

---

## Banco de dados

SQLite em `prototipo/dados/prototipo.db` (criado automaticamente; ignorado pelo Git). Tabelas principais:

`usuarios`, `questoes` (com `origem` original/gerada_simulada e `alertas_json`), `topicos_questao`,
`tentativas`, `flashcards`, `revisoes_flashcard`, `redacoes`, `simulados`, `foco`, `configuracoes`,
`revisoes_semanais`, `plano_itens`, `fila_envio`, `meta`.

Todas as tabelas de atividade têm `usuario_id`; as consultas sempre filtram pelo usuário atual.

---

## Estrutura de pastas

```
.
├── README.md
├── REQUISITOS.md
├── .gitignore
├── docs/screenshots/         # imagens deste README
├── prototipo/
│   ├── servidor.py          # servidor HTTP local + roteamento + segurança
│   ├── LEIAME.md
│   ├── app/
│   │   ├── db.py            # esquema SQLite e migração
│   │   ├── importador.py    # leitura das fontes + alertas de inconsistência
│   │   ├── imagens.py       # validação de imagens pelo conteúdo
│   │   ├── servicos.py      # regras: questões, métricas, calendário, simulados, plano
│   │   └── ia_simulada.py   # IA SIMULADA (sem API)
│   ├── web/
│   │   ├── index.html
│   │   ├── estilo.css
│   │   ├── seguro.js        # escape e renderização segura
│   │   └── app.js           # telas
│   └── testes/
│       ├── test_prototipo.py
│       └── test_seguro.js
└── android/
    ├── LEIAME.md
    ├── settings.gradle, build.gradle, gradle.properties
    └── app/
        ├── build.gradle
        └── src/main/
            ├── AndroidManifest.xml
            ├── java/br/estudos/prototipo/MainActivity.java
            └── res/ (xml/network_security_config.xml, values/, drawable/, mipmap-anydpi-v26/)
```

---

## Limitações

- **Sem autenticação** e sem autorização de aparelho.
- **IA simulada**: sem questões realmente novas, sem correção de redação, sem explicações.
- **Fontes parciais**: PDFs não importados; BLUEX só 1ª fase; ENEM via `enem-api` só até 2023; concursos sem fonte; integridade não verificada por completo.
- Quando a fonte é inconsistente, imagens podem não corresponder ao pretendido — os alertas avisam, mas nada é corrigido automaticamente.
- Tópicos dependem de classificação manual (taxonomia em aberto).
- Tempos de prova, intervalos e quantidades são provisórios; sem TRI/nota oficial.
- Interface aberta apenas no Chrome para desktop, sem validação completa; ainda não testada em aparelho Android.
- APK não compilado (exige Android SDK).
- SQLite local sem backup automático.

---

## Próximos passos

Dependem de decisões em aberto em `REQUISITOS.md`:

- Escolher provedor/modelo de IA e onde ficam as chamadas e a chave (4.3).
- Definir backend hospedado, banco de métricas e sincronização (4.13).
- Definir autenticação, handshake e autorização de aparelhos (4.12).
- Extrair PDFs e definir fontes de concursos (4.2); verificar licenças.
- Definir taxonomia de matérias/tópicos (4.4) e critérios de redação (4.6).
