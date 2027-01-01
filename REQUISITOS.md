# Requisitos — Aplicativo de Estudos para Vestibular e Concursos

> Documento inicial de requisitos. Registra apenas o que já foi informado.
> Tudo o que ainda não foi decidido está listado na seção **4. Pontos em aberto**, sem suposições.
> Exemplos entre parênteses nos pontos em aberto são apenas possibilidades a avaliar, não decisões.

---

## 1. Objetivo

Aplicativo de estudos para preparação para o **ENEM**, a **Fuvest** e **concursos públicos**, com apoio de inteligência artificial, acompanhamento diário da rotina e métricas de evolução. Inicialmente será usado por **duas pessoas** (ver RF11).

### 1.1 Terminologia

- **Usuário autorizador**: a pessoa que definiu estes requisitos e que **autoriza quem terá acesso** ao aplicativo (ver RF13).
- **Usuários do app**: todas as pessoas com acesso ao aplicativo. Inicialmente, o usuário autorizador e **um amigo** (ver RF11).
- Nos requisitos de funcionalidades (RF01–RF10 e RF15), **"o usuário"** designa quem está usando o aplicativo. Se todas as funcionalidades valem igualmente para todos os usuários do app está **em aberto** (ver 4.12).
- **Incorporado ao contexto**: material de provas efetivamente disponível para a IA e para o estudo no aplicativo. **Nenhuma prova está incorporada até o momento** (ver seção 3).

---

## 2. Requisitos funcionais

### RF01 — Estudo de questões
- Permitir estudar questões do **ENEM**, da **Fuvest** e de **concursos públicos** dos últimos anos.
- A quantidade de anos de "últimos anos" está **em aberto** (ver 4.2).

### RF02 — Base de contexto com provas anteriores
- Usar como contexto **todas as provas do ENEM e da Fuvest dos últimos dez anos**.
- O ano de referência para contar os dez anos está **em aberto** (ver 4.2).
- Se concursos públicos também terão base de contexto está **em aberto** (ver 4.2).

### RF03 — Integração com inteligência artificial e geração de questões
- Interagir com uma inteligência artificial **via API**.
- **Gerar novas questões** a partir da IA.
- A geração deve se basear em:
  - **questões de anos recentes** (ver RF02 e RF06);
  - **o histórico** do usuário (o que já fez);
  - **as métricas** atuais do usuário;
  - **o foco escolhido** pelo usuário (ver RF09).
- O mecanismo dessa combinação está **em aberto** (ver 4.3 e 4.11).

### RF04 — Calendário de progressão
- Exibir um **calendário** que mostre:
  - a **progressão** ao longo do tempo;
  - **o que foi feito em cada dia**.

### RF05 — Revisão de redação
- Permitir a **revisão de redações**.
- Se a redação entra nas métricas e na revisão semanal está **em aberto** (ver 4.6).

### RF06 — Revisão de questões
- Permitir a **revisão de questões**.
- Na revisão de questões, o usuário **vê as questões na íntegra** e **pode tentar respondê-las**.
- A revisão de questões inclui:
  - **questões originais**;
  - **questões geradas pela IA** com base nas questões dos últimos anos.

### RF07 — Métricas
- **Intenção**: registrar e exibir **métricas de tudo** o que for feito no aplicativo.
- Entre as métricas, mostrar a **evolução**, por exemplo:
  - **por matéria**;
  - **por tópico**.
- Matéria e tópico são exemplos de recortes da evolução, não uma lista fechada.
- Tipos **explicitamente definidos para envio ao servidor**: apenas **acertos** e **revisões feitas** (ver RF14).
- Quais das demais métricas existirão, onde ficarão armazenadas e se serão enviadas ao servidor está **em aberto** (ver 4.8 e 4.13).

### RF08 — Revisões e simulados periódicos
- **De tempos em tempos**, o aplicativo deve **solicitar**:
  - **revisões**;
  - **simulações de cenário de prova real** (simulados).

### RF09 — Conteúdo novo baseado no progresso
- O **conteúdo novo** deve se basear em:
  - **o que o usuário já fez** (histórico);
  - **as métricas atuais**;
  - **o foco escolhido** pelo usuário;
  - no caso de questões geradas, também nas **questões de anos recentes** (ver RF03).
- Frase dita pelo usuário autorizador, registrada literalmente: **“a IA sempre vai sugerir o meu progresso”**. O **sentido dessa frase é ambíguo** e **ainda precisa ser esclarecido** (ver 4.11).
- **O mecanismo ainda não foi definido** (ver 4.11).

### RF10 — Modos de revisão
- O aplicativo deve oferecer **modos de revisão**, que incluem:
  - **Flashcards**, para detalhes de memorização, como **fórmulas**;
  - **Revisão de questões** (ver RF06).
- Outros modos de revisão, se houver, estão **em aberto** (ver 4.7).

### RF11 — Usuários do app
- Inicialmente, o aplicativo terá **duas pessoas** usando: o **usuário autorizador** e **um amigo** com quem pretende compartilhar o aplicativo.
- O servidor deve **criar um usuário** para cada pessoa autorizada.
- As **métricas de cada usuário** devem ficar **separadas**, sem se misturarem.
- A associação entre aparelhos e usuários (por exemplo, uma mesma pessoa com mais de um aparelho) está **em aberto** (ver 4.12).

### RF12 — Aplicativo Android (APK em WebView)
- O aplicativo será distribuído como um **APK** que funciona como **WebView**, para simplificar.

### RF13 — Primeira instalação e autorização de aparelho
- Na **primeira instalação**, o APK faz um **handshake** com o servidor.
- O **usuário autorizador** precisa **autenticar o novo aparelho no servidor**: **somente quem o usuário autorizador autorizar terá acesso**.
- Depois da autorização, o **novo usuário é criado no servidor** (ver RF11).
- O **mecanismo de autenticação**, os detalhes do handshake e a associação de vários aparelhos a um mesmo usuário estão **em aberto** (ver 4.12).

### RF14 — Backend hospedado e envio de métricas
- O **backend** que recebe as métricas deve ser **hospedado**. O **local de hospedagem ainda não foi definido**.
- As métricas de **acertos** e de **revisões feitas** são **enviadas ao servidor** e **armazenadas em banco de dados**.
- A **tecnologia** do backend e do banco de dados **ainda não foi escolhida**.
- O banco de métricas **pode ser documental ou de outro tipo mais adequado**. **Não há decisão ainda.**

### RF15 — Revisão semanal de métricas com a IA
- **Semanalmente**, o usuário revisa **com a IA** as **métricas armazenadas no banco**.
- A partir dessa revisão, a IA sugere **novas questões** e **material suficiente para uma semana inteira de revisão**, para **não faltar conteúdo**.
- Hoje, as únicas métricas explicitamente definidas para o banco são **acertos** e **revisões feitas** (RF14). Se outras métricas (como evolução por matéria e tópico, redação ou simulados) estarão disponíveis para essa revisão está **em aberto** (ver 4.14).

---

## 3. Situação atual das fontes de provas

> **Nenhuma prova foi incorporada ao contexto da IA até o momento.** As informações abaixo descrevem apenas o que foi baixado ou observado localmente.

| Fonte                                  | Situação                                                                                                                                                                                                                                                                                                                                                                                                               |
| -------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **ENEM — PDFs 2017–2026**              | Foram baixados os **PDFs regulares dos dois dias** de **2017 a 2026** e os **gabaritos correspondentes**. Em cada ano, foi baixado um caderno por dia. A **cobertura de variantes** (cadernos/cores, outras aplicações) e a **integridade** **não foram verificadas**. **Não incorporados** ao contexto da IA.                                                                                                         |
| **ENEM — `yunger7/enem-api`**          | O ZIP do repositório público foi baixado e **extraído localmente**. A pasta **`public`** contém **pastas de 2009 a 2023**. Em **`2017/questions`** foram observadas **185 pastas**, incluindo **variantes de idioma**, e um **`details.json` na questão 6**. Essas observações **não confirmam a integridade**, que **não foi verificada** (questões, gabaritos, imagens etc.). **Não incorporado** ao contexto da IA. |
| **Fuvest — PDFs oficiais 2017 e 2018** | Foram baixados os PDFs de **2017** e **2018** da **primeira fase**, o **gabarito** e os **dias da segunda fase**. A **cobertura de variantes** e a **integridade** **não foram verificadas**. **Não incorporados** ao contexto da IA.                                                                                                                                                                                  |
| **Fuvest — PDFs oficiais 2019–2023**   | Baixados para a pasta **`Fuvest`**: para cada ano de **2019 a 2023**, a **primeira fase (uma versão)**, o **gabarito** e a **segunda fase (dias 1 e 2)**. A **cobertura de variantes** e a **integridade** **não foram verificadas**. **Não incorporados** ao contexto da IA.                                                                                                                                          |
| **Fuvest — PDFs oficiais 2024–2026**   | Baixados para a pasta **`Fuvest`**: para cada ano, **uma prova da primeira fase** e os **dois dias da segunda fase**. Também foram baixados os **gabaritos oficiais da primeira fase** de **2024, 2025 e 2026**. As **respostas esperadas da segunda fase** **não foram verificadas**. A **cobertura de variantes** e a **integridade** **não foram verificadas**. **Não incorporados** ao contexto da IA.             |
| **BLUEX (USP/Fuvest)**                 | Dataset de questões **USP/Fuvest estruturadas, com imagens**. Foi **extraído localmente** e tem **pastas USP de 2018 a 2024**. Foram observados **90 arquivos JSON em cada uma** das pastas **USP/2018** e **USP/2024** (90 em cada pasta, não 90 somados). As demais pastas não tiveram contagem registrada. **Integridade**, **licença** e **incorporação ao contexto da IA** **não foram confirmadas**.             |
| **Concursos públicos**                 | **Nenhuma fonte foi definida.**                                                                                                                                                                                                                                                                                                                                                                                        |

Observações:
- A cobertura dos **dez anos** exigidos (RF02) para ENEM e Fuvest **não foi confirmada** para nenhuma das duas provas.
- Para a Fuvest, foram baixados PDFs oficiais de **2017 a 2026**, sem verificação de integridade nem de variantes. Para **2024 a 2026**, os **gabaritos oficiais da primeira fase** foram baixados; as **respostas esperadas da segunda fase** não foram verificadas.
- BLUEX (pastas USP 2018–2024) e PDFs oficiais da Fuvest se **sobrepõem de 2018 a 2024**.

---

## 4. Pontos em aberto (a definir)

### 4.1 Plataforma e distribuição
- Já definido: APK Android funcionando como WebView (RF12) e backend hospedado (RF14).
- Se haverá outras plataformas além do APK Android (iOS, navegador, desktop), inclusive se todos os usuários do app usam Android.
- Onde fica o conteúdo exibido na WebView: servido pelo servidor ou empacotado no APK.
- Tecnologias e linguagem do front-end.
- Funcionamento offline ou somente online.
- Forma de distribuir e atualizar o APK.

### 4.2 Fontes de provas e dados
**Escopo**
- Ano de referência para contar os "últimos dez anos" (RF02).
- Quantidade de anos de "últimos anos" (RF01 e RF06) e se coincide com os dez anos do RF02.
- Concursos públicos: quais concursos, bancas, cargos e anos; fontes; e se terão base de contexto e geração de questões pela IA.

**ENEM**
- Verificação da integridade do `enem-api` (2009–2023) e quais anos entram no período de dez anos.
- No `enem-api`: estrutura das pastas de questões e dos arquivos de detalhes em todos os anos (só foi observado `2017/questions`, com 185 pastas e `details.json` na questão 6) e como tratar as variantes de idioma.
- Verificação da integridade dos PDFs e gabaritos de 2024–2026 e da cobertura de variantes (cadernos/cores).
- Se haverá outras aplicações além da regular (o que foi baixado é a aplicação regular).

**Fuvest**
- Verificação dos gabaritos oficiais da primeira fase de 2024–2026 já baixados.
- Verificação das respostas esperadas da segunda fase de 2024–2026 (disponibilidade e conteúdo).
- Se os PDFs baixados (2017–2026) completam os dez anos exigidos, conforme o ano de referência ainda em aberto.
- Verificação da integridade e da cobertura de variantes dos PDFs oficiais de 2017 a 2026 (para 2019–2023 foi baixada uma versão da primeira fase).
- Verificação do BLUEX: integridade, contagem das pastas de 2019 a 2023, fases cobertas e imagens.
- Como BLUEX e PDFs oficiais se combinam, inclusive na sobreposição de 2018 a 2024 e no tratamento de duplicatas.
- Como extrair o conteúdo dos PDFs (texto, imagens, questões discursivas da segunda fase).
- Como as provas da segunda fase (discursivas) serão usadas no estudo e na revisão.

**Geral**
- Licença e direitos de uso de todas as fontes (BLUEX, `enem-api`, PDFs oficiais e futuras fontes de concursos).
- Tratamento de questões com imagens, gráficos e textos de apoio.
- Resoluções comentadas.
- Questões anuladas.
- Como e quando as provas serão incorporadas ao contexto.
- Forma de manter a base atualizada com provas novas.

### 4.3 Inteligência artificial e geração
- Qual provedor e modelo de IA será usado.
- Onde ficam as chamadas à API (no aparelho ou no servidor), onde a chave de API é armazenada e qual o limite de custo aceitável.
- Se haverá uma chave compartilhada ou uma por usuário do app, e como o custo se divide entre os usuários.
- Como as provas serão usadas como contexto (técnica, volume enviado por requisição).
- Como a geração combina questões de anos recentes, histórico, métricas e foco (ver também 4.11).
- Outras interações com a IA além de gerar questões (tirar dúvidas, explicar resoluções, montar planos de estudo etc.).
- Como validar a qualidade e a correção das questões geradas.
- Se as questões geradas ficam salvas e entram nas métricas.

### 4.4 Classificação de conteúdo
- Lista de matérias e de tópicos (taxonomia) e quem faz a classificação das questões (manual, IA ou fonte original), inclusive das questões geradas pela IA.
- Se a classificação será a mesma para ENEM, Fuvest e concursos.

### 4.5 Calendário
- O que conta como atividade registrada em um dia (questões, tempo de estudo, redações, simulados, flashcards etc.).
- Se haverá planejamento futuro (metas, agenda) ou apenas histórico, inclusive se o material da revisão semanal aparece no calendário.
- Integração ou não com calendários externos.

### 4.6 Revisão de redação
- Quem corrige (IA, manual ou ambos).
- Critérios de correção (competências do ENEM, critérios da Fuvest, outros).
- Forma de envio da redação (digitada, foto, arquivo).
- Geração ou não de temas de redação.
- Se a redação entra nas métricas, no envio ao servidor e na revisão semanal.

### 4.7 Modos de revisão

**Gerais**
- Se haverá outros modos de revisão além de flashcards e revisão de questões.
- Como o usuário escolhe o modo de revisão.

**Revisão de questões**
- Critérios para escolher o que revisar (erros, questões já respondidas, questões marcadas, repetição espaçada etc.).
- Proporção entre questões originais e questões geradas pela IA.
- Como as questões geradas pela IA se identificam (se há indicação de que foram geradas e em qual questão original se basearam).
- O que acontece após a tentativa de resposta (gabarito, resolução, explicação da IA).
- Se responder na revisão é obrigatório ou opcional e se as tentativas entram nas métricas.
- Tratamento de questões discursivas (ex.: segunda fase da Fuvest) na revisão.

**Flashcards**
- Quem cria os flashcards (usuário, IA, extraídos das provas ou combinação).
- Conteúdos cobertos além de fórmulas.
- Formato do cartão (frente/verso, suporte a fórmulas matemáticas e imagens).
- Critério de repetição e agendamento dos cartões.
- Se os flashcards entram nas métricas e de que forma.

### 4.8 Métricas
- Lista completa de métricas além de acertos e revisões feitas (erros, tempo por questão, volume, sequência de dias, notas de redação, desempenho em simulados, flashcards etc.).
- Quais métricas ficam só no aparelho e quais vão para o servidor (ver 4.13).
- Como calcular a evolução por matéria e por tópico (depende da classificação, ver 4.4).
- Formatos de visualização (gráficos, tabelas, relatórios).
- Períodos de comparação (semana, mês, desde o início).

### 4.9 Revisões e simulados periódicos
- Frequência ("de tempos em tempos" ainda não está definido).
- Regra de disparo (data fixa, volume estudado, desempenho).
- Formato do simulado: quantidade de questões, tempo, composição por matéria e se reproduz fielmente uma prova real.
- Forma de aviso (notificação, lembrete dentro do app etc.).
- Se a solicitação é obrigatória ou pode ser adiada.
- Se os resultados dos simulados entram nas métricas e no envio ao servidor.

### 4.10 Foco escolhido
- O que é o "foco" (exame-alvo, matéria, tópico, período ou combinação).
- Como e quando o usuário escolhe ou muda o foco.
- Se pode haver mais de um foco ao mesmo tempo.
- Se o foco fica armazenado no servidor.

### 4.11 Mecanismo de sugestão baseado no progresso
- **Esclarecer o sentido** da frase **“a IA sempre vai sugerir o meu progresso”** (RF09). O sentido não está fixado neste documento.
- **Mecanismo em aberto**: como a IA combina questões de anos recentes, histórico, métricas atuais e foco para sugerir.
- Que tipo de conteúdo é sugerido (questões novas, questões de provas anteriores, revisões, temas de redação, simulados, plano de estudo).
- Quais dados de progresso são enviados à IA e com que nível de detalhe.
- Peso de cada fator e regras quando houver conflito entre eles.
- Comportamento no início, quando ainda não há histórico nem métricas.
- Se o usuário pode recusar, ajustar ou ignorar as sugestões.
- Relação com os pedidos periódicos de revisão e simulado (RF08) e com a revisão semanal (RF15).

### 4.12 Usuários, papéis e aparelhos
- Já definido: duas pessoas no início, com o usuário autorizador como quem autoriza acesso (RF11 e RF13).
- Se haverá mais usuários do app no futuro e qual o limite.
- Se todas as funcionalidades valem igualmente para todos os usuários do app.
- Se o usuário autorizador tem funções administrativas além de autorizar aparelhos, e se outros usuários poderão autorizar.
- **Mecanismo de autenticação** (em aberto).
- Como funciona o handshake da primeira instalação: o que o aparelho envia e o que o servidor responde.
- Como o usuário autorizador autoriza um novo aparelho (painel, comando, código, aprovação manual etc.).
- Como o usuário é criado no servidor após a autorização (automático ou manual) e quais dados de cadastro são exigidos.
- **Associação de vários aparelhos**: se um mesmo usuário pode ter mais de um aparelho e como um novo aparelho é associado a um usuário já existente sem criar um usuário duplicado.
- Como revogar o acesso de um aparelho ou usuário, inclusive em caso de perda ou troca do aparelho.
- Duração da sessão e se é necessário autenticar de novo.
- Se os usuários podem ver ou comparar as métricas um do outro, ou se elas ficam totalmente privadas.

### 4.13 Backend, hospedagem e sincronização
- **Local de hospedagem** do backend (em aberto).
- **Tecnologia** do backend e do banco de dados (em aberto).
- **Tipo de banco de métricas**: documental ou outro tipo mais adequado (em aberto), e os critérios para essa escolha.
- Quais métricas são enviadas além de acertos e revisões feitas (ver RF07 e 4.8).
- Momento do envio (em tempo real, em lote, periódico) e o que acontece sem conexão.
- Se o servidor também armazena outros dados (histórico de questões, redações, flashcards, calendário, foco escolhido, material da revisão semanal).
- Proteção dos dados no envio e no armazenamento, backup e retenção.
- Custos de hospedagem.

### 4.14 Revisão semanal com a IA
- Dia e horário da revisão semanal, se são fixos ou escolhidos pelo usuário, e como o usuário é lembrado.
- Formato da revisão (conversa com a IA, relatório gerado, ou ambos).
- Quais métricas e qual período são enviados à IA na revisão, considerando que hoje só acertos e revisões feitas estão definidos para o banco.
- O que significa "material suficiente para uma semana inteira": quantidade de questões, flashcards, revisões e simulados por dia ou por semana.
- Tipos de material sugeridos além de questões (flashcards, temas de redação, simulados, resumos).
- Se o usuário aprova, edita ou recusa o material sugerido antes de usá-lo.
- Onde o material gerado fica armazenado (aparelho ou servidor) e se aparece no calendário.
- O que acontece se o material acabar antes do fim da semana ou se a revisão semanal não for feita.
- Se a revisão é feita por cada usuário do app, com suas próprias métricas (RF11).
- Relação com o mecanismo de sugestão (RF09/4.11) e com os pedidos periódicos de revisão e simulado (RF08).
- Custo de uso da API de IA na geração semanal.

### 4.15 Requisitos não funcionais
- Desempenho, segurança e privacidade.
- Idioma e acessibilidade.
- Orçamento e prazos.
