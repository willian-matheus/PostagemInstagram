import pytest

from postagem_instagram.gerador import legenda

LIMITE = legenda.LIMITE_CARACTERES


def test_montar_texto_final_junta_corpo_e_hashtags():
    texto = legenda.montar("Corpo do post", ["#ia", "#produtividade"])

    assert texto.startswith("Corpo do post")
    assert texto.rstrip().endswith("#ia #produtividade")


def test_legenda_dentro_do_limite_passa():
    legenda.validar("a" * 100, ["#ia"])


def test_legenda_acima_de_2200_caracteres_e_rejeitada():
    with pytest.raises(legenda.LegendaInvalida) as exc:
        legenda.validar("a" * (LIMITE + 1), [])

    assert "2200" in str(exc.value)


def test_limite_considera_as_hashtags_no_total():
    corpo = "a" * (LIMITE - 10)

    with pytest.raises(legenda.LegendaInvalida):
        legenda.validar(corpo, ["#umahashtaglonga", "#outra"])


def test_mais_de_30_hashtags_e_rejeitado():
    with pytest.raises(legenda.LegendaInvalida) as exc:
        legenda.validar("corpo", [f"#tag{i}" for i in range(31)])

    assert "30" in str(exc.value)


def test_exatamente_30_hashtags_passa():
    legenda.validar("corpo", [f"#tag{i}" for i in range(30)])


def test_corpo_vazio_e_rejeitado():
    with pytest.raises(legenda.LegendaInvalida):
        legenda.validar("   ", ["#ia"])


def test_normalizar_hashtags_adiciona_cerquilha_e_remove_duplicadas():
    assert legenda.normalizar_hashtags(["ia", "#ia", "Produtividade"]) == [
        "#ia",
        "#produtividade",
    ]


def test_normalizar_hashtags_descarta_espacos_internos():
    assert legenda.normalizar_hashtags(["inteligencia artificial"]) == [
        "#inteligenciaartificial"
    ]


def test_interpretar_resposta_da_ia_extrai_os_tres_campos():
    bruto = """
    {
      "titulo_card": "3 horas por semana lendo e-mail",
      "legenda": "Voce abre a caixa de entrada e perde a manha.",
      "hashtags": ["ia", "produtividade"]
    }
    """

    resultado = legenda.interpretar(bruto)

    assert resultado["titulo_card"] == "3 horas por semana lendo e-mail"
    assert resultado["hashtags"] == ["#ia", "#produtividade"]


def test_interpretar_aceita_json_envolvido_em_cerca_de_codigo():
    bruto = '```json\n{"titulo_card": "T", "legenda": "L", "hashtags": []}\n```'

    assert legenda.interpretar(bruto)["titulo_card"] == "T"


def test_interpretar_resposta_sem_json_da_erro_claro():
    with pytest.raises(legenda.LegendaInvalida):
        legenda.interpretar("desculpe, nao consegui gerar")


def test_interpretar_rejeita_json_sem_os_campos_obrigatorios():
    with pytest.raises(legenda.LegendaInvalida):
        legenda.interpretar('{"legenda": "so isso"}')


def test_titulo_do_card_muito_longo_e_rejeitado():
    longo = "palavra " * 40
    with pytest.raises(legenda.LegendaInvalida):
        legenda.interpretar(
            '{"titulo_card": "%s", "legenda": "L", "hashtags": []}' % longo.strip()
        )
