from datetime import date

from src import rules


def test_regime_per_data_restituisce_regime():
    regime = rules.regime_per_data("2025-10-06")
    assert regime is rules.REGIME_2025


def test_regime_riferimento():
    regime = rules.regime_per_data("2025-10-06")
    assert "41/2024" in regime.riferimento


def test_regime_2025_valori_41_2024():
    regime = rules.REGIME_2025
    assert regime.massimali_giornalieri["trasferta_italia"] == 46.48
    assert regime.massimali_giornalieri["trasferta_estero"] == 77.47
    assert regime.massimali_giornalieri["pasto"] == 8.00
    assert regime.massimale_km == 0.42
    assert regime.massimale_notte == 150.00
    assert regime.plafond_mensile == 1200.00


def test_regime_per_data_seleziona_per_periodo():
    # Confine al cambio d'anno: ≤ 31/12/2025 → 2025; ≥ 01/01/2026 → 2026.
    assert rules.regime_per_data("2025-12-31") is rules.REGIME_2025
    assert rules.regime_per_data("2026-01-01") is rules.REGIME_2026
    # Date più lontane in entrambe le direzioni restano coperte dai rispettivi regimi.
    assert rules.regime_per_data("2020-03-01") is rules.REGIME_2025
    assert rules.regime_per_data("2030-12-31") is rules.REGIME_2026


def test_regime_2026_valori_18_2026():
    regime = rules.REGIME_2026
    assert "18/2026" in regime.riferimento
    assert regime.massimali_giornalieri["trasferta_italia"] == 50.00
    assert regime.massimali_giornalieri["trasferta_estero"] == 85.00
    assert regime.massimali_giornalieri["pasto"] == 10.00
    assert regime.massimale_km == 0.45
    assert regime.massimale_notte == 170.00
    assert regime.plafond_mensile == 1400.00
