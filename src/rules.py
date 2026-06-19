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


REGIME_2025 = Regime(
    riferimento="Circolare MEF n. 41/2024",
    valido_dal=date.min,
    valido_fino_al=None,
    massimali_giornalieri={
        "trasferta_italia": 46.48,
        "trasferta_estero": 77.47,
        "pasto": 8.00,
    },
    massimale_km=0.42,
    massimale_notte=150.00,
    plafond_mensile=1200.00,
    categorie={
        "trasferta_italia": "Trasferta in Italia",
        "trasferta_estero": "Trasferta all'estero",
        "pasto": "Rimborso pasto",
        "chilometrico": "Rimborso chilometrico",
        "alloggio": "Rimborso alloggio",
    },
    categorie_a_giornate=("trasferta_italia", "trasferta_estero", "pasto"),
)

# Regimi ordinati per data di validità decrescente: il primo che copre la data vince.
REGIMI: tuple[Regime, ...] = (REGIME_2025,)


def regime_per_data(data):
    """Restituisce il regime applicabile alla data di sostenimento (stringa ISO)."""
    d = date.fromisoformat(data)
    for r in REGIMI:
        if d >= r.valido_dal and (r.valido_fino_al is None or d <= r.valido_fino_al):
            return r
    raise ValueError(f"nessun regime per la data {data}")
