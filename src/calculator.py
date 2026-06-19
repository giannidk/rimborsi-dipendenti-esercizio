"""Calcolo della quota esente e della quota imponibile di una richiesta."""

from src import rules


def _regime(richiesta, regime):
    """Regime applicabile: quello passato, o derivato dalla data della richiesta."""
    return regime or rules.regime_per_data(richiesta["data"])


def massimale_teorico(richiesta, regime=None):
    """Massimale di esenzione applicabile alla richiesta, in base alla categoria."""
    regime = _regime(richiesta, regime)
    categoria = richiesta["categoria"]
    if categoria in regime.categorie_a_giornate:
        return round(regime.massimali_giornalieri[categoria] * richiesta["giorni"], 2)
    if categoria == "chilometrico":
        return round(regime.massimale_km * richiesta["km"], 2)
    if categoria == "alloggio":
        return round(regime.massimale_notte * richiesta["notti"], 2)
    raise ValueError(f"categoria non gestita: {categoria}")


def calcola(richiesta, esente_gia_riconosciuta, regime=None):
    """Restituisce (quota_esente, quota_imponibile, dettaglio).

    `esente_gia_riconosciuta` è la quota esente già riconosciuta al dipendente
    nel mese della richiesta, ai fini del plafond mensile.
    """
    regime = _regime(richiesta, regime)
    importo = richiesta["importo"]
    teorico = massimale_teorico(richiesta, regime)
    esente_teorica = min(importo, teorico)
    capienza = max(regime.plafond_mensile - esente_gia_riconosciuta, 0.0)
    esente = round(min(esente_teorica, capienza), 2)
    imponibile = round(importo - esente, 2)
    dettaglio = {
        "massimale_teorico": teorico,
        "esente_teorica": round(esente_teorica, 2),
        "capienza_plafond": round(capienza, 2),
    }
    return esente, imponibile, dettaglio
