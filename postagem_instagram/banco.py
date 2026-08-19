"""Persistencia dos posts e das pautas, com transicoes de estado controladas."""

import sqlite3
from datetime import datetime, timedelta, timezone

RASCUNHO = "rascunho"
APROVADO = "aprovado"
PUBLICANDO = "publicando"
PUBLICADO = "publicado"
RECUSADO = "recusado"
ERRO = "erro"

# Unicas transicoes permitidas. Estados ausentes (publicado, recusado) sao finais.
TRANSICOES = {
    RASCUNHO: {APROVADO, RECUSADO, ERRO},
    APROVADO: {PUBLICANDO, RECUSADO, ERRO},
    PUBLICANDO: {PUBLICADO, ERRO},
    ERRO: {APROVADO, RECUSADO, RASCUNHO},
}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS posts (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    pauta          TEXT NOT NULL,
    titulo_card    TEXT NOT NULL,
    legenda        TEXT NOT NULL,
    imagem         TEXT NOT NULL,
    imagem_url     TEXT,
    status         TEXT NOT NULL DEFAULT 'rascunho',
    ig_creation_id TEXT,
    ig_media_id    TEXT,
    erro           TEXT,
    criado_em      TEXT NOT NULL,
    publicado_em   TEXT
);

CREATE TABLE IF NOT EXISTS pautas (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    texto     TEXT NOT NULL UNIQUE,
    usada     INTEGER NOT NULL DEFAULT 0,
    origem    TEXT NOT NULL DEFAULT 'inicial',
    criada_em TEXT NOT NULL
);
"""


class TransicaoInvalida(Exception):
    """Tentativa de mover um post para um estado que nao e alcancavel."""


def agora():
    """Instante atual em ISO-8601 UTC.

    Guardado como texto: o conversor automatico do sqlite3 esta descontinuado
    no Python 3.12, e o formato ISO fixo ordena e compara corretamente.
    """
    return datetime.now(timezone.utc).isoformat()


def conectar(caminho):
    conn = sqlite3.connect(caminho)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def criar_esquema(conn):
    conn.executescript(ESQUEMA)
    conn.commit()


def criar_post(conn, pauta, titulo_card, legenda, imagem):
    cursor = conn.execute(
        """INSERT INTO posts (pauta, titulo_card, legenda, imagem, status, criado_em)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (pauta, titulo_card, legenda, imagem, RASCUNHO, agora()),
    )
    conn.commit()
    return cursor.lastrowid


def obter_post(conn, post_id):
    linha = conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
    return dict(linha) if linha else None


def listar_posts(conn, status=None, limite=100):
    if status:
        linhas = conn.execute(
            "SELECT * FROM posts WHERE status = ? ORDER BY id DESC LIMIT ?",
            (status, limite),
        ).fetchall()
    else:
        linhas = conn.execute(
            "SELECT * FROM posts ORDER BY id DESC LIMIT ?", (limite,)
        ).fetchall()
    return [dict(l) for l in linhas]


def mudar_status(conn, post_id, novo_status, **campos):
    """Move o post para novo_status, se a transicao for permitida.

    Campos extras aceitos: ig_creation_id, ig_media_id, imagem_url, erro.
    Ao sair do estado de erro a mensagem anterior e apagada, para nao
    confundir uma falha antiga com a situacao atual.
    """
    post = obter_post(conn, post_id)
    if post is None:
        raise TransicaoInvalida(f"post {post_id} nao existe")

    atual = post["status"]
    permitidos = TRANSICOES.get(atual, set())
    if novo_status not in permitidos:
        raise TransicaoInvalida(
            f"nao e possivel ir de '{atual}' para '{novo_status}'. "
            f"A partir de '{atual}' so cabe: {sorted(permitidos) or 'nada (estado final)'}"
        )

    atualizacoes = {"status": novo_status}
    for campo in ("ig_creation_id", "ig_media_id", "imagem_url"):
        if campo in campos:
            atualizacoes[campo] = campos[campo]

    atualizacoes["erro"] = campos.get("erro") if novo_status == ERRO else None

    if novo_status == PUBLICADO:
        atualizacoes["publicado_em"] = agora()

    colunas = ", ".join(f"{c} = ?" for c in atualizacoes)
    conn.execute(
        f"UPDATE posts SET {colunas} WHERE id = ?",
        (*atualizacoes.values(), post_id),
    )
    conn.commit()


def publicados_ultimas_24h(conn):
    """A Meta limita a 25 publicacoes por janela de 24h."""
    corte = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    linha = conn.execute(
        "SELECT COUNT(*) AS total FROM posts WHERE status = ? AND publicado_em >= ?",
        (PUBLICADO, corte),
    ).fetchone()
    return linha["total"]
