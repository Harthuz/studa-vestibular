"""Servidor LOCAL do protótipo (somente 127.0.0.1, sem acesso à rede externa).

Uso:
    python -I servidor.py                 # inicia em http://127.0.0.1:8765
    python -I servidor.py --porta 9000
    python -I servidor.py --reimportar    # reimporta as questões das fontes locais

Tecnologia PROVISÓRIA: biblioteca padrão do Python (http.server + sqlite3).
Não há autenticação: o "usuário atual" é escolhido na tela e enviado no cabeçalho
X-Usuario-Id. Isso só simula a separação de métricas por usuário (RF11).
"""
import argparse
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))  # necessário porque o modo -I não inclui a pasta do script

from app import db, imagens, importador, servicos  # noqa: E402
from app.servicos import ErroValidacao  # noqa: E402

RAIZ_PROJETO = AQUI.parent
PASTA_WEB = AQUI / "web"
FONTES = {
    "enem": RAIZ_PROJETO / "enem-api-main" / "public",
    "bluex": RAIZ_PROJETO / "bluex_dataset",
}


SEGMENTO_SEGURO = re.compile(r"^[A-Za-z0-9_.-]{1,120}$")
# MIME explícito: não depende do registro do Windows (mimetypes pode devolver text/plain
# para .js, o que o navegador bloquearia com nosniff).
TIPOS_WEB = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".png": "image/png",
    ".ico": "image/x-icon",
}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; "
       "font-src 'none'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


def _dentro(base, caminho):
    try:
        caminho.resolve().relative_to(base.resolve())
        return True
    except (ValueError, OSError):
        return False


def _segmentos_seguros(partes):
    return all(SEGMENTO_SEGURO.match(p) and p not in (".", "..") for p in partes)


class Aplicacao:
    def __init__(self, caminho_db, fonte_enem=None, fonte_bluex=None, porta=8765):
        self.definir_porta(porta)
        self.con = db.conectar(caminho_db)
        self.trava = threading.Lock()
        self.fonte_enem = Path(fonte_enem or FONTES["enem"])
        self.fonte_bluex = Path(fonte_bluex or FONTES["bluex"])
        db.inicializar(self.con)

    def definir_porta(self, porta):
        """Só aceita Host/Origin do próprio loopback nesta porta (proteção contra DNS rebinding e CSRF)."""
        self.porta = porta
        self.hosts_permitidos = {f"127.0.0.1:{porta}", f"localhost:{porta}"}
        self.origens_permitidas = {f"http://{h}" for h in self.hosts_permitidos}

    def importar_se_vazio(self, forcar=False):
        n = self.con.execute("SELECT COUNT(*) FROM questoes WHERE origem = 'original'").fetchone()[0]
        if n and not forcar:
            return None
        with self.trava:
            return importador.importar_tudo(self.con, self.fonte_enem, self.fonte_bluex)

    def estado(self):
        meta = self.con.execute("SELECT valor FROM meta WHERE chave = 'ultima_importacao'").fetchone()
        fontes = [dict(r) for r in self.con.execute(
            """SELECT exame, fonte, MIN(ano) AS ano_min, MAX(ano) AS ano_max, COUNT(*) AS questoes
               FROM questoes WHERE origem = 'original' GROUP BY exame, fonte""")]
        return {
            "usuarios": servicos.listar_usuarios(self.con),
            "fontes_importadas": fontes,
            "ultima_importacao": json.loads(meta["valor"]) if meta else None,
            "nao_integrado": [
                "IA via API (questões 'geradas' são SIMULADAS: alternativas embaralhadas de questões originais)",
                "Servidor remoto, handshake e autenticação de aparelho (seleção de usuário é local, sem senha)",
                "Envio de métricas (fica numa fila local que nunca é transmitida)",
                "PDFs do ENEM (2017–2026) e PDFs oficiais da Fuvest (sem extração de PDF)",
                "Concursos públicos (nenhuma fonte definida)",
                "Correção de redação (apenas contagens locais e autoavaliação)",
            ],
        }

    # ------------------------------------------------------------ roteamento da API
    def tratar(self, metodo, caminho, consulta, corpo, uid):
        c = self.con
        partes = [p for p in caminho.split("/") if p][1:]  # remove 'api'
        q = {k: v[0] for k, v in consulta.items()}

        if partes == ["estado"] and metodo == "GET":
            return self.estado()
        if partes == ["usuarios"] and metodo == "POST":
            return servicos.criar_usuario(c, corpo.get("nome"))

        if uid is None or not servicos.usuario_existe(c, uid):
            raise PermissionError("Selecione um usuário válido (cabeçalho X-Usuario-Id).")

        rota = (metodo, partes[0] if partes else "", len(partes))
        if rota == ("GET", "catalogo", 1):
            return servicos.catalogo(c, uid)
        if rota == ("GET", "questoes", 1):
            return servicos.listar_questoes(c, uid, q.get("exame"), q.get("ano"), q.get("materia"),
                                            q.get("status", "todas"), q.get("origem"), q.get("limite", 30))
        if rota == ("GET", "questoes", 2):
            r = servicos.obter_questao(c, uid, partes[1])
            if not r:
                raise LookupError("Questão não encontrada.")
            return r
        if rota == ("PUT", "questoes", 3) and partes[2] == "topico":
            return servicos.definir_topico(c, uid, partes[1], corpo.get("topico"))
        if rota == ("POST", "tentativas", 1):
            return servicos.responder(c, uid, corpo)
        if rota == ("GET", "revisao", 1):
            return servicos.revisao_questoes(c, uid, q.get("modo", "mix"), q.get("limite", 10))
        if rota == ("POST", "ia", 2) and partes[1] == "gerar":
            return servicos.gerar_questoes_ia(c, uid, corpo.get("quantidade", 3))
        if rota == ("GET", "flashcards", 1):
            return servicos.listar_flashcards(c, uid, q.get("pendentes") == "1")
        if rota == ("POST", "flashcards", 1):
            return servicos.criar_flashcard(c, uid, corpo)
        if rota == ("POST", "flashcards", 3) and partes[2] == "revisar":
            return servicos.revisar_flashcard(c, uid, int(partes[1]), bool(corpo.get("acertou")),
                                              corpo.get("plano_item_id"))
        if rota == ("DELETE", "flashcards", 2):
            return servicos.excluir_flashcard(c, uid, int(partes[1]))
        if rota == ("GET", "redacoes", 1):
            return servicos.listar_redacoes(c, uid)
        if rota == ("GET", "redacoes", 2):
            r = servicos.obter_redacao(c, uid, int(partes[1]))
            if not r:
                raise LookupError("Redação não encontrada.")
            return r
        if rota == ("POST", "redacoes", 1):
            return servicos.salvar_redacao(c, uid, corpo)
        if rota == ("PUT", "redacoes", 2):
            return servicos.salvar_redacao(c, uid, corpo, int(partes[1]))
        if rota == ("GET", "simulados", 1):
            return servicos.listar_simulados(c, uid)
        if rota == ("POST", "simulados", 1):
            return servicos.criar_simulado(c, uid, corpo)
        if rota == ("GET", "simulados", 2):
            r = servicos.obter_simulado(c, uid, int(partes[1]))
            if not r:
                raise LookupError("Simulado não encontrado.")
            return r
        if rota == ("POST", "simulados", 3) and partes[2] == "finalizar":
            return servicos.finalizar_simulado(c, uid, int(partes[1]))
        if rota == ("GET", "metricas", 1):
            return servicos.metricas(c, uid)
        if rota == ("GET", "calendario", 1):
            return servicos.calendario(c, uid, q.get("mes"))
        if rota == ("GET", "calendario", 2) and partes[1] == "dia":
            return servicos.detalhe_dia(c, uid, q.get("data"))
        if rota == ("GET", "avisos", 1):
            return servicos.avisos(c, uid)
        if rota == ("GET", "foco", 1):
            return servicos.obter_foco(c, uid)
        if rota == ("PUT", "foco", 1):
            return servicos.salvar_foco(c, uid, corpo)
        if rota == ("GET", "config", 1):
            return servicos.obter_config(c, uid)
        if rota == ("PUT", "config", 1):
            return servicos.salvar_config(c, uid, corpo)
        if rota == ("GET", "semanal", 1):
            return servicos.resumo_semanal(c, uid)
        if rota == ("POST", "semanal", 2) and partes[1] == "plano":
            return servicos.gerar_plano_semanal(c, uid)
        if rota == ("GET", "plano", 1):
            return servicos.plano_do_dia(c, uid, q.get("data") or servicos.hoje().isoformat())
        if rota == ("GET", "fila", 1):
            return servicos.fila_envio(c, uid)
        raise LookupError("Rota não encontrada.")


def criar_manipulador(app):
    class Manipulador(BaseHTTPRequestHandler):
        server_version = "PrototipoLocal/0.1"
        sys_version = ""

        def log_message(self, fmt, *args):
            sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))

        def end_headers(self):
            # Cabeçalhos de segurança em TODAS as respostas (inclusive erros).
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Cross-Origin-Opener-Policy", "same-origin")
            super().end_headers()

        def _negar(self, status, motivo):
            self._json(status, {"erro": motivo})

        def _json(self, status, dados):
            corpo = json.dumps(dados, ensure_ascii=False, default=str).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corpo)

        def _arquivo(self, caminho, tipo):
            if not caminho.is_file():
                self._negar(404, "Arquivo não encontrado.")
                return
            dados = caminho.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def _estatico(self, caminho):
            partes = [unquote(p) for p in caminho.split("/") if p]
            if not _segmentos_seguros(partes):
                self._negar(404, "Caminho inválido.")
                return
            if partes[:1] == ["img"]:
                # Imagens: somente das duas fontes locais, com estrutura fixa e extensão de imagem.
                if len(partes) == 5 and partes[1] == "enem":
                    base = app.fonte_enem
                    alvo = base / partes[2] / "questions" / partes[3] / partes[4]
                elif len(partes) == 5 and partes[1] == "bluex":
                    base = app.fonte_bluex / "imgs" / "USP"
                    alvo = base / partes[2] / partes[3] / partes[4]
                else:
                    self._negar(404, "Imagem fora das fontes locais.")
                    return
                if alvo.suffix.lower() not in imagens.EXTENSOES_ROTA or not _dentro(base, alvo):
                    self._negar(404, "Caminho não permitido.")
                    return
                # Tipo pela assinatura do conteúdo; recusa o que não for PNG/JPEG/GIF/WebP/BMP.
                tipo = imagens.tipo_do_arquivo(alvo)
                if tipo is None:
                    self._negar(404, "Imagem ausente ou em formato não suportado.")
                    return
                self._arquivo(alvo, tipo)
                return
            alvo = PASTA_WEB.joinpath(*partes) if partes else PASTA_WEB / "index.html"
            tipo = TIPOS_WEB.get(alvo.suffix.lower())
            if tipo is None or not _dentro(PASTA_WEB, alvo):
                self._negar(404, "Caminho não permitido.")
                return
            self._arquivo(alvo, tipo)

        def _origem_valida(self, metodo, eh_api):
            """Valida Host (DNS rebinding) e, na API, Origin/Sec-Fetch-Site/Content-Type (cross-origin)."""
            host = (self.headers.get("Host") or "").strip().lower()
            if host not in app.hosts_permitidos:
                return 421, "Host não permitido."
            if not eh_api:
                return None
            origem = self.headers.get("Origin")
            if origem is not None and origem not in app.origens_permitidas:
                return 403, "Origem não permitida."
            site = self.headers.get("Sec-Fetch-Site")
            if site is not None and site not in ("same-origin", "none"):
                return 403, "Requisição entre sites não permitida."
            if metodo in ("POST", "PUT"):
                tipo = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                if tipo != "application/json":
                    return 415, "Content-Type deve ser application/json."
            if metodo == "DELETE" and (self.headers.get("Content-Length") or "0") != "0":
                return 400, "DELETE não aceita corpo."
            return None

        def _processar(self, metodo):
            url = urlparse(self.path)
            eh_api = url.path.startswith("/api/")
            problema = self._origem_valida(metodo, eh_api)
            if problema:
                self._negar(*problema)
                return
            if not eh_api:
                if metodo != "GET":
                    self._negar(405, "Método não permitido.")
                    return
                self._estatico(url.path)
                return
            corpo = {}
            try:
                tamanho = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                self._negar(400, "Content-Length inválido.")
                return
            if tamanho < 0 or tamanho > 1_000_000:
                self._negar(413, "Corpo muito grande.")
                return
            if tamanho:
                try:
                    corpo = json.loads(self.rfile.read(tamanho).decode("utf-8"))
                    if not isinstance(corpo, dict):
                        raise ValueError
                except (ValueError, UnicodeDecodeError):
                    self._json(400, {"erro": "JSON inválido."})
                    return
            uid = self.headers.get("X-Usuario-Id")
            uid = int(uid) if uid and uid.isdigit() else None
            try:
                with app.trava:
                    resultado = app.tratar(metodo, url.path, parse_qs(url.query), corpo, uid)
                self._json(200, resultado)
            except ErroValidacao as e:
                self._json(400, {"erro": str(e)})
            except PermissionError as e:
                self._json(401, {"erro": str(e)})
            except LookupError as e:
                self._json(404, {"erro": str(e)})
            except (ValueError, TypeError) as e:
                self._json(400, {"erro": f"Parâmetro inválido: {e}"})
            except Exception as e:  # noqa: BLE001 — protótipo: devolve o erro em vez de derrubar o servidor
                app.con.rollback()
                self._json(500, {"erro": f"Erro interno: {e.__class__.__name__}"})

        def do_GET(self):
            self._processar("GET")

        def do_POST(self):
            self._processar("POST")

        def do_PUT(self):
            self._processar("PUT")

        def do_DELETE(self):
            self._processar("DELETE")

    return Manipulador


def main():
    p = argparse.ArgumentParser(description="Servidor local do protótipo de estudos.")
    p.add_argument("--porta", type=int, default=8765)
    p.add_argument("--banco", default=str(AQUI / "dados" / "prototipo.db"))
    p.add_argument("--reimportar", action="store_true", help="reimporta as questões das fontes locais")
    args = p.parse_args()

    Path(args.banco).parent.mkdir(parents=True, exist_ok=True)
    app = Aplicacao(args.banco, porta=args.porta)
    resumo = app.importar_se_vazio(forcar=args.reimportar)
    if resumo:
        print("Importação:", json.dumps(resumo, ensure_ascii=False))
    # Somente loopback: o protótipo não fica acessível por outros aparelhos da rede.
    servidor = ThreadingHTTPServer(("127.0.0.1", args.porta), criar_manipulador(app))
    print(f"Protótipo em http://127.0.0.1:{args.porta}  (Ctrl+C para encerrar)")
    print(f"Banco local: {args.banco}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
