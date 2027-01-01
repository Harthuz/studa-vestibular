"""Regras do protótipo. Valores marcados como PROVISÓRIO não foram definidos em REQUISITOS.md."""
import json
import random
from datetime import date, datetime, timedelta

from . import ia_simulada
from .db import agora


class ErroValidacao(Exception):
    pass


# PROVISÓRIO: todos estes padrões podem ser alterados na tela "Ajustes".
CONFIG_PADRAO = {
    "idioma_enem": "ingles",           # variante de idioma das questões 1–5 do ENEM
    "intervalo_revisao_dias": "3",      # RF08: "de tempos em tempos" (em aberto, 4.9)
    "intervalo_simulado_dias": "14",    # RF08 (em aberto, 4.9)
    "questoes_por_dia_plano": "10",     # RF15: "material para uma semana" (em aberto, 4.14)
    "geradas_por_dia_plano": "2",
    "anos_recentes": "5",               # "anos recentes" (em aberto, 4.2)
}

INTERVALOS_LEITNER = {1: 1, 2: 2, 3: 4, 4: 8, 5: 16}  # PROVISÓRIO (4.7)


def hoje():
    return date.today()


# ---------------------------------------------------------------- usuários
def listar_usuarios(con):
    return [dict(r) for r in con.execute("SELECT id, nome, papel, criado_em FROM usuarios ORDER BY id")]


def criar_usuario(con, nome):
    nome = (nome or "").strip()
    if not nome or len(nome) > 60:
        raise ErroValidacao("Informe um nome com até 60 caracteres.")
    existe = con.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
    papel = "autorizador" if existe == 0 else "usuario"
    cur = con.execute("INSERT INTO usuarios (nome, papel, criado_em) VALUES (?, ?, ?)", (nome, papel, agora()))
    con.commit()
    return {"id": cur.lastrowid, "nome": nome, "papel": papel}


def usuario_existe(con, uid):
    return con.execute("SELECT 1 FROM usuarios WHERE id = ?", (uid,)).fetchone() is not None


# ---------------------------------------------------------------- configurações e foco
def obter_config(con, uid):
    cfg = dict(CONFIG_PADRAO)
    for r in con.execute("SELECT chave, valor FROM configuracoes WHERE usuario_id = ?", (uid,)):
        cfg[r["chave"]] = r["valor"]
    return cfg


def salvar_config(con, uid, dados):
    for chave, valor in (dados or {}).items():
        if chave not in CONFIG_PADRAO:
            continue
        valor = str(valor).strip()
        if chave == "idioma_enem":
            if valor not in ("ingles", "espanhol"):
                raise ErroValidacao("Idioma deve ser 'ingles' ou 'espanhol'.")
        elif not valor.isdigit() or not (1 <= int(valor) <= 60):
            raise ErroValidacao(f"'{chave}' deve ser um número entre 1 e 60.")
        con.execute(
            "INSERT OR REPLACE INTO configuracoes (usuario_id, chave, valor) VALUES (?, ?, ?)", (uid, chave, valor)
        )
    con.commit()
    return obter_config(con, uid)


def obter_foco(con, uid):
    r = con.execute("SELECT exame, materias_json, atualizado_em FROM foco WHERE usuario_id = ?", (uid,)).fetchone()
    if not r:
        return {"exame": None, "materias": [], "atualizado_em": None}
    return {"exame": r["exame"], "materias": json.loads(r["materias_json"]), "atualizado_em": r["atualizado_em"]}


def salvar_foco(con, uid, dados):
    exame = (dados or {}).get("exame") or None
    if exame not in (None, "ENEM", "Fuvest"):
        raise ErroValidacao("Exame de foco inválido.")
    materias = [str(m) for m in (dados or {}).get("materias") or []][:20]
    con.execute(
        "INSERT OR REPLACE INTO foco (usuario_id, exame, materias_json, atualizado_em) VALUES (?, ?, ?, ?)",
        (uid, exame, json.dumps(materias, ensure_ascii=False), agora()),
    )
    con.commit()
    return obter_foco(con, uid)


# ---------------------------------------------------------------- questões
def _visivel(uid, cfg):
    return (
        "(q.origem = 'original' OR q.criado_por = ?) AND (q.idioma IS NULL OR q.idioma = ?)",
        [uid, cfg["idioma_enem"]],
    )


def catalogo(con, uid):
    cfg = obter_config(con, uid)
    cond, args = _visivel(uid, cfg)
    linhas = con.execute(
        f"""SELECT q.exame, q.ano, q.materia, q.origem, COUNT(*) AS n FROM questoes q
            WHERE {cond} GROUP BY q.exame, q.ano, q.materia, q.origem""",
        args,
    ).fetchall()
    return [dict(r) for r in linhas]


def _ultima_tentativa_sql():
    return """(SELECT t.correta FROM tentativas t
               WHERE t.usuario_id = ? AND t.questao_id = q.id ORDER BY t.id DESC LIMIT 1)"""


def listar_questoes(con, uid, exame=None, ano=None, materia=None, status="todas", origem=None, limite=30):
    cfg = obter_config(con, uid)
    cond, args = _visivel(uid, cfg)
    sql = f"SELECT q.id, q.exame, q.ano, q.numero, q.materia, q.origem, {_ultima_tentativa_sql()} AS ultima FROM questoes q WHERE {cond}"
    args = [uid] + args
    if exame:
        sql += " AND q.exame = ?"
        args.append(exame)
    if ano:
        sql += " AND q.ano = ?"
        args.append(int(ano))
    if materia:
        sql += " AND q.materia = ?"
        args.append(materia)
    if origem in ("original", "gerada_simulada"):
        sql += " AND q.origem = ?"
        args.append(origem)
    sql += " ORDER BY q.exame, q.ano DESC, q.numero"
    linhas = [dict(r) for r in con.execute(sql, args)]
    if status == "nao_respondidas":
        linhas = [l for l in linhas if l["ultima"] is None]
    elif status == "erradas":
        linhas = [l for l in linhas if l["ultima"] == 0]
    total = len(linhas)
    limite = max(1, min(int(limite or 30), 500))
    return {"total": total, "itens": linhas[:limite]}


def obter_questao(con, uid, qid, revelar=False):
    cfg = obter_config(con, uid)
    cond, args = _visivel(uid, cfg)
    r = con.execute(f"SELECT q.* FROM questoes q WHERE q.id = ? AND {cond}", [qid] + args).fetchone()
    if not r:
        return None
    topico = con.execute(
        "SELECT topico FROM topicos_questao WHERE usuario_id = ? AND questao_id = ?", (uid, qid)
    ).fetchone()
    hist = con.execute(
        "SELECT resposta, correta, criado_em FROM tentativas WHERE usuario_id = ? AND questao_id = ? ORDER BY id DESC LIMIT 5",
        (uid, qid),
    ).fetchall()
    d = {
        "id": r["id"], "exame": r["exame"], "ano": r["ano"], "numero": r["numero"], "idioma": r["idioma"],
        "materia": r["materia"], "materias_extras": json.loads(r["materias_extras"]) if r["materias_extras"] else [],
        "introducao": r["introducao"], "enunciado": r["enunciado"],
        "alternativas": json.loads(r["alternativas_json"]), "origem": r["origem"],
        "base_questao_id": r["base_questao_id"],
        "justificativa": json.loads(r["justificativa_json"]) if r["justificativa_json"] else None,
        "fonte": r["fonte"], "tem_gabarito": r["correta"] is not None,
        "alertas": json.loads(r["alertas_json"]) if r["alertas_json"] else [],
        "topico": topico["topico"] if topico else None,
        "historico": [dict(h) for h in hist],
    }
    if revelar:
        d["correta"] = r["correta"]
    return d


def definir_topico(con, uid, qid, topico):
    topico = (topico or "").strip()[:80]
    if not con.execute("SELECT 1 FROM questoes WHERE id = ?", (qid,)).fetchone():
        raise ErroValidacao("Questão não encontrada.")
    if topico:
        con.execute(
            "INSERT OR REPLACE INTO topicos_questao (usuario_id, questao_id, topico) VALUES (?, ?, ?)", (uid, qid, topico)
        )
    else:
        con.execute("DELETE FROM topicos_questao WHERE usuario_id = ? AND questao_id = ?", (uid, qid))
    con.commit()
    return {"topico": topico or None}


def _enfileirar(con, uid, tipo, payload):
    con.execute(
        "INSERT INTO fila_envio (usuario_id, tipo, payload_json, criado_em) VALUES (?, ?, ?, ?)",
        (uid, tipo, json.dumps(payload, ensure_ascii=False), agora()),
    )


def responder(con, uid, dados):
    qid = dados.get("questao_id")
    resposta = (dados.get("resposta") or "").upper()[:1]
    contexto = dados.get("contexto") or "estudo"
    if contexto not in ("estudo", "revisao", "simulado", "plano"):
        raise ErroValidacao("Contexto inválido.")
    q = obter_questao(con, uid, qid, revelar=True)
    if not q:
        raise ErroValidacao("Questão não encontrada.")
    if resposta not in [a["letra"] for a in q["alternativas"]]:
        raise ErroValidacao("Resposta inválida.")
    if not q["tem_gabarito"]:
        raise ErroValidacao("Esta questão não tem gabarito na fonte local; não é possível registrar acerto.")
    simulado_id = dados.get("simulado_id")
    if simulado_id is not None:
        s = con.execute(
            "SELECT finalizado_em FROM simulados WHERE id = ? AND usuario_id = ?", (simulado_id, uid)
        ).fetchone()
        if not s:
            raise ErroValidacao("Simulado não encontrado.")
        if s["finalizado_em"]:
            raise ErroValidacao("Simulado já finalizado.")
    tempo = dados.get("tempo_s")
    tempo = max(0, min(int(tempo), 86400)) if isinstance(tempo, (int, float)) else None
    correta = 1 if resposta == q["correta"] else 0
    momento = agora()
    if simulado_id is not None:
        # No simulado vale a última resposta dada a cada questão.
        con.execute(
            "DELETE FROM tentativas WHERE usuario_id = ? AND questao_id = ? AND simulado_id = ?",
            (uid, qid, simulado_id),
        )
    cur = con.execute(
        """INSERT INTO tentativas (usuario_id, questao_id, resposta, correta, tempo_s, contexto, simulado_id, criado_em)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (uid, qid, resposta, correta, tempo, contexto, simulado_id, momento),
    )
    if simulado_id is None:
        _enfileirar(con, uid, "acerto", {"questao_id": qid, "correta": bool(correta), "contexto": contexto, "em": momento})
        if contexto == "revisao":
            _enfileirar(con, uid, "revisao_feita", {"modo": "questao", "questao_id": qid, "em": momento})
    item = dados.get("plano_item_id")
    if item:
        con.execute(
            "UPDATE plano_itens SET feito = 1 WHERE id = ? AND usuario_id = ? AND tipo = 'questao' AND ref = ?",
            (item, uid, qid),
        )
    con.commit()
    resultado = {"tentativa_id": cur.lastrowid, "correta": bool(correta)}
    if simulado_id is None:
        resultado["gabarito"] = q["correta"]
    return resultado


def revisao_questoes(con, uid, modo="mix", limite=10):
    cfg = obter_config(con, uid)
    cond, args = _visivel(uid, cfg)
    base = f"""SELECT q.id, q.exame, q.ano, q.materia, q.origem,
                      (SELECT t.correta FROM tentativas t WHERE t.usuario_id = ? AND t.questao_id = q.id
                       ORDER BY t.id DESC LIMIT 1) AS ultima,
                      (SELECT MAX(t.criado_em) FROM tentativas t WHERE t.usuario_id = ? AND t.questao_id = q.id) AS quando
               FROM questoes q WHERE {cond}"""
    linhas = [dict(r) for r in con.execute(base, [uid, uid] + args)]
    respondidas = sorted([l for l in linhas if l["quando"]], key=lambda l: l["quando"])
    erradas = [l for l in respondidas if l["ultima"] == 0]
    geradas = [l for l in linhas if l["origem"] == "gerada_simulada"]
    limite = max(1, min(int(limite or 10), 100))
    if modo == "erradas":
        sel = erradas
    elif modo == "respondidas":
        sel = respondidas
    elif modo == "geradas":
        sel = sorted(geradas, key=lambda l: (l["quando"] is not None, l["quando"] or ""))
    elif modo == "mix":
        # PROVISÓRIO: metade erradas, um quarto geradas, resto respondidas mais antigas.
        sel, vistos = [], set()
        for grupo, cota in ((erradas, max(1, limite // 2)), (geradas, max(1, limite // 4)), (respondidas, limite)):
            usados = 0
            for l in grupo:
                if usados >= cota or len(sel) >= limite:
                    break
                if l["id"] not in vistos:
                    vistos.add(l["id"])
                    sel.append(l)
                    usados += 1
    else:
        raise ErroValidacao("Modo de revisão inválido.")
    return {"modo": modo, "total_disponivel": len(sel), "itens": sel[:limite]}


def gerar_questoes_ia(con, uid, quantidade=3):
    quantidade = max(1, min(int(quantidade or 3), 20))
    ctx = ia_simulada.coletar_contexto(con, uid, obter_config(con, uid))
    ids = ia_simulada.ProvedorSimulado().gerar(con, uid, ctx, quantidade)
    return {"provedor": ia_simulada.ProvedorSimulado.nome, "simulado": True, "criadas": ids}


# ---------------------------------------------------------------- flashcards
def listar_flashcards(con, uid, somente_pendentes=False):
    sql = "SELECT * FROM flashcards WHERE usuario_id = ?"
    args = [uid]
    if somente_pendentes:
        sql += " AND proxima_revisao <= ?"
        args.append(hoje().isoformat())
    sql += " ORDER BY proxima_revisao, id"
    return [dict(r) for r in con.execute(sql, args)]


def criar_flashcard(con, uid, dados):
    frente = (dados.get("frente") or "").strip()
    verso = (dados.get("verso") or "").strip()
    if not frente or not verso or len(frente) > 2000 or len(verso) > 2000:
        raise ErroValidacao("Preencha frente e verso (até 2000 caracteres cada).")
    cur = con.execute(
        """INSERT INTO flashcards (usuario_id, frente, verso, materia, topico, caixa, proxima_revisao, criado_em)
           VALUES (?, ?, ?, ?, ?, 1, ?, ?)""",
        (uid, frente, verso, (dados.get("materia") or "").strip()[:80] or None,
         (dados.get("topico") or "").strip()[:80] or None, hoje().isoformat(), agora()),
    )
    con.commit()
    return {"id": cur.lastrowid}


def revisar_flashcard(con, uid, fid, acertou, plano_item_id=None):
    r = con.execute("SELECT caixa FROM flashcards WHERE id = ? AND usuario_id = ?", (fid, uid)).fetchone()
    if not r:
        raise ErroValidacao("Flashcard não encontrado.")
    caixa = min(r["caixa"] + 1, 5) if acertou else 1
    proxima = hoje() + timedelta(days=INTERVALOS_LEITNER[caixa])
    momento = agora()
    con.execute("UPDATE flashcards SET caixa = ?, proxima_revisao = ? WHERE id = ?", (caixa, proxima.isoformat(), fid))
    con.execute(
        "INSERT INTO revisoes_flashcard (usuario_id, flashcard_id, acertou, criado_em) VALUES (?, ?, ?, ?)",
        (uid, fid, 1 if acertou else 0, momento),
    )
    _enfileirar(con, uid, "revisao_feita", {"modo": "flashcard", "flashcard_id": fid, "acertou": bool(acertou), "em": momento})
    if plano_item_id:
        con.execute(
            "UPDATE plano_itens SET feito = 1 WHERE id = ? AND usuario_id = ? AND tipo = 'flashcard'",
            (plano_item_id, uid),
        )
    con.commit()
    return {"caixa": caixa, "proxima_revisao": proxima.isoformat()}


def excluir_flashcard(con, uid, fid):
    con.execute("DELETE FROM flashcards WHERE id = ? AND usuario_id = ?", (fid, uid))
    con.commit()
    return {"ok": True}


# ---------------------------------------------------------------- redações
def _analise_local(texto):
    """Análise MECÂNICA local (contagens). Não é correção: critérios estão em aberto (4.6)."""
    paragrafos = [p for p in texto.split("\n") if p.strip()]
    palavras = len(texto.split())
    return {
        "palavras": palavras,
        "paragrafos": len(paragrafos),
        "linhas_estimadas": max(1, round(len(texto) / 70)) if texto.strip() else 0,
        "aviso": "Contagens automáticas apenas. Correção por IA ou por critérios do ENEM/Fuvest não implementada.",
    }


def listar_redacoes(con, uid):
    return [
        dict(r)
        for r in con.execute(
            "SELECT id, tema, palavras, nota_autoavaliacao, criado_em, atualizado_em FROM redacoes WHERE usuario_id = ? ORDER BY id DESC",
            (uid,),
        )
    ]


def obter_redacao(con, uid, rid):
    r = con.execute("SELECT * FROM redacoes WHERE id = ? AND usuario_id = ?", (rid, uid)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["analise"] = _analise_local(d["texto"])
    return d


def salvar_redacao(con, uid, dados, rid=None):
    tema = (dados.get("tema") or "").strip()[:300]
    texto = (dados.get("texto") or "").strip()
    if not tema or not texto:
        raise ErroValidacao("Informe tema e texto.")
    if len(texto) > 20000:
        raise ErroValidacao("Texto muito longo.")
    nota = dados.get("nota_autoavaliacao")
    if nota in ("", None):
        nota = None
    else:
        try:
            nota = int(nota)
        except (TypeError, ValueError):
            raise ErroValidacao("Nota deve ser um número inteiro.")
        if not 0 <= nota <= 1000:
            raise ErroValidacao("Nota de autoavaliação deve estar entre 0 e 1000.")
    obs = (dados.get("observacoes") or "").strip()[:4000] or None
    palavras = len(texto.split())
    momento = agora()
    if rid:
        cur = con.execute(
            """UPDATE redacoes SET tema = ?, texto = ?, palavras = ?, nota_autoavaliacao = ?, observacoes = ?, atualizado_em = ?
               WHERE id = ? AND usuario_id = ?""",
            (tema, texto, palavras, nota, obs, momento, rid, uid),
        )
        if cur.rowcount == 0:
            raise ErroValidacao("Redação não encontrada.")
    else:
        cur = con.execute(
            """INSERT INTO redacoes (usuario_id, tema, texto, palavras, nota_autoavaliacao, observacoes, criado_em, atualizado_em)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (uid, tema, texto, palavras, nota, obs, momento, momento),
        )
        rid = cur.lastrowid
    con.commit()
    return obter_redacao(con, uid, rid)


# ---------------------------------------------------------------- simulados
def criar_simulado(con, uid, dados):
    cfg = obter_config(con, uid)
    cond, args = _visivel(uid, cfg)
    tipo = dados.get("tipo") or "curto"
    exame = dados.get("exame") or "ENEM"
    if exame not in ("ENEM", "Fuvest"):
        raise ErroValidacao("Exame inválido.")
    if tipo == "prova_real":
        ano = int(dados.get("ano") or 0)
        sql = f"SELECT q.id FROM questoes q WHERE {cond} AND q.origem = 'original' AND q.exame = ? AND q.ano = ?"
        params = args + [exame, ano]
        if exame == "ENEM":
            dia = int(dados.get("dia") or 1)
            faixa = (1, 90) if dia == 1 else (91, 180)
            sql += " AND q.numero BETWEEN ? AND ?"
            params += list(faixa)
            # PROVISÓRIO: tempos oficiais recentes (5h30 no 1º dia, 5h no 2º); conferir por ano.
            duracao = 330 if dia == 1 else 300
        else:
            duracao = 300  # PROVISÓRIO: 1ª fase Fuvest (BLUEX tem só a 1ª fase)
        ids = [r["id"] for r in con.execute(sql + " ORDER BY q.numero", params)]
        if not ids:
            raise ErroValidacao("Não há questões locais para essa prova.")
    elif tipo == "curto":
        quantidade = max(5, min(int(dados.get("quantidade") or 10), 90))
        foco = obter_foco(con, uid)
        sql = f"SELECT q.id FROM questoes q WHERE {cond} AND q.origem = 'original' AND q.exame = ? AND q.correta IS NOT NULL"
        params = args + [exame]
        if foco["materias"]:
            sql += f" AND q.materia IN ({','.join('?' * len(foco['materias']))})"
            params += foco["materias"]
        ids = [r["id"] for r in con.execute(sql, params)]
        if not ids:
            raise ErroValidacao("Não há questões locais com esses filtros (verifique o foco).")
        ids = random.sample(ids, min(quantidade, len(ids)))
        ano = None
        duracao = quantidade * 3  # PROVISÓRIO: 3 min por questão
    else:
        raise ErroValidacao("Tipo de simulado inválido.")
    # Questões sem gabarito na fonte ficam no caderno (fidelidade à prova), mas não contam no total.
    avaliaveis = con.execute(
        f"SELECT COUNT(*) FROM questoes WHERE correta IS NOT NULL AND id IN ({','.join('?' * len(ids))})", ids
    ).fetchone()[0]
    cur = con.execute(
        """INSERT INTO simulados (usuario_id, tipo, exame, ano, questoes_json, duracao_min, iniciado_em, total)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (uid, tipo, exame, ano, json.dumps(ids), duracao, agora(), avaliaveis),
    )
    con.commit()
    return obter_simulado(con, uid, cur.lastrowid)


def obter_simulado(con, uid, sid):
    r = con.execute("SELECT * FROM simulados WHERE id = ? AND usuario_id = ?", (sid, uid)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["questoes"] = json.loads(d.pop("questoes_json"))
    d["sem_gabarito"] = [
        x["id"] for x in con.execute(
            f"SELECT id FROM questoes WHERE correta IS NULL AND id IN ({','.join('?' * len(d['questoes']))})",
            d["questoes"],
        )
    ] if d["questoes"] else []
    d["respostas"] = {
        t["questao_id"]: t["resposta"]
        for t in con.execute(
            "SELECT questao_id, resposta FROM tentativas WHERE simulado_id = ? AND usuario_id = ?", (sid, uid)
        )
    }
    if d["finalizado_em"]:
        d["resultado"] = [
            dict(t)
            for t in con.execute(
                """SELECT t.questao_id, t.resposta, t.correta, q.correta AS gabarito, q.materia
                   FROM tentativas t JOIN questoes q ON q.id = t.questao_id
                   WHERE t.simulado_id = ? AND t.usuario_id = ?""",
                (sid, uid),
            )
        ]
    return d


def finalizar_simulado(con, uid, sid):
    s = obter_simulado(con, uid, sid)
    if not s:
        raise ErroValidacao("Simulado não encontrado.")
    if s["finalizado_em"]:
        return s
    acertos = con.execute(
        "SELECT COALESCE(SUM(correta), 0) FROM tentativas WHERE simulado_id = ? AND usuario_id = ?", (sid, uid)
    ).fetchone()[0]
    momento = agora()
    con.execute("UPDATE simulados SET finalizado_em = ?, acertos = ? WHERE id = ?", (momento, acertos, sid))
    for t in con.execute(
        "SELECT questao_id, correta FROM tentativas WHERE simulado_id = ? AND usuario_id = ?", (sid, uid)
    ).fetchall():
        _enfileirar(con, uid, "acerto", {"questao_id": t["questao_id"], "correta": bool(t["correta"]),
                                         "contexto": "simulado", "simulado_id": sid, "em": momento})
    con.commit()
    return obter_simulado(con, uid, sid)


def listar_simulados(con, uid):
    return [
        dict(r)
        for r in con.execute(
            "SELECT id, tipo, exame, ano, total, acertos, duracao_min, iniciado_em, finalizado_em FROM simulados WHERE usuario_id = ? ORDER BY id DESC",
            (uid,),
        )
    ]


# ---------------------------------------------------------------- métricas
def _taxa(acertos, total):
    return round(acertos / total, 4) if total else None


def metricas(con, uid):
    def agrupado(colunas_sql, juncao=""):
        grupos = ", ".join(str(i + 1) for i in range(len(colunas_sql)))
        return [
            {**dict(r), "taxa": _taxa(r["acertos"] or 0, r["tentativas"])}
            for r in con.execute(
                f"""SELECT {', '.join(colunas_sql)}, COUNT(*) AS tentativas, SUM(t.correta) AS acertos,
                           ROUND(AVG(t.tempo_s)) AS tempo_medio_s
                    FROM tentativas t JOIN questoes q ON q.id = t.questao_id {juncao}
                    WHERE t.usuario_id = ? GROUP BY {grupos} ORDER BY {grupos}""",
                (uid,),
            )
        ]

    total = con.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(correta),0) AS a, ROUND(AVG(tempo_s)) AS tm, COUNT(DISTINCT questao_id) AS qd FROM tentativas WHERE usuario_id = ?",
        (uid,),
    ).fetchone()
    inicio = hoje() - timedelta(weeks=7, days=hoje().weekday())
    semanas = {(inicio + timedelta(weeks=i)).isoformat(): {"tentativas": 0, "acertos": 0} for i in range(8)}
    for r in con.execute(
        "SELECT date(criado_em) AS d, correta FROM tentativas WHERE usuario_id = ? AND date(criado_em) >= ?",
        (uid, inicio.isoformat()),
    ):
        d = date.fromisoformat(r["d"])
        chave = (d - timedelta(days=d.weekday())).isoformat()
        if chave in semanas:
            semanas[chave]["tentativas"] += 1
            semanas[chave]["acertos"] += r["correta"]
    evolucao = [{"semana": k, **v, "taxa": _taxa(v["acertos"], v["tentativas"])} for k, v in semanas.items()]

    fc = con.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(acertou),0) AS a FROM revisoes_flashcard WHERE usuario_id = ?", (uid,)
    ).fetchone()
    fc_total = con.execute("SELECT COUNT(*) FROM flashcards WHERE usuario_id = ?", (uid,)).fetchone()[0]
    red = con.execute(
        "SELECT COUNT(*) AS n, ROUND(AVG(nota_autoavaliacao)) AS media, ROUND(AVG(palavras)) AS palavras FROM redacoes WHERE usuario_id = ?",
        (uid,),
    ).fetchone()
    sims = con.execute(
        "SELECT id, exame, tipo, ano, acertos, total, finalizado_em FROM simulados WHERE usuario_id = ? AND finalizado_em IS NOT NULL ORDER BY id",
        (uid,),
    ).fetchall()

    return {
        "geral": {"tentativas": total["n"], "acertos": total["a"], "taxa": _taxa(total["a"], total["n"]),
                  "tempo_medio_s": total["tm"], "questoes_distintas": total["qd"],
                  "sequencia_dias": sequencia_dias(con, uid)},
        "por_exame": agrupado(["q.exame"]),
        "por_materia": agrupado(["q.exame", "q.materia"]),
        "por_topico": agrupado(
            ["q.materia", "COALESCE(tq.topico, 'Sem tópico') AS topico"],
            "LEFT JOIN topicos_questao tq ON tq.questao_id = q.id AND tq.usuario_id = t.usuario_id",
        ),
        "por_origem": agrupado(["q.origem"]),
        "por_contexto": [
            {**dict(r), "taxa": _taxa(r["acertos"] or 0, r["tentativas"])}
            for r in con.execute(
                "SELECT contexto, COUNT(*) AS tentativas, SUM(correta) AS acertos FROM tentativas WHERE usuario_id = ? GROUP BY contexto",
                (uid,),
            )
        ],
        "evolucao_semanal": evolucao,
        "flashcards": {"cartoes": fc_total, "revisoes": fc["n"], "acertos": fc["a"], "taxa": _taxa(fc["a"], fc["n"])},
        "redacoes": {"total": red["n"], "media_autoavaliacao": red["media"], "media_palavras": red["palavras"]},
        "simulados": [{**dict(s), "taxa": _taxa(s["acertos"] or 0, s["total"])} for s in sims],
    }


# ---------------------------------------------------------------- calendário
def _atividades_por_dia(con, uid, inicio, fim):
    consultas = {
        "questoes": "SELECT date(criado_em) d, COUNT(*) n, SUM(correta) a FROM tentativas WHERE usuario_id = ? AND date(criado_em) BETWEEN ? AND ? GROUP BY d",
        "flashcards": "SELECT date(criado_em) d, COUNT(*) n, SUM(acertou) a FROM revisoes_flashcard WHERE usuario_id = ? AND date(criado_em) BETWEEN ? AND ? GROUP BY d",
        "redacoes": "SELECT date(criado_em) d, COUNT(*) n, NULL a FROM redacoes WHERE usuario_id = ? AND date(criado_em) BETWEEN ? AND ? GROUP BY d",
        "simulados": "SELECT date(finalizado_em) d, COUNT(*) n, SUM(acertos) a FROM simulados WHERE usuario_id = ? AND finalizado_em IS NOT NULL AND date(finalizado_em) BETWEEN ? AND ? GROUP BY d",
        "plano": "SELECT data d, COUNT(*) n, SUM(feito) a FROM plano_itens WHERE usuario_id = ? AND data BETWEEN ? AND ? GROUP BY d",
    }
    dias = {}
    for tipo, sql in consultas.items():
        for r in con.execute(sql, (uid, inicio, fim)):
            dias.setdefault(r["d"], {})[tipo] = {"n": r["n"], "a": r["a"]}
    return dias


def calendario(con, uid, mes):
    try:
        primeiro = datetime.strptime(mes, "%Y-%m").date()
    except (TypeError, ValueError):
        primeiro = hoje().replace(day=1)
    prox = (primeiro.replace(day=28) + timedelta(days=4)).replace(day=1)
    ultimo = prox - timedelta(days=1)
    return {"mes": primeiro.strftime("%Y-%m"),
            "dias": _atividades_por_dia(con, uid, primeiro.isoformat(), ultimo.isoformat())}


def detalhe_dia(con, uid, dia):
    try:
        d = date.fromisoformat(dia).isoformat()
    except (TypeError, ValueError):
        raise ErroValidacao("Data inválida.")
    return {
        "data": d,
        "questoes": [dict(r) for r in con.execute(
            """SELECT t.criado_em, t.correta, t.contexto, q.id, q.exame, q.ano, q.materia, q.origem
               FROM tentativas t JOIN questoes q ON q.id = t.questao_id
               WHERE t.usuario_id = ? AND date(t.criado_em) = ? ORDER BY t.id""", (uid, d))],
        "flashcards": [dict(r) for r in con.execute(
            """SELECT r.criado_em, r.acertou, f.frente FROM revisoes_flashcard r JOIN flashcards f ON f.id = r.flashcard_id
               WHERE r.usuario_id = ? AND date(r.criado_em) = ? ORDER BY r.id""", (uid, d))],
        "redacoes": [dict(r) for r in con.execute(
            "SELECT id, tema, palavras, criado_em FROM redacoes WHERE usuario_id = ? AND date(criado_em) = ?", (uid, d))],
        "simulados": [dict(r) for r in con.execute(
            "SELECT id, exame, tipo, acertos, total, finalizado_em FROM simulados WHERE usuario_id = ? AND date(finalizado_em) = ?", (uid, d))],
        "plano": plano_do_dia(con, uid, d),
    }


def sequencia_dias(con, uid):
    dias = {
        r[0]
        for r in con.execute(
            """SELECT date(criado_em) FROM tentativas WHERE usuario_id = ?
               UNION SELECT date(criado_em) FROM revisoes_flashcard WHERE usuario_id = ?
               UNION SELECT date(criado_em) FROM redacoes WHERE usuario_id = ?""",
            (uid, uid, uid),
        )
    }
    d = hoje()
    if d.isoformat() not in dias:
        d -= timedelta(days=1)
    n = 0
    while d.isoformat() in dias:
        n += 1
        d -= timedelta(days=1)
    return n


# ---------------------------------------------------------------- avisos periódicos (RF08)
def avisos(con, uid):
    cfg = obter_config(con, uid)
    resultado = []

    def dias_desde(sql):
        r = con.execute(sql, (uid,)).fetchone()[0]
        return None if not r else (hoje() - date.fromisoformat(r[:10])).days

    rev = [x for x in (
        dias_desde("SELECT MAX(criado_em) FROM tentativas WHERE usuario_id = ? AND contexto = 'revisao'"),
        dias_desde("SELECT MAX(criado_em) FROM revisoes_flashcard WHERE usuario_id = ?"),
    ) if x is not None]
    ultima_rev = min(rev) if rev else None
    tem_atividade = con.execute("SELECT 1 FROM tentativas WHERE usuario_id = ? LIMIT 1", (uid,)).fetchone()
    if tem_atividade and (ultima_rev is None or ultima_rev >= int(cfg["intervalo_revisao_dias"])):
        resultado.append({"tipo": "revisao", "texto": "Hora de fazer uma revisão." if ultima_rev is None
                          else f"Sua última revisão foi há {ultima_rev} dia(s)."})
    sim = dias_desde("SELECT MAX(finalizado_em) FROM simulados WHERE usuario_id = ?")
    if sim is None or sim >= int(cfg["intervalo_simulado_dias"]):
        resultado.append({"tipo": "simulado", "texto": "Você ainda não fez um simulado." if sim is None
                          else f"Seu último simulado foi há {sim} dia(s). Que tal uma prova em cenário real?"})
    sem = dias_desde("SELECT MAX(criado_em) FROM revisoes_semanais WHERE usuario_id = ?")
    if sem is None or sem >= 7:
        resultado.append({"tipo": "semanal", "texto": "Revisão semanal de métricas pendente."})
    pend = con.execute(
        "SELECT COUNT(*) FROM flashcards WHERE usuario_id = ? AND proxima_revisao <= ?", (uid, hoje().isoformat())
    ).fetchone()[0]
    if pend:
        resultado.append({"tipo": "flashcards", "texto": f"{pend} flashcard(s) para revisar hoje."})
    return resultado


# ---------------------------------------------------------------- revisão semanal (RF15)
def resumo_semanal(con, uid):
    fim = hoje()
    inicio = fim - timedelta(days=6)
    por_materia = [
        {**dict(r), "taxa": _taxa(r["acertos"] or 0, r["tentativas"])}
        for r in con.execute(
            """SELECT q.exame, q.materia, COUNT(*) AS tentativas, SUM(t.correta) AS acertos
               FROM tentativas t JOIN questoes q ON q.id = t.questao_id
               WHERE t.usuario_id = ? AND date(t.criado_em) BETWEEN ? AND ?
               GROUP BY q.exame, q.materia ORDER BY 1, 2""",
            (uid, inicio.isoformat(), fim.isoformat()),
        )
    ]
    revisoes = con.execute(
        """SELECT (SELECT COUNT(*) FROM tentativas WHERE usuario_id = ? AND contexto = 'revisao' AND date(criado_em) BETWEEN ? AND ?)
                + (SELECT COUNT(*) FROM revisoes_flashcard WHERE usuario_id = ? AND date(criado_em) BETWEEN ? AND ?)""",
        (uid, inicio.isoformat(), fim.isoformat(), uid, inicio.isoformat(), fim.isoformat()),
    ).fetchone()[0]
    ctx = ia_simulada.coletar_contexto(con, uid, obter_config(con, uid))
    ranking = ia_simulada.ranking_materias(con, ctx)[:5]
    payload = {
        "periodo": {"inicio": inicio.isoformat(), "fim": fim.isoformat()},
        "acertos_por_materia": por_materia,
        "revisoes_feitas": revisoes,
        "foco": obter_foco(con, uid),
    }
    return {
        "payload_que_seria_enviado_a_ia": payload,
        "materias_prioritarias_simulacao": ranking,
        "aviso": "IA não integrada: a análise abaixo é calculada localmente por regras simples.",
        "ultimas": [dict(r) for r in con.execute(
            "SELECT id, semana_inicio, criado_em FROM revisoes_semanais WHERE usuario_id = ? ORDER BY id DESC LIMIT 5", (uid,))],
    }


def gerar_plano_semanal(con, uid):
    cfg = obter_config(con, uid)
    por_dia = int(cfg["questoes_por_dia_plano"])
    geradas_dia = int(cfg["geradas_por_dia_plano"])
    resumo = resumo_semanal(con, uid)
    inicio = hoje()
    cur = con.execute(
        "INSERT INTO revisoes_semanais (usuario_id, semana_inicio, resumo_json, criado_em) VALUES (?, ?, ?, ?)",
        (uid, inicio.isoformat(), json.dumps(resumo, ensure_ascii=False, default=str), agora()),
    )
    rev_id = cur.lastrowid
    # Remove itens futuros ainda não feitos de planos anteriores para não duplicar.
    con.execute("DELETE FROM plano_itens WHERE usuario_id = ? AND data >= ? AND feito = 0", (uid, inicio.isoformat()))

    geradas = gerar_questoes_ia(con, uid, min(geradas_dia * 7, 20))["criadas"]
    ctx = ia_simulada.coletar_contexto(con, uid, cfg)
    ranking = ia_simulada.ranking_materias(con, ctx)
    erradas = [i["id"] for i in revisao_questoes(con, uid, "erradas", 100)["itens"]]
    usadas = set(geradas) | set(erradas)
    originais = []
    alvo_originais = max(0, por_dia * 7 - len(geradas) - len(erradas))
    for i in range(alvo_originais):
        if not ranking:
            break
        alvo = ranking[i % min(len(ranking), 4)]
        qid = ia_simulada._questao_base(con, ctx, alvo["exame"], alvo["materia"], usadas)
        if qid:
            usadas.add(qid)
            originais.append(qid)
    fila = erradas + geradas + originais
    random.shuffle(fila)
    for d in range(7):
        dia = (inicio + timedelta(days=d)).isoformat()
        for qid in fila[d * por_dia:(d + 1) * por_dia]:
            con.execute("INSERT INTO plano_itens (usuario_id, revisao_semanal_id, data, tipo, ref) VALUES (?, ?, ?, 'questao', ?)",
                        (uid, rev_id, dia, qid))
    # Flashcards: agenda cada cartão na data prevista (dentro da semana).
    for f in listar_flashcards(con, uid):
        dia = max(f["proxima_revisao"], inicio.isoformat())
        if dia <= (inicio + timedelta(days=6)).isoformat():
            con.execute("INSERT INTO plano_itens (usuario_id, revisao_semanal_id, data, tipo, ref) VALUES (?, ?, ?, 'flashcard', ?)",
                        (uid, rev_id, dia, str(f["id"])))
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM plano_itens WHERE revisao_semanal_id = ?", (rev_id,)).fetchone()[0]
    return {"revisao_semanal_id": rev_id, "itens": n, "geradas_simuladas": len(geradas),
            "erradas_incluidas": len(erradas[:por_dia * 7]), "originais": len(originais), "simulado": True}


def plano_do_dia(con, uid, dia):
    itens = []
    for r in con.execute("SELECT * FROM plano_itens WHERE usuario_id = ? AND data = ? ORDER BY id", (uid, dia)):
        d = dict(r)
        if d["tipo"] == "questao":
            q = con.execute("SELECT exame, ano, materia, origem FROM questoes WHERE id = ?", (d["ref"],)).fetchone()
            d["descricao"] = f"{q['exame']} {q['ano']} · {q['materia']}" + (" · gerada (simulada)" if q["origem"] == "gerada_simulada" else "") if q else "questão removida"
        else:
            f = con.execute("SELECT frente FROM flashcards WHERE id = ?", (int(d["ref"]),)).fetchone()
            d["descricao"] = f"Flashcard: {f['frente'][:60]}" if f else "flashcard removido"
        itens.append(d)
    return itens


# ---------------------------------------------------------------- fila de envio (RF14)
def fila_envio(con, uid):
    resumo = {r["tipo"]: r["n"] for r in con.execute(
        "SELECT tipo, COUNT(*) AS n FROM fila_envio WHERE usuario_id = ? AND enviado = 0 GROUP BY tipo", (uid,))}
    ultimos = [
        {**dict(r), "payload": json.loads(r["payload_json"])}
        for r in con.execute(
            "SELECT id, tipo, payload_json, criado_em, enviado FROM fila_envio WHERE usuario_id = ? ORDER BY id DESC LIMIT 20",
            (uid,),
        )
    ]
    for u in ultimos:
        u.pop("payload_json", None)
    return {"pendentes": resumo, "ultimos": ultimos,
            "aviso": "Servidor NÃO conectado. Estes registros ficam apenas no banco local e nunca são transmitidos."}
