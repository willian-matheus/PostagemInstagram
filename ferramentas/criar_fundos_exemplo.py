"""Gera fundos de exemplo na paleta proposta.

Servem para o sistema rodar de ponta a ponta hoje. Quando os fundos do Canva
estiverem prontos, basta jogar os JPEGs em midia/fundos e apagar estes - o
codigo nao muda.
"""

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

LARGURA, ALTURA = 1080, 1350

FUNDO = (18, 18, 26)
VARIACOES = [
    ("violeta", (124, 92, 255)),
    ("indigo", (79, 70, 200)),
    ("menta", (52, 211, 153)),
    ("ardosia", (71, 85, 120)),
    ("ameixa", (139, 74, 168)),
]


def _mistura(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def gerar_fundo(destino, acento, semente):
    imagem = Image.new("RGB", (LARGURA, ALTURA), FUNDO)
    desenho = ImageDraw.Draw(imagem, "RGBA")

    # Brilho suave no topo, onde nao ha texto.
    for y in range(0, int(ALTURA * 0.55)):
        t = 1 - (y / (ALTURA * 0.55))
        desenho.line([(0, y), (LARGURA, y)], fill=(*_mistura(FUNDO, acento, t * 0.35), 255))

    # Circulos concentricos: sugerem rede/conexao sem virar clipart de robo.
    centro = (LARGURA * 0.72, ALTURA * 0.24)
    for i in range(7):
        raio = 90 + i * 78
        alpha = max(0, 60 - i * 8)
        desenho.ellipse(
            [centro[0] - raio, centro[1] - raio, centro[0] + raio, centro[1] + raio],
            outline=(*acento, alpha),
            width=2,
        )

    # Pontos distribuidos em espiral, densidade decrescente.
    for i in range(1, 90):
        angulo = i * 0.6 + semente
        raio = 30 + i * 6.2
        x = centro[0] + math.cos(angulo) * raio
        y = centro[1] + math.sin(angulo) * raio * 0.85
        if 0 < x < LARGURA and 0 < y < ALTURA * 0.6:
            tamanho = max(2, 7 - i // 18)
            desenho.ellipse(
                [x - tamanho, y - tamanho, x + tamanho, y + tamanho],
                fill=(*acento, max(30, 190 - i * 2)),
            )

    imagem.save(destino, "JPEG", quality=92, optimize=True)
    return destino


def main():
    pasta = RAIZ / "midia" / "fundos"
    pasta.mkdir(parents=True, exist_ok=True)

    for indice, (nome, acento) in enumerate(VARIACOES):
        destino = pasta / f"exemplo-{nome}.jpg"
        gerar_fundo(destino, acento, semente=indice * 1.3)
        print(f"criado: {destino.name}")

    print(f"\n{len(VARIACOES)} fundos em {pasta}")
    print("Substitua pelos seus fundos do Canva quando quiser.")


if __name__ == "__main__":
    main()
