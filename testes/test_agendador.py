import pytest
from PIL import Image

from postagem_instagram import agendador, banco, config, pautas


class ClienteIAFalso:
    """Devolve sempre o mesmo post, sem chamar a API."""

    def __init__(self):
        self.chamadas = 0

    def gerar(self, pauta, cliente=None):
        self.chamadas += 1
        return {
            "titulo_card": "3 horas por semana lendo e-mail",
            "legenda": "Corpo do post",
            "hashtags": ["#ia"],
            "texto_final": "Corpo do post\n\n#ia",
        }


class ClienteIGFalso:
    def __init__(self, erro=None):
        self.erro = erro
        self.chamadas = []

    def publicar(self, url, caption, creation_id=None, espera=3):
        self.chamadas.append({"url": url, "creation_id": creation_id})
        if self.erro:
            raise self.erro
        return {"creation_id": creation_id or "C1", "media_id": "MEDIA1"}


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    fundos = tmp_path / "fundos"
    fundos.mkdir()
    Image.new("RGB", (1080, 1350), "#12121A").save(fundos / "fundo.jpg")

    monkeypatch.setattr(config, "PASTA_FUNDOS", fundos)
    monkeypatch.setattr(config, "PASTA_GERADOS", tmp_path / "gerados")
    monkeypatch.setattr(agendador.legenda, "gerar", ClienteIAFalso().gerar)
    monkeypatch.setattr(agendador.armazenamento, "subir", lambda c: "https://cdn/x.jpg")

    conn = banco.conectar(":memory:")
    banco.criar_esquema(conn)
    yield conn
    conn.close()


def test_gerar_post_cria_rascunho_com_imagem_no_disco(ambiente):
    pautas.importar(ambiente, ["Responder e-mails com IA"])

    post_id = agendador.gerar_post(ambiente, cliente_ia=None)

    post = banco.obter_post(ambiente, post_id)
    assert post["status"] == "rascunho"
    assert post["titulo_card"] == "3 horas por semana lendo e-mail"
    with Image.open(post["imagem"]) as img:
        assert img.size == (1080, 1350)


def test_gerar_post_consome_a_pauta_para_nao_repetir(ambiente):
    pautas.importar(ambiente, ["Unica"])

    agendador.gerar_post(ambiente, cliente_ia=None)

    assert pautas.restantes(ambiente) == 0


def test_gerar_post_sem_pautas_avisa_em_vez_de_falhar_silenciosamente(ambiente):
    with pytest.raises(RuntimeError, match="fila de pautas"):
        agendador.gerar_post(ambiente, cliente_ia=None)


def test_publicar_exige_post_aprovado(ambiente):
    pautas.importar(ambiente, ["A"])
    post_id = agendador.gerar_post(ambiente, cliente_ia=None)

    with pytest.raises(RuntimeError, match="aprovado"):
        agendador.publicar_post(ambiente, post_id, ClienteIGFalso())

    assert banco.obter_post(ambiente, post_id)["status"] == "rascunho"


def test_publicar_aprovado_marca_como_publicado(ambiente):
    pautas.importar(ambiente, ["A"])
    post_id = agendador.gerar_post(ambiente, cliente_ia=None)
    banco.mudar_status(ambiente, post_id, "aprovado")

    media_id = agendador.publicar_post(ambiente, post_id, ClienteIGFalso())

    post = banco.obter_post(ambiente, post_id)
    assert media_id == "MEDIA1"
    assert post["status"] == "publicado"
    assert post["ig_media_id"] == "MEDIA1"
    assert post["imagem_url"] == "https://cdn/x.jpg"


def test_falha_na_publicacao_registra_erro_e_nao_marca_publicado(ambiente):
    pautas.importar(ambiente, ["A"])
    post_id = agendador.gerar_post(ambiente, cliente_ia=None)
    banco.mudar_status(ambiente, post_id, "aprovado")

    cliente = ClienteIGFalso(erro=RuntimeError("a Meta recusou"))
    with pytest.raises(RuntimeError):
        agendador.publicar_post(ambiente, post_id, cliente)

    post = banco.obter_post(ambiente, post_id)
    assert post["status"] == "erro"
    assert "a Meta recusou" in post["erro"]
    assert post["ig_media_id"] is None


def test_nova_tentativa_reaproveita_container_para_nao_duplicar(ambiente):
    pautas.importar(ambiente, ["A"])
    post_id = agendador.gerar_post(ambiente, cliente_ia=None)
    banco.mudar_status(ambiente, post_id, "aprovado")
    banco.mudar_status(ambiente, post_id, "publicando", ig_creation_id="CONTAINER_ANTIGO")
    banco.mudar_status(ambiente, post_id, "erro", erro="queda de rede")
    banco.mudar_status(ambiente, post_id, "aprovado")

    cliente = ClienteIGFalso()
    agendador.publicar_post(ambiente, post_id, cliente)

    assert cliente.chamadas[0]["creation_id"] == "CONTAINER_ANTIGO"


def test_limite_diario_da_meta_impede_nova_publicacao(ambiente, monkeypatch):
    monkeypatch.setattr(config, "LIMITE_DIARIO_DA_META", 1)
    pautas.importar(ambiente, ["A", "B"])

    primeiro = agendador.gerar_post(ambiente, cliente_ia=None)
    banco.mudar_status(ambiente, primeiro, "aprovado")
    agendador.publicar_post(ambiente, primeiro, ClienteIGFalso())

    segundo = agendador.gerar_post(ambiente, cliente_ia=None)
    banco.mudar_status(ambiente, segundo, "aprovado")

    with pytest.raises(RuntimeError, match="limite"):
        agendador.publicar_post(ambiente, segundo, ClienteIGFalso())

    assert banco.obter_post(ambiente, segundo)["status"] == "aprovado"


def test_publicar_aprovados_processa_a_fila_inteira(ambiente):
    pautas.importar(ambiente, ["A", "B"])
    for _ in range(2):
        post_id = agendador.gerar_post(ambiente, cliente_ia=None)
        banco.mudar_status(ambiente, post_id, "aprovado")

    assert len(agendador.publicar_aprovados(ambiente, ClienteIGFalso())) == 2
