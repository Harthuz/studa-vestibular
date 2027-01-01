"""Importa questões das fontes LOCAIS para o banco do protótipo.

Fontes lidas (somente leitura, nenhum código delas é executado):
- enem-api-main/public/<ano>/questions/<pasta>/details.json  -> ENEM 2009–2023
- bluex_dataset/questions/USP/<ano>/<n>.json                  -> Fuvest (BLUEX/USP) 2018–2024

NÃO importados: PDFs do ENEM e PDFs oficiais da Fuvest (não há extração de PDF no protótipo).

A integridade das fontes NÃO é garantida. O importador não inventa dados: quando algo não
bate (imagem ausente, marcador sem arquivo, arquivo sem marcador, formato não suportado,
gabarito nulo, questão sem alternativas), registra um ALERTA na questão (`alertas_json`) e
no resumo da importação, para que a inconsistência fique visível na interface.
"""
import json
import re
from pathlib import Path

from .db import agora
from .imagens import problema_de_imagem

MATERIAS_ENEM = {
    "linguagens": "Linguagens",
    "ciencias-humanas": "Ciências Humanas",
    "ciencias-natureza": "Ciências da Natureza",
    "matematica": "Matemática",
}

MATERIAS_BLUEX = {
    "portuguese": "Português",
    "history": "História",
    "geography": "Geografia",
    "mathematics": "Matemática",
    "chemistry": "Química",
    "physics": "Física",
    "biology": "Biologia",
    "english": "Inglês",
    "philosophy": "Filosofia",
}

URL_ENEM = re.compile(r"https://enem\.dev/(\d{4})/questions/([^/\s)\"]+)/([^/\s)\"]+)")
IMG_MD = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")
MARCADOR_BLUEX = re.compile(r"\[IMAGE (\d+)\]")
PREFIXO_ALT = re.compile(r"^\s*([a-eA-E])\)\s?")
LETRAS = "ABCDE"

SQL_UPSERT = """INSERT INTO questoes
    (id, exame, ano, numero, idioma, materia, materias_extras, introducao, enunciado,
     alternativas_json, correta, origem, base_questao_id, justificativa_json, fonte,
     criado_por, criado_em, alertas_json)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'original', NULL, NULL, ?, NULL, ?, ?)
    ON CONFLICT(id) DO UPDATE SET
        exame = excluded.exame, ano = excluded.ano, numero = excluded.numero,
        idioma = excluded.idioma, materia = excluded.materia,
        materias_extras = excluded.materias_extras, introducao = excluded.introducao,
        enunciado = excluded.enunciado, alternativas_json = excluded.alternativas_json,
        correta = excluded.correta, fonte = excluded.fonte, alertas_json = excluded.alertas_json"""


def _novo_stats():
    return {"importadas": 0, "ignoradas": 0, "com_alertas": 0, "anos": [], "problemas": []}


def _gravar(con, stats, valores, alertas):
    con.execute(SQL_UPSERT, (*valores, agora(), json.dumps(alertas, ensure_ascii=False) if alertas else None))
    stats["importadas"] += 1
    if alertas:
        stats["com_alertas"] += 1
        stats["problemas"].append({"id": valores[0], "alertas": alertas})


def _ignorar(stats, ident, motivo):
    stats["ignoradas"] += 1
    stats["problemas"].append({"id": ident, "ignorada": True, "alertas": [motivo]})


def _gabarito(valor, letras, alertas):
    letra = valor.strip().upper() if isinstance(valor, str) else None
    if letra not in letras:
        alertas.append(f"Sem gabarito válido na fonte (valor: {valor!r}); acertos não são registrados.")
        return None
    return letra


# ---------------------------------------------------------------------- ENEM
def _url_local_enem(texto):
    if not texto:
        return texto
    return URL_ENEM.sub(lambda m: f"/img/enem/{m.group(1)}/{m.group(2)}/{m.group(3)}", texto)


def _verificar_imagem_enem(raiz, url):
    """Devolve None se a imagem local está disponível; senão, a descrição do problema."""
    if url.endswith("/broken-image.svg"):
        return "imagem marcada como quebrada na própria fonte (broken-image.svg)"
    if not url.startswith("/img/enem/"):
        return f"imagem externa não carregada ({url[:80]})"
    partes = url.split("/")
    if len(partes) != 6:
        return f"caminho de imagem fora do padrão ({url[:80]})"
    _, _, _, ano, pasta, arquivo = partes
    return problema_de_imagem(Path(raiz) / ano / "questions" / pasta / arquivo)


def importar_enem(con, raiz_public):
    raiz = Path(raiz_public)
    stats = _novo_stats()
    if not raiz.is_dir():
        return stats
    for pasta_ano in sorted(p for p in raiz.iterdir() if p.is_dir() and p.name.isdigit()):
        ano = int(pasta_ano.name)
        pasta_q = pasta_ano / "questions"
        if not pasta_q.is_dir():
            continue
        stats["anos"].append(ano)
        for arq in sorted(pasta_q.glob("*/details.json")):
            ident = f"ENEM_{ano}_{arq.parent.name}"
            try:
                d = json.loads(arq.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                _ignorar(stats, ident, f"JSON ilegível: {e.__class__.__name__}")
                continue
            if not isinstance(d, dict):
                _ignorar(stats, ident, "JSON não é um objeto")
                continue
            alertas = []
            contexto = _url_local_enem(str(d.get("context") or ""))
            for f in d.get("files") or []:
                local = _url_local_enem(str(f))
                if local not in contexto:
                    contexto += f"\n\n![]({local})"
            introducao = _url_local_enem(str(d.get("alternativesIntroduction") or ""))
            for url in IMG_MD.findall(contexto) + IMG_MD.findall(introducao):
                problema = _verificar_imagem_enem(raiz, url)
                if problema:
                    alertas.append(f"Enunciado: {problema}.")
            alternativas = []
            for a in d.get("alternatives") or []:
                if not isinstance(a, dict) or a.get("letter") not in LETRAS:
                    continue
                texto = _url_local_enem(str(a.get("text") or ""))
                imagem = _url_local_enem(a.get("file")) if a.get("file") else None
                if imagem:
                    problema = _verificar_imagem_enem(raiz, imagem)
                    if problema:
                        alertas.append(f"Alternativa {a['letter']}: {problema}.")
                        imagem = None
                for url in IMG_MD.findall(texto):
                    problema = _verificar_imagem_enem(raiz, url)
                    if problema:
                        alertas.append(f"Alternativa {a['letter']}: {problema}.")
                alternativas.append({"letra": a["letter"], "texto": texto, "imagem": imagem})
            if not alternativas:
                _ignorar(stats, ident, "questão sem alternativas na fonte")
                continue
            correta = _gabarito(d.get("correctAlternative"), [x["letra"] for x in alternativas], alertas)
            _gravar(con, stats, (
                ident, "ENEM", ano, d.get("index"), d.get("language"),
                MATERIAS_ENEM.get(d.get("discipline"), d.get("discipline") or "Sem matéria"), None,
                introducao, contexto, json.dumps(alternativas, ensure_ascii=False), correta, "enem-api (local)",
            ), alertas)
    return stats


# ---------------------------------------------------------------------- BLUEX
def importar_bluex(con, raiz_bluex):
    raiz = Path(raiz_bluex)
    stats = _novo_stats()
    base = raiz / "questions" / "USP"
    if not base.is_dir():
        return stats
    for pasta_ano in sorted(p for p in base.iterdir() if p.is_dir() and p.name.isdigit()):
        ano = int(pasta_ano.name)
        stats["anos"].append(ano)
        for arq in sorted(pasta_ano.glob("*.json")):
            ident = f"FUVEST_BLUEX_{ano}_{arq.stem}"
            try:
                d = json.loads(arq.read_text(encoding="utf-8"))
                numero = int(d.get("number"))
            except (OSError, ValueError, TypeError, AttributeError) as e:
                _ignorar(stats, ident, f"JSON ilegível ou sem número: {e.__class__.__name__}")
                continue
            ident = f"FUVEST_BLUEX_{ano}_{numero}"
            pasta_img = raiz / "imgs" / "USP" / str(ano) / str(numero)
            arquivos = {}
            if pasta_img.is_dir():
                for f in pasta_img.iterdir():
                    if f.is_file():
                        arquivos.setdefault(f.stem, f.name)
            usados, alertas = set(), []

            def url_de(nome_base, onde):
                nome = arquivos.get(nome_base)
                if not nome:
                    return None
                usados.add(nome_base)
                problema = problema_de_imagem(pasta_img / nome)
                if problema:
                    alertas.append(f"{onde}: {problema}.")
                    return None
                return f"/img/bluex/{ano}/{numero}/{nome}"

            def trocar_marcadores(texto, onde):
                def troca(m):
                    url = url_de(m.group(1), onde)
                    if url:
                        return f"\n\n![]({url})\n\n"
                    alertas.append(f"{onde}: o texto cita [IMAGE {m.group(1)}], mas não há arquivo correspondente na pasta local.")
                    return f"[imagem {m.group(1)} ausente na fonte]"
                return MARCADOR_BLUEX.sub(troca, texto)

            enunciado = trocar_marcadores(str(d.get("question") or ""), "Enunciado")
            alternativas = []
            for i, alt in enumerate(d.get("alternatives") or []):
                alt = str(alt)
                m = PREFIXO_ALT.match(alt)
                letra = m.group(1).upper() if m else (LETRAS[i] if i < 5 else None)
                if not letra:
                    continue
                texto = alt[m.end():] if m else alt
                marcadores = MARCADOR_BLUEX.findall(texto)
                imagem = None
                if len(marcadores) == 1 and letra in arquivos:
                    # Arquivos por letra (A.jpg–E.jpg) são a imagem da alternativa, mesmo que o
                    # marcador use outro índice (ex.: USP 2019/3, 35, 39, 44, 49, 56).
                    imagem = url_de(letra, f"Alternativa {letra}")
                    texto = MARCADOR_BLUEX.sub("", texto).strip()
                    if not imagem:
                        texto = (texto + " [imagem da alternativa indisponível]").strip()
                elif marcadores:
                    # Texto misto ou vários marcadores (ex.: USP 2020/8): cada marcador vira imagem inline.
                    texto = trocar_marcadores(texto, f"Alternativa {letra}")
                alternativas.append({"letra": letra, "texto": texto, "imagem": imagem})
            if not alternativas:
                _ignorar(stats, ident, "questão sem alternativas na fonte")
                continue
            sobras = sorted(n for k, n in arquivos.items() if k not in usados)
            if sobras:
                alertas.append("Arquivo(s) de imagem na pasta sem marcador correspondente: " + ", ".join(sobras)
                               + ". As imagens exibidas podem não corresponder às pretendidas.")
            correta = _gabarito(d.get("answer"), [a["letra"] for a in alternativas], alertas)
            materias = [MATERIAS_BLUEX.get(s, s) for s in d.get("subject") or []]
            _gravar(con, stats, (
                ident, "Fuvest", ano, numero, None, materias[0] if materias else "Sem matéria",
                json.dumps(materias[1:], ensure_ascii=False) if len(materias) > 1 else None,
                "", enunciado, json.dumps(alternativas, ensure_ascii=False), correta, "BLUEX USP (local)",
            ), alertas)
    return stats


def importar_tudo(con, raiz_enem, raiz_bluex):
    enem = importar_enem(con, raiz_enem)
    bluex = importar_bluex(con, raiz_bluex)
    con.commit()
    def contar(stats, *termos):
        return sum(1 for p in stats["problemas"] for a in p["alertas"] if any(t in a for t in termos))

    for st in (enem, bluex):
        st["alertas_imagem_ausente"] = contar(st, "ausente", "quebrada", "não há arquivo correspondente")
        st["alertas_imagem_nao_exibivel"] = contar(st, "não suportado", "não reconhecido", "externa", "fora do padrão")
        st["sem_gabarito"] = contar(st, "Sem gabarito")
    resumo = {"enem": enem, "bluex": bluex, "em": agora()}
    con.execute(
        "INSERT OR REPLACE INTO meta (chave, valor) VALUES ('ultima_importacao', ?)",
        (json.dumps(resumo, ensure_ascii=False),),
    )
    con.commit()
    return resumo
