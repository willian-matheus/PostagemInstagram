"""Sobe a imagem para um endereco publico.

A Meta busca o arquivo pela URL no momento da publicacao, entao uma imagem que
so existe no disco local nao serve. Toda a integracao esta atras da funcao
`subir`: trocar o Cloudinary por Supabase Storage ou S3 e reescrever este
arquivo, sem tocar no resto do sistema.
"""

from pathlib import Path

import cloudinary
import cloudinary.uploader

from postagem_instagram import config

PASTA_REMOTA = "postagem-instagram"


class FalhaNoUpload(Exception):
    """Nao foi possivel hospedar a imagem."""


def _configurar():
    url = config.ler("CLOUDINARY_URL", obrigatoria=True)
    cloudinary.config(cloudinary_url=url, secure=True)


def subir(caminho):
    """Envia o JPEG e devolve a URL publica."""
    caminho = Path(caminho)
    if not caminho.exists():
        raise FalhaNoUpload(f"arquivo nao encontrado: {caminho}")

    _configurar()
    try:
        resposta = cloudinary.uploader.upload(
            str(caminho),
            folder=PASTA_REMOTA,
            resource_type="image",
            format="jpg",
        )
    except Exception as erro:
        raise FalhaNoUpload(f"o upload falhou: {erro}") from erro

    url = resposta.get("secure_url")
    if not url:
        raise FalhaNoUpload("o servico nao devolveu a URL da imagem")
    return url
