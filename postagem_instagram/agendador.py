"""Orquestra a geracao e a publicacao. Ponto de entrada da automacao.

Geracao e publicacao sao independentes de proposito: o agendador gera de
manha e a publicacao so acontece depois da aprovacao no painel. Se nada for
aprovado, nada vai ao ar.
"""

import argparse
import sys
from datetime import datetime

from postagem_instagram import armazenamento, banco, config, instagram, pautas
from postagem_instagram.gerador import card, legenda


def abrir_banco():
    conn = banco.conectar(config.CAMINHO_BANCO)
    banco.criar_esquema(conn)
    return conn


def carregar_pautas_iniciais(conn):
    """Importa pautas.md para o banco, se o arquivo existir."""
    if not config.ARQUIVO_PAUTAS.exists():
        return 0
    textos = pautas.ler_arquivo(config.ARQUIVO_PAUTAS)
    return pautas.importar(conn, textos, origem="inicial")


def gerar_post(conn, cliente_ia):
    """Gera um rascunho a partir da proxima pauta da fila."""
    pauta = pautas.proxima(conn)
    if pauta is None:
        raise RuntimeError(
            "A fila de pautas acabou. Adicione itens em pautas.md e rode "
            "'gerar' de novo, ou peca novas pautas a IA."
        )

    texto = legenda.gerar(pauta["texto"], cliente_ia)

    config.preparar_pastas()
    fundo = card.sortear_fundo(config.PASTA_FUNDOS)
    marca = datetime.now().strftime("%Y%m%d-%H%M%S")
    destino = config.PASTA_GERADOS / f"post-{marca}.jpg"
    card.gerar(texto["titulo_card"], fundo, destino)

    post_id = banco.criar_post(
        conn,
        pauta=pauta["texto"],
        titulo_card=texto["titulo_card"],
        legenda=texto["texto_final"],
        imagem=str(destino),
    )
    pautas.marcar_usada(conn, pauta["id"])
    return post_id


def publicar_post(conn, post_id, cliente_ig):
    """Sobe a imagem e publica. Reaproveita container em nova tentativa."""
    post = banco.obter_post(conn, post_id)
    if post is None:
        raise RuntimeError(f"post {post_id} nao existe")
    if post["status"] != banco.APROVADO:
        raise RuntimeError(
            f"o post {post_id} esta como '{post['status']}'; so publico o que foi aprovado"
        )

    if banco.publicados_ultimas_24h(conn) >= config.LIMITE_DIARIO_DA_META:
        raise RuntimeError(
            f"limite de {config.LIMITE_DIARIO_DA_META} publicacoes em 24h atingido; "
            f"a Meta recusaria o post. Tente mais tarde."
        )

    banco.mudar_status(conn, post_id, banco.PUBLICANDO)
    try:
        url = post["imagem_url"] or armazenamento.subir(post["imagem"])
        resultado = cliente_ig.publicar(
            url, post["legenda"], creation_id=post["ig_creation_id"]
        )
    except Exception as erro:
        banco.mudar_status(conn, post_id, banco.ERRO, erro=str(erro))
        raise

    banco.mudar_status(
        conn,
        post_id,
        banco.PUBLICADO,
        imagem_url=url,
        ig_creation_id=resultado["creation_id"],
        ig_media_id=resultado["media_id"],
    )
    return resultado["media_id"]


def publicar_aprovados(conn, cliente_ig):
    publicados = []
    for post in banco.listar_posts(conn, status=banco.APROVADO):
        publicados.append(publicar_post(conn, post["id"], cliente_ig))
    return publicados


def _cliente_ia():
    import anthropic

    chaves = config.exigir_para_gerar()
    return anthropic.Anthropic(api_key=chaves["anthropic_api_key"])


def _cliente_ig():
    chaves = config.exigir_para_publicar()
    return instagram.ClienteInstagram(
        usuario_id=chaves["ig_user_id"], token=chaves["ig_access_token"]
    )


def comando_gerar(args):
    conn = abrir_banco()
    novas = carregar_pautas_iniciais(conn)
    if novas:
        print(f"{novas} pautas importadas de pautas.md")

    cliente = _cliente_ia()
    for _ in range(args.quantidade):
        post_id = gerar_post(conn, cliente)
        post = banco.obter_post(conn, post_id)
        print(f"rascunho #{post_id}: {post['titulo_card']}")
    print(f"\nRestam {pautas.restantes(conn)} pautas na fila.")
    print("Abra o painel para aprovar: python -m postagem_instagram.painel.app")


def comando_publicar(args):
    conn = abrir_banco()
    cliente = _cliente_ig()

    dias = cliente.dias_restantes_do_token()
    if dias <= config.DIAS_DE_AVISO_DO_TOKEN:
        print(f"AVISO: o token da Meta expira em {dias} dias. Renove-o.")

    publicados = publicar_aprovados(conn, cliente)
    if not publicados:
        print("Nenhum post aprovado aguardando publicacao.")
    for media_id in publicados:
        print(f"publicado: {media_id}")


def comando_status(args):
    conn = abrir_banco()
    print(f"Pautas na fila: {pautas.restantes(conn)}")
    for estado in (banco.RASCUNHO, banco.APROVADO, banco.ERRO, banco.PUBLICADO):
        print(f"{estado:12} {len(banco.listar_posts(conn, status=estado))}")

    for post in banco.listar_posts(conn, status=banco.ERRO):
        print(f"  erro no #{post['id']}: {post['erro']}")


def principal(argv=None):
    parser = argparse.ArgumentParser(prog="postagem", description=__doc__)
    sub = parser.add_subparsers(dest="comando", required=True)

    p_gerar = sub.add_parser("gerar", help="gera rascunhos a partir das pautas")
    p_gerar.add_argument("-n", "--quantidade", type=int, default=1)
    p_gerar.set_defaults(funcao=comando_gerar)

    p_pub = sub.add_parser("publicar", help="publica tudo que foi aprovado")
    p_pub.set_defaults(funcao=comando_publicar)

    p_status = sub.add_parser("status", help="mostra a situacao da fila")
    p_status.set_defaults(funcao=comando_status)

    args = parser.parse_args(argv)
    try:
        args.funcao(args)
    except (config.ConfiguracaoIncompleta, card.SemFundos, RuntimeError) as erro:
        print(f"\n{erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
