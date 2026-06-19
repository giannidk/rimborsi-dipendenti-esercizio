"""Parametri normativi per il calcolo dei rimborsi spese, organizzati per regime.

Ogni regime raccoglie i parametri (massimali, plafond, categorie, regole speciali)
validi in un intervallo di date di sostenimento della spesa. `regime_per_data`
seleziona il regime applicabile a una data. Questo modulo resta la fonte unica dei
valori normativi: nessun massimale/plafond va duplicato altrove.

Vedi `docs/adr/0001-gestione-temporale-normativa.md`.
"""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Regime:
    """Parametri normativi validi in un intervallo di date di sostenimento."""

    riferimento: str
    valido_dal: date
    valido_fino_al: date | None  # None = intervallo aperto a destra
    massimali_giornalieri: dict[str, float]
    massimale_km: float
    massimale_notte: float
    plafond_mensile: float
    categorie: dict[str, str]
    categorie_a_giornate: tuple[str, ...]
    # Regole speciali, popolate solo dove previste dal regime.
    limite_giornate_lavoro_agile: int | None = None
    scaglioni_estero: tuple[tuple[int | None, float], ...] | None = None
    incompatibilita_agile_trasferta: bool = False


_CATEGORIE_STANDARD = {
    "trasferta_italia": "Trasferta in Italia",
    "trasferta_estero": "Trasferta all'estero",
    "pasto": "Rimborso pasto",
    "chilometrico": "Rimborso chilometrico",
    "alloggio": "Rimborso alloggio",
}

REGIME_2025 = Regime(
    riferimento="Circolare MEF n. 41/2024",
    valido_dal=date.min,
    valido_fino_al=date(2025, 12, 31),
    massimali_giornalieri={
        "trasferta_italia": 46.48,
        "trasferta_estero": 77.47,
        "pasto": 8.00,
    },
    massimale_km=0.42,
    massimale_notte=150.00,
    plafond_mensile=1200.00,
    categorie=dict(_CATEGORIE_STANDARD),
    categorie_a_giornate=("trasferta_italia", "trasferta_estero", "pasto"),
)

REGIME_2026 = Regime(
    riferimento="Circolare MEF n. 18/2026",
    valido_dal=date(2026, 1, 1),
    valido_fino_al=None,
    massimali_giornalieri={
        "trasferta_italia": 50.00,
        "trasferta_estero": 85.00,
        "pasto": 10.00,
        "lavoro_agile": 3.50,
    },
    massimale_km=0.45,
    massimale_notte=170.00,
    plafond_mensile=1400.00,
    categorie={**_CATEGORIE_STANDARD, "lavoro_agile": "Indennità lavoro agile"},
    categorie_a_giornate=("trasferta_italia", "trasferta_estero", "pasto", "lavoro_agile"),
    limite_giornate_lavoro_agile=12,
    # Scaglioni estero (Sez. 4): (giornate dello scaglione | None per illimitato, tariffa).
    # 1-5 → 85,00; 6-10 → 76,50 (-10%); 11+ → 68,00 (-20%).
    scaglioni_estero=((5, 85.00), (5, 76.50), (None, 68.00)),
    incompatibilita_agile_trasferta=True,
)

# Regimi ordinati per data di validità decrescente: il primo che copre la data vince.
REGIMI: tuple[Regime, ...] = (REGIME_2026, REGIME_2025)


def regime_per_data(data):
    """Restituisce il regime applicabile alla data di sostenimento (stringa ISO)."""
    d = date.fromisoformat(data)
    for r in REGIMI:
        if d >= r.valido_dal and (r.valido_fino_al is None or d <= r.valido_fino_al):
            return r
    raise ValueError(f"nessun regime per la data {data}")
