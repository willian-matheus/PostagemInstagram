import pytest

from postagem_instagram import banco, pautas


@pytest.fixture
def conn():
    c = banco.conectar(":memory:")
    banco.criar_esquema(c)
    yield c
    c.close()


def test_ler_arquivo_markdown_ignora_titulos_e_vazios(tmp_path):
    arquivo = tmp_path / "pautas.md"
    arquivo.write_text(
        "# Pautas\n"
        "\n"
        "- Responder e-mails com IA\n"
        "- Resumir reunioes automaticamente\n"
        "\n"
        "## Outra secao\n"
        "- Organizar planilhas\n",
        encoding="utf-8",
    )

    assert pautas.ler_arquivo(arquivo) == [
        "Responder e-mails com IA",
        "Resumir reunioes automaticamente",
        "Organizar planilhas",
    ]


def test_importar_nao_duplica_pautas_existentes(conn):
    pautas.importar(conn, ["A", "B"], origem="inicial")
    novas = pautas.importar(conn, ["B", "C"], origem="inicial")

    assert novas == 1
    assert len(pautas.listar(conn)) == 3


def test_proxima_devolve_pauta_nao_usada(conn):
    pautas.importar(conn, ["Primeira", "Segunda"], origem="inicial")

    pauta = pautas.proxima(conn)

    assert pauta["texto"] == "Primeira"
    assert pauta["usada"] == 0


def test_proxima_nao_repete_pauta_ja_usada(conn):
    pautas.importar(conn, ["Primeira", "Segunda"], origem="inicial")

    primeira = pautas.proxima(conn)
    pautas.marcar_usada(conn, primeira["id"])
    segunda = pautas.proxima(conn)

    assert segunda["texto"] == "Segunda"


def test_proxima_devolve_none_quando_fila_esgota(conn):
    pautas.importar(conn, ["Unica"], origem="inicial")
    pautas.marcar_usada(conn, pautas.proxima(conn)["id"])

    assert pautas.proxima(conn) is None


def test_restantes_conta_apenas_nao_usadas(conn):
    pautas.importar(conn, ["A", "B", "C"], origem="inicial")
    pautas.marcar_usada(conn, pautas.proxima(conn)["id"])

    assert pautas.restantes(conn) == 2
