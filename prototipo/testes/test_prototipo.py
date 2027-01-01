"""Testes locais do protótipo.

- Usam SEMPRE bancos temporários (nunca prototipo/dados/prototipo.db).
- Leem as fontes locais (enem-api-main/public e bluex_dataset) apenas para leitura.
- Sobem o servidor em 127.0.0.1 numa porta livre; nenhuma conexão externa é feita.

Executar a partir da pasta do projeto:
    python -I prototipo/testes/test_prototipo.py
"""
import http.client
import json
import shutil
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

PROTOTIPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROTOTIPO))

import servidor  # noqa: E402
from app import servicos  # noqa: E402

FONTE_ENEM = servidor.FONTES["enem"]
FONTE_BLUEX = servidor.FONTES["bluex"]
BANCO_REAL = (PROTOTIPO / "dados" / "prototipo.db").resolve()


class ServidorTeste:
    """Sobe o servidor do protótipo com um banco temporário numa porta livre do loopback."""

    def __init__(self, caminho_db, fonte_enem=FONTE_ENEM, fonte_bluex=FONTE_BLUEX):
        assert Path(caminho_db).resolve() != BANCO_REAL, "testes nunca usam o banco real"
        self.app = servidor.Aplicacao(caminho_db, fonte_enem, fonte_bluex)
        self.resumo = self.app.importar_se_vazio()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), servidor.criar_manipulador(self.app))
        self.porta = self.httpd.server_address[1]
        self.app.definir_porta(self.porta)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def pedir(self, metodo, caminho, corpo=None, cabecalhos=None, host=None, tipo="application/json", uid=None):
        con = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=30)
        dados = None
        hdr = {"Host": host or f"127.0.0.1:{self.porta}"}
        if corpo is not None:
            dados = corpo if isinstance(corpo, (bytes, str)) else json.dumps(corpo)
            if isinstance(dados, str):
                dados = dados.encode("utf-8")
            if tipo:
                hdr["Content-Type"] = tipo
        if uid is not None:
            hdr["X-Usuario-Id"] = str(uid)
        hdr.update(cabecalhos or {})
        con.putrequest(metodo, caminho, skip_host=True, skip_accept_encoding=True)
        for k, v in hdr.items():
            con.putheader(k, v)
        if dados is not None:
            con.putheader("Content-Length", str(len(dados)))
        con.endheaders(dados)
        r = con.getresponse()
        bruto = r.read()
        con.close()
        ctype = r.getheader("Content-Type") or ""
        corpo_resp = json.loads(bruto) if ctype.startswith("application/json") else bruto
        return r.status, corpo_resp, dict(r.getheaders())

    def fechar(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.app.con.close()


@unittest.skipUnless(FONTE_ENEM.is_dir() and FONTE_BLUEX.is_dir(), "fontes locais não encontradas")
class TestFluxoComFontesLocais(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="prototipo_teste_")
        cls.db = str(Path(cls.tmp) / "teste.db")
        cls.srv = ServidorTeste(cls.db)

    @classmethod
    def tearDownClass(cls):
        cls.srv.fechar()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def criar_usuario(self, nome):
        st, u, _ = self.srv.pedir("POST", "/api/usuarios", {"nome": nome})
        self.assertEqual(st, 200, u)
        return u["id"]

    # ------------------------------------------------------------ importação
    def test_01_importacao(self):
        r = self.srv.resumo
        self.assertIsNotNone(r, "a importação deveria rodar no banco vazio")
        self.assertEqual(r["enem"]["anos"], list(range(2009, 2024)))
        self.assertGreater(r["enem"]["importadas"], 2500)
        self.assertEqual(r["bluex"]["anos"], list(range(2018, 2025)))
        # USP 2021/25 não tem alternativas na fonte: fica fora e aparece como problema visível.
        self.assertEqual(r["bluex"]["importadas"] + r["bluex"]["ignoradas"], 630)
        ignoradas = [p["id"] for p in r["bluex"]["problemas"] if p.get("ignorada")]
        self.assertIn("FUVEST_BLUEX_2021_25", ignoradas)
        self.assertGreaterEqual(r["bluex"]["sem_gabarito"], 1)
        self.assertGreater(r["bluex"]["com_alertas"], 0)
        self.assertGreaterEqual(r["bluex"]["alertas_imagem_ausente"], 2, "USP 2019/39 e 2020/8 citam imagens sem arquivo")
        st, est, _ = self.srv.pedir("GET", "/api/estado")
        self.assertEqual(st, 200)
        textos = " ".join(est["nao_integrado"])
        for termo in ("SIMULADAS", "autenticação", "PDFs"):
            self.assertIn(termo, textos)

    # ------------------------------------------------------------ imagem ponta a ponta
    def test_02_imagem_fuvest_2018_q1(self):
        uid = self.criar_usuario("Teste imagem")
        st, q, _ = self.srv.pedir("GET", "/api/questoes/FUVEST_BLUEX_2018_1", uid=uid)
        self.assertEqual(st, 200, q)
        url = "/img/bluex/2018/1/0.jpg"
        self.assertIn(f"![]({url})", q["enunciado"])
        self.assertNotIn("[IMAGE 0]", q["enunciado"])
        self.assertNotIn("correta", q, "gabarito não deve vir antes da resposta")
        st, img, h = self.srv.pedir("GET", url)
        self.assertEqual(st, 200)
        self.assertEqual(h["Content-Type"], "image/jpeg")
        self.assertEqual(img, (FONTE_BLUEX / "imgs" / "USP" / "2018" / "1" / "0.jpg").read_bytes())
        self.assertIn("default-src 'none'", h["Content-Security-Policy"])
        self.assertEqual(h["X-Content-Type-Options"], "nosniff")

    def test_03_imagem_enem(self):
        uid = self.criar_usuario("Teste ENEM")
        st, q, _ = self.srv.pedir("GET", "/api/questoes/ENEM_2023_1-ingles", uid=uid)
        self.assertEqual(st, 200, q)
        self.assertIn("/img/enem/2023/1-ingles/", q["enunciado"])
        self.assertNotIn("https://enem.dev", q["enunciado"])
        url = q["enunciado"].split("](", 1)[1].split(")", 1)[0]
        st, img, h = self.srv.pedir("GET", url)
        self.assertEqual(st, 200)
        self.assertEqual(h["Content-Type"], "image/png")

    # ------------------------------------------------------------ resposta, métricas, separação
    def test_04_resposta_metricas_e_separacao(self):
        a = self.criar_usuario("Usuária A")
        b = self.criar_usuario("Usuário B")
        qid = "FUVEST_BLUEX_2018_1"  # gabarito B na fonte
        st, r, _ = self.srv.pedir("POST", "/api/tentativas", {"questao_id": qid, "resposta": "B", "contexto": "estudo", "tempo_s": 40}, uid=a)
        self.assertEqual((st, r["correta"], r["gabarito"]), (200, True, "B"), r)
        st, r, _ = self.srv.pedir("POST", "/api/tentativas", {"questao_id": qid, "resposta": "A", "contexto": "revisao", "tempo_s": 20}, uid=a)
        self.assertEqual((st, r["correta"]), (200, False))
        st, m, _ = self.srv.pedir("GET", "/api/metricas", uid=a)
        self.assertEqual(m["geral"]["tentativas"], 2)
        self.assertEqual(m["geral"]["acertos"], 1)
        self.assertEqual(m["por_materia"][0]["materia"], "Física")
        st, f, _ = self.srv.pedir("GET", "/api/fila", uid=a)
        self.assertEqual(f["pendentes"], {"acerto": 2, "revisao_feita": 1})
        st, mb, _ = self.srv.pedir("GET", "/api/metricas", uid=b)
        self.assertEqual(mb["geral"]["tentativas"], 0, "métricas de usuários não podem se misturar")
        st, _, _ = self.srv.pedir("GET", "/api/metricas")
        self.assertEqual(st, 401)

    def test_05_ia_simulada_e_revisao(self):
        uid = self.criar_usuario("Teste IA")
        st, r, _ = self.srv.pedir("POST", "/api/ia/gerar", {"quantidade": 2}, uid=uid)
        self.assertEqual(st, 200, r)
        self.assertTrue(r["simulado"])
        self.assertEqual(len(r["criadas"]), 2)
        st, q, _ = self.srv.pedir("GET", f"/api/questoes/{r['criadas'][0]}", uid=uid)
        self.assertEqual(q["origem"], "gerada_simulada")
        self.assertIn("SIMULAÇÃO", q["justificativa"]["aviso"])
        outro = self.criar_usuario("Outro")
        st, _, _ = self.srv.pedir("GET", f"/api/questoes/{r['criadas'][0]}", uid=outro)
        self.assertEqual(st, 404, "questão gerada é visível só para quem a gerou")
        st, rev, _ = self.srv.pedir("GET", "/api/revisao?modo=geradas", uid=uid)
        self.assertEqual(rev["total_disponivel"], 2)

    def test_06_simulado_e_plano(self):
        uid = self.criar_usuario("Teste simulado")
        st, s, _ = self.srv.pedir("POST", "/api/simulados", {"tipo": "prova_real", "exame": "Fuvest", "ano": 2018}, uid=uid)
        self.assertEqual((st, s["total"]), (200, 90), s)
        q0 = s["questoes"][0]
        st, r, _ = self.srv.pedir("POST", "/api/tentativas", {"questao_id": q0, "resposta": "A", "contexto": "simulado", "simulado_id": s["id"]}, uid=uid)
        self.assertNotIn("gabarito", r, "simulado não revela gabarito antes do fim")
        st, fim, _ = self.srv.pedir("POST", f"/api/simulados/{s['id']}/finalizar", {}, uid=uid)
        self.assertIsNotNone(fim["finalizado_em"])
        st, p, _ = self.srv.pedir("POST", "/api/semanal/plano", {}, uid=uid)
        self.assertEqual(st, 200, p)
        self.assertGreater(p["itens"], 0)

    # ------------------------------------------------------------ persistência e reimportação
    def test_07_persistencia_e_reimportacao_sem_perda(self):
        tmp = tempfile.mkdtemp(prefix="prototipo_persist_")
        try:
            db = str(Path(tmp) / "persist.db")
            srv = ServidorTeste(db)
            uid = srv.pedir("POST", "/api/usuarios", {"nome": "Persistência"})[1]["id"]
            srv.pedir("POST", "/api/tentativas", {"questao_id": "ENEM_2023_10", "resposta": "E", "contexto": "estudo"}, uid=uid)
            srv.pedir("PUT", "/api/questoes/ENEM_2023_10/topico", {"topico": "Interpretação"}, uid=uid)
            gerada = srv.pedir("POST", "/api/ia/gerar", {"quantidade": 1}, uid=uid)[1]["criadas"][0]
            srv.pedir("POST", "/api/tentativas", {"questao_id": gerada, "resposta": "A", "contexto": "revisao"}, uid=uid)
            n_q = srv.app.con.execute("SELECT COUNT(*) FROM questoes").fetchone()[0]
            srv.fechar()

            # Reabre (persistência) e força a reimportação das fontes.
            srv2 = ServidorTeste(db)
            self.assertIsNone(srv2.resumo, "não reimporta sozinho se já há questões")
            resumo = srv2.app.importar_se_vazio(forcar=True)
            self.assertEqual(resumo["bluex"]["importadas"], srv.resumo["bluex"]["importadas"])
            con = srv2.app.con
            self.assertEqual(con.execute("SELECT COUNT(*) FROM questoes").fetchone()[0], n_q)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM tentativas WHERE usuario_id = ?", (uid,)).fetchone()[0], 2)
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
            st, m, _ = srv2.pedir("GET", "/api/metricas", uid=uid)
            self.assertEqual(m["geral"]["tentativas"], 2)
            self.assertEqual({t["topico"] for t in m["por_topico"]} & {"Interpretação"}, {"Interpretação"})
            st, q, _ = srv2.pedir("GET", f"/api/questoes/{gerada}", uid=uid)
            self.assertEqual((st, q["origem"]), (200, "gerada_simulada"))
            srv2.fechar()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # ------------------------------------------------------------ testes negativos de segurança
    def test_10_host_nao_permitido(self):
        for host in ("evil.example", "evil.example:%d" % self.srv.porta, "127.0.0.1:1", "localhost", "0.0.0.0:%d" % self.srv.porta):
            st, corpo, _ = self.srv.pedir("GET", "/api/estado", host=host)
            self.assertEqual(st, 421, host)
            st, _, _ = self.srv.pedir("GET", "/index.html", host=host)
            self.assertEqual(st, 421, host)
        st, _, _ = self.srv.pedir("GET", "/api/estado", host=f"localhost:{self.srv.porta}")
        self.assertEqual(st, 200)

    def test_11_origin_nao_permitida(self):
        corpo = {"nome": "Ataque"}
        for origem in ("http://evil.example", "null", f"http://127.0.0.1:{self.srv.porta + 1}", f"https://127.0.0.1:{self.srv.porta}"):
            st, r, _ = self.srv.pedir("POST", "/api/usuarios", corpo, cabecalhos={"Origin": origem})
            self.assertEqual(st, 403, origem)
        st, _, _ = self.srv.pedir("POST", "/api/usuarios", corpo, cabecalhos={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(st, 403)
        st, _, _ = self.srv.pedir("GET", "/api/estado", cabecalhos={"Sec-Fetch-Site": "same-site"})
        self.assertEqual(st, 403)
        n = self.srv.app.con.execute("SELECT COUNT(*) FROM usuarios WHERE nome = 'Ataque'").fetchone()[0]
        self.assertEqual(n, 0, "nenhuma requisição cross-origin pode gravar")
        st, _, h = self.srv.pedir("GET", "/api/estado", cabecalhos={"Origin": f"http://127.0.0.1:{self.srv.porta}"})
        self.assertEqual(st, 200)
        self.assertNotIn("Access-Control-Allow-Origin", h)

    def test_12_content_type_invalido(self):
        for tipo in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data; boundary=x", None):
            st, r, _ = self.srv.pedir("POST", "/api/usuarios", '{"nome": "CT"}', tipo=tipo)
            self.assertEqual(st, 415, tipo)
        st, _, _ = self.srv.pedir("PUT", "/api/config", '{"anos_recentes": 3}', tipo="text/plain", uid=1)
        self.assertEqual(st, 415)
        st, _, _ = self.srv.pedir("POST", "/api/usuarios", "não é json", tipo="application/json")
        self.assertEqual(st, 400)
        st, _, _ = self.srv.pedir("POST", "/api/usuarios", "[1, 2]", tipo="application/json")
        self.assertEqual(st, 400)
        n = self.srv.app.con.execute("SELECT COUNT(*) FROM usuarios WHERE nome = 'CT'").fetchone()[0]
        self.assertEqual(n, 0)

    def test_13_caminhos_de_imagem_fora_das_fontes(self):
        caminhos = [
            "/img/bluex/../../REQUISITOS.md",
            "/img/bluex/2018/1/../../../../../REQUISITOS.md",
            "/img/bluex/2018/%2e%2e/%2e%2e/0.jpg",
            "/img/bluex/2018/1/..%2F..%2F..%2Fsecret.jpg",
            "/img/bluex/2018/1/..%5C..%5Csecret.jpg",
            "/img/enem/2023/1-ingles/..%2F..%2Fdetails.json",
            "/img/enem/2023/questions/details.json",
            "/img/bluex/2018/1/0.txt",
            "/img/bluex/2018/1",
            "/img/bluex/2018/1/0.jpg/extra",
            "/img/externo/a/b/c.jpg",
            "/img/bluex/C:/Windows/win.ini",
            "/img/https:/evil.example/x.jpg",
            "/..%2F..%2FREQUISITOS.md",
            "/%2e%2e/REQUISITOS.md",
            "/../servidor.py",
            "/app/../servidor.py",
            "/../dados/prototipo.db",
        ]
        for c in caminhos:
            st, corpo, _ = self.srv.pedir("GET", c)
            self.assertIn(st, (404,), c)
        st, _, _ = self.srv.pedir("POST", "/index.html", {})
        self.assertEqual(st, 405)

    def test_14_conteudo_do_dataset_volta_como_json_texto(self):
        # Fonte sintética maliciosa, em pasta temporária.
        tmp = Path(tempfile.mkdtemp(prefix="prototipo_malicioso_"))
        try:
            pasta = tmp / "enem" / "2023" / "questions" / "1"
            pasta.mkdir(parents=True)
            maligno = '<script>alert("x")</script><img src=x onerror=alert(1)> ![](https://evil.example/r.png) ![](/img/bluex/../../x.jpg)'
            (pasta / "details.json").write_text(json.dumps({
                "index": 1, "year": 2023, "language": None, "discipline": "linguagens",
                "context": maligno, "files": ["https://evil.example/f.png"], "correctAlternative": "A",
                "alternativesIntroduction": "<b onmouseover=alert(2)>intro</b>",
                "alternatives": [
                    {"letter": "A", "text": "<iframe src=//evil.example>", "file": "https://evil.example/a.png", "isCorrect": True},
                    {"letter": "B", "text": "javascript:alert(3)", "file": None, "isCorrect": False},
                ],
            }), encoding="utf-8")
            srv = ServidorTeste(str(tmp / "mal.db"), fonte_enem=tmp / "enem", fonte_bluex=tmp / "nao_existe")
            uid = srv.pedir("POST", "/api/usuarios", {"nome": "Mal"})[1]["id"]
            st, q, h = srv.pedir("GET", "/api/questoes/ENEM_2023_1", uid=uid)
            self.assertEqual(st, 200)
            self.assertTrue(h["Content-Type"].startswith("application/json"))
            self.assertEqual(h["X-Content-Type-Options"], "nosniff")
            self.assertIn("<script>", q["enunciado"], "o servidor guarda o texto como dado; o escape é feito na interface")
            self.assertIsNone(q["alternativas"][0]["imagem"], "imagem externa de alternativa é descartada na importação")
            st, b, _ = srv.pedir("GET", "/api/questoes/ENEM_2023_1", uid=uid)
            self.assertEqual(st, 200)
            self.assertEqual(q["introducao"], "<b onmouseover=alert(2)>intro</b>")
            srv.fechar()
            # A renderização segura desses mesmos textos é verificada em testes/test_seguro.js.
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_15_validacoes_basicas(self):
        uid = self.criar_usuario("Validação")
        st, _, _ = self.srv.pedir("POST", "/api/tentativas", {"questao_id": "ENEM_2023_10", "resposta": "Z"}, uid=uid)
        self.assertEqual(st, 400)
        st, _, _ = self.srv.pedir("GET", "/api/questoes/NAO_EXISTE", uid=uid)
        self.assertEqual(st, 404)
        st, _, _ = self.srv.pedir("GET", "/api/metricas", uid=999999)
        self.assertEqual(st, 401)
        st, _, _ = self.srv.pedir("DELETE", "/api/flashcards/1", '{"x":1}', uid=uid)
        self.assertEqual(st, 400)

    # ------------------------------------------------------------ casos concretos do BLUEX / ENEM
    def _q(self, qid):
        if not hasattr(type(self), "_uid_casos"):
            type(self)._uid_casos = self.criar_usuario("Casos")
        st, q, _ = self.srv.pedir("GET", f"/api/questoes/{qid}", uid=type(self)._uid_casos)
        self.assertEqual(st, 200, (qid, q))
        return q

    def test_20_bluex_alternativas_com_arquivos_por_letra(self):
        for n in (3, 35, 49, 44, 56):
            q = self._q(f"FUVEST_BLUEX_2019_{n}")
            for a in q["alternativas"]:
                self.assertEqual(a["imagem"], f"/img/bluex/2019/{n}/{a['letra']}.jpg", (n, a))
                self.assertNotIn("[IMAGE", a["texto"])
                st, _, h = self.srv.pedir("GET", a["imagem"])
                self.assertEqual((st, h["Content-Type"]), (200, "image/jpeg"))
        q44 = self._q("FUVEST_BLUEX_2019_44")
        self.assertIn("/img/bluex/2019/44/0.jpg", q44["enunciado"])
        self.assertIn("/img/bluex/2019/44/1.jpg", q44["enunciado"])

    def test_21_bluex_texto_misto_e_imagem_ausente(self):
        q = self._q("FUVEST_BLUEX_2019_39")
        self.assertTrue(q["alternativas"][0]["texto"].startswith("3 combina"))
        self.assertEqual(q["alternativas"][0]["imagem"], "/img/bluex/2019/39/A.jpg")
        self.assertIn("[imagem 5 ausente na fonte]", q["enunciado"])
        self.assertTrue(any("[IMAGE 5]" in a for a in q["alertas"]))
        self.assertTrue(any("0.jpg" in a and "sem marcador" in a for a in q["alertas"]),
                        "arquivo existente sem marcador deve ser sinalizado, não usado no lugar do ausente")
        self.assertNotIn("/img/bluex/2019/39/0.jpg", q["enunciado"])
        q8 = self._q("FUVEST_BLUEX_2020_8")
        for a in q8["alternativas"]:
            self.assertNotIn("[IMAGE", a["texto"])
            self.assertIsNone(a["imagem"])
        self.assertEqual(q8["alternativas"][2]["texto"].count("![](/img/bluex/2020/8/"), 2)
        self.assertIn("[imagem 0 ausente na fonte]", q8["alternativas"][1]["texto"])
        self.assertTrue(any("10.jpg" in a for a in q8["alertas"]))

    def test_22_bluex_gabarito_nulo_sem_metrica_enganosa(self):
        q = self._q("FUVEST_BLUEX_2022_54")
        self.assertFalse(q["tem_gabarito"])
        self.assertTrue(any("Sem gabarito" in a for a in q["alertas"]))
        uid = self.criar_usuario("Sem gabarito")
        st, _, _ = self.srv.pedir("POST", "/api/tentativas", {"questao_id": q["id"], "resposta": "A", "contexto": "estudo"}, uid=uid)
        self.assertEqual(st, 400)
        st, m, _ = self.srv.pedir("GET", "/api/metricas", uid=uid)
        self.assertEqual(m["geral"]["tentativas"], 0)
        st, s, _ = self.srv.pedir("POST", "/api/simulados", {"tipo": "prova_real", "exame": "Fuvest", "ano": 2022}, uid=uid)
        self.assertIn(q["id"], s["questoes"])
        self.assertIn(q["id"], s["sem_gabarito"])
        self.assertEqual(s["total"], len(s["questoes"]) - len(s["sem_gabarito"]))
        st, _, _ = self.srv.pedir("POST", "/api/tentativas", {"questao_id": q["id"], "resposta": "A", "contexto": "simulado", "simulado_id": s["id"]}, uid=uid)
        self.assertEqual(st, 400)
        st, g, _ = self.srv.pedir("POST", "/api/ia/gerar", {"quantidade": 5}, uid=uid)
        for qid in g["criadas"]:
            st, gq, _ = self.srv.pedir("GET", f"/api/questoes/{qid}", uid=uid)
            self.assertTrue(gq["tem_gabarito"])

    def test_23_enem_latex_gif_bmp_e_alt(self):
        q = self._q("ENEM_2018_136")
        self.assertIn("![1 \\leq i \\leq 5](/img/enem/2018/136/", q["enunciado"])
        urls = [u.split(")")[0] for u in q["enunciado"].split("](")[1:]]
        latex = [u for u in urls if u.endswith(".latex")]
        self.assertEqual(len(latex), 2)
        for u in latex:
            st, corpo, h = self.srv.pedir("GET", u)
            self.assertEqual((st, h["Content-Type"]), (200, "image/gif"))
            self.assertTrue(corpo.startswith(b"GIF8"))
        bmp = next((FONTE_ENEM / "2013" / "questions" / "138").glob("*.bmp"))
        st, _, h = self.srv.pedir("GET", f"/img/enem/2013/138/{bmp.name}")
        self.assertEqual((st, h["Content-Type"]), (200, "image/bmp"))

    def test_24_mime_explicito_dos_arquivos_web(self):
        esperados = {"/": "text/html; charset=utf-8", "/index.html": "text/html; charset=utf-8",
                     "/app.js": "text/javascript; charset=utf-8", "/seguro.js": "text/javascript; charset=utf-8",
                     "/estilo.css": "text/css; charset=utf-8"}
        for caminho, tipo in esperados.items():
            st, _, h = self.srv.pedir("GET", caminho)
            self.assertEqual((st, h["Content-Type"], h["X-Content-Type-Options"]), (200, tipo, "nosniff"), caminho)

    def test_25_imagem_com_conteudo_invalido_ou_svg_recusada(self):
        tmp = Path(tempfile.mkdtemp(prefix="prototipo_img_"))
        try:
            pasta = tmp / "enem" / "2020" / "questions" / "1"
            pasta.mkdir(parents=True)
            (pasta / "falso.png").write_bytes(b"<script>alert(1)</script>")
            (pasta / "x.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>')
            (pasta / "fala.latex").write_text("\\frac{1}{2}")
            (pasta / "ok.gif").write_bytes(b"GIF89a" + b"\x00" * 20)
            base = "https://enem.dev/2020/questions/1/"
            (pasta / "details.json").write_text(json.dumps({
                "index": 1, "discipline": "matematica", "correctAlternative": "A",
                "context": f"![]({base}falso.png) ![]({base}x.svg) ![]({base}fala.latex) ![]({base}nao_existe.png) "
                           "![](https://enem.dev/broken-image.svg)",
                "alternatives": [{"letter": "A", "text": "a", "file": None}, {"letter": "B", "text": "b", "file": None}],
            }), encoding="utf-8")
            srv = ServidorTeste(str(tmp / "img.db"), fonte_enem=tmp / "enem", fonte_bluex=tmp / "nada")
            for nome in ("falso.png", "x.svg", "fala.latex", "nao_existe.png"):
                st, _, _ = srv.pedir("GET", f"/img/enem/2020/1/{nome}")
                self.assertEqual(st, 404, nome)
            st, _, h = srv.pedir("GET", "/img/enem/2020/1/ok.gif")
            self.assertEqual((st, h["Content-Type"]), (200, "image/gif"))
            uid = srv.pedir("POST", "/api/usuarios", {"nome": "img"})[1]["id"]
            q = srv.pedir("GET", "/api/questoes/ENEM_2020_1", uid=uid)[1]
            texto = " ".join(q["alertas"])
            for trecho in ("conteúdo não reconhecido", "formato não suportado", "ausente", "quebrada"):
                self.assertIn(trecho, texto)
            imp = srv.resumo["enem"]
            self.assertEqual(imp["alertas_imagem_ausente"], 2)
            self.assertEqual(imp["alertas_imagem_nao_exibivel"], 3)
            srv.fechar()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestUnidades(unittest.TestCase):
    def test_config_rejeita_valores_invalidos(self):
        from app import db
        con = db.conectar(":memory:")
        db.inicializar(con)
        u = servicos.criar_usuario(con, "X")
        with self.assertRaises(servicos.ErroValidacao):
            servicos.salvar_config(con, u["id"], {"intervalo_revisao_dias": "0"})
        with self.assertRaises(servicos.ErroValidacao):
            servicos.salvar_config(con, u["id"], {"idioma_enem": "frances"})
        self.assertEqual(u["papel"], "autorizador")
        self.assertEqual(servicos.criar_usuario(con, "Y")["papel"], "usuario")


if __name__ == "__main__":
    unittest.main(verbosity=2)
