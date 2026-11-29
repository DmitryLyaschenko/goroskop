# tests/test_synastry.py
"""Синастрия: calculate_compatibility между двумя картами.

Что проверяем: полнота пар (ни одна не теряется, ни одна не дублируется),
соответствие орбисов описанным правилам, углы карт, одинаковые карты.
Эталон аспектов считаем независимо — прямым перебором долгот с теми же
орбисами, что заявлены для синастрии (10° со светилом, иначе 8°).
"""

import pytest

from conftest import TOL, angle_diff, assert_close

# Орбисы, заявленные в calculate_compatibility
ASPECTS = [(0, "соединение"), (60, "секстиль"), (90, "квадрат"),
           (120, "трин"), (150, "квиконс"), (180, "оппозиция")]



def orb_limit(p1, p2):
    """Светила и углы карты — 10°, прочие планеты — 8°."""
    wide = {"Солнце", "Луна", "ASC", "MC"}
    return 10.0 if (p1 in wide or p2 in wide) else 8.0


def all_points(chart):
    """Планеты + ASC/MC (углы существуют только при известном времени)."""
    pts = dict(chart["planets"])
    if chart.get("time_known"):
        for key, label in (("ascendant", "ASC"), ("mc", "MC")):
            node = chart.get(key)
            if isinstance(node, dict) and "longitude" in node:
                pts[label] = node
    return pts


def expected_aspects(points1, points2):
    """Пары (p1, p2) → (аспект, орб) | None. Независимый перебор по точкам карты."""
    out = {}
    for n1, d1 in points1.items():
        for n2, d2 in points2.items():
            diff = angle_diff(d1["longitude"], d2["longitude"])
            limit = orb_limit(n1, n2)
            hit = None
            for angle, name in ASPECTS:
                if abs(diff - angle) <= limit:
                    hit = (name, angle, abs(diff - angle))
                    break
            out[(n1, n2)] = hit
    return out


@pytest.fixture
def two_charts():
    from app.core.calculations import calculate_natal_chart
    a = calculate_natal_chart(1990, 5, 15, 14, 30, "Europe/Moscow", 59.93, 30.31)
    b = calculate_natal_chart(1985, 3, 20, 8, 15, "Europe/Moscow", 55.75, 37.62)
    return a, b


def test_compatibility_structure(two_charts):
    """Результат описывает обе карты и содержит список аспектов."""
    from app.core.calculations import calculate_compatibility
    a, b = two_charts
    comp = calculate_compatibility(a, b)
    assert set(comp) == {"chart1_data", "chart2_data", "planet_aspects", "points_summary"}
    assert comp["chart1_data"]["datetime"] == a["datetime_local"]
    assert comp["chart2_data"]["datetime"] == b["datetime_local"]
    assert comp["chart1_data"]["time_known"] is True
    assert isinstance(comp["planet_aspects"], list) and comp["planet_aspects"]


def test_no_pair_lost_no_pair_duplicated(two_charts):
    """Каждая пара планет: не больше одного аспекта и ровно те, что есть в эталоне."""
    from app.core.calculations import calculate_compatibility
    a, b = two_charts
    comp = calculate_compatibility(a, b)
    got = [(x["planet1"], x["planet2"]) for x in comp["planet_aspects"]]

    # Дубликатов нет
    assert len(got) == len(set(got)), "одна и та же пара планет встретилась дважды"
    # Пары ровно те, где есть аспект по независимому расчёту
    exp = expected_aspects(all_points(a), all_points(b))
    want = {p for p, hit in exp.items() if hit is not None}
    assert set(got) == want, (
        f"лишние: {sorted(set(got) - want)}; потерянные: {sorted(want - set(got))}"
    )


def test_orb_within_limit(two_charts):
    """Орб и exact_angle согласованы, орб не превышает заявленный предел."""
    from app.core.calculations import calculate_compatibility
    a, b = two_charts
    comp = calculate_compatibility(a, b)
    for asp in comp["planet_aspects"]:
        p1, p2 = asp["planet1"], asp["planet2"]
        assert orb_limit(p1, p2) >= asp["orb"] - 1e-9
        assert asp["angle"] in [ang for ang, _ in ASPECTS]
        assert asp["aspect_name"] == dict((ang, nm) for ang, nm in ASPECTS)[asp["angle"]]
        # exact_angle — угол между планетами, orb — отклонение от точного аспекта
        pts_a, pts_b = all_points(a), all_points(b)
        real = angle_diff(pts_a[p1]["longitude"], pts_b[p2]["longitude"])
        assert abs(asp["exact_angle"] - real) < 1e-9, f"{p1}/{p2}: exact_angle не тот"
        assert abs(asp["orb"] - abs(asp["exact_angle"] - asp["angle"])) < 1e-9


def test_aspect_counts_consistent(two_charts):
    """point_summary.aspect_counts — сводка по тому же списку аспектов."""
    from app.core.calculations import calculate_compatibility
    a, b = two_charts
    comp = calculate_compatibility(a, b)
    manual = {}
    for asp in comp["planet_aspects"]:
        manual[asp["aspect_name"]] = manual.get(asp["aspect_name"], 0) + 1
    assert comp["points_summary"]["aspect_counts"] == manual
    assert sum(manual.values()) == len(comp["planet_aspects"])


def test_symmetry(two_charts):
    """Синастрия A→B и B→A даёт зеркально те же аспекты (с перестановкой сторон)."""
    from app.core.calculations import calculate_compatibility
    a, b = two_charts
    ab = calculate_compatibility(a, b)
    ba = calculate_compatibility(b, a)

    def norm(aspects, swap):
        # В A→B первая сторона — планета карты 1; в B→A они меняются местами
        return sorted((x["planet2"], x["planet1"], x["aspect_name"]) if swap
                      else (x["planet1"], x["planet2"], x["aspect_name"])
                      for x in aspects)

    assert norm(ab["planet_aspects"], False) == norm(ba["planet_aspects"], True)


def test_identical_charts():
    """Карта сама с собой: много точных аспектов (соединения с орбом 0), без падения."""
    from app.core.calculations import calculate_compatibility
    from app.core.calculations import calculate_natal_chart
    a = calculate_natal_chart(1990, 5, 15, 14, 30, "Europe/Moscow", 59.93, 30.31)
    comp = calculate_compatibility(a, a)
    exact_self = [x for x in comp["planet_aspects"]
                  if x["planet1"] == x["planet2"] and x["aspect_name"] == "соединение"]
    # Каждой планете соответствует соединение с самой собой с орбом 0
    for name in a["planets"]:
        assert any(x["planet1"] == name and x["orb"] == 0 for x in exact_self), (
            f"{name}: нет точного соединения с самой собой"
        )


def test_angles_are_considered(two_charts):
    """ASC/MC участвуют в синастрии: углы одной карты дают аспекты к планетам другой.

    Раньше calculate_compatibility перебирал только planets и углы терялись.
    """
    from app.core.calculations import calculate_compatibility
    a, b = two_charts
    comp = calculate_compatibility(a, b)
    got = {(x["planet1"], x["planet2"]) for x in comp["planet_aspects"]}

    pts_a = {"ASC": a["ascendant"]["longitude"], "MC": a["mc"]["longitude"]}
    pts_b = {"ASC": b["ascendant"]["longitude"], "MC": b["mc"]["longitude"]}

    expected_angle_hits = []
    for n1, lon1 in pts_a.items():
        for n2, d2 in b["planets"].items():
            if any(abs(angle_diff(lon1, d2["longitude"]) - ang) <= 8.0 for ang, _ in ASPECTS):
                expected_angle_hits.append((n1, n2))
    assert expected_angle_hits, "на этой паре карт аспектов по углам нет — тест нужно переделать"
    missing = [p for p in expected_angle_hits if p not in got]
    assert not missing, f"аспекты по углам не попали в синастрию: {missing}"


def test_planets_match_reference(two_charts):
    """Позиции в обеих картах — те же, что прямой расчёт pyswisseph (контроль входа)."""
    from conftest import MAIN_PLANETS, reference_positions
    from zoneinfo import ZoneInfo
    from datetime import datetime
    a, b = two_charts
    for chart, (y, m, d, hh, mm, tz) in [
        (a, (1990, 5, 15, 14, 30, "Europe/Moscow")),
        (b, (1985, 3, 20, 8, 15, "Europe/Moscow")),
    ]:
        off = datetime(y, m, d, hh, mm, tzinfo=ZoneInfo(tz)).utcoffset().total_seconds() / 3600
        ref, _ = reference_positions(y, m, d, hh + mm / 60.0 - off)
        for _, name in MAIN_PLANETS:
            assert_close(chart["planets"][name]["longitude"], ref[name][0], TOL, name)
