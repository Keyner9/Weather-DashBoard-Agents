import json

import pytest

from apps.agent import tools
from apps.agent.tests.helpers import NOW, seed_city

pytestmark = pytest.mark.django_db


def run(name, arguments):
    return tools.run_tool(name, json.dumps(arguments), NOW)


def test_estadistica_calcula_en_la_base_y_da_evidencia():
    seed_city("Bogotá", temps=(10.0, 12.0, 17.0))
    ok, out, args = run("calcular_estadistica", {"ciudad": "bogota", "metrica": "temperatura"})
    assert ok
    assert (out["promedio"], out["minimo"], out["maximo"]) == (13.0, 10.0, 17.0)
    assert out["muestras"] == 3 and out["sin_datos"] is False
    assert out["evidencia"]["registros"] == 3 and out["evidencia"]["ciudad"] == "Bogotá"
    assert args["ciudad"] == "Bogotá"


def test_estadistica_con_una_operacion():
    seed_city("Bogotá", temps=(10.0, 20.0))
    _, out, _ = run("calcular_estadistica", {"ciudad": "Bogotá", "metrica": "temperatura", "operacion": "maximo"})
    assert out["maximo"] == 20.0 and "promedio" not in out


def test_estadistica_humedad_y_viento():
    seed_city("Cali", temps=(25.0,), humidity=80, wind=4.5)
    _, hum, _ = run("calcular_estadistica", {"ciudad": "cali", "metrica": "humedad", "operacion": "promedio"})
    _, vie, _ = run("calcular_estadistica", {"ciudad": "cali", "metrica": "viento", "operacion": "promedio"})
    assert hum["promedio"] == 80.0 and hum["unidad"] == "%"
    assert vie["promedio"] == 4.5 and vie["unidad"] == "m/s"


def test_sin_datos_no_inventa_cifras():
    ok, out, _ = run("calcular_estadistica", {"ciudad": "madrid", "metrica": "temperatura"})
    assert ok and out["sin_datos"] is True and out["muestras"] == 0
    assert out["promedio"] is None and out["minimo"] is None and out["maximo"] is None


def test_rango_de_fechas_y_ultimas_horas():
    seed_city("Bogotá", temps=(10.0, 12.0, 14.0, 16.0))  # 15:00, 16:00, 17:00, 18:00
    _, by_hours, _ = run("calcular_estadistica", {"ciudad": "bogota", "metrica": "temperatura", "ultimas_horas": 1})
    assert by_hours["muestras"] == 2 and by_hours["promedio"] == 15.0
    _, by_dates, _ = run(
        "calcular_estadistica",
        {"ciudad": "bogota", "metrica": "temperatura", "desde": "2026-11-26T16:30:00Z", "hasta": "2026-11-26T18:00:00Z"},
    )
    assert by_dates["muestras"] == 2


def test_fecha_sin_zona_se_toma_como_utc():
    seed_city("Bogotá", temps=(10.0, 12.0))
    _, out, _ = run("consultar_clima", {"ciudad": "bogota", "desde": "2026-11-26"})
    assert out["total_coincidencias"] == 2 and out["filtros"]["desde"] == "2026-11-26T00:00:00Z"


def test_consultar_devuelve_filas_con_id_mas_recientes_primero_y_limite():
    rows = seed_city("Bogotá", temps=(10.0, 12.0, 14.0))
    _, out, _ = run("consultar_clima", {"ciudad": "bogota", "limite": 2})
    assert out["total_coincidencias"] == 3 and out["devueltas"] == 2
    assert [fila["id"] for fila in out["filas"]] == out["evidencia"]["ids"]
    assert out["filas"][0]["timestamp"] > out["filas"][1]["timestamp"]
    assert out["filas"][0]["id"] == rows[0].id


def test_consultar_no_mezcla_ciudades():
    seed_city("Bogotá", temps=(10.0,))
    seed_city("Cali", temps=(30.0,))
    _, out, _ = run("consultar_clima", {"ciudad": "cali"})
    assert [fila["temperatura_c"] for fila in out["filas"]] == [30.0]


@pytest.mark.parametrize(
    "name,arguments,fragment",
    [
        ("consultar_clima", {}, "ciudad"),  # falta la ciudad
        ("consultar_clima", {"ciudad": "tokio"}, "catálogo"),
        ("consultar_clima", {"ciudad": "bogota", "limite": 500}, "limite"),
        ("consultar_clima", {"ciudad": "bogota", "sql": "DROP TABLE x"}, "sql"),  # argumento no permitido
        ("consultar_clima", {"ciudad": "bogota", "ultimas_horas": 5, "desde": "2026-01-01"}, "no ambos"),
        ("consultar_clima", {"ciudad": "bogota", "desde": "2026-12-01", "hasta": "2026-01-01"}, "posterior"),
        ("consultar_clima", {"ciudad": "bogota", "desde": "ayer"}, "desde"),
        ("calcular_estadistica", {"ciudad": "bogota"}, "metrica"),
        ("calcular_estadistica", {"ciudad": "bogota", "metrica": "presion"}, "metrica"),
        ("calcular_estadistica", {"ciudad": "bogota", "metrica": "temperatura", "operacion": "mediana"}, "operacion"),
    ],
)
def test_argumentos_invalidos_vuelven_como_error_y_no_lanzan(name, arguments, fragment):
    ok, out, _ = run(name, arguments)
    assert not ok and out["error"] == "argumentos_invalidos"
    assert fragment in out["detalle"]


def test_herramienta_desconocida_y_json_roto():
    assert run("ejecutar_sql", {"q": "select 1"})[1]["error"] == "herramienta_desconocida"
    ok, out, _ = tools.run_tool("consultar_clima", "{no es json", NOW)
    assert not ok and out["error"] == "argumentos_invalidos"
    ok, out, _ = tools.run_tool("consultar_clima", "[1, 2]", NOW)
    assert not ok and out["error"] == "argumentos_invalidos"


def test_un_texto_de_inyeccion_no_llega_a_la_base():
    ok, out, _ = run("consultar_clima", {"ciudad": "bogota'; DROP TABLE weather_weatherdata; --"})
    assert not ok and "catálogo" in out["detalle"]


def test_los_esquemas_listan_las_ciudades_y_los_campos_requeridos():
    by_name = {spec["function"]["name"]: spec["function"] for spec in tools.TOOL_SPECS}
    assert set(by_name) == {"consultar_clima", "calcular_estadistica"}
    assert by_name["calcular_estadistica"]["parameters"]["required"] == ["ciudad", "metrica"]
    assert "bogota" in by_name["consultar_clima"]["parameters"]["properties"]["ciudad"]["enum"]
