# Protótipo local — como testar e limitações

Protótipo do aplicativo descrito em `../REQUISITOS.md`, para teste **somente nesta máquina**.
Todas as escolhas técnicas são **provisórias**.

## O que é real, o que é simulado e o que falta

| Item | Situação no protótipo |
|---|---|
| Estudo de questões ENEM | **Real**: 2.757 questões do `enem-api` local (2009–2023), com imagens locais |
| Estudo de questões Fuvest | **Real**: 629 questões do BLUEX local (USP 2018–2024, 1ª fase); 1 ignorada (2021/25, sem alternativas) |
| PDFs do ENEM e PDFs oficiais da Fuvest | **Não importados** (não há extração de PDF) |
| Concursos públicos | **Sem fonte**: a opção aparece, mas avisa que não há questões |
| IA via API | **SIMULADA**: as questões "geradas" são questões originais com alternativas embaralhadas, escolhidas por regras locais (histórico, métricas, foco, anos recentes). Ficam marcadas como "GERADA · SIMULADA (sem IA)" |
| Revisão semanal com IA (RF15) | **Simulada**: mostra o JSON que *seria* enviado à IA e monta 7 dias de material por regras locais |
| Autenticação / handshake / autorização de aparelho (RF13) | **Não implementados**: o usuário é escolhido na tela, sem senha; "autorizador" é só um rótulo |
| Envio de métricas ao servidor (RF14) | **Não transmitido**: acertos e revisões feitas vão para uma fila local (`fila_envio`), visível em Ajustes |
| Revisão de redação | Guarda texto, faz contagens e registra autoavaliação. **Correção por IA ou por critérios não implementada** |
| Métricas | Locais: geral, por exame, matéria, tópico (classificação manual), origem, contexto, evolução semanal, flashcards, redações e simulados |
| Flashcards | Criação manual; repetição em 5 caixas (1/2/4/8/16 dias, provisório) |
| Simulados | "Prova real" (ENEM por dia, Fuvest 1ª fase BLUEX) e "curto" (foco); sem TRI/nota oficial |
| Pedidos periódicos (RF08) | Avisos na tela inicial; intervalos provisórios em Ajustes |
| Inconsistências das fontes | Mostradas na tela inicial e em cada questão (imagem ausente, arquivo sem marcador, sem gabarito etc.). **Integridade não foi verificada por completo** |

## Requisitos

Só o que já está instalado: **Python 3.14** (http.server + sqlite3 da biblioteca padrão) e, para
os testes de interface, **Node 24**. Nenhuma dependência externa, nenhum acesso à rede.

## Iniciar

Na pasta `Vestibular App`:

```powershell
python -I prototipo/servidor.py
```

Abra **http://127.0.0.1:8765** no navegador. Na primeira execução as questões são importadas
para o banco `prototipo/dados/prototipo.db` (alguns segundos).

Opções:

```powershell
python -I prototipo/servidor.py --porta 9000
python -I prototipo/servidor.py --banco C:\caminho\outro.db   # banco separado (ex.: testes)
python -I prototipo/servidor.py --reimportar                  # reimporta as fontes sem apagar histórico
```

Para começar do zero, pare o servidor e apague `prototipo/dados/prototipo.db*`.

## Roteiro de teste sugerido

1. Crie dois usuários (ex.: você e o amigo) e confira que as métricas não se misturam.
2. **Estudar**: filtre por Fuvest 2018, abra a Q1 (tem imagem) e responda.
3. **Estudar**: abra ENEM 2018 Q136 (fórmulas em GIF com extensão `.latex`) e Fuvest 2019 Q39 (alerta de imagem ausente).
4. Clique em **Gerar 3 questões (IA simulada)** e veja o painel "Por que esta questão?".
5. **Revisar** → modo "Só as que errei".
6. **Flashcards**: crie um cartão de fórmula e revise.
7. **Redação**: salve um texto e veja as contagens.
8. **Simulados**: faça um curto; teste também Fuvest 2022 prova real (a Q54 não tem gabarito e fica fora do total).
9. **Semanal** → "Gerar material da semana"; confira o **Calendário** e o **Plano de hoje**.
10. **Métricas** e **Ajustes** (foco, valores provisórios, fila de envio não transmitida).

## Testes automatizados

```powershell
python -I prototipo/testes/test_prototipo.py   # 20 testes: API, importação, segurança (banco temporário)
node prototipo/testes/test_seguro.js           # 10 casos: escape/renderização segura da interface
```

Os testes usam bancos temporários e nunca tocam em `prototipo/dados/`. Leem as fontes locais só para leitura.

## Segurança do protótipo local

- Servidor preso a **127.0.0.1**; aceita só `Host` `127.0.0.1:<porta>`/`localhost:<porta>` (contra DNS rebinding).
- API recusa `Origin` de outros sites, `Sec-Fetch-Site` entre sites e `POST`/`PUT` sem `Content-Type: application/json`. Não emite cabeçalhos CORS.
- CSP restrita (`default-src 'none'`, scripts/estilos/imagens só da própria origem), `nosniff`, `X-Frame-Options: DENY`, MIME explícito (não depende do registro do Windows).
- Imagens só de `enem-api-main/public` e `bluex_dataset/imgs/USP`, com estrutura de caminho fixa, sem `..`, e validadas pelo **conteúdo** (PNG/JPEG/GIF/WebP/BMP). SVG e outros formatos são recusados.
- Todo texto dos datasets é escapado na interface; só `![alt](/img/...)` local vira `<img>`, com `alt` escapado.
- Nenhum código das fontes baixadas é executado; elas são lidas como dados.

## Limitações conhecidas

- **Sem autenticação**: qualquer pessoa com acesso a este computador pode escolher qualquer usuário.
- **IA simulada**: não há questões realmente novas, correção de redação nem explicações.
- **Fontes parciais**: PDFs não importados; BLUEX só 1ª fase; ENEM só até 2023 pelo `enem-api`; concursos sem fonte. Imagens podem não corresponder ao pretendido quando a fonte é inconsistente (os alertas avisam).
- Tópicos dependem de classificação manual (taxonomia em aberto).
- Tempos de prova, intervalos e quantidades são provisórios.
- Interface **não testada em navegador real** por mim (testada com testes de API e de renderização em Node).
- Banco SQLite local: tecnologia provisória, sem backup automático.

## APK (WebView Java)

Veja `../android/LEIAME.md`.
