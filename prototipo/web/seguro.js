"use strict";
/*
 * Funções de saída segura da interface (carregadas antes de app.js e testadas em testes/test_seguro.js).
 * - `html`: template que ESCAPA toda interpolação, exceto fragmentos criados por `raw`/`html`.
 * - `renderTexto`: trata conteúdo dos datasets como TEXTO; só converte ![](url) em <img> se a URL
 *   for uma rota local /img/enem/<ano>/<pasta>/<arquivo> ou /img/bluex/<ano>/<questão>/<arquivo>.
 */
const RAW = Symbol("raw");
const raw = (s) => ({ [RAW]: String(s) });
const esc = (s) =>
  String(s).replace(/[&<>"'`]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;", "`": "&#96;" }[c]));
function fmt(v) {
  if (v === null || v === undefined || v === false) return "";
  if (Array.isArray(v)) return v.map(fmt).join("");
  if (typeof v === "object" && RAW in v) return v[RAW];
  return esc(v);
}
function html(strings, ...vals) {
  let out = strings[0];
  vals.forEach((v, i) => { out += fmt(v) + strings[i + 1]; });
  return raw(out);
}

// Rotas locais aceitas: /img/enem/<ano>/<pasta>/<arquivo> e /img/bluex/<ano>/<questão>/<arquivo>.
// O servidor ainda valida o CONTEÚDO (assinatura PNG/JPEG/GIF/WebP/BMP); .latex do enem-api é GIF.
const IMG_LOCAL = /^\/img\/(enem|bluex)\/[A-Za-z0-9_-]+\/[A-Za-z0-9_-]+\/[A-Za-z0-9_-]+\.(png|jpe?g|gif|webp|bmp|latex)$/i;
const IMG_ROTA_LOCAL = /^\/img\//;
const IMG_MD = /!\[([^\]]*)\]\(([^)\s]+)\)/g;

/** Converte texto do dataset em HTML seguro: escapa tudo e só permite imagens locais. */
function renderTexto(texto) {
  if (!texto) return raw("");
  const paragrafos = String(texto).split(/\n\s*\n/);
  return raw(paragrafos.map((p) => {
    let out = "", ultimo = 0, m;
    IMG_MD.lastIndex = 0;
    while ((m = IMG_MD.exec(p))) {
      out += esc(p.slice(ultimo, m.index)).replace(/\n/g, "<br>");
      out += imagemSegura(m[2], m[1])[RAW];
      ultimo = m.index + m[0].length;
    }
    out += esc(p.slice(ultimo)).replace(/\n/g, "<br>");
    return out.trim() ? `<p>${out}</p>` : "";
  }).join(""));
}

/** Motivo pelo qual uma URL de imagem não é exibida, ou null se pode ser exibida. */
function motivoImagem(url) {
  if (!url) return "imagem ausente na fonte";
  if (IMG_LOCAL.test(url)) return null;
  if (/\/broken-image\.svg$/i.test(url)) return "imagem ausente na fonte (marcada como quebrada)";
  if (IMG_ROTA_LOCAL.test(url)) return "imagem local indisponível (caminho ou formato não suportado)";
  return "imagem externa não carregada";
}

function imagemSegura(url, alt) {
  const descricao = String(alt || "").trim();
  const motivo = motivoImagem(url);
  if (!motivo) {
    return html`<img src="${url}" alt="${descricao || "Imagem da questão"}" loading="lazy">`;
  }
  return html`<span class="selo" title="${descricao}">${motivo}${descricao ? `: ${descricao}` : ""}</span>`;
}

if (typeof module !== "undefined") {
  module.exports = { RAW, raw, esc, html, renderTexto, imagemSegura, motivoImagem, IMG_LOCAL };
}
