"""Monta a imagem do post: fundo desenhado no Canva + texto escrito por codigo.

O texto nunca e pedido a um gerador de imagem. Geradores ainda deformam letras
e inventam palavras; escrever por codigo garante que nenhum post va ao ar com
uma palavra torta.
"""

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

LARGURA, ALTURA = 1080, 1350  # 4:5, dentro da faixa aceita pelo Instagram
MARGEM = 90
# Maior que a lateral: a baseline da ultima linha nao inclui os descendentes,
# entao uma margem igual a lateral parece menor do que e.
MARGEM_INFERIOR = 140
LARGURA_TEXTO = LARGURA - 2 * MARGEM
ALTURA_TEXTO = 640

TAMANHO_ETIQUETA = 30
TAMANHO_TITULO = 76
TAMANHO_RODAPE = 34

COR_TEXTO = "#FFFFFF"
COR_APOIO = "#A8A8B8"
COR_ACENTO = "#7C5CFF"
COR_VEU = (18, 18, 26)

EXTENSOES = (".jpg", ".jpeg", ".png", ".webp")

# Preferencia de fontes: as do projeto primeiro, depois as do sistema.
CANDIDATAS_TITULO = (
    "midia/fontes/Inter-Bold.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)
CANDIDATAS_APOIO = (
    "midia/fontes/Inter-Regular.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


class TextoNaoCabe(Exception):
    """O titulo excede a area segura da imagem."""


class SemFundos(Exception):
    """A pasta de fundos esta vazia."""


def carregar_fonte(tamanho, negrito=True):
    candidatas = CANDIDATAS_TITULO if negrito else CANDIDATAS_APOIO
    for caminho in candidatas:
        if Path(caminho).exists():
            return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default(size=tamanho)


def largura_do_texto(texto, fonte):
    esquerda, _, direita, _ = fonte.getbbox(texto)
    return direita - esquerda


def altura_da_linha(fonte):
    _, topo, _, base = fonte.getbbox("Ag")
    return base - topo


def quebrar_texto(texto, fonte, largura_max):
    """Quebra o texto em linhas que cabem em largura_max.

    Uma palavra sozinha maior que a largura vira sua propria linha em vez de
    ser cortada no meio: melhor um transbordo visivel do que uma palavra
    mutilada.
    """
    palavras = texto.split()
    if not palavras:
        return []

    linhas = []
    atual = palavras[0]
    for palavra in palavras[1:]:
        tentativa = f"{atual} {palavra}"
        if largura_do_texto(tentativa, fonte) <= largura_max:
            atual = tentativa
        else:
            linhas.append(atual)
            atual = palavra
    linhas.append(atual)
    return linhas


def sortear_fundo(pasta):
    pasta = Path(pasta)
    arquivos = sorted(
        p for p in pasta.glob("*") if p.suffix.lower() in EXTENSOES and p.is_file()
    )
    if not arquivos:
        raise SemFundos(
            f"Nenhum fundo em {pasta}. Exporte seus fundos do Canva "
            f"(1080x1350, JPEG) para essa pasta."
        )
    return random.choice(arquivos)


def _reenquadrar(imagem):
    """Recorta e redimensiona para 1080x1350 preservando o centro."""
    proporcao_alvo = LARGURA / ALTURA
    proporcao = imagem.width / imagem.height

    if proporcao > proporcao_alvo:
        nova_largura = int(imagem.height * proporcao_alvo)
        deslocamento = (imagem.width - nova_largura) // 2
        imagem = imagem.crop((deslocamento, 0, deslocamento + nova_largura, imagem.height))
    elif proporcao < proporcao_alvo:
        nova_altura = int(imagem.width / proporcao_alvo)
        deslocamento = (imagem.height - nova_altura) // 2
        imagem = imagem.crop((0, deslocamento, imagem.width, deslocamento + nova_altura))

    return imagem.resize((LARGURA, ALTURA), Image.LANCZOS)


def _aplicar_veu(imagem, forca=170):
    """Escurece a metade inferior para o texto ter contraste em qualquer fundo."""
    veu = Image.new("RGBA", (LARGURA, ALTURA), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(veu)
    inicio = int(ALTURA * 0.38)
    passos = ALTURA - inicio
    for i in range(passos):
        alpha = int(forca * (i / passos) ** 0.85)
        desenho.line([(0, inicio + i), (LARGURA, inicio + i)], fill=(*COR_VEU, alpha))
    return Image.alpha_composite(imagem.convert("RGBA"), veu)


def gerar(titulo, fundo, destino, etiqueta="IA NO DIA A DIA", rodape=None, veu=True):
    """Monta o card e grava como JPEG. Devolve o caminho gerado."""
    if not titulo or not titulo.strip():
        raise ValueError("o titulo do card nao pode ser vazio")

    fundo = Path(fundo)
    if not fundo.exists():
        raise FileNotFoundError(f"fundo nao encontrado: {fundo}")

    fonte_titulo = carregar_fonte(TAMANHO_TITULO, negrito=True)
    linhas = quebrar_texto(titulo.strip(), fonte_titulo, LARGURA_TEXTO)

    espacamento = int(TAMANHO_TITULO * 1.22)
    altura_bloco = espacamento * len(linhas)
    if altura_bloco > ALTURA_TEXTO:
        raise TextoNaoCabe(
            f"o titulo ocupa {altura_bloco}px, acima do limite de {ALTURA_TEXTO}px "
            f"({len(linhas)} linhas). Use uma frase mais curta."
        )

    with Image.open(fundo) as original:
        imagem = _reenquadrar(original.convert("RGB"))

    imagem = _aplicar_veu(imagem) if veu else imagem.convert("RGBA")
    desenho = ImageDraw.Draw(imagem)

    base_rodape = ALTURA - MARGEM_INFERIOR
    if rodape:
        fonte_rodape = carregar_fonte(TAMANHO_RODAPE, negrito=False)
        desenho.text(
            (MARGEM, base_rodape),
            rodape,
            font=fonte_rodape,
            fill=COR_APOIO,
            anchor="ls",
        )
        base_rodape -= int(TAMANHO_RODAPE * 2.0)

    y = base_rodape
    for linha in reversed(linhas):
        desenho.text((MARGEM, y), linha, font=fonte_titulo, fill=COR_TEXTO, anchor="ls")
        y -= espacamento

    if etiqueta:
        fonte_etiqueta = carregar_fonte(TAMANHO_ETIQUETA, negrito=True)
        topo_etiqueta = y - int(TAMANHO_TITULO * 0.9)
        desenho.text(
            (MARGEM, topo_etiqueta),
            etiqueta,
            font=fonte_etiqueta,
            fill=COR_ACENTO,
            anchor="ls",
        )

    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    imagem.convert("RGB").save(destino, "JPEG", quality=92, optimize=True)
    return destino
