import pytest
from PIL import Image

from postagem_instagram.gerador import card

LARGURA, ALTURA = 1080, 1350


@pytest.fixture
def fundo(tmp_path):
    caminho = tmp_path / "fundo.jpg"
    Image.new("RGB", (LARGURA, ALTURA), "#12121A").save(caminho, "JPEG")
    return caminho


def test_gera_jpeg_no_tamanho_exigido(fundo, tmp_path):
    destino = tmp_path / "post.jpg"

    card.gerar("Tres horas por semana lendo e-mail", fundo, destino)

    with Image.open(destino) as img:
        assert img.format == "JPEG"
        assert img.size == (LARGURA, ALTURA)
        assert img.mode == "RGB"


def test_proporcao_fica_dentro_da_faixa_aceita_pelo_instagram(fundo, tmp_path):
    destino = tmp_path / "post.jpg"

    card.gerar("Titulo", fundo, destino)

    with Image.open(destino) as img:
        proporcao = img.width / img.height
    assert 0.8 <= proporcao <= 1.91


def test_fundo_de_tamanho_diferente_e_reenquadrado(tmp_path):
    origem = tmp_path / "quadrado.jpg"
    Image.new("RGB", (2000, 2000), "#12121A").save(origem, "JPEG")
    destino = tmp_path / "post.jpg"

    card.gerar("Titulo", origem, destino)

    with Image.open(destino) as img:
        assert img.size == (LARGURA, ALTURA)


def test_titulo_longo_quebra_em_varias_linhas(fundo):
    fonte = card.carregar_fonte(card.TAMANHO_TITULO)
    texto = "Voce perde tres horas por semana lendo e-mail e nem percebe isso"

    linhas = card.quebrar_texto(texto, fonte, card.LARGURA_TEXTO)

    assert len(linhas) > 1
    assert " ".join(linhas) == texto


def test_nenhuma_linha_ultrapassa_a_largura_segura():
    fonte = card.carregar_fonte(card.TAMANHO_TITULO)
    texto = "Automatize o resumo das suas reunioes e recupere horas do seu mes"

    for linha in card.quebrar_texto(texto, fonte, card.LARGURA_TEXTO):
        assert card.largura_do_texto(linha, fonte) <= card.LARGURA_TEXTO


def test_palavra_unica_gigante_nao_trava_a_quebra():
    fonte = card.carregar_fonte(card.TAMANHO_TITULO)

    linhas = card.quebrar_texto("A" * 200, fonte, card.LARGURA_TEXTO)

    assert len(linhas) == 1


def test_titulo_que_nao_cabe_na_area_segura_e_rejeitado(fundo, tmp_path):
    texto_absurdo = "palavra " * 200

    with pytest.raises(card.TextoNaoCabe):
        card.gerar(texto_absurdo, fundo, tmp_path / "post.jpg")


def test_fundo_inexistente_da_erro_explicito(tmp_path):
    with pytest.raises(FileNotFoundError):
        card.gerar("Titulo", tmp_path / "nao_existe.jpg", tmp_path / "post.jpg")


def test_titulo_vazio_e_rejeitado(fundo, tmp_path):
    with pytest.raises(ValueError):
        card.gerar("   ", fundo, tmp_path / "post.jpg")


def test_sortear_fundo_escolhe_dentre_os_arquivos_da_pasta(tmp_path):
    for nome in ("a.jpg", "b.jpg", "c.png"):
        Image.new("RGB", (LARGURA, ALTURA), "#12121A").save(tmp_path / nome)

    escolhido = card.sortear_fundo(tmp_path)

    assert escolhido.parent == tmp_path
    assert escolhido.suffix in {".jpg", ".png"}


def test_sortear_fundo_sem_arquivos_da_erro_com_instrucao(tmp_path):
    with pytest.raises(card.SemFundos) as exc:
        card.sortear_fundo(tmp_path)

    assert str(tmp_path) in str(exc.value)
