"""Gera o texto do post a partir de uma pauta, respeitando os limites do Instagram."""

import json
import re

LIMITE_CARACTERES = 2200
LIMITE_HASHTAGS = 30
LIMITE_TITULO_CARD = 90

CAMPOS_OBRIGATORIOS = ("titulo_card", "legenda", "hashtags")

MODELO = "claude-sonnet-5"

INSTRUCAO = """Você escreve posts de Instagram para um perfil sobre inteligência
artificial aplicada ao cotidiano. O público é formado por pessoas comuns, não
técnicas, que querem economizar tempo em tarefas do dia a dia.

Escreva um post sobre esta pauta: {pauta}

Estruture a legenda nesta ordem:
1. O problema concreto, em uma frase que a pessoa reconheça na própria rotina
2. Como a IA resolve
3. Qual ferramenta usar, pelo nome
4. Como funciona na prática, em passos curtos
5. O benefício real, com estimativa honesta de tempo economizado

Regras de tom:
- Português do Brasil, direto, sem jargão
- Acentuação e pontuação corretas, como neste enunciado
- Nada de promessa exagerada nem de tratar IA como mágica
- Diga onde ainda é preciso trabalho humano, quando for o caso
- Sem emoji

O campo titulo_card é a frase que aparece impressa na imagem: no máximo
{limite_titulo} caracteres, idealmente o problema em forma de impacto.

Responda somente com JSON válido neste formato, com os acentos escritos
diretamente no texto (UTF-8) — nunca use escapes \\uXXXX nem remova acentos:
{{"titulo_card": "...", "legenda": "...", "hashtags": ["...", "..."]}}

A legenda inteira, somada às hashtags, deve caber em {limite} caracteres.
Use entre 8 e 15 hashtags. Só nas hashtags os acentos e espaços são
removidos, por exigência do Instagram (#organizacaopessoal). O titulo_card
e a legenda mantêm a acentuação normal do português."""


class LegendaInvalida(Exception):
    """O texto gerado nao atende aos limites da plataforma."""


def normalizar_hashtags(hashtags):
    """Deixa tudo minusculo, com uma cerquilha so, sem espacos e sem repetidas."""
    resultado = []
    for bruta in hashtags:
        limpa = re.sub(r"[^0-9a-zA-Z]", "", str(bruta).replace("#", ""))
        if not limpa:
            continue
        etiqueta = f"#{limpa.lower()}"
        if etiqueta not in resultado:
            resultado.append(etiqueta)
    return resultado


def montar(corpo, hashtags):
    """Junta o corpo e as hashtags no texto final da publicacao."""
    corpo = corpo.strip()
    if not hashtags:
        return corpo
    return f"{corpo}\n\n{' '.join(hashtags)}"


def validar(corpo, hashtags):
    if not corpo or not corpo.strip():
        raise LegendaInvalida("a legenda nao pode ser vazia")

    if len(hashtags) > LIMITE_HASHTAGS:
        raise LegendaInvalida(
            f"{len(hashtags)} hashtags excedem o limite de {LIMITE_HASHTAGS} do Instagram"
        )

    total = len(montar(corpo, hashtags))
    if total > LIMITE_CARACTERES:
        raise LegendaInvalida(
            f"a legenda tem {total} caracteres, acima do limite de "
            f"{LIMITE_CARACTERES} do Instagram"
        )


def _extrair_json(bruto):
    texto = bruto.strip()
    texto = re.sub(r"^```(?:json)?\s*", "", texto)
    texto = re.sub(r"\s*```$", "", texto)

    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        pass

    achado = re.search(r"\{.*\}", texto, re.DOTALL)
    if not achado:
        raise LegendaInvalida(
            "a resposta da IA nao trouxe JSON reconhecivel: " + bruto[:120]
        )
    try:
        return json.loads(achado.group(0))
    except json.JSONDecodeError as erro:
        raise LegendaInvalida(f"JSON malformado na resposta da IA: {erro}") from erro


def interpretar(bruto):
    """Converte a resposta da IA em campos validados e prontos para uso."""
    dados = _extrair_json(bruto)

    if not isinstance(dados, dict):
        raise LegendaInvalida("a resposta da IA nao e um objeto JSON")

    faltando = [c for c in CAMPOS_OBRIGATORIOS if c not in dados]
    if faltando:
        raise LegendaInvalida(f"campos ausentes na resposta da IA: {faltando}")

    titulo = str(dados["titulo_card"]).strip()
    if not titulo:
        raise LegendaInvalida("titulo_card veio vazio")
    if len(titulo) > LIMITE_TITULO_CARD:
        raise LegendaInvalida(
            f"titulo_card tem {len(titulo)} caracteres, acima de "
            f"{LIMITE_TITULO_CARD}; nao caberia na imagem"
        )

    corpo = str(dados["legenda"]).strip()
    hashtags = normalizar_hashtags(dados["hashtags"] or [])
    validar(corpo, hashtags)

    return {
        "titulo_card": titulo,
        "legenda": corpo,
        "hashtags": hashtags,
        "texto_final": montar(corpo, hashtags),
    }


def texto_da_resposta(resposta):
    """Primeiro bloco de texto da resposta.

    O modelo pensa antes de responder, entao `content` costuma comecar com um
    bloco de raciocinio. Pegar `content[0]` as cegas quebra.
    """
    for bloco in resposta.content:
        if bloco.type == "text":
            return bloco.text
    raise LegendaInvalida(
        "a IA respondeu sem nenhum bloco de texto "
        f"(stop_reason={resposta.stop_reason})"
    )


def gerar(pauta, cliente):
    """Pede o post a IA e devolve os campos ja validados.

    `cliente` e um anthropic.Anthropic. Fica como parametro para que os testes
    nunca facam chamada real.
    """
    resposta = cliente.messages.create(
        model=MODELO,
        max_tokens=2000,
        messages=[
            {
                "role": "user",
                "content": INSTRUCAO.format(
                    pauta=pauta,
                    limite=LIMITE_CARACTERES,
                    limite_titulo=LIMITE_TITULO_CARD,
                ),
            }
        ],
    )
    return interpretar(texto_da_resposta(resposta))
