"use strict";
/*
 * Interface do protótipo local (JavaScript puro, sem bibliotecas externas).
 * Segurança: todo texto vindo dos datasets ou do usuário passa por escape (template `html`).
 * Imagens só são exibidas se apontarem para as rotas locais /img/enem/... ou /img/bluex/...
 */

// ------------------------------------------------------------------ utilidades seguras
// utilidades seguras (esc, html, raw, renderTexto, imagemSegura) estão em seguro.js
function montar(el, frag) {
  el.innerHTML = frag[RAW];
  // Larguras dinâmicas via CSSOM (a CSP proíbe atributos style inline).
  el.querySelectorAll("[data-largura]").forEach((x) => {
    x.style.width = `${Math.max(0, Math.min(100, Number(x.dataset.largura) || 0))}%`;
  });
}


const pct = (x) => (x === null || x === undefined ? "—" : `${Math.round(x * 100)}%`);
const hojeISO = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* sem armazenamento: segue sem lembrar */ } },
  del(k) { try { localStorage.removeItem(k); } catch { /* idem */ } },
};

function toast(msg) {
  const t = document.getElementById("aviso-toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { t.hidden = true; }, 3200);
}

// ------------------------------------------------------------------ API
const estado = { uid: null, usuario: null, info: null, cronometros: [] };

async function api(metodo, caminho, corpo) {
  const opcoes = { method: metodo, headers: { Accept: "application/json" }, credentials: "same-origin" };
  if (estado.uid) opcoes.headers["X-Usuario-Id"] = String(estado.uid);
  if (metodo === "POST" || metodo === "PUT") {
    opcoes.headers["Content-Type"] = "application/json";
    opcoes.body = JSON.stringify(corpo || {});
  }
  const r = await fetch(caminho, opcoes);
  let dados = null;
  try { dados = await r.json(); } catch { dados = null; }
  if (!r.ok) throw new Error((dados && dados.erro) || `Erro ${r.status}`);
  return dados;
}

function pararCronometros() {
  estado.cronometros.forEach(clearInterval);
  estado.cronometros = [];
}

const conteudo = () => document.getElementById("conteudo");
function erroNaTela(e) {
  montar(conteudo(), html`<div class="aviso erro">${e.message || e}</div>`);
}

// ------------------------------------------------------------------ usuário (sem autenticação real)
async function telaUsuarios() {
  document.getElementById("topo").hidden = true;
  document.getElementById("abas").hidden = true;
  const info = await api("GET", "/api/estado");
  estado.info = info;
  montar(conteudo(), html`
    <h1>Quem está usando?</h1>
    <div class="aviso simulado">
      <strong>Sem autenticação real.</strong> Handshake, autorização de aparelho e login (RF13) não estão implementados.
      Aqui qualquer pessoa com acesso a este computador escolhe o usuário. O primeiro usuário criado recebe o papel
      "autorizador" apenas como rótulo. As métricas de cada usuário ficam separadas no banco local.
    </div>
    <div class="cartao">
      ${info.usuarios.length ? html`<ul class="lista">${info.usuarios.map((u) => html`
        <li><span>${u.nome} <span class="selo">${u.papel}</span></span>
            <button type="button" data-entrar="${u.id}">Entrar</button></li>`)}</ul>`
      : html`<p class="suave">Nenhum usuário ainda.</p>`}
    </div>
    <form class="cartao" id="form-usuario">
      <label for="nome-usuario">Novo usuário (local)</label>
      <input id="nome-usuario" maxlength="60" required autocomplete="off">
      <div class="acoes"><button type="submit">Criar usuário</button></div>
    </form>`);
  conteudo().querySelectorAll("[data-entrar]").forEach((b) => b.addEventListener("click", () => entrar(Number(b.dataset.entrar))));
  document.getElementById("form-usuario").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const u = await api("POST", "/api/usuarios", { nome: document.getElementById("nome-usuario").value });
      entrar(u.id);
    } catch (e) { toast(e.message); }
  });
}

async function entrar(uid) {
  const info = estado.info || (await api("GET", "/api/estado"));
  const u = info.usuarios.find((x) => x.id === uid);
  if (!u) { store.del("uid"); return telaUsuarios(); }
  estado.uid = uid;
  estado.usuario = u;
  store.set("uid", String(uid));
  document.getElementById("topo").hidden = false;
  document.getElementById("abas").hidden = false;
  document.getElementById("usuario-atual").textContent = `${u.nome} · trocar`;
  if (!location.hash || location.hash === "#/") location.hash = "#/inicio";
  else rotear();
}

// ------------------------------------------------------------------ visualização de questão
/**
 * Mostra uma questão completa. opcoes:
 *  contexto: 'estudo' | 'revisao' | 'plano' | 'simulado'
 *  planoItemId, simuladoId, respostaAtual, aoResponder(resultado)
 */
async function mostrarQuestao(el, qid, opcoes) {
  const q = await api("GET", `/api/questoes/${encodeURIComponent(qid)}`);
  const inicio = Date.now();
  const simulado = opcoes.contexto === "simulado";
  let escolhida = opcoes.respostaAtual || null;
  const j = q.justificativa;
  montar(el, html`
    <div class="cartao">
      <div class="pequeno">
        <span class="selo">${q.exame} ${q.ano || ""}${q.numero ? ` · Q${q.numero}` : ""}</span>
        <span class="selo">${q.materia}</span>
        ${q.materias_extras.map((m) => html`<span class="selo">${m}</span>`)}
        ${q.idioma ? html`<span class="selo">${q.idioma}</span>` : ""}
        ${q.origem === "gerada_simulada" ? html`<span class="selo simulado">GERADA · SIMULADA (sem IA)</span>` : ""}
      </div>
      ${q.origem === "gerada_simulada" && j ? html`
        <details class="aviso simulado"><summary>Por que esta questão? (simulação)</summary>
          <p>${j.aviso}</p>
          <ul>
            <li>Questões recentes: ${j.fatores.questoes_recentes}</li>
            <li>Histórico: ${j.fatores.historico}</li>
            <li>Métricas: ${j.fatores.metricas}</li>
            <li>Foco: ${j.fatores.foco.exame || "nenhum exame"} · ${(j.fatores.foco.materias || []).join(", ") || "todas as matérias"}</li>
          </ul>
          <p class="pequeno">Baseada em: ${q.base_questao_id}</p>
        </details>` : ""}
      ${q.alertas.length ? html`<details class="aviso alerta"><summary>Dados possivelmente inconsistentes na fonte (${q.alertas.length})</summary>
        <ul>${q.alertas.map((a) => html`<li>${a}</li>`)}</ul>
        <p class="pequeno">O protótipo não completa nem corrige dados ausentes; a integridade das fontes não foi verificada.</p></details>` : ""}
      <div class="enunciado">${renderTexto(q.enunciado)}</div>
      ${q.introducao ? html`<div class="enunciado"><strong>${renderTexto(q.introducao)}</strong></div>` : ""}
      <div class="alternativas" role="group" aria-label="Alternativas">
        ${q.alternativas.map((a) => html`
          <button type="button" class="alternativa${escolhida === a.letra ? " marcada" : ""}" data-letra="${a.letra}">
            <span class="letra">${a.letra}</span>
            <span>${a.texto ? renderTexto(a.texto) : ""}${a.imagem ? imagemSegura(a.imagem) : ""}</span>
          </button>`)}
      </div>
      ${!q.tem_gabarito ? html`<div class="aviso alerta">Sem gabarito na fonte local: não é possível registrar acerto${simulado ? " e a questão não conta no total do simulado" : ""}.</div>` : ""}
      <div class="resultado"></div>
      <div class="acoes">
        ${simulado ? "" : html`<button type="button" class="responder" disabled>Responder</button>`}
        <span class="extra"></span>
      </div>
      <details class="pequeno espaco"><summary>Tópico (classificação manual provisória)</summary>
        <div class="linha-form">
          <input class="topico" maxlength="80" placeholder="ex.: Termologia" value="${q.topico || ""}">
          <button type="button" class="sec salvar-topico">Salvar tópico</button>
        </div>
        <p class="suave">A taxonomia de matérias/tópicos está em aberto (REQUISITOS 4.4). As fontes locais não trazem tópicos.</p>
      </details>
      <p class="suave pequeno">Fonte: ${q.fonte} · ${q.id}</p>
    </div>`);

  const btnResp = el.querySelector(".responder");
  el.querySelectorAll(".alternativa").forEach((b) => b.addEventListener("click", async () => {
    if (el.dataset.respondida) return;
    if (simulado && !q.tem_gabarito) { toast("Questão sem gabarito na fonte: não conta no simulado."); return; }
    escolhida = b.dataset.letra;
    el.querySelectorAll(".alternativa").forEach((x) => x.classList.toggle("marcada", x === b));
    if (btnResp) btnResp.disabled = !q.tem_gabarito;
    if (simulado) {
      try {
        await api("POST", "/api/tentativas", { questao_id: q.id, resposta: escolhida, contexto: "simulado",
          simulado_id: opcoes.simuladoId, tempo_s: Math.round((Date.now() - inicio) / 1000) });
        opcoes.aoResponder && opcoes.aoResponder({ resposta: escolhida });
      } catch (e) { toast(e.message); }
    }
  }));
  if (btnResp) btnResp.addEventListener("click", async () => {
    if (!escolhida) return;
    btnResp.disabled = true;
    try {
      const r = await api("POST", "/api/tentativas", { questao_id: q.id, resposta: escolhida, contexto: opcoes.contexto,
        plano_item_id: opcoes.planoItemId || null, tempo_s: Math.round((Date.now() - inicio) / 1000) });
      el.dataset.respondida = "1";
      el.querySelectorAll(".alternativa").forEach((x) => {
        if (x.dataset.letra === r.gabarito) x.classList.add("certa");
        else if (x.dataset.letra === escolhida) x.classList.add("errada");
      });
      montar(el.querySelector(".resultado"), html`<div class="aviso ${r.correta ? "ok" : "erro"}">
        ${r.correta ? "Resposta correta!" : `Resposta incorreta. Gabarito: ${r.gabarito}.`}
        <span class="pequeno">Resolução comentada/explicação da IA: não integrada.</span></div>`);
      opcoes.aoResponder && opcoes.aoResponder(r);
    } catch (e) { btnResp.disabled = false; toast(e.message); }
  });
  el.querySelector(".salvar-topico").addEventListener("click", async () => {
    try {
      await api("PUT", `/api/questoes/${encodeURIComponent(q.id)}/topico`, { topico: el.querySelector(".topico").value });
      toast("Tópico salvo.");
    } catch (e) { toast(e.message); }
  });
  return { extra: el.querySelector(".extra") };
}

/** Sessão sequencial de questões (estudo, revisão ou plano). itens: [{id, planoItemId?}] */
function sessaoQuestoes(titulo, itens, contexto, voltar) {
  let i = 0;
  const raiz = conteudo();
  async function passo() {
    if (i >= itens.length) {
      montar(raiz, html`<h1>${titulo}</h1><div class="aviso ok">Sessão concluída (${itens.length} questão(ões)).</div>
        <div class="acoes"><a class="botao" href="#/metricas">Ver métricas</a><a class="botao" href="${voltar}">Voltar</a></div>`);
      return;
    }
    montar(raiz, html`<h1>${titulo}</h1><p class="suave">Questão ${i + 1} de ${itens.length}</p><div id="q"></div>
      <div class="acoes"><button type="button" class="sec" id="pular">${i + 1 < itens.length ? "Pular / próxima" : "Encerrar"}</button>
      <a class="botao sec" href="${voltar}">Sair</a></div>`);
    raiz.querySelector("#pular").addEventListener("click", () => { i++; passo(); });
    try {
      const { extra } = await mostrarQuestao(raiz.querySelector("#q"), itens[i].id, {
        contexto, planoItemId: itens[i].planoItemId,
        aoResponder: () => { raiz.querySelector("#pular").textContent = i + 1 < itens.length ? "Próxima" : "Concluir"; },
      });
      void extra;
    } catch (e) { toast(e.message); }
    window.scrollTo(0, 0);
  }
  passo();
}

// ------------------------------------------------------------------ telas
async function telaInicio() {
  const [avisos, plano, m] = await Promise.all([
    api("GET", "/api/avisos"), api("GET", `/api/plano?data=${hojeISO()}`), api("GET", "/api/metricas"),
  ]);
  const info = estado.info;
  const destino = { revisao: "#/revisar", simulado: "#/simulados", semanal: "#/semanal", flashcards: "#/flashcards" };
  const pendentes = plano.filter((p) => !p.feito);
  montar(conteudo(), html`
    <h1>Olá, ${estado.usuario.nome}</h1>
    ${avisos.map((a) => html`<div class="aviso alerta">${a.texto} <a href="${destino[a.tipo] || "#/inicio"}">Abrir</a></div>`)}
    <div class="grade">
      <div class="cartao"><div class="rotulo">Questões respondidas</div><div class="numero">${m.geral.tentativas}</div></div>
      <div class="cartao"><div class="rotulo">Acerto geral</div><div class="numero">${pct(m.geral.taxa)}</div></div>
      <div class="cartao"><div class="rotulo">Sequência de dias</div><div class="numero">${m.geral.sequencia_dias}</div></div>
      <div class="cartao"><div class="rotulo">Flashcards revisados</div><div class="numero">${m.flashcards.revisoes}</div></div>
    </div>
    <h2>Plano de hoje</h2>
    <div class="cartao">
      ${plano.length ? html`
        <p class="suave">${plano.length - pendentes.length} de ${plano.length} itens feitos.</p>
        <ul class="lista">${plano.map((p) => html`<li><span>${p.feito ? "✓ " : ""}${p.descricao}</span>
          ${p.feito ? "" : html`<span class="selo">${p.tipo}</span>`}</li>`)}</ul>
        ${pendentes.length ? html`<div class="acoes"><button type="button" id="fazer-plano">Fazer itens pendentes</button></div>` : ""}`
      : html`<p class="suave">Sem plano para hoje. Gere o material da semana em <a href="#/semanal">Semanal</a>.</p>`}
    </div>
    <h2>O que ainda é simulado ou não está integrado</h2>
    <div class="cartao"><ul>${info.nao_integrado.map((t) => html`<li>${t}</li>`)}</ul></div>
    ${painelInconsistencias(info.ultima_importacao)}
    <h2>Questões disponíveis neste protótipo</h2>
    <div class="cartao"><ul class="lista">${info.fontes_importadas.map((f) => html`
      <li><span>${f.exame} · ${f.fonte}</span><span class="suave">${f.ano_min}–${f.ano_max} · ${f.questoes} questões</span></li>`)}</ul>
      <p class="suave pequeno">Importadas das pastas locais apenas para estudo no protótipo. Isso não equivale a "incorporar ao contexto da IA" (não há IA integrada). Integridade das fontes não verificada.</p>
    </div>`);
  const btn = document.getElementById("fazer-plano");
  if (btn) btn.addEventListener("click", () => fazerPlano(pendentes));
}

function painelInconsistencias(imp) {
  if (!imp) return "";
  const linhas = [["ENEM (enem-api)", imp.enem], ["Fuvest (BLUEX)", imp.bluex]];
  return html`<h2>Inconsistências detectadas nas fontes</h2>
    <div class="cartao">
      <p class="suave pequeno">Detectadas na importação de ${imp.em.replace("T", " ")}. Não são corrigidas nem preenchidas pelo protótipo;
        isto não é uma verificação completa de integridade.</p>
      <div class="tabela-rolagem"><table><thead><tr><th>Fonte</th><th class="num">Importadas</th><th class="num">Ignoradas</th>
        <th class="num">Com alertas</th><th class="num">Imagens ausentes</th><th class="num">Imagens não exibíveis</th><th class="num">Sem gabarito</th></tr></thead>
        <tbody>${linhas.map(([n, st]) => html`<tr><td>${n}</td><td class="num">${st.importadas}</td><td class="num">${st.ignoradas}</td>
          <td class="num">${st.com_alertas}</td><td class="num">${st.alertas_imagem_ausente}</td><td class="num">${st.alertas_imagem_nao_exibivel}</td>
          <td class="num">${st.sem_gabarito}</td></tr>`)}</tbody></table></div>
      <details><summary>Lista de questões com alertas</summary><ul class="pequeno">${linhas.map(([, st]) => st.problemas.map((p) => html`
        <li><strong>${p.id}</strong>${p.ignorada ? " (ignorada)" : ""}: ${p.alertas.join(" ")}</li>`))}</ul></details>
    </div>`;
}

async function fazerPlano(pendentes) {
  const questoes = pendentes.filter((p) => p.tipo === "questao").map((p) => ({ id: p.ref, planoItemId: p.id }));
  const cartoes = pendentes.filter((p) => p.tipo === "flashcard");
  if (cartoes.length) {
    const todos = await api("GET", "/api/flashcards");
    const fila = cartoes.map((p) => ({ ...todos.find((f) => String(f.id) === p.ref), planoItemId: p.id })).filter((f) => f.id);
    return revisarCartoes(fila, () => (questoes.length ? sessaoQuestoes("Plano de hoje", questoes, "plano", "#/inicio") : (location.hash = "#/inicio")));
  }
  sessaoQuestoes("Plano de hoje", questoes, "plano", "#/inicio");
}

async function telaEstudar() {
  const cat = await api("GET", "/api/catalogo");
  const anos = (ex) => [...new Set(cat.filter((c) => !ex || c.exame === ex).map((c) => c.ano))].sort((a, b) => b - a);
  const materias = (ex) => [...new Set(cat.filter((c) => !ex || c.exame === ex).map((c) => c.materia))].sort();
  const filtros = JSON.parse(store.get("filtros_estudo") || "{}");
  montar(conteudo(), html`
    <h1>Estudar questões</h1>
    <form class="cartao" id="filtros">
      <div class="linha-form">
        <div><label for="f-exame">Exame</label><select id="f-exame">
          <option value="">Todos</option><option>ENEM</option><option>Fuvest</option><option value="CONCURSOS">Concursos públicos</option></select></div>
        <div><label for="f-ano">Ano</label><select id="f-ano"></select></div>
        <div><label for="f-materia">Matéria</label><select id="f-materia"></select></div>
        <div><label for="f-status">Situação</label><select id="f-status">
          <option value="todas">Todas</option><option value="nao_respondidas">Não respondidas</option><option value="erradas">Erradas</option></select></div>
        <div><label for="f-origem">Origem</label><select id="f-origem">
          <option value="">Todas</option><option value="original">Originais</option><option value="gerada_simulada">Geradas (simuladas)</option></select></div>
      </div>
      <div class="acoes"><button type="submit">Buscar</button>
        <button type="button" class="sec" id="gerar">Gerar 3 questões (IA simulada)</button></div>
    </form>
    <div id="resultado"></div>`);
  const sel = (id) => document.getElementById(id);
  function preencher() {
    const ex = sel("f-exame").value === "CONCURSOS" ? "__nenhum" : sel("f-exame").value;
    montar(sel("f-ano"), html`<option value="">Todos</option>${anos(ex).map((a) => html`<option>${a}</option>`)}`);
    montar(sel("f-materia"), html`<option value="">Todas</option>${materias(ex).map((m) => html`<option>${m}</option>`)}`);
  }
  sel("f-exame").value = filtros.exame || "";
  preencher();
  ["ano", "materia", "status", "origem"].forEach((k) => { if (filtros[k]) sel(`f-${k}`).value = filtros[k]; });
  sel("f-exame").addEventListener("change", preencher);
  sel("gerar").addEventListener("click", async () => {
    try {
      const r = await api("POST", "/api/ia/gerar", { quantidade: 3 });
      toast(`${r.criadas.length} questão(ões) simulada(s) criada(s).`);
      if (r.criadas.length) sessaoQuestoes("Questões geradas (simuladas)", r.criadas.map((id) => ({ id })), "estudo", "#/estudar");
    } catch (e) { toast(e.message); }
  });
  async function buscar(ev) {
    if (ev) ev.preventDefault();
    const f = { exame: sel("f-exame").value, ano: sel("f-ano").value, materia: sel("f-materia").value,
      status: sel("f-status").value, origem: sel("f-origem").value };
    store.set("filtros_estudo", JSON.stringify(f));
    if (f.exame === "CONCURSOS") {
      montar(sel("resultado"), html`<div class="aviso alerta">Concursos públicos: nenhuma fonte foi definida ainda (REQUISITOS seção 3). Não há questões para estudar.</div>`);
      return;
    }
    const p = new URLSearchParams({ limite: "200" });
    Object.entries(f).forEach(([k, v]) => v && p.set(k, v));
    try {
      const r = await api("GET", `/api/questoes?${p}`);
      montar(sel("resultado"), html`
        <div class="cartao">
          <p class="suave">${r.total} questão(ões)${r.total > r.itens.length ? `, mostrando ${r.itens.length}` : ""}.</p>
          ${r.itens.length ? html`<div class="acoes"><button type="button" id="seq">Estudar em sequência</button>
            <button type="button" class="sec" id="aleatorio">Ordem aleatória</button></div>` : ""}
          <ul class="lista">${r.itens.map((q, i) => html`<li>
            <span>${q.exame} ${q.ano}${q.numero ? ` · Q${q.numero}` : ""} · ${q.materia}
              ${q.origem === "gerada_simulada" ? html`<span class="selo simulado">simulada</span>` : ""}
              ${q.ultima === 1 ? html`<span class="selo ok">acertou</span>` : q.ultima === 0 ? html`<span class="selo erro">errou</span>` : ""}</span>
            <button type="button" class="sec" data-i="${i}">Abrir</button></li>`)}</ul>
        </div>`);
      const itens = r.itens.map((q) => ({ id: q.id }));
      sel("resultado").querySelectorAll("[data-i]").forEach((b) => b.addEventListener("click", () =>
        sessaoQuestoes("Estudo", itens.slice(Number(b.dataset.i)), "estudo", "#/estudar")));
      const s = document.getElementById("seq");
      if (s) s.addEventListener("click", () => sessaoQuestoes("Estudo", itens, "estudo", "#/estudar"));
      const a = document.getElementById("aleatorio");
      if (a) a.addEventListener("click", () => sessaoQuestoes("Estudo", [...itens].sort(() => Math.random() - 0.5), "estudo", "#/estudar"));
    } catch (e) { toast(e.message); }
  }
  sel("filtros").addEventListener("submit", buscar);
  buscar();
}

async function telaRevisar() {
  montar(conteudo(), html`
    <h1>Revisar</h1>
    <div class="cartao">
      <h2>Revisão de questões</h2>
      <p class="suave pequeno">Questões na íntegra, com nova tentativa de resposta. Inclui originais e geradas (simuladas).
        Critérios e proporções são provisórios (REQUISITOS 4.7).</p>
      <div class="linha-form">
        <div><label for="r-modo">Modo</label><select id="r-modo">
          <option value="mix">Misto (erradas + geradas + antigas)</option>
          <option value="erradas">Só as que errei</option>
          <option value="respondidas">Respondidas (mais antigas primeiro)</option>
          <option value="geradas">Geradas (simuladas)</option></select></div>
        <div><label for="r-limite">Quantidade</label><input id="r-limite" type="number" min="1" max="100" value="10"></div>
      </div>
      <div class="acoes"><button type="button" id="r-iniciar">Iniciar revisão</button></div>
      <div id="r-msg"></div>
    </div>
    <div class="cartao"><h2>Flashcards</h2>
      <p class="suave pequeno">Para detalhes de memorização, como fórmulas.</p>
      <a class="botao" href="#/flashcards">Abrir flashcards</a></div>`);
  document.getElementById("r-iniciar").addEventListener("click", async () => {
    try {
      const modo = document.getElementById("r-modo").value;
      const r = await api("GET", `/api/revisao?modo=${modo}&limite=${Number(document.getElementById("r-limite").value) || 10}`);
      if (!r.itens.length) {
        montar(document.getElementById("r-msg"), html`<div class="aviso alerta">Nada para revisar neste modo ainda. Responda questões em Estudar ou gere questões simuladas.</div>`);
        return;
      }
      sessaoQuestoes("Revisão de questões", r.itens.map((q) => ({ id: q.id })), "revisao", "#/revisar");
    } catch (e) { toast(e.message); }
  });
}

function revisarCartoes(fila, aoTerminar) {
  let i = 0;
  const raiz = conteudo();
  function passo() {
    if (i >= fila.length) { toast("Flashcards concluídos."); return aoTerminar(); }
    const f = fila[i];
    montar(raiz, html`<h1>Flashcards</h1><p class="suave">${i + 1} de ${fila.length} · caixa ${f.caixa}</p>
      <div class="flashcard" id="face">${f.frente}</div>
      <div class="acoes" id="botoes"><button type="button" id="virar">Mostrar verso</button></div>`);
    document.getElementById("virar").addEventListener("click", () => {
      document.getElementById("face").textContent = f.verso;
      montar(document.getElementById("botoes"), html`<button type="button" id="acertei">Acertei</button>
        <button type="button" class="perigo" id="errei">Errei</button>`);
      const responder = async (acertou) => {
        try {
          await api("POST", `/api/flashcards/${f.id}/revisar`, { acertou, plano_item_id: f.planoItemId || null });
          i++; passo();
        } catch (e) { toast(e.message); }
      };
      document.getElementById("acertei").addEventListener("click", () => responder(true));
      document.getElementById("errei").addEventListener("click", () => responder(false));
    });
  }
  passo();
}

async function telaFlashcards() {
  const todos = await api("GET", "/api/flashcards");
  const hoje = hojeISO();
  const pend = todos.filter((f) => f.proxima_revisao <= hoje);
  montar(conteudo(), html`
    <h1>Flashcards</h1>
    <p class="suave pequeno">Repetição em 5 caixas com intervalos de 1, 2, 4, 8 e 16 dias (provisório, REQUISITOS 4.7). Cartões criados manualmente; criação por IA não integrada.</p>
    <div class="acoes"><button type="button" id="rev" ${pend.length ? "" : "disabled"}>Revisar pendentes (${pend.length})</button></div>
    <form class="cartao" id="novo">
      <h2>Novo cartão</h2>
      <label for="fc-frente">Frente</label><textarea id="fc-frente" required maxlength="2000" placeholder="ex.: Fórmula de Bhaskara"></textarea>
      <label for="fc-verso">Verso</label><textarea id="fc-verso" required maxlength="2000" placeholder="x = (−b ± √(b² − 4ac)) / 2a"></textarea>
      <div class="linha-form">
        <div><label for="fc-materia">Matéria</label><input id="fc-materia" maxlength="80"></div>
        <div><label for="fc-topico">Tópico</label><input id="fc-topico" maxlength="80"></div>
      </div>
      <div class="acoes"><button type="submit">Salvar cartão</button></div>
    </form>
    <div class="cartao"><h2>Meus cartões (${todos.length})</h2>
      <ul class="lista">${todos.map((f) => html`<li><span>${f.frente.slice(0, 80)}<br>
        <span class="suave pequeno">${f.materia || "sem matéria"} · caixa ${f.caixa} · próxima ${f.proxima_revisao}</span></span>
        <button type="button" class="perigo" data-del="${f.id}">Excluir</button></li>`)}</ul></div>`);
  document.getElementById("rev").addEventListener("click", () => revisarCartoes(pend, () => telaFlashcards()));
  document.getElementById("novo").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      await api("POST", "/api/flashcards", {
        frente: document.getElementById("fc-frente").value, verso: document.getElementById("fc-verso").value,
        materia: document.getElementById("fc-materia").value, topico: document.getElementById("fc-topico").value });
      toast("Cartão salvo."); telaFlashcards();
    } catch (e) { toast(e.message); }
  });
  conteudo().querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("Excluir este cartão?")) return;
    await api("DELETE", `/api/flashcards/${b.dataset.del}`); telaFlashcards();
  }));
}

async function telaRedacao(idEdicao) {
  const lista = await api("GET", "/api/redacoes");
  const atual = idEdicao ? await api("GET", `/api/redacoes/${idEdicao}`) : null;
  montar(conteudo(), html`
    <h1>Redação</h1>
    <div class="aviso simulado">Correção por IA e critérios do ENEM/Fuvest <strong>não estão integrados</strong> (REQUISITOS 4.6).
      O protótipo guarda o texto, faz contagens automáticas e registra uma autoavaliação opcional.</div>
    <form class="cartao" id="form-red">
      <h2>${atual ? "Editar redação" : "Nova redação"}</h2>
      <label for="red-tema">Tema</label><input id="red-tema" required maxlength="300" value="${atual ? atual.tema : ""}">
      <label for="red-texto">Texto</label><textarea id="red-texto" class="alta" required>${atual ? atual.texto : ""}</textarea>
      <p class="suave pequeno" id="red-contagem"></p>
      <div class="linha-form">
        <div><label for="red-nota">Autoavaliação (0–1000, provisório)</label>
          <input id="red-nota" type="number" min="0" max="1000" value="${atual && atual.nota_autoavaliacao !== null ? atual.nota_autoavaliacao : ""}"></div>
      </div>
      <label for="red-obs">Observações da revisão</label><textarea id="red-obs" maxlength="4000">${atual ? atual.observacoes || "" : ""}</textarea>
      <div class="acoes"><button type="submit">Salvar</button>${atual ? html`<a class="botao sec" href="#/redacao">Nova</a>` : ""}</div>
      ${atual ? html`<div class="aviso alerta espaco">${atual.analise.palavras} palavras · ${atual.analise.paragrafos} parágrafos ·
        ~${atual.analise.linhas_estimadas} linhas estimadas. ${atual.analise.aviso}</div>` : ""}
    </form>
    <div class="cartao"><h2>Minhas redações</h2>
      ${lista.length ? html`<ul class="lista">${lista.map((r) => html`<li><span>${r.tema}<br>
        <span class="suave pequeno">${r.palavras} palavras · ${r.criado_em.slice(0, 10)}${r.nota_autoavaliacao !== null ? ` · autoavaliação ${r.nota_autoavaliacao}` : ""}</span></span>
        <a href="#/redacao/${r.id}">Abrir</a></li>`)}</ul>` : html`<p class="suave">Nenhuma ainda.</p>`}</div>`);
  const texto = document.getElementById("red-texto");
  const contar = () => { document.getElementById("red-contagem").textContent = `${texto.value.split(/\s+/).filter(Boolean).length} palavras`; };
  texto.addEventListener("input", contar); contar();
  document.getElementById("form-red").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const corpo = { tema: document.getElementById("red-tema").value, texto: texto.value,
      nota_autoavaliacao: document.getElementById("red-nota").value, observacoes: document.getElementById("red-obs").value };
    try {
      const r = atual ? await api("PUT", `/api/redacoes/${atual.id}`, corpo) : await api("POST", "/api/redacoes", corpo);
      toast("Redação salva.");
      if (location.hash === `#/redacao/${r.id}`) telaRedacao(r.id); else location.hash = `#/redacao/${r.id}`;
    } catch (e) { toast(e.message); }
  });
}

async function telaSimulados(idSim) {
  if (idSim) return executarSimulado(Number(idSim));
  const [lista, cat] = await Promise.all([api("GET", "/api/simulados"), api("GET", "/api/catalogo")]);
  const anos = (ex) => [...new Set(cat.filter((c) => c.exame === ex && c.origem === "original").map((c) => c.ano))].sort((a, b) => b - a);
  montar(conteudo(), html`
    <h1>Simulados</h1>
    <p class="suave pequeno">Formato, tempos e frequência são provisórios (REQUISITOS 4.9). "Prova real" usa a prova completa da fonte local:
      ENEM por dia (Q1–90 / Q91–180) e Fuvest 1ª fase via BLUEX. Tempos: ENEM 5h30 (dia 1) e 5h (dia 2), Fuvest 5h — conferir.</p>
    <form class="cartao" id="form-sim">
      <div class="linha-form">
        <div><label for="s-tipo">Tipo</label><select id="s-tipo">
          <option value="prova_real">Cenário de prova real</option><option value="curto">Simulado curto (foco)</option></select></div>
        <div><label for="s-exame">Exame</label><select id="s-exame"><option>ENEM</option><option>Fuvest</option></select></div>
        <div class="so-real"><label for="s-ano">Ano</label><select id="s-ano"></select></div>
        <div class="so-real so-enem"><label for="s-dia">Dia</label><select id="s-dia"><option value="1">1º dia</option><option value="2">2º dia</option></select></div>
        <div class="so-curto" hidden><label for="s-qtd">Questões</label><input id="s-qtd" type="number" min="5" max="90" value="10"></div>
      </div>
      <div class="acoes"><button type="submit">Iniciar simulado</button></div>
    </form>
    <div class="cartao"><h2>Histórico</h2>
      ${lista.length ? html`<ul class="lista">${lista.map((s) => html`<li><span>${s.exame}${s.ano ? ` ${s.ano}` : ""} · ${s.tipo === "prova_real" ? "prova real" : "curto"} · ${s.total} questões<br>
        <span class="suave pequeno">${s.iniciado_em.replace("T", " ")}${s.finalizado_em ? ` · ${s.acertos}/${s.total} acertos` : " · em andamento"}</span></span>
        <a href="#/simulados/${s.id}">${s.finalizado_em ? "Ver" : "Continuar"}</a></li>`)}</ul>` : html`<p class="suave">Nenhum simulado ainda.</p>`}</div>`);
  const sel = (id) => document.getElementById(id);
  function ajustar() {
    const real = sel("s-tipo").value === "prova_real";
    conteudo().querySelectorAll(".so-real").forEach((e) => { e.hidden = !real; });
    conteudo().querySelectorAll(".so-curto").forEach((e) => { e.hidden = real; });
    if (real && sel("s-exame").value !== "ENEM") conteudo().querySelector(".so-enem").hidden = true;
    montar(sel("s-ano"), html`${anos(sel("s-exame").value).map((a) => html`<option>${a}</option>`)}`);
  }
  sel("s-tipo").addEventListener("change", ajustar);
  sel("s-exame").addEventListener("change", ajustar);
  ajustar();
  sel("form-sim").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const s = await api("POST", "/api/simulados", { tipo: sel("s-tipo").value, exame: sel("s-exame").value,
        ano: sel("s-ano").value, dia: sel("s-dia").value, quantidade: sel("s-qtd").value });
      location.hash = `#/simulados/${s.id}`;
    } catch (e) { toast(e.message); }
  });
}

async function executarSimulado(sid) {
  let s = await api("GET", `/api/simulados/${sid}`);
  const raiz = conteudo();
  if (s.finalizado_em) return resultadoSimulado(s);
  let idx = Math.max(0, s.questoes.findIndex((q) => !s.respostas[q]));
  const fim = new Date(s.iniciado_em).getTime() + s.duracao_min * 60000;
  async function desenhar() {
    montar(raiz, html`
      <h1>Simulado ${s.exame}${s.ano ? ` ${s.ano}` : ""}</h1>
      <div class="cartao"><span class="rotulo">Tempo restante</span> <span class="cronometro" id="crono"></span>
        <span class="suave pequeno"> · ${Object.keys(s.respostas).length}/${s.total} respondidas · gabarito só no final</span></div>
      <div class="cartao grade-sim">${s.questoes.map((q, i) => html`<button type="button" data-ir="${i}"
        class="${s.respostas[q] ? "respondida" : ""} ${i === idx ? "atual" : ""}">${i + 1}</button>`)}</div>
      <div id="q"></div>
      <div class="acoes"><button type="button" class="sec" id="ant" ${idx === 0 ? "disabled" : ""}>Anterior</button>
        <button type="button" class="sec" id="prox" ${idx >= s.total - 1 ? "disabled" : ""}>Próxima</button>
        <button type="button" class="perigo" id="fin">Finalizar simulado</button></div>`);
    raiz.querySelectorAll("[data-ir]").forEach((b) => b.addEventListener("click", () => { idx = Number(b.dataset.ir); desenhar(); }));
    raiz.querySelector("#ant").addEventListener("click", () => { idx--; desenhar(); });
    raiz.querySelector("#prox").addEventListener("click", () => { idx++; desenhar(); });
    raiz.querySelector("#fin").addEventListener("click", async () => {
      const faltam = s.total - Object.keys(s.respostas).length;
      if (!confirm(faltam ? `Ainda faltam ${faltam} questão(ões). Finalizar mesmo assim?` : "Finalizar simulado?")) return;
      finalizar();
    });
    const qid = s.questoes[idx];
    try {
      await mostrarQuestao(raiz.querySelector("#q"), qid, { contexto: "simulado", simuladoId: sid, respostaAtual: s.respostas[qid],
        aoResponder: ({ resposta }) => {
          s.respostas[qid] = resposta;
          const b = raiz.querySelector(`[data-ir="${idx}"]`); if (b) b.classList.add("respondida");
        } });
    } catch (e) { toast(e.message); }
  }
  async function finalizar() {
    pararCronometros();
    s = await api("POST", `/api/simulados/${sid}/finalizar`);
    resultadoSimulado(s);
  }
  pararCronometros();
  const tick = () => {
    const el = document.getElementById("crono");
    const resta = Math.max(0, fim - Date.now());
    if (el) {
      const h = Math.floor(resta / 3600000), m = Math.floor((resta % 3600000) / 60000), seg = Math.floor((resta % 60000) / 1000);
      el.textContent = `${h}:${String(m).padStart(2, "0")}:${String(seg).padStart(2, "0")}`;
    }
    if (resta <= 0) { toast("Tempo esgotado. Simulado finalizado."); finalizar(); }
  };
  estado.cronometros.push(setInterval(tick, 1000));
  await desenhar();
  tick();
}

function resultadoSimulado(s) {
  const porMateria = {};
  s.resultado.forEach((r) => {
    const m = (porMateria[r.materia] = porMateria[r.materia] || { t: 0, a: 0 });
    m.t++; m.a += r.correta;
  });
  montar(conteudo(), html`
    <h1>Resultado do simulado</h1>
    <div class="grade">
      <div class="cartao"><div class="rotulo">Acertos</div><div class="numero">${s.acertos}/${s.total}</div></div>
      <div class="cartao"><div class="rotulo">Aproveitamento</div><div class="numero">${pct(s.total ? s.acertos / s.total : null)}</div></div>
      <div class="cartao"><div class="rotulo">Em branco</div><div class="numero">${s.total - s.resultado.length}</div></div>
    </div>
    ${s.sem_gabarito.length ? html`<div class="aviso alerta">${s.sem_gabarito.length} questão(ões) sem gabarito na fonte ficaram fora do total: ${s.sem_gabarito.join(", ")}.</div>` : ""}
    <p class="suave pequeno">Pontuação por TRI (ENEM) ou nota oficial não é calculada.</p>
    <div class="cartao"><table><thead><tr><th>Matéria</th><th class="num">Acertos</th><th class="num">Respondidas</th></tr></thead>
      <tbody>${Object.entries(porMateria).map(([m, v]) => html`<tr><td>${m}</td><td class="num">${v.a}</td><td class="num">${v.t}</td></tr>`)}</tbody></table></div>
    <div class="cartao"><h2>Gabarito</h2><div class="grade-sim">${s.questoes.map((q, i) => {
      const r = s.resultado.find((x) => x.questao_id === q);
      const semGab = s.sem_gabarito.includes(q);
      return html`<span class="selo ${r ? (r.correta ? "ok" : "erro") : ""}" title="${q}">${i + 1}: ${semGab ? "sem gabarito" : r ? `${r.resposta}/${r.gabarito}` : "—"}</span>`;
    })}</div></div>
    <div class="acoes"><a class="botao" href="#/simulados">Voltar</a></div>`);
}

async function telaCalendario(mesParam) {
  const mes = mesParam || hojeISO().slice(0, 7);
  const cal = await api("GET", `/api/calendario?mes=${mes}`);
  const [a, m] = cal.mes.split("-").map(Number);
  const primeiro = new Date(a, m - 1, 1);
  const diasNoMes = new Date(a, m, 0).getDate();
  const deslocamento = (primeiro.getDay() + 6) % 7; // semana começa na segunda
  const nav = (d) => { const x = new Date(a, m - 1 + d, 1); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}`; };
  const celulas = [];
  for (let i = 0; i < deslocamento; i++) celulas.push(html`<div class="dia vazio"></div>`);
  for (let d = 1; d <= diasNoMes; d++) {
    const iso = `${cal.mes}-${String(d).padStart(2, "0")}`;
    const info = cal.dias[iso] || {};
    const total = ["questoes", "flashcards", "redacoes", "simulados"].reduce((s, k) => s + (info[k] ? info[k].n : 0), 0);
    const nivel = total === 0 ? 0 : total < 5 ? 1 : total < 20 ? 2 : 3;
    celulas.push(html`<button type="button" class="dia n${nivel}${iso === hojeISO() ? " hoje" : ""}" data-dia="${iso}" aria-label="${iso}: ${total} atividades">
      <span>${d}</span>${info.plano ? html`<span class="plan">plano ${info.plano.a || 0}/${info.plano.n}</span>` : ""}</button>`);
  }
  montar(conteudo(), html`
    <h1>Calendário</h1>
    <div class="acoes navegacao">
      <a class="botao" href="#/calendario/${nav(-1)}">‹</a><strong>${primeiro.toLocaleDateString("pt-BR", { month: "long", year: "numeric" })}</strong>
      <a class="botao" href="#/calendario/${nav(1)}">›</a></div>
    <div class="cartao">
      <div class="calendario">${["seg", "ter", "qua", "qui", "sex", "sáb", "dom"].map((d) => html`<div class="cab">${d}</div>`)}${celulas}</div>
      <p class="suave pequeno">Cor = questões + flashcards + redações + simulados no dia. "plano x/y" = itens da revisão semanal feitos/planejados.
        O que conta como atividade está em aberto (REQUISITOS 4.5).</p>
    </div>
    <div id="detalhe"></div>`);
  conteudo().querySelectorAll("[data-dia]").forEach((b) => b.addEventListener("click", () => detalheDia(b.dataset.dia)));
  detalheDia(mes === hojeISO().slice(0, 7) ? hojeISO() : `${mes}-01`);
}

async function detalheDia(dia) {
  const d = await api("GET", `/api/calendario/dia?data=${dia}`);
  const acertos = d.questoes.filter((q) => q.correta).length;
  montar(document.getElementById("detalhe"), html`<div class="cartao">
    <h2>${dia}</h2>
    <p>${d.questoes.length} questão(ões) (${acertos} acertos) · ${d.flashcards.length} flashcard(s) · ${d.redacoes.length} redação(ões) · ${d.simulados.length} simulado(s)</p>
    ${d.questoes.length ? html`<h3>Questões</h3><ul class="lista">${d.questoes.map((q) => html`<li><span>${q.criado_em.slice(11, 16)} · ${q.exame} ${q.ano} · ${q.materia}
      ${q.origem === "gerada_simulada" ? html`<span class="selo simulado">simulada</span>` : ""}<span class="selo">${q.contexto}</span></span>
      <span class="selo ${q.correta ? "ok" : "erro"}">${q.correta ? "acerto" : "erro"}</span></li>`)}</ul>` : ""}
    ${d.flashcards.length ? html`<h3>Flashcards</h3><ul class="lista">${d.flashcards.map((f) => html`<li><span>${f.frente.slice(0, 60)}</span>
      <span class="selo ${f.acertou ? "ok" : "erro"}">${f.acertou ? "acertou" : "errou"}</span></li>`)}</ul>` : ""}
    ${d.redacoes.length ? html`<h3>Redações</h3><ul class="lista">${d.redacoes.map((r) => html`<li><span>${r.tema}</span><a href="#/redacao/${r.id}">Abrir</a></li>`)}</ul>` : ""}
    ${d.simulados.length ? html`<h3>Simulados</h3><ul class="lista">${d.simulados.map((s) => html`<li><span>${s.exame} · ${s.acertos}/${s.total}</span><a href="#/simulados/${s.id}">Ver</a></li>`)}</ul>` : ""}
    ${d.plano.length ? html`<h3>Plano</h3><ul class="lista">${d.plano.map((p) => html`<li><span>${p.descricao}</span>
      <span class="selo ${p.feito ? "ok" : ""}">${p.feito ? "feito" : "pendente"}</span></li>`)}</ul>` : ""}
  </div>`);
}

function tabelaTaxa(linhas, colunas) {
  if (!linhas.length) return html`<p class="suave">Sem dados ainda.</p>`;
  return html`<div class="tabela-rolagem"><table><thead><tr>${colunas.map((c) => html`<th>${c[1]}</th>`)}
    <th class="num">Tentativas</th><th class="num">Acerto</th><th>Evolução</th><th class="num">Tempo médio</th></tr></thead>
    <tbody>${linhas.map((l) => html`<tr>${colunas.map((c) => html`<td>${c[0] === "origem" && l[c[0]] === "gerada_simulada" ? "gerada (simulada)" : l[c[0]]}</td>`)}
      <td class="num">${l.tentativas}</td><td class="num">${pct(l.taxa)}</td>
      <td><div class="barra"><span data-largura="${Math.round((l.taxa || 0) * 100)}"></span></div></td>
      <td class="num">${l.tempo_medio_s !== null && l.tempo_medio_s !== undefined ? `${l.tempo_medio_s}s` : "—"}</td></tr>`)}</tbody></table></div>`;
}

function graficoEvolucao(ev) {
  const L = 600, A = 180, mx = 30, my = 20;
  const maxT = Math.max(1, ...ev.map((e) => e.tentativas));
  const passo = (L - 2 * mx) / ev.length;
  const barras = ev.map((e, i) => {
    const h = ((A - 2 * my) * e.tentativas) / maxT;
    const x = mx + i * passo + passo * 0.2;
    return `<rect x="${x}" y="${A - my - h}" width="${passo * 0.6}" height="${h}" class="g-barra" rx="3"><title>${esc(e.semana)}: ${e.tentativas} tentativas</title></rect>
      <text x="${x + passo * 0.3}" y="${A - 5}" text-anchor="middle">${esc(e.semana.slice(5))}</text>`;
  }).join("");
  const pts = ev.map((e, i) => (e.taxa === null ? null : [mx + i * passo + passo / 2, A - my - (A - 2 * my) * e.taxa])).filter(Boolean);
  const linha = pts.length > 1 ? `<polyline class="g-linha" points="${pts.map((p) => p.join(",")).join(" ")}"/>` : "";
  const pontos = pts.map((p) => `<circle cx="${p[0]}" cy="${p[1]}" r="3.5" class="g-ponto"/>`).join("");
  return raw(`<svg class="grafico" viewBox="0 0 ${L} ${A}" role="img" aria-label="Tentativas por semana (barras) e taxa de acerto (linha)">
    <line x1="${mx}" x2="${L - mx}" y1="${A - my}" y2="${A - my}" class="g-eixo"/>${barras}${linha}${pontos}
    <text x="${mx}" y="12">barras: tentativas (máx ${maxT}) · linha: % de acerto</text></svg>`);
}

async function telaMetricas() {
  const m = await api("GET", "/api/metricas");
  montar(conteudo(), html`
    <h1>Métricas</h1>
    <div class="aviso simulado pequeno">Todas as métricas abaixo ficam só no banco local. Para envio ao servidor estão definidos apenas
      <strong>acertos</strong> e <strong>revisões feitas</strong> (RF14), que ficam numa fila local não transmitida (ver Ajustes).</div>
    <div class="grade">
      <div class="cartao"><div class="rotulo">Tentativas</div><div class="numero">${m.geral.tentativas}</div></div>
      <div class="cartao"><div class="rotulo">Acerto</div><div class="numero">${pct(m.geral.taxa)}</div></div>
      <div class="cartao"><div class="rotulo">Questões distintas</div><div class="numero">${m.geral.questoes_distintas}</div></div>
      <div class="cartao"><div class="rotulo">Tempo médio</div><div class="numero">${m.geral.tempo_medio_s !== null ? `${m.geral.tempo_medio_s}s` : "—"}</div></div>
      <div class="cartao"><div class="rotulo">Sequência</div><div class="numero">${m.geral.sequencia_dias} d</div></div>
    </div>
    <h2>Evolução semanal</h2><div class="cartao">${graficoEvolucao(m.evolucao_semanal)}</div>
    <h2>Por exame</h2><div class="cartao">${tabelaTaxa(m.por_exame, [["exame", "Exame"]])}</div>
    <h2>Por matéria</h2><div class="cartao">${tabelaTaxa(m.por_materia, [["exame", "Exame"], ["materia", "Matéria"]])}</div>
    <h2>Por tópico</h2><div class="cartao">${tabelaTaxa(m.por_topico, [["materia", "Matéria"], ["topico", "Tópico"]])}
      <p class="suave pequeno">Tópicos vêm da classificação manual feita na própria questão (provisório; taxonomia em aberto).</p></div>
    <h2>Por origem e por contexto</h2>
    <div class="cartao">${tabelaTaxa(m.por_origem, [["origem", "Origem"]])}${tabelaTaxa(m.por_contexto, [["contexto", "Contexto"]])}</div>
    <h2>Flashcards, redações e simulados</h2>
    <div class="grade">
      <div class="cartao"><div class="rotulo">Flashcards</div><div class="numero">${m.flashcards.cartoes}</div>
        <div class="suave pequeno">${m.flashcards.revisoes} revisões · ${pct(m.flashcards.taxa)} acerto</div></div>
      <div class="cartao"><div class="rotulo">Redações</div><div class="numero">${m.redacoes.total}</div>
        <div class="suave pequeno">média autoavaliação ${m.redacoes.media_autoavaliacao ?? "—"} · ${m.redacoes.media_palavras ?? "—"} palavras</div></div>
      <div class="cartao"><div class="rotulo">Simulados finalizados</div><div class="numero">${m.simulados.length}</div>
        <div class="suave pequeno">${m.simulados.slice(-3).map((s) => `${s.exame} ${pct(s.taxa)}`).join(" · ") || "—"}</div></div>
    </div>`);
}

async function telaSemanal() {
  const s = await api("GET", "/api/semanal");
  montar(conteudo(), html`
    <h1>Revisão semanal</h1>
    <div class="aviso simulado"><strong>IA não integrada.</strong> ${s.aviso} O botão abaixo monta 7 dias de material usando regras locais:
      questões erradas, questões "geradas" simuladas e questões originais de anos recentes nas matérias mais fracas, além dos flashcards previstos.
      Quantidades são provisórias (Ajustes).</div>
    <div class="cartao"><h2>Matérias prioritárias (regra local)</h2>
      ${s.materias_prioritarias_simulacao.length ? html`<ol>${s.materias_prioritarias_simulacao.map((r) => html`<li>${r.exame} · ${r.materia} — ${r.motivo}</li>`)}</ol>`
      : html`<p class="suave">Sem dados.</p>`}</div>
    <div class="cartao"><h2>Dados que seriam enviados à IA</h2>
      <pre class="json">${JSON.stringify(s.payload_que_seria_enviado_a_ia, null, 2)}</pre>
      <p class="suave pequeno">Nada é enviado: não há provedor de IA nem servidor configurado.</p></div>
    <div class="acoes"><button type="button" id="gerar-plano">Gerar material da semana (simulado)</button></div>
    <div id="res-plano"></div>
    ${s.ultimas.length ? html`<div class="cartao"><h2>Revisões anteriores</h2><ul class="lista">
      ${s.ultimas.map((u) => html`<li><span>Semana iniciada em ${u.semana_inicio}</span><span class="suave pequeno">${u.criado_em.replace("T", " ")}</span></li>`)}</ul></div>` : ""}`);
  document.getElementById("gerar-plano").addEventListener("click", async (ev) => {
    ev.target.disabled = true;
    try {
      const r = await api("POST", "/api/semanal/plano");
      montar(document.getElementById("res-plano"), html`<div class="aviso ok">Plano criado: ${r.itens} itens em 7 dias
        (${r.erradas_incluidas} erradas, ${r.geradas_simuladas} geradas simuladas, ${r.originais} originais + flashcards).
        <a href="#/calendario">Ver no calendário</a> · <a href="#/inicio">Plano de hoje</a></div>`);
    } catch (e) { toast(e.message); ev.target.disabled = false; }
  });
}

async function telaAjustes() {
  const [foco, cfg, cat, fila] = await Promise.all([api("GET", "/api/foco"), api("GET", "/api/config"), api("GET", "/api/catalogo"), api("GET", "/api/fila")]);
  const materias = (ex) => [...new Set(cat.filter((c) => (!ex || c.exame === ex) && c.origem === "original").map((c) => c.materia))].sort();
  const campos = [
    ["intervalo_revisao_dias", "Pedir revisão a cada (dias)"], ["intervalo_simulado_dias", "Pedir simulado a cada (dias)"],
    ["questoes_por_dia_plano", "Questões por dia no plano semanal"], ["geradas_por_dia_plano", "Geradas (simuladas) por dia no plano"],
    ["anos_recentes", "\"Anos recentes\" para geração (anos)"],
  ];
  montar(conteudo(), html`
    <h1>Ajustes</h1>
    <form class="cartao" id="form-foco">
      <h2>Foco escolhido</h2>
      <p class="suave pequeno">Definição provisória de "foco": exame-alvo + matérias (REQUISITOS 4.10). Usado pela IA simulada, simulados curtos e plano semanal.</p>
      <label for="foco-exame">Exame-alvo</label>
      <select id="foco-exame"><option value="">Nenhum (todos)</option><option>ENEM</option><option>Fuvest</option></select>
      <label>Matérias (nenhuma marcada = todas)</label><div id="foco-materias"></div>
      <div class="acoes"><button type="submit">Salvar foco</button></div>
    </form>
    <form class="cartao" id="form-cfg">
      <h2>Valores provisórios</h2>
      <div class="linha-form">${campos.map(([k, rot]) => html`<div><label for="cfg-${k}">${rot}</label>
        <input id="cfg-${k}" type="number" min="1" max="60" value="${cfg[k]}"></div>`)}
        <div><label for="cfg-idioma">Língua estrangeira (ENEM Q1–5)</label><select id="cfg-idioma">
          <option value="ingles">Inglês</option><option value="espanhol">Espanhol</option></select></div></div>
      <div class="acoes"><button type="submit">Salvar valores</button></div>
    </form>
    <div class="cartao"><h2>Fila de envio ao servidor (não transmitida)</h2>
      <div class="aviso alerta pequeno">${fila.aviso}</div>
      <p>Pendentes: acertos ${fila.pendentes.acerto || 0} · revisões feitas ${fila.pendentes.revisao_feita || 0}</p>
      <details><summary>Últimos registros</summary><pre class="json">${JSON.stringify(fila.ultimos, null, 2)}</pre></details></div>
    <div class="cartao"><h2>Usuário</h2>
      <p>${estado.usuario.nome} <span class="selo">${estado.usuario.papel}</span></p>
      <p class="suave pequeno">Sem autenticação real: autorização de aparelho e login não implementados.</p>
      <button type="button" class="sec" id="trocar">Trocar usuário</button></div>`);
  const sel = (id) => document.getElementById(id);
  sel("foco-exame").value = foco.exame || "";
  sel("cfg-idioma").value = cfg.idioma_enem;
  function desenharMaterias() {
    montar(sel("foco-materias"), html`${materias(sel("foco-exame").value).map((m) => html`<label class="check">
      <input type="checkbox" value="${m}" ${foco.materias.includes(m) ? "checked" : ""}> ${m}</label>`)}`);
  }
  desenharMaterias();
  sel("foco-exame").addEventListener("change", desenharMaterias);
  sel("form-foco").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const novo = await api("PUT", "/api/foco", { exame: sel("foco-exame").value || null,
        materias: [...sel("foco-materias").querySelectorAll("input:checked")].map((i) => i.value) });
      Object.assign(foco, novo); toast("Foco salvo.");
    } catch (e) { toast(e.message); }
  });
  sel("form-cfg").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const dados = { idioma_enem: sel("cfg-idioma").value };
    campos.forEach(([k]) => { dados[k] = sel(`cfg-${k}`).value; });
    try { await api("PUT", "/api/config", dados); toast("Valores salvos."); } catch (e) { toast(e.message); }
  });
  sel("trocar").addEventListener("click", trocarUsuario);
}

function trocarUsuario() {
  pararCronometros();
  estado.uid = null; estado.usuario = null; estado.info = null;
  store.del("uid");
  history.replaceState(null, "", "#/");
  telaUsuarios().catch(erroNaTela);
}

// ------------------------------------------------------------------ roteador
const ROTAS = {
  inicio: telaInicio, estudar: telaEstudar, revisar: telaRevisar, flashcards: telaFlashcards,
  redacao: telaRedacao, simulados: telaSimulados, calendario: telaCalendario, metricas: telaMetricas,
  semanal: telaSemanal, ajustes: telaAjustes,
};

async function rotear() {
  if (!estado.uid) return;
  pararCronometros();
  const [nome, arg] = location.hash.replace(/^#\/?/, "").split("/");
  const tela = ROTAS[nome] || telaInicio;
  document.querySelectorAll("#abas a").forEach((a) => a.classList.toggle("ativa", a.dataset.rota === (ROTAS[nome] ? nome : "inicio")));
  montar(conteudo(), html`<p class="suave">Carregando…</p>`);
  try {
    if (!estado.info) estado.info = await api("GET", "/api/estado");
    await tela(arg ? decodeURIComponent(arg) : undefined);
  } catch (e) { erroNaTela(e); }
}

window.addEventListener("hashchange", rotear);
document.getElementById("usuario-atual").addEventListener("click", trocarUsuario);
(async () => {
  try {
    const salvo = Number(store.get("uid"));
    estado.info = await api("GET", "/api/estado");
    if (salvo && estado.info.usuarios.some((u) => u.id === salvo)) entrar(salvo);
    else telaUsuarios();
  } catch (e) { erroNaTela(e); }
})();
