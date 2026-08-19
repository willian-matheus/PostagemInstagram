"""Fila de assuntos que alimentam a geracao de posts."""

import re
from pathlib import Path

from postagem_instagram.banco import agora

ITEM_DE_LISTA = re.compile(r"^\s*[-*+]\s+(.+?)\s*$")


def ler_arquivo(caminho):
    """Le pautas de um markdown. Considera apenas itens de lista."""
    texto = Path(caminho).read_text(encoding="utf-8")
    encontradas = []
    for linha in texto.splitlines():
        achado = ITEM_DE_LISTA.match(linha)
        if achado:
            encontradas.append(achado.group(1))
    return encontradas


def importar(conn, textos, origem="inicial"):
    """Insere pautas novas. Devolve quantas foram realmente adicionadas."""
    adicionadas = 0
    for texto in textos:
        texto = texto.strip()
        if not texto:
            continue
        cursor = conn.execute(
            "INSERT OR IGNORE INTO pautas (texto, origem, criada_em) VALUES (?, ?, ?)",
            (texto, origem, agora()),
        )
        adicionadas += cursor.rowcount
    conn.commit()
    return adicionadas


def listar(conn):
    linhas = conn.execute("SELECT * FROM pautas ORDER BY id").fetchall()
    return [dict(l) for l in linhas]


def proxima(conn):
    """Pauta mais antiga ainda nao usada, ou None se a fila esgotou."""
    linha = conn.execute(
        "SELECT * FROM pautas WHERE usada = 0 ORDER BY id LIMIT 1"
    ).fetchone()
    return dict(linha) if linha else None


def marcar_usada(conn, pauta_id):
    conn.execute("UPDATE pautas SET usada = 1 WHERE id = ?", (pauta_id,))
    conn.commit()


def restantes(conn):
    linha = conn.execute("SELECT COUNT(*) AS total FROM pautas WHERE usada = 0").fetchone()
    return linha["total"]
