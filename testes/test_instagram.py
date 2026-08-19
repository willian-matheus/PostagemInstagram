import pytest

from postagem_instagram import instagram


class RespostaFalsa:
    def __init__(self, dados, status=200):
        self._dados = dados
        self.status_code = status

    def json(self):
        return self._dados


class SessaoFalsa:
    """Substitui requests.Session nos testes. Registra o que foi chamado."""

    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.chamadas = []

    def post(self, url, data=None, timeout=None):
        self.chamadas.append(("POST", url, data or {}))
        return self._proxima()

    def get(self, url, params=None, timeout=None):
        self.chamadas.append(("GET", url, params or {}))
        return self._proxima()

    def _proxima(self):
        if not self.respostas:
            raise AssertionError("chamada inesperada a API")
        return self.respostas.pop(0)


def cliente(respostas):
    return instagram.ClienteInstagram(
        usuario_id="17841400000000000",
        token="TOKEN_FALSO",
        sessao=SessaoFalsa(respostas),
    )


def test_criar_container_envia_url_e_legenda():
    c = cliente([RespostaFalsa({"id": "CONTAINER123"})])

    creation_id = c.criar_container("https://cdn.exemplo/post.jpg", "Minha legenda")

    assert creation_id == "CONTAINER123"
    metodo, url, dados = c.sessao.chamadas[0]
    assert metodo == "POST"
    assert "17841400000000000/media" in url
    assert dados["image_url"] == "https://cdn.exemplo/post.jpg"
    assert dados["caption"] == "Minha legenda"


def test_publicar_container_devolve_id_da_media():
    c = cliente([RespostaFalsa({"id": "MEDIA999"})])

    assert c.publicar_container("CONTAINER123") == "MEDIA999"
    _, url, dados = c.sessao.chamadas[0]
    assert "media_publish" in url
    assert dados["creation_id"] == "CONTAINER123"


def test_fluxo_completo_cria_e_publica():
    c = cliente(
        [
            RespostaFalsa({"id": "CONTAINER123"}),
            RespostaFalsa({"status_code": "FINISHED"}),
            RespostaFalsa({"id": "MEDIA999"}),
        ]
    )

    resultado = c.publicar("https://cdn.exemplo/post.jpg", "Legenda")

    assert resultado == {"creation_id": "CONTAINER123", "media_id": "MEDIA999"}


def test_container_existente_e_reaproveitado_para_nao_duplicar_post():
    c = cliente([RespostaFalsa({"status_code": "FINISHED"}), RespostaFalsa({"id": "MEDIA999"})])

    resultado = c.publicar(
        "https://cdn.exemplo/post.jpg", "Legenda", creation_id="CONTAINER_ANTIGO"
    )

    assert resultado["creation_id"] == "CONTAINER_ANTIGO"
    assert all("media_publish" in ch[1] or "?fields=status_code" in ch[1] or "status_code" in str(ch[2]) for ch in c.sessao.chamadas)
    assert not any(ch[2].get("image_url") for ch in c.sessao.chamadas)


def test_container_ainda_processando_espera_antes_de_publicar():
    c = cliente(
        [
            RespostaFalsa({"id": "C1"}),
            RespostaFalsa({"status_code": "IN_PROGRESS"}),
            RespostaFalsa({"status_code": "FINISHED"}),
            RespostaFalsa({"id": "MEDIA999"}),
        ]
    )

    resultado = c.publicar("https://cdn.exemplo/post.jpg", "Legenda", espera=0)

    assert resultado["media_id"] == "MEDIA999"


def test_container_com_erro_no_processamento_interrompe():
    c = cliente([RespostaFalsa({"id": "C1"}), RespostaFalsa({"status_code": "ERROR"})])

    with pytest.raises(instagram.FalhaNaPublicacao):
        c.publicar("https://cdn.exemplo/post.jpg", "Legenda", espera=0)


def test_token_expirado_levanta_erro_especifico_e_nao_generico():
    erro = {
        "error": {
            "message": "Error validating access token: Session has expired",
            "code": 190,
        }
    }
    c = cliente([RespostaFalsa(erro, status=400)])

    with pytest.raises(instagram.TokenExpirado):
        c.criar_container("https://cdn.exemplo/post.jpg", "Legenda")


def test_erro_generico_da_api_vira_falha_na_publicacao_com_mensagem():
    erro = {"error": {"message": "Media aspect ratio nao suportado", "code": 36001}}
    c = cliente([RespostaFalsa(erro, status=400)])

    with pytest.raises(instagram.FalhaNaPublicacao) as exc:
        c.criar_container("https://cdn.exemplo/post.jpg", "Legenda")

    assert "aspect ratio" in str(exc.value)


def test_dias_restantes_do_token_e_calculado_a_partir_da_expiracao():
    import time

    daqui_10_dias = int(time.time()) + 10 * 86400
    c = cliente([RespostaFalsa({"data": {"expires_at": daqui_10_dias, "is_valid": True}})])

    assert c.dias_restantes_do_token() == 10


def test_token_invalido_reporta_zero_dias():
    c = cliente([RespostaFalsa({"data": {"is_valid": False, "expires_at": 0}})])

    assert c.dias_restantes_do_token() == 0
