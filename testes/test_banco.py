import pytest

from postagem_instagram import banco


@pytest.fixture
def conn():
    c = banco.conectar(":memory:")
    banco.criar_esquema(c)
    yield c
    c.close()


def test_criar_post_nasce_como_rascunho(conn):
    post_id = banco.criar_post(
        conn,
        pauta="Responder e-mails com IA",
        titulo_card="3 horas por semana lendo e-mail",
        legenda="Texto da legenda",
        imagem="midia/gerados/1.jpg",
    )

    post = banco.obter_post(conn, post_id)
    assert post["status"] == "rascunho"
    assert post["pauta"] == "Responder e-mails com IA"
    assert post["publicado_em"] is None


def test_listar_filtra_por_status(conn):
    a = banco.criar_post(conn, pauta="A", titulo_card="A", legenda="A", imagem="a.jpg")
    banco.criar_post(conn, pauta="B", titulo_card="B", legenda="B", imagem="b.jpg")
    banco.mudar_status(conn, a, "aprovado")

    aprovados = banco.listar_posts(conn, status="aprovado")
    rascunhos = banco.listar_posts(conn, status="rascunho")

    assert [p["id"] for p in aprovados] == [a]
    assert len(rascunhos) == 1


@pytest.mark.parametrize(
    "origem,destino",
    [
        ("rascunho", "aprovado"),
        ("rascunho", "recusado"),
        ("aprovado", "publicando"),
        ("publicando", "publicado"),
        ("publicando", "erro"),
        ("erro", "aprovado"),
    ],
)
def test_transicoes_validas(conn, origem, destino):
    post_id = banco.criar_post(conn, pauta="P", titulo_card="T", legenda="L", imagem="i.jpg")
    _forcar_status(conn, post_id, origem)

    banco.mudar_status(conn, post_id, destino)

    assert banco.obter_post(conn, post_id)["status"] == destino


@pytest.mark.parametrize(
    "origem,destino",
    [
        ("rascunho", "publicado"),
        ("rascunho", "publicando"),
        ("publicado", "rascunho"),
        ("publicado", "aprovado"),
        ("recusado", "publicado"),
        ("aprovado", "publicado"),
    ],
)
def test_transicoes_invalidas_levantam_erro(conn, origem, destino):
    post_id = banco.criar_post(conn, pauta="P", titulo_card="T", legenda="L", imagem="i.jpg")
    _forcar_status(conn, post_id, origem)

    with pytest.raises(banco.TransicaoInvalida):
        banco.mudar_status(conn, post_id, destino)

    assert banco.obter_post(conn, post_id)["status"] == origem


def test_publicar_registra_data_e_id_da_media(conn):
    post_id = banco.criar_post(conn, pauta="P", titulo_card="T", legenda="L", imagem="i.jpg")
    banco.mudar_status(conn, post_id, "aprovado")
    banco.mudar_status(conn, post_id, "publicando", ig_creation_id="123")
    banco.mudar_status(conn, post_id, "publicado", ig_media_id="456")

    post = banco.obter_post(conn, post_id)
    assert post["ig_creation_id"] == "123"
    assert post["ig_media_id"] == "456"
    assert post["publicado_em"] is not None


def test_erro_guarda_mensagem_e_limpa_ao_reprocessar(conn):
    post_id = banco.criar_post(conn, pauta="P", titulo_card="T", legenda="L", imagem="i.jpg")
    banco.mudar_status(conn, post_id, "aprovado")
    banco.mudar_status(conn, post_id, "publicando")
    banco.mudar_status(conn, post_id, "erro", erro="token expirado")

    assert banco.obter_post(conn, post_id)["erro"] == "token expirado"

    banco.mudar_status(conn, post_id, "aprovado")
    assert banco.obter_post(conn, post_id)["erro"] is None


def test_status_desconhecido_e_rejeitado(conn):
    post_id = banco.criar_post(conn, pauta="P", titulo_card="T", legenda="L", imagem="i.jpg")

    with pytest.raises(banco.TransicaoInvalida):
        banco.mudar_status(conn, post_id, "qualquer_coisa")


def test_contar_publicados_nas_ultimas_24h(conn):
    for _ in range(3):
        post_id = banco.criar_post(conn, pauta="P", titulo_card="T", legenda="L", imagem="i.jpg")
        banco.mudar_status(conn, post_id, "aprovado")
        banco.mudar_status(conn, post_id, "publicando")
        banco.mudar_status(conn, post_id, "publicado", ig_media_id="x")

    assert banco.publicados_ultimas_24h(conn) == 3


def _forcar_status(conn, post_id, status):
    conn.execute("UPDATE posts SET status = ? WHERE id = ?", (status, post_id))
    conn.commit()
