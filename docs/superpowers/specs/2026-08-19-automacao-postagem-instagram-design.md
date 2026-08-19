# Automação de postagem no Instagram — Design

**Data:** 2026-08-19
**Status:** Aprovado para planejamento

## Objetivo

Publicar automaticamente no Instagram posts educativos sobre **IA aplicada ao cotidiano**, com conteúdo gerado por IA e aprovação humana antes de cada publicação.

O sistema roda na máquina Windows do usuário, gera os posts, aguarda aprovação num painel web e publica pela API oficial da Meta.

## Decisões tomadas

| Decisão | Escolha | Motivo |
|---|---|---|
| Integração | Instagram Graph API oficial | Não usa senha, não viola os Termos, não é bloqueada |
| Conta | Comercial/Criador | Requisito da API de publicação |
| Legenda | Gerada por IA | Volume e consistência |
| Imagem | Fundo desenhado no Canva + texto por código | Qualidade garantida, custo zero por post |
| Aprovação | Painel web, obrigatória | Nenhum post vai ao ar sem revisão |
| Stack | Python + FastAPI + SQLite | Simples, sem build de frontend, fácil de migrar para nuvem |
| Execução | Local (Windows), agendada | Sem custo de servidor |

### Por que não usar login e senha

Automação por navegador (Selenium, instagrapi) viola os Termos de Uso do Instagram e é detectada por padrão de comportamento. Consequências reais: bloqueio temporário, exigência de verificação e banimento em reincidência. A API oficial autentica por token e é estável.

**As credenciais `user`/`Senha` presentes no `.env` inicial não são usadas por este sistema e devem ser removidas do arquivo.**

### Por que não usar a API do Canva

A API de *Autofill* do Canva — única que preencheria templates programaticamente — exige plano **Canva Enterprise** (times de 30+, preço sob consulta). Planos Pro e Teams só conseguem ler templates, não preenchê-los.

O Canva entra no fluxo onde é insubstituível: **desenhar os fundos**. Exportados como JPEG para uma pasta, servem de base para todos os posts. O código apenas sobrepõe o texto. O usuário troca o visual jogando arquivos novos na pasta, sem tocar em código.

### Por que o texto não é gerado dentro da imagem por IA

Geradores de imagem ainda deformam letras e inventam palavras. Todo texto é desenhado por código sobre o fundo, garantindo que nenhum post saia com uma palavra deformada no perfil.

## Arquitetura

```
Agendador do Windows
        |
        v
   [gerador] pauta -> legenda (IA) + card (fundo Canva + texto)
        |
        v
   rascunho no SQLite  -->  [painel web]  aprovar / editar / recusar
                                   |
                                   v
                          [armazenamento] sobe JPEG -> URL publica
                                   |
                                   v
                          [instagram] cria container -> publica
                                   |
                                   v
                             marca publicado
```

Geração e publicação são **independentes**. O agendador gera; a publicação só ocorre após aprovação. Se nada for aprovado, nada é publicado — falha em segurança.

### Módulos

| Módulo | Responsabilidade | Depende de |
|---|---|---|
| `config` | Carrega `.env` e `config.toml`; valida na inicialização | — |
| `pautas` | Fila de assuntos; entrega a próxima não usada | — |
| `gerador/legenda` | Pauta -> título do card, legenda e hashtags | config |
| `gerador/card` | Fundo + título -> JPEG pronto para publicação | config |
| `armazenamento` | Sobe JPEG, devolve URL pública | config |
| `instagram` | Graph API: container, publicação, validação de token | armazenamento |
| `banco` | Persistência e transições de estado | — |
| `painel` | FastAPI: listar, aprovar, editar, recusar | banco |
| `agendador` | Orquestra geração e publicação | todos |

Cada módulo é testável isoladamente: dá para gerar posts sem tocar no Instagram, e testar publicação com imagem fixa sem gastar IA.

### Estrutura de arquivos

```
postagem_instagram/
├── config.py
├── banco.py
├── pautas.py
├── gerador/
│   ├── legenda.py
│   └── card.py
├── armazenamento.py
├── instagram.py
├── agendador.py
└── painel/
    ├── app.py
    └── templates/
midia/
├── fundos/          # JPEGs exportados do Canva
└── gerados/         # posts prontos
config.toml
pautas.md
testes/
```

## Modelo de dados (SQLite)

**posts**

| Campo | Tipo | Nota |
|---|---|---|
| `id` | INTEGER PK | |
| `pauta` | TEXT | assunto de origem |
| `titulo_card` | TEXT | frase impressa na imagem |
| `legenda` | TEXT | texto da publicação |
| `imagem` | TEXT | caminho local do JPEG |
| `imagem_url` | TEXT | URL pública após upload |
| `status` | TEXT | ver ciclo de vida |
| `ig_creation_id` | TEXT | container da Meta, para idempotência |
| `ig_media_id` | TEXT | id do post publicado |
| `erro` | TEXT | última mensagem de falha |
| `criado_em` | TIMESTAMP | |
| `publicado_em` | TIMESTAMP | |

**pautas**: `id`, `texto`, `usada` (BOOLEAN), `criada_em`, `origem` (`inicial` ou `ia`).

### Ciclo de vida

```
rascunho -> aprovado -> publicando -> publicado
    |           |            |
 recusado     erro <---------+
```

Transições válidas são as únicas permitidas pelo módulo `banco`. Qualquer tentativa de transição inválida levanta exceção — o estado do sistema nunca fica ambíguo.

## Conteúdo

### Nicho

IA aplicada ao cotidiano: cada post ensina um caso prático em que uma pessoa comum economiza tempo usando IA.

### Estrutura da legenda

```
Problema -> Solução com IA -> Ferramenta -> Como funciona -> Benefício
```

Limites da plataforma respeitados na geração: **2.200 caracteres** e no máximo **30 hashtags**.

### Fila de pautas

`pautas.md` guarda a lista de assuntos. A carga inicial será derivada do prompt-mestre fornecido pelo usuário, que define as áreas a cobrir (trabalho, estudos, organização pessoal, e-mails, WhatsApp, agenda, tarefas repetitivas, documentos, planilhas, pesquisa, criação de conteúdo, redes sociais, atendimento, finanças, compras, planejamento, comunicação, programação, marketing e automação de processos) e o formato de cada caso: `Problema → Solução com IA → Ferramenta → Como funciona → Benefício`.

Na Fase 1, esse prompt é executado uma vez para produzir os ~20 primeiros casos, que o usuário revisa e aprova como fila inicial.

Quando a fila se esgota, a IA propõe novas pautas a partir do nicho. Essas entram como **pautas pendentes de aprovação** — antes de virarem post. O controle editorial permanece com o usuário.

## Identidade visual proposta

O usuário pediu uma proposta. Ela é ponto de partida, ajustável no Canva sem alterar código.

**Paleta**

| Uso | Cor |
|---|---|
| Fundo | `#12121A` |
| Acento principal | `#7C5CFF` (violeta) |
| Acento secundário | `#34D399` (verde — ganho, economia) |
| Texto principal | `#FFFFFF` |
| Texto de apoio | `#A8A8B8` |

Violeta em vez do ciano-neon típico do nicho: diferencia no feed sem parecer genérico.

**Tipografia:** Inter (Google Fonts, livre). Título 700, apoio 400.

**Formato:** 1080 x 1350 px (4:5). Ocupa mais área vertical no feed que o quadrado, sem sair da faixa aceita pela API.

## Credenciais

`.env` (nunca versionado — já protegido pelo `.gitignore`):

```
IG_USER_ID=
IG_ACCESS_TOKEN=
ANTHROPIC_API_KEY=
CLOUDINARY_URL=
```

Um `.env.exemplo` versionado documenta as chaves sem valores.

### Provedor de storage

**Cloudinary**, decidido. Plano gratuito com folga para o volume previsto (um
post por dia), entrega a URL pública direto na resposta do upload e tem SDK
Python oficial. O módulo `armazenamento` expõe uma única função
(`subir(caminho) -> url`), então trocar por Supabase Storage ou S3 depois é
reescrever um arquivo, sem tocar no resto.

### Token da Meta

O token de longa duração **expira em 60 dias**. O sistema:

- Verifica a validade na inicialização e antes de cada publicação
- Exibe aviso no painel quando faltarem menos de 7 dias
- Oferece comando de renovação

Sem isso a automação para silenciosamente e a falha só é percebida depois.

## Tratamento de erros

| Falha | Comportamento |
|---|---|
| Geração de IA | Post vai a `erro` com a mensagem; reprocessável pelo painel |
| Upload da imagem | Post permanece `aprovado`; nova tentativa reenvia |
| Publicação | Reaproveita o `ig_creation_id` salvo em vez de criar outro container — **evita post duplicado no perfil** |
| Token expirado | Mensagem explícita no painel, não erro genérico |
| Limite de 25 posts/24h | Agendador respeita o teto e adia |
| Fundos ausentes | Falha na inicialização com instrução clara |

## Requisitos técnicos da API

- Imagem em **URL pública** no momento da publicação (a Meta busca o arquivo)
- Formato **JPEG** — PNG e WebP são rejeitados
- Proporção entre 4:5 e 1.91:1
- Publicação em duas etapas: cria container, depois publica

Como o sistema roda localmente, o upload para storage público é obrigatório — não há como contornar.

## Testes

Escritos antes do código (TDD). Prioridade:

1. **card** — gera JPEG na proporção correta; quebra linha sem estourar a imagem; título longo não vaza da área segura
2. **legenda** — respeita 2.200 caracteres e 30 hashtags
3. **banco** — transições de estado válidas; transições inválidas levantam erro
4. **instagram** — fluxo container/publicação com API simulada, incluindo caminhos de falha e reaproveitamento de container
5. **pautas** — não repete pauta já usada

Nenhum teste faz chamada real ao Instagram ou à IA.

## Fases de entrega

Cada fase termina com resultado visível.

1. **Fundação** — config, banco, pautas, card com fundo de exemplo → *abre um JPEG pronto*
2. **IA** — legenda real a partir da pauta → *lê o texto que iria ao ar*
3. **Publicação** — storage + Graph API → *primeiro post real no perfil*
4. **Painel** — aprovar, editar, recusar → *fluxo completo pela tela*
5. **Agendamento** — Agendador de Tarefas do Windows → *roda sozinho*

Fases 1 e 2 não exigem credenciais da Meta e podem começar imediatamente, enquanto o app na Meta é configurado.

## Custos

| Item | Custo |
|---|---|
| App Meta for Developers | Grátis (modo desenvolvimento publica na própria conta, sem App Review) |
| IA para legenda | ~R$ 0,05 por post |
| Imagem | R$ 0 (fundos do Canva) |
| Storage público | Grátis no plano gratuito |

Sem custo fixo mensal.

## Fora de escopo

- Carrossel (evolução futura; o desenho não impede)
- Reels e Stories
- Publicação em outras redes
- Múltiplas contas
- Métricas e relatórios de desempenho
