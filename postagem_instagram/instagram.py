"""Publicacao pela Instagram Graph API oficial.

A publicacao tem duas etapas: cria-se um container com a imagem e a legenda,
espera-se a Meta processar, e so entao publica-se. O creation_id do container
e guardado no banco para que uma nova tentativa reaproveite o container em vez
de criar outro - e assim nao gere post duplicado no perfil.
"""

import time

import requests

VERSAO_API = "v21.0"
BASE = f"https://graph.facebook.com/{VERSAO_API}"

CODIGO_TOKEN_INVALIDO = 190
TEMPO_LIMITE = 60
TENTATIVAS_DE_STATUS = 12


class ErroDoInstagram(Exception):
    """Base para as falhas vindas da API."""


class TokenExpirado(ErroDoInstagram):
    """O token de acesso expirou ou foi revogado."""


class FalhaNaPublicacao(ErroDoInstagram):
    """A API recusou a operacao."""


class ClienteInstagram:
    def __init__(self, usuario_id, token, sessao=None):
        self.usuario_id = usuario_id
        self.token = token
        self.sessao = sessao or requests.Session()

    def _verificar(self, resposta):
        dados = resposta.json()
        if resposta.status_code == 200 and "error" not in dados:
            return dados

        erro = dados.get("error", {})
        mensagem = erro.get("message", "erro desconhecido da API")

        if erro.get("code") == CODIGO_TOKEN_INVALIDO:
            raise TokenExpirado(
                f"O token de acesso da Meta nao vale mais ({mensagem}). "
                f"Gere um novo token de longa duracao e atualize IG_ACCESS_TOKEN no .env."
            )

        raise FalhaNaPublicacao(mensagem)

    def criar_container(self, image_url, caption):
        resposta = self.sessao.post(
            f"{BASE}/{self.usuario_id}/media",
            data={
                "image_url": image_url,
                "caption": caption,
                "access_token": self.token,
            },
            timeout=TEMPO_LIMITE,
        )
        return self._verificar(resposta)["id"]

    def status_do_container(self, creation_id):
        resposta = self.sessao.get(
            f"{BASE}/{creation_id}",
            params={"fields": "status_code", "access_token": self.token},
            timeout=TEMPO_LIMITE,
        )
        return self._verificar(resposta).get("status_code", "IN_PROGRESS")

    def publicar_container(self, creation_id):
        resposta = self.sessao.post(
            f"{BASE}/{self.usuario_id}/media_publish",
            data={"creation_id": creation_id, "access_token": self.token},
            timeout=TEMPO_LIMITE,
        )
        return self._verificar(resposta)["id"]

    def aguardar_container(self, creation_id, espera=3, tentativas=TENTATIVAS_DE_STATUS):
        for _ in range(tentativas):
            estado = self.status_do_container(creation_id)
            if estado == "FINISHED":
                return
            if estado in ("ERROR", "EXPIRED"):
                raise FalhaNaPublicacao(
                    f"a Meta nao conseguiu processar a imagem (status {estado}). "
                    f"Verifique se a URL e publica e se o arquivo e JPEG."
                )
            if espera:
                time.sleep(espera)
        raise FalhaNaPublicacao(
            f"o container {creation_id} nao ficou pronto a tempo; tente publicar de novo"
        )

    def publicar(self, image_url, caption, creation_id=None, espera=3):
        """Publica o post. Reaproveita creation_id se houver, evitando duplicata."""
        if creation_id is None:
            creation_id = self.criar_container(image_url, caption)

        self.aguardar_container(creation_id, espera=espera)
        media_id = self.publicar_container(creation_id)
        return {"creation_id": creation_id, "media_id": media_id}

    def dias_restantes_do_token(self):
        """Quantos dias faltam para o token expirar. Zero se ja nao vale."""
        resposta = self.sessao.get(
            f"{BASE}/debug_token",
            params={"input_token": self.token, "access_token": self.token},
            timeout=TEMPO_LIMITE,
        )
        dados = self._verificar(resposta).get("data", {})

        if not dados.get("is_valid"):
            return 0

        expira_em = dados.get("expires_at", 0)
        if not expira_em:  # 0 significa token sem prazo de validade
            return 999

        return max(0, round((expira_em - time.time()) / 86400))
