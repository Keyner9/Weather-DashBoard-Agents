from apps.agent.grounding import figures_in, ungrounded_figures

OUT = {"promedio": 28.76, "minimo": 24.2, "maximo": 33.8, "muestras": 144, "primer_registro": "2026-11-24T18:00:00Z"}


def test_detecta_cifras_con_unidad():
    assert figures_in("Promedio 28,8 °C, humedad 63 % y viento 4.5 m/s en 144 lecturas") == [28.8, 63.0, 4.5]


def test_cifras_respaldadas_o_redondeadas_pasan():
    assert ungrounded_figures("El promedio fue 28,8 °C (máx 33,8 °C, mín 24,2 °C) con 144 lecturas.", [OUT]) == []
    assert ungrounded_figures("Promedio de unos 29 °C.", [OUT]) == []


def test_cifra_inventada_se_marca():
    assert ungrounded_figures("El promedio fue 31,4 °C.", [OUT]) == [31.4]


def test_sin_herramientas_cualquier_cifra_con_unidad_es_inventada():
    assert ungrounded_figures("Hoy hacen 25 °C.", []) == [25.0]


def test_numeros_sin_unidad_no_se_revisan():
    assert ungrounded_figures("Usé 7 lecturas del 26 de noviembre.", [OUT]) == []


def test_detecta_salida_rota_y_deja_pasar_texto_normal():
    from apps.agent.grounding import looks_garbled

    assert looks_garbled("Barranquilla, 2024… ? No . La respuesta… La … … ... ...")
    assert looks_garbled("ok\u200b\u200b\u200b\u200b")
    assert not looks_garbled("Barranquilla: 33 °C a las 18:38 UTC (1 lectura)...")
    assert not looks_garbled("Son 3 lecturas… aunque pocas.")
