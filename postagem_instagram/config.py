"""Configuracao central: caminhos e credenciais, validados na inicializacao."""

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent

CAMINHO_BANCO = RAIZ / "postagem.db"
PASTA_FUNDOS = RAIZ / "midia" / "fundos"
PASTA_GERADOS = RAIZ / "midia" / "gerados"
ARQUIVO_PAUTAS = RAIZ / "pautas.md"

DIAS_DE_AVISO_DO_TOKEN = 7
LIMITE_DIARIO_DA_META = 25

load_dotenv(RAIZ / ".env")


class ConfiguracaoIncompleta(Exception):
    """Falta uma credencial necessaria para a operacao pedida."""


def ler(chave, obrigatoria=False):
    valor = os.getenv(chave, "").strip()
    if obrigatoria and not valor:
        raise ConfiguracaoIncompleta(
            f"{chave} nao esta definida no .env. "
            f"Veja .env.exemplo para o formato esperado."
        )
    return valor


def exigir_para_gerar():
    """Credenciais minimas para gerar posts (nao publica nada)."""
    return {"anthropic_api_key": ler("ANTHROPIC_API_KEY", obrigatoria=True)}


def exigir_para_publicar():
    """Credenciais minimas para publicar no Instagram."""
    return {
        "ig_user_id": ler("IG_USER_ID", obrigatoria=True),
        "ig_access_token": ler("IG_ACCESS_TOKEN", obrigatoria=True),
        "cloudinary_url": ler("CLOUDINARY_URL", obrigatoria=True),
    }


def preparar_pastas():
    PASTA_FUNDOS.mkdir(parents=True, exist_ok=True)
    PASTA_GERADOS.mkdir(parents=True, exist_ok=True)
