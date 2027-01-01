"""IA SIMULADA — nenhuma API de IA é chamada.

REQUISITOS.md (RF03/RF09/RF15) pede geração de questões por IA via API, baseada em
questões de anos recentes, histórico, métricas e foco. O provedor, o modelo, a chave e o
mecanismo estão em aberto (4.3/4.11). Este módulo apenas SIMULA o fluxo localmente:

- usa histórico, métricas por matéria e foco do usuário para escolher a matéria;
- escolhe uma questão ORIGINAL de anos recentes da base local como referência;
- cria uma "questão gerada (simulada)" que é a mesma questão com as alternativas
  embaralhadas. Isso NÃO é uma questão nova de verdade: serve só para testar a interface,
  o armazenamento, a revisão e as métricas de questões geradas.

Para integrar uma IA real, substitua `ProvedorSimulado` por um provedor que implemente
`gerar(contexto) -> lista de questões`. `ProvedorAPI` existe apenas como marcador.
"""
import json
import random
from datetime import datetime

from .db import agora


class ProvedorAPI:
    """Marcador: integração real com IA via API — NÃO implementada neste protótipo."""

    nome = "api-nao-integrada"

    def gerar(self, contexto, quantidade):
        raise NotImplementedError("Integração com IA via API ainda não implementada (ver REQUISITOS.md 4.3).")


def coletar_contexto(con, uid, config):
    """Reúne o que seria enviado à IA: foco, métricas por matéria, histórico e anos recentes."""
    foco = con.execute("SELECT exame, materias_json FROM foco WHERE usuario_id = ?", (uid,)).fetchone()
    exame_foco = foco["exame"] if foco and foco["exame"] else None
    materias_foco = json.loads(foco["materias_json"]) if foco else []

    por_materia = [
        dict(r)
        for r in con.execute(
            """SELECT q.exame, q.materia, COUNT(*) AS tentativas, SUM(t.correta) AS acertos
               FROM tentativas t JOIN questoes q ON q.id = t.questao_id
               WHERE t.usuario_id = ?
               GROUP BY q.exame, q.materia""",
            (uid,),
        )
    ]
    respondidas = {
        r[0] for r in con.execute("SELECT DISTINCT questao_id FROM tentativas WHERE usuario_id = ?", (uid,))
    }
    anos_recentes = int(config.get("anos_recentes", 5))
    limites = {
        r["exame"]: r["max_ano"] - anos_recentes + 1
        for r in con.execute(
            "SELECT exame, MAX(ano) AS max_ano FROM questoes WHERE origem = 'original' GROUP BY exame"
        )
    }
    return {
        "exame_foco": exame_foco,
        "materias_foco": materias_foco,
        "metricas_por_materia": por_materia,
        "total_respondidas": len(respondidas),
        "respondidas": respondidas,
        "anos_recentes": anos_recentes,
        "ano_minimo_por_exame": limites,
        "idioma_enem": config.get("idioma_enem", "ingles"),
    }


def ranking_materias(con, ctx):
    """Ordena (exame, matéria) da mais fraca para a mais forte, priorizando o foco."""
    exames = [ctx["exame_foco"]] if ctx["exame_foco"] else ["ENEM", "Fuvest"]
    disponiveis = con.execute(
        f"""SELECT DISTINCT exame, materia FROM questoes
            WHERE origem = 'original' AND exame IN ({','.join('?' * len(exames))})""",
        exames,
    ).fetchall()
    metricas = {(m["exame"], m["materia"]): m for m in ctx["metricas_por_materia"]}
    itens = []
    for r in disponiveis:
        chave = (r["exame"], r["materia"])
        if ctx["materias_foco"] and r["materia"] not in ctx["materias_foco"]:
            continue
        m = metricas.get(chave)
        if m and m["tentativas"]:
            acuracia = (m["acertos"] or 0) / m["tentativas"]
            motivo = f"acurácia de {acuracia:.0%} em {m['tentativas']} tentativa(s)"
            # Poucas tentativas: puxa para 50% para não superestimar.
            peso = (acuracia * m["tentativas"] + 0.5 * 3) / (m["tentativas"] + 3)
        else:
            acuracia, peso, motivo = None, 0.4, "matéria ainda não praticada"
        itens.append({"exame": r["exame"], "materia": r["materia"], "peso": peso,
                      "acuracia": acuracia, "motivo": motivo})
    itens.sort(key=lambda i: (i["peso"], random.random()))
    return itens


def _questao_base(con, ctx, exame, materia, usadas):
    ano_min = ctx["ano_minimo_por_exame"].get(exame, 0)
    candidatas = [
        r["id"]
        for r in con.execute(
            """SELECT id FROM questoes
               WHERE origem = 'original' AND exame = ? AND materia = ? AND ano >= ?
                 AND correta IS NOT NULL AND (idioma IS NULL OR idioma = ?)""",
            (exame, materia, ano_min, ctx["idioma_enem"]),
        )
        if r["id"] not in usadas
    ]
    nao_resp = [c for c in candidatas if c not in ctx["respondidas"]]
    escolha = nao_resp or candidatas
    return random.choice(escolha) if escolha else None


class ProvedorSimulado:
    nome = "simulado-local"

    def gerar(self, con, uid, ctx, quantidade):
        ranking = ranking_materias(con, ctx)
        if not ranking:
            return []
        criadas, usadas = [], set()
        carimbo = datetime.now().strftime("%Y%m%d%H%M%S%f")
        for n in range(quantidade):
            alvo = ranking[n % min(len(ranking), 3)]  # alterna entre as 3 mais fracas
            base_id = _questao_base(con, ctx, alvo["exame"], alvo["materia"], usadas)
            if not base_id:
                continue
            usadas.add(base_id)
            base = con.execute("SELECT * FROM questoes WHERE id = ?", (base_id,)).fetchone()
            alts = json.loads(base["alternativas_json"])
            correta_obj = next((a for a in alts if a["letra"] == base["correta"]), None)
            if correta_obj is None:
                continue
            random.shuffle(alts)
            letras = "ABCDE"
            nova_correta = None
            for i, a in enumerate(alts):
                if a is correta_obj:
                    nova_correta = letras[i]
                a["letra"] = letras[i]
            justificativa = {
                "provedor": self.nome,
                "aviso": "SIMULAÇÃO: alternativas embaralhadas de uma questão original; não é uma questão nova gerada por IA.",
                "fatores": {
                    "questoes_recentes": f"{base['exame']} {base['ano']} (anos >= {ctx['ano_minimo_por_exame'].get(base['exame'])})",
                    "historico": f"{ctx['total_respondidas']} questão(ões) já respondida(s)",
                    "metricas": f"{alvo['materia']}: {alvo['motivo']}",
                    "foco": {"exame": ctx["exame_foco"], "materias": ctx["materias_foco"]},
                },
            }
            qid = f"SIM_{uid}_{carimbo}_{n}"
            con.execute(
                """INSERT INTO questoes
                (id, exame, ano, numero, idioma, materia, materias_extras, introducao, enunciado,
                 alternativas_json, correta, origem, base_questao_id, justificativa_json, fonte,
                 criado_por, criado_em, alertas_json)
                VALUES (?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, 'gerada_simulada', ?, ?, 'IA simulada (local)', ?, ?, ?)""",
                (qid, base["exame"], base["ano"], base["idioma"], base["materia"], base["materias_extras"],
                 base["introducao"], base["enunciado"], json.dumps(alts, ensure_ascii=False), nova_correta,
                 base_id, json.dumps(justificativa, ensure_ascii=False), uid, agora(), base["alertas_json"]),
            )
            criadas.append(qid)
        con.commit()
        return criadas
