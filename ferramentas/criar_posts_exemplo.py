"""Cria rascunhos de exemplo, sem chamar a IA nem o Instagram.

Serve para conhecer o painel antes de configurar qualquer credencial.
Os textos sao fixos: nada aqui representa a qualidade real da IA.
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from postagem_instagram import banco, config, pautas
from postagem_instagram.gerador import card, legenda

EXEMPLOS = [
    {
        "titulo_card": "Voce perde 3h por semana so lendo e-mail",
        "corpo": (
            "Voce abre a caixa de entrada de manha e, quando percebe, a manha acabou.\n\n"
            "A IA resolve a parte mecanica: le a thread inteira, entende o que estao "
            "pedindo e escreve um rascunho de resposta no seu tom.\n\n"
            "Ferramenta: Claude ou o Gmail com Gemini.\n\n"
            "Na pratica:\n"
            "1. Cole a thread e peca um rascunho\n"
            "2. Diga o tom que quer\n"
            "3. Revise antes de enviar\n\n"
            "O ganho fica entre 2 e 3 horas por semana para quem recebe muito e-mail. "
            "O que a IA nao faz e decidir o que responder: o contexto e a decisao "
            "continuam suas."
        ),
        "hashtags": ["ia", "produtividade", "email", "trabalho", "organizacao"],
    },
    {
        "titulo_card": "Seu contrato de 20 paginas em 2 minutos",
        "corpo": (
            "Ninguem le contrato inteiro. E ai voce assina no escuro.\n\n"
            "A IA le o documento e aponta prazos, multas, renovacao automatica e "
            "clausulas fora do padrao.\n\n"
            "Ferramenta: Claude, que aceita o PDF direto.\n\n"
            "Na pratica:\n"
            "1. Suba o arquivo\n"
            "2. Peca um resumo e a lista do que exige atencao\n"
            "3. Pergunte sobre os pontos que ficaram estranhos\n\n"
            "Economiza cerca de uma hora por contrato. Importante: isso reduz o risco "
            "de passar algo batido, mas nao substitui advogado em contrato de peso."
        ),
        "hashtags": ["ia", "contratos", "documentos", "juridico", "produtividade"],
    },
    {
        "titulo_card": "Pare de brigar com formula de planilha",
        "corpo": (
            "Voce sabe o que quer da planilha. So nao sabe escrever a formula.\n\n"
            "Descreva em portugues o que precisa e a IA devolve a formula pronta, "
            "explicando o que cada parte faz.\n\n"
            "Ferramenta: ChatGPT, Claude ou o Copilot do proprio Excel.\n\n"
            "Na pratica:\n"
            "1. Descreva as colunas que voce tem\n"
            "2. Diga o resultado que quer\n"
            "3. Cole a formula e confira num caso conhecido\n\n"
            "Poupa de 20 minutos a algumas horas, dependendo da planilha. Sempre "
            "teste com um caso cujo resultado voce ja sabe: formula errada tambem "
            "devolve numero."
        ),
        "hashtags": ["ia", "excel", "planilhas", "produtividade", "dados"],
    },
]


def main():
    config.preparar_pastas()

    try:
        fundo = card.sortear_fundo(config.PASTA_FUNDOS)
    except card.SemFundos:
        print("Rode antes: python ferramentas/criar_fundos_exemplo.py")
        return 1

    conn = banco.conectar(config.CAMINHO_BANCO)
    banco.criar_esquema(conn)

    importadas = pautas.importar(conn, pautas.ler_arquivo(config.ARQUIVO_PAUTAS))
    if importadas:
        print(f"{importadas} pautas importadas de pautas.md")

    for indice, exemplo in enumerate(EXEMPLOS, start=1):
        hashtags = legenda.normalizar_hashtags(exemplo["hashtags"])
        legenda.validar(exemplo["corpo"], hashtags)

        destino = config.PASTA_GERADOS / f"exemplo-{indice}.jpg"
        card.gerar(exemplo["titulo_card"], card.sortear_fundo(config.PASTA_FUNDOS), destino)

        post_id = banco.criar_post(
            conn,
            pauta="exemplo para conhecer o painel",
            titulo_card=exemplo["titulo_card"],
            legenda=legenda.montar(exemplo["corpo"], hashtags),
            imagem=str(destino),
        )
        print(f"rascunho #{post_id}: {exemplo['titulo_card']}")

    conn.close()
    print("\nAbra o painel: python -m postagem_instagram.painel.app")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
