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


def test_regime_per_data_indipendente_dalla_data():
    # In Task 1 esiste un unico regime con validità aperta: qualsiasi data lo seleziona
    # (comportamento invariato rispetto alle costanti uniche preesistenti).
    for data in ("2020-03-01", "2025-10-06", "2030-12-31"):
        assert rules.regime_per_data(data) is rules.REGIME_2025
