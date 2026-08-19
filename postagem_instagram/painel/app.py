"""Painel de aprovacao. Nenhum post vai ao ar sem passar por aqui."""

from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from postagem_instagram import agendador, banco, config, instagram
from postagem_instagram.gerador import card

app = FastAPI(title="Postagem Instagram")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def conexao():
    conn = banco.conectar(config.CAMINHO_BANCO)
    banco.criar_esquema(conn)
    return conn


def aviso_do_token():
    """Avisa antes de o token expirar, para a automacao nao parar sozinha."""
    try:
        chaves = config.exigir_para_publicar()
    except config.ConfiguracaoIncompleta:
        return "Credenciais da Meta ainda nao configuradas: da para aprovar, mas nao publicar."

    try:
        cliente = instagram.ClienteInstagram(
            usuario_id=chaves["ig_user_id"], token=chaves["ig_access_token"]
        )
        dias = cliente.dias_restantes_do_token()
    except Exception as erro:
        return f"Nao consegui verificar o token: {erro}"

    if dias == 0:
        return "O token da Meta expirou. Renove-o antes de publicar."
    if dias <= config.DIAS_DE_AVISO_DO_TOKEN:
        return f"O token da Meta expira em {dias} dias. Renove-o."
    return None


@app.get("/")
def inicio(request: Request):
    conn = conexao()
    contexto = {
        "rascunhos": banco.listar_posts(conn, status=banco.RASCUNHO),
        "aprovados": banco.listar_posts(conn, status=banco.APROVADO),
        "erros": banco.listar_posts(conn, status=banco.ERRO),
        "publicados": banco.listar_posts(conn, status=banco.PUBLICADO, limite=10),
        "aviso": aviso_do_token(),
    }
    conn.close()
    return templates.TemplateResponse(request, "inicio.html", contexto)


@app.get("/imagem/{post_id}")
def imagem(post_id: int):
    conn = conexao()
    post = banco.obter_post(conn, post_id)
    conn.close()
    if not post or not Path(post["imagem"]).exists():
        return RedirectResponse("/", status_code=303)
    return FileResponse(post["imagem"], media_type="image/jpeg")


@app.post("/aprovar/{post_id}")
def aprovar(post_id: int):
    conn = conexao()
    banco.mudar_status(conn, post_id, banco.APROVADO)
    conn.close()
    return RedirectResponse("/", status_code=303)


@app.post("/recusar/{post_id}")
def recusar(post_id: int):
    conn = conexao()
    banco.mudar_status(conn, post_id, banco.RECUSADO)
    conn.close()
    return RedirectResponse("/", status_code=303)


@app.post("/editar/{post_id}")
def editar(post_id: int, titulo_card: str = Form(...), legenda: str = Form(...)):
    """Salva as edicoes. Se o titulo mudou, redesenha a imagem."""
    conn = conexao()
    post = banco.obter_post(conn, post_id)

    if post and titulo_card.strip() and titulo_card.strip() != post["titulo_card"]:
        try:
            fundo = card.sortear_fundo(config.PASTA_FUNDOS)
            card.gerar(titulo_card.strip(), fundo, post["imagem"])
        except (card.TextoNaoCabe, card.SemFundos) as erro:
            conn.execute("UPDATE posts SET erro = ? WHERE id = ?", (str(erro), post_id))
            conn.commit()
            conn.close()
            return RedirectResponse("/", status_code=303)

    conn.execute(
        "UPDATE posts SET titulo_card = ?, legenda = ?, erro = NULL WHERE id = ?",
        (titulo_card.strip(), legenda.strip(), post_id),
    )
    conn.commit()
    conn.close()
    return RedirectResponse("/", status_code=303)


@app.post("/reprocessar/{post_id}")
def reprocessar(post_id: int):
    conn = conexao()
    banco.mudar_status(conn, post_id, banco.APROVADO)
    conn.close()
    return RedirectResponse("/", status_code=303)


@app.post("/publicar/{post_id}")
def publicar(post_id: int):
    conn = conexao()
    try:
        cliente = agendador._cliente_ig()
        agendador.publicar_post(conn, post_id, cliente)
    except Exception as erro:
        conn.execute("UPDATE posts SET erro = ? WHERE id = ?", (str(erro), post_id))
        conn.commit()
    conn.close()
    return RedirectResponse("/", status_code=303)


def main():
    import uvicorn

    config.preparar_pastas()
    print("Painel em http://127.0.0.1:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
