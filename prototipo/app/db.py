"""Banco de dados local do protótipo.

PROVISÓRIO: SQLite (módulo sqlite3 da biblioteca padrão do Python).
REQUISITOS.md deixa em aberto o tipo de banco (documental ou outro);
este arquivo existe apenas para persistir dados do protótipo nesta máquina.
"""
import sqlite3
from datetime import datetime

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    papel TEXT NOT NULL CHECK (papel IN ('autorizador', 'usuario')),
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS questoes (
    id TEXT PRIMARY KEY,
    exame TEXT NOT NULL,
    ano INTEGER,
    numero INTEGER,
    idioma TEXT,
    materia TEXT,
    materias_extras TEXT,
    introducao TEXT,
    enunciado TEXT NOT NULL,
    alternativas_json TEXT NOT NULL,
    correta TEXT,
    origem TEXT NOT NULL CHECK (origem IN ('original', 'gerada_simulada')),
    base_questao_id TEXT,
    justificativa_json TEXT,
    fonte TEXT NOT NULL,
    criado_por INTEGER REFERENCES usuarios(id),
    criado_em TEXT NOT NULL,
    alertas_json TEXT
);
CREATE INDEX IF NOT EXISTS ix_questoes_filtro ON questoes(exame, ano, materia);

-- Tópico atribuído manualmente pelo usuário (taxonomia em aberto, ver 4.4).
CREATE TABLE IF NOT EXISTS topicos_questao (
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    questao_id TEXT NOT NULL REFERENCES questoes(id),
    topico TEXT NOT NULL,
    PRIMARY KEY (usuario_id, questao_id)
);

CREATE TABLE IF NOT EXISTS tentativas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    questao_id TEXT NOT NULL REFERENCES questoes(id),
    resposta TEXT,
    correta INTEGER NOT NULL,
    tempo_s INTEGER,
    contexto TEXT NOT NULL CHECK (contexto IN ('estudo', 'revisao', 'simulado', 'plano')),
    simulado_id INTEGER REFERENCES simulados(id),
    criado_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tentativas_usuario ON tentativas(usuario_id, criado_em);

CREATE TABLE IF NOT EXISTS flashcards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    frente TEXT NOT NULL,
    verso TEXT NOT NULL,
    materia TEXT,
    topico TEXT,
    caixa INTEGER NOT NULL DEFAULT 1,
    proxima_revisao TEXT NOT NULL,
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS revisoes_flashcard (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    flashcard_id INTEGER NOT NULL REFERENCES flashcards(id) ON DELETE CASCADE,
    acertou INTEGER NOT NULL,
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS redacoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    tema TEXT NOT NULL,
    texto TEXT NOT NULL,
    palavras INTEGER NOT NULL,
    nota_autoavaliacao INTEGER,
    observacoes TEXT,
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS simulados (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    tipo TEXT NOT NULL,
    exame TEXT NOT NULL,
    ano INTEGER,
    questoes_json TEXT NOT NULL,
    duracao_min INTEGER NOT NULL,
    iniciado_em TEXT NOT NULL,
    finalizado_em TEXT,
    acertos INTEGER,
    total INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS foco (
    usuario_id INTEGER PRIMARY KEY REFERENCES usuarios(id),
    exame TEXT,
    materias_json TEXT NOT NULL DEFAULT '[]',
    atualizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS configuracoes (
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    chave TEXT NOT NULL,
    valor TEXT NOT NULL,
    PRIMARY KEY (usuario_id, chave)
);

CREATE TABLE IF NOT EXISTS revisoes_semanais (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    semana_inicio TEXT NOT NULL,
    resumo_json TEXT NOT NULL,
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS plano_itens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    revisao_semanal_id INTEGER REFERENCES revisoes_semanais(id),
    data TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('questao', 'flashcard')),
    ref TEXT NOT NULL,
    feito INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_plano_usuario_data ON plano_itens(usuario_id, data);

-- Fila local do que SERIA enviado ao servidor (RF14). Nada é transmitido.
CREATE TABLE IF NOT EXISTS fila_envio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('acerto', 'revisao_feita')),
    payload_json TEXT NOT NULL,
    criado_em TEXT NOT NULL,
    enviado INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS meta (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
"""


def agora():
    return datetime.now().isoformat(timespec="seconds")


def conectar(caminho):
    con = sqlite3.connect(caminho, check_same_thread=False, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    return con


def inicializar(con):
    con.executescript(ESQUEMA)
    # Migração simples para bancos criados antes da coluna de alertas.
    colunas = {r[1] for r in con.execute("PRAGMA table_info(questoes)")}
    if "alertas_json" not in colunas:
        con.execute("ALTER TABLE questoes ADD COLUMN alertas_json TEXT")
    con.commit()
