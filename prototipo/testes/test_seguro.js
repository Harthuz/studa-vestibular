"use strict";
// Testa web/seguro.js com o Node já instalado (sem navegador, sem rede, sem dependências).
// Executar: node prototipo/testes/test_seguro.js
const assert = require("node:assert/strict");
const path = require("node:path");
const { RAW, raw, esc, html, renderTexto, imagemSegura, motivoImagem } = require(path.join(__dirname, "..", "web", "seguro.js"));

let falhas = 0, total = 0;
function caso(nome, fn) {
  total++;
  try { fn(); console.log(`ok   - ${nome}`); }
  catch (e) { falhas++; console.log(`FALHA - ${nome}\n  ${e.message}`); }
}
const s = (frag) => frag[RAW];
const semTagsPerigosas = (out) => {
  assert.doesNotMatch(out, /<script/i);
  assert.doesNotMatch(out, /<iframe/i);
  assert.doesNotMatch(out, /<img(?![^>]*src="\/img\/(enem|bluex)\/)/i, "só <img> com src local");
  assert.doesNotMatch(out, /<[a-z][^>]*\son[a-z]+=/i, "nenhum atributo de evento dentro de tag real");
  assert.doesNotMatch(out, /evil\.example\/[^"<]*"/i);
};

caso("esc escapa todos os caracteres especiais", () => {
  assert.equal(esc(`<a href="x" onclick='y'>&\``), "&lt;a href=&quot;x&quot; onclick=&#39;y&#39;&gt;&amp;&#96;");
});

caso("html escapa interpolações e mantém fragmentos confiáveis", () => {
  const dado = '<script>alert("x")</script>';
  const out = s(html`<p>${dado}</p>${html`<b>${"<i>"}</b>`}`);
  assert.equal(out, "<p>&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;</p><b>&lt;i&gt;</b>");
  assert.equal(s(html`<input value="${'" autofocus onfocus="alert(1)'}">`), '<input value="&quot; autofocus onfocus=&quot;alert(1)">');
});

caso("conteúdo malicioso de dataset é renderizado como texto", () => {
  const maligno = '<script>alert("x")</script><img src=x onerror=alert(1)> ![](https://evil.example/r.png) ![](/img/bluex/../../x.jpg)';
  const out = s(renderTexto(maligno));
  semTagsPerigosas(out);
  assert.match(out, /&lt;script&gt;/);
  assert.match(out, /&lt;img src=x onerror=alert\(1\)&gt;/);
  assert.equal((out.match(/imagem externa não carregada/g) || []).length, 1);
  assert.equal((out.match(/imagem local indisponível/g) || []).length, 1);
});

caso("alt do ENEM é preservado e escapado", () => {
  const out = s(renderTexto("![1 \\leq i \\leq 5](/img/enem/2018/136/23c2a29c-f447-4817-ac9b-03321d6090a0.latex)"));
  assert.match(out, /<img src="\/img\/enem\/2018\/136\/23c2a29c-f447-4817-ac9b-03321d6090a0\.latex" alt="1 \\leq i \\leq 5"/);
  const mal = s(renderTexto('![x" onerror="alert(1)](/img/bluex/2018/1/0.jpg)'));
  assert.match(mal, /alt="x&quot; onerror=&quot;alert\(1\)"/);
  // Estrutura exata: só src, alt (com aspas escapadas) e loading — nenhum atributo extra real.
  assert.match(mal, /^<p><img src="\/img\/bluex\/2018\/1\/0\.jpg" alt="[^"<>]*" loading="lazy"><\/p>$/);
  const ext = s(renderTexto("![<b>foto</b>](https://evil.example/a.png)"));
  assert.match(ext, /imagem externa não carregada: &lt;b&gt;foto&lt;\/b&gt;/);
});

caso("motivos de indisponibilidade são diferenciados", () => {
  assert.equal(motivoImagem("/img/bluex/2018/1/0.jpg"), null);
  assert.equal(motivoImagem("/img/enem/2013/138/2854e931-9b7c-441c-9652-567df9eee479.bmp"), null);
  assert.match(motivoImagem("https://enem.dev/broken-image.svg"), /ausente na fonte/);
  assert.match(motivoImagem("/img/enem/2020/1/x.svg"), /local indisponível/);
  assert.match(motivoImagem("/img/bluex/../../x.jpg"), /local indisponível/);
  assert.match(motivoImagem("https://evil.example/x.png"), /externa/);
  assert.match(motivoImagem(""), /ausente/);
});

caso("alternativas e introdução com HTML viram texto", () => {
  for (const t of ["<iframe src=//evil.example>", "<b onmouseover=alert(2)>intro</b>", "javascript:alert(3)"]) {
    const out = s(renderTexto(t));
    semTagsPerigosas(out);
    assert.ok(!out.includes("<b "), out);
  }
});

caso("imagem local real da Fuvest 2018 Q1 (BLUEX) é aceita", () => {
  const out = s(renderTexto("Texto\n\n![](/img/bluex/2018/1/0.jpg)\n\nmais"));
  assert.match(out, /<img src="\/img\/bluex\/2018\/1\/0\.jpg" alt="Imagem da questão" loading="lazy">/);
});

caso("imagem local real do ENEM (enem-api) é aceita", () => {
  const out = s(imagemSegura("/img/enem/2023/1-ingles/59a5b837-9914-48b0-a1b4-959562038c9a.png"));
  assert.match(out, /^<img src="\/img\/enem\/2023\/1-ingles\/59a5b837/);
});

caso("imagens externas, traversal e caminhos fora do padrão são recusados", () => {
  const recusar = [
    "https://evil.example/x.png", "//evil.example/x.png", "http://127.0.0.1:8765/img/bluex/2018/1/0.jpg",
    "/img/bluex/../../REQUISITOS.md", "/img/bluex/2018/../1/0.jpg", "/img/bluex/2018/1/0.jpg?x=1",
    "/img/bluex/2018/1/0.svg", "/img/bluex/2018/0.jpg", "/img/bluex/2018/1/2/0.jpg", "/img/outro/2018/1/0.jpg",
    'javascript:alert(1)', "data:image/png;base64,AAAA", '/img/bluex/2018/1/0.jpg" onerror="alert(1)',
    "/img/bluex/2018/1/%2e%2e.jpg", "/img/bluex/2018/1/..jpg",
  ];
  for (const u of recusar) {
    const out = s(imagemSegura(u));
    assert.doesNotMatch(out, /<img/, u);
    assert.match(out, /imagem (externa não carregada|local indisponível|ausente)/, u);
  }
});

caso("raw é a única forma de inserir HTML sem escape", () => {
  assert.equal(s(html`${raw("<hr>")}`), "<hr>");
  assert.equal(s(html`${"<hr>"}`), "&lt;hr&gt;");
});

console.log(`\n${total - falhas}/${total} casos ok`);
process.exit(falhas ? 1 : 0);
