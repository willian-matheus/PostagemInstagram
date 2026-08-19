# PostagemInstagram

Automação de posts para Instagram sobre **IA aplicada ao cotidiano**.
A IA escreve a legenda, o código monta a imagem, e **nada vai ao ar sem a sua
aprovação** num painel web.

Publica pela API oficial da Meta — sem login e senha, sem risco de bloqueio.

```
pauta → legenda (IA) → card (fundo + texto) → rascunho
                                                  ↓
        publicado ← Instagram ← upload ← você aprova no painel
```

## Começando (sem precisar de credencial nenhuma)

```bash
.venv/Scripts/python.exe ferramentas/criar_fundos_exemplo.py
```

```bash
.venv/Scripts/python.exe ferramentas/criar_posts_exemplo.py
```

```bash
.venv/Scripts/python.exe -m postagem_instagram.painel.app
```

Abra <http://127.0.0.1:8000>. Você verá três rascunhos de exemplo com imagem,
legenda editável e os botões de aprovar e recusar.

## Uso no dia a dia

```bash
.venv/Scripts/python.exe -m postagem_instagram.agendador gerar -n 3
```

```bash
.venv/Scripts/python.exe -m postagem_instagram.agendador status
```

```bash
.venv/Scripts/python.exe -m postagem_instagram.agendador publicar
```

`gerar` cria rascunhos a partir das pautas. `publicar` envia tudo que você já
aprovou. Aprovar e editar é pelo painel.

## Configuração

Copie `.env.exemplo` para `.env` e preencha:

| Chave | Onde conseguir |
|---|---|
| `IG_USER_ID` | Meta for Developers, id da conta Instagram profissional |
| `IG_ACCESS_TOKEN` | Token de longa duração da Meta (vale 60 dias) |
| `ANTHROPIC_API_KEY` | console.anthropic.com |
| `CLOUDINARY_URL` | cloudinary.com, plano gratuito |

O `.env` nunca é versionado.

**O token da Meta expira em 60 dias.** O painel avisa quando faltarem 7 dias.
Sem renovar, a automação para sozinha.

## Imagens

Os fundos ficam em `midia/fundos/`. Desenhe os seus no Canva, exporte em
**1080x1350 JPEG** e jogue na pasta — o código sorteia um a cada post e escreve
o título por cima. Não é preciso mudar nada no código.

O texto nunca é gerado por IA dentro da imagem: geradores ainda deformam letras.
Escrever por código garante que nenhum post saia com uma palavra torta.

## Pautas

`pautas.md` é a fila de assuntos. Cada linha começando com `-` vira um post, na
ordem. Para adicionar, basta escrever mais linhas.

## Agendar no Windows

Agendador de Tarefas → Criar Tarefa Básica → diária → Iniciar um programa:

- Programa: `C:\Users\supweb15\Documents\GitHub\PostagemInstagram\.venv\Scripts\python.exe`
- Argumentos: `-m postagem_instagram.agendador gerar`
- Iniciar em: `C:\Users\supweb15\Documents\GitHub\PostagemInstagram`

Agende só o `gerar`. A publicação continua dependendo da sua aprovação.

## Testes

```bash
.venv/Scripts/python.exe -m pytest
```

## Estrutura

| Caminho | O que faz |
|---|---|
| `postagem_instagram/banco.py` | Persistência e transições de estado |
| `postagem_instagram/pautas.py` | Fila de assuntos |
| `postagem_instagram/gerador/legenda.py` | Texto do post via IA |
| `postagem_instagram/gerador/card.py` | Monta a imagem |
| `postagem_instagram/armazenamento.py` | Hospeda a imagem publicamente |
| `postagem_instagram/instagram.py` | API oficial da Meta |
| `postagem_instagram/agendador.py` | Orquestra e expõe os comandos |
| `postagem_instagram/painel/` | Painel web de aprovação |
| `docs/superpowers/specs/` | Documento de design |
