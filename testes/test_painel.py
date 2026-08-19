import pytest
from fastapi.testclient import TestClient
from PIL import Image

from postagem_instagram import banco, config
from postagem_instagram.painel import app as painel


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    fundos = tmp_path / "fundos"
    fundos.mkdir()
    Image.new("RGB", (1080, 1350), "#12121A").save(fundos / "fundo.jpg")

    monkeypatch.setattr(config, "CAMINHO_BANCO", str(tmp_path / "teste.db"))
    monkeypatch.setattr(config, "PASTA_FUNDOS", fundos)
    monkeypatch.setattr(painel, "aviso_do_token", lambda: None)

    return TestClient(painel.app, follow_redirects=False)


def criar_rascunho(tmp_path, titulo="Titulo do card", legenda="Legenda"):
    imagem = tmp_path / "post.jpg"
    Image.new("RGB", (1080, 1350), "#12121A").save(imagem)

    conn = banco.conectar(config.CAMINHO_BANCO)
    banco.criar_esquema(conn)
    post_id = banco.criar_post(
        conn, pauta="Pauta", titulo_card=titulo, legenda=legenda, imagem=str(imagem)
    )
    conn.close()
    return post_id


def status_do_post(post_id):
    conn = banco.conectar(config.CAMINHO_BANCO)
    post = banco.obter_post(conn, post_id)
    conn.close()
    return post


def test_pagina_inicial_abre_sem_erro(cliente):
    resposta = cliente.get("/")

    assert resposta.status_code == 200
    assert "Postagem Instagram" in resposta.text


def test_pagina_inicial_mostra_o_rascunho(cliente, tmp_path):
    criar_rascunho(tmp_path, titulo="Voce perde 3h por semana")

    assert "Voce perde 3h por semana" in cliente.get("/").text


def test_pagina_vazia_orienta_a_gerar_posts(cliente):
    assert "agendador gerar" in cliente.get("/").text


def test_aprovar_muda_o_status(cliente, tmp_path):
    post_id = criar_rascunho(tmp_path)

    resposta = cliente.post(f"/aprovar/{post_id}")

    assert resposta.status_code == 303
    assert status_do_post(post_id)["status"] == "aprovado"


def test_recusar_muda_o_status(cliente, tmp_path):
    post_id = criar_rascunho(tmp_path)

    cliente.post(f"/recusar/{post_id}")

    assert status_do_post(post_id)["status"] == "recusado"


def test_editar_salva_titulo_e_legenda(cliente, tmp_path):
    post_id = criar_rascunho(tmp_path)

    cliente.post(
        f"/editar/{post_id}",
        data={"titulo_card": "Novo titulo", "legenda": "Nova legenda"},
    )

    post = status_do_post(post_id)
    assert post["titulo_card"] == "Novo titulo"
    assert post["legenda"] == "Nova legenda"


def test_editar_titulo_longo_demais_registra_erro_e_nao_quebra(cliente, tmp_path):
    post_id = criar_rascunho(tmp_path)

    resposta = cliente.post(
        f"/editar/{post_id}",
        data={"titulo_card": "palavra " * 200, "legenda": "Legenda"},
    )

    assert resposta.status_code == 303
    post = status_do_post(post_id)
    assert post["erro"] is not None
    assert post["titulo_card"] == "Titulo do card"


def test_imagem_e_servida_como_jpeg(cliente, tmp_path):
    post_id = criar_rascunho(tmp_path)

    resposta = cliente.get(f"/imagem/{post_id}")

    assert resposta.status_code == 200
    assert resposta.headers["content-type"] == "image/jpeg"


def test_imagem_de_post_inexistente_volta_para_o_inicio(cliente):
    assert cliente.get("/imagem/999").status_code == 303


def test_reprocessar_devolve_post_com_erro_para_a_fila(cliente, tmp_path):
    post_id = criar_rascunho(tmp_path)
    conn = banco.conectar(config.CAMINHO_BANCO)
    banco.mudar_status(conn, post_id, "erro", erro="falhou")
    conn.close()

    cliente.post(f"/reprocessar/{post_id}")

    post = status_do_post(post_id)
    assert post["status"] == "aprovado"
    assert post["erro"] is None
