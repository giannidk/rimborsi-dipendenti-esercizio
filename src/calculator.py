"""Calcolo della quota esente e della quota imponibile di una richiesta."""

from src import rules


def _regime(richiesta, regime):
    """Regime applicabile: quello passato, o derivato dalla data della richiesta."""
    return regime or rules.regime_per_data(richiesta["data"])


def _massimale_estero_progressivo(giorni, scaglioni):
    """Somma dei massimali giornalieri esteri applicando gli scaglioni progressivi."""
    totale, rimanenti = 0.0, giorni
    for soglia, tariffa in scaglioni:
        n = rimanenti if soglia is None else min(rimanenti, soglia)
        totale += n * tariffa
        rimanenti -= n
        if rimanenti <= 0:
            break
    return round(totale, 2)


def giornate_ammesse_lavoro_agile(richiesta, regime, giornate_agile_gia_riconosciute):
    """Giornate di lavoro agile esentabili: min(richieste, capienza del limite mensile)."""
    capienza = max(
        regime.limite_giornate_lavoro_agile - giornate_agile_gia_riconosciute, 0
    )
    return min(richiesta["giorni"], capienza)


def massimale_teorico(richiesta, regime=None, giornate_agile_gia_riconosciute=0):
    """Massimale di esenzione applicabile alla richiesta, in base alla categoria."""
    regime = _regime(richiesta, regime)
    categoria = richiesta["categoria"]
    if categoria == "lavoro_agile":
        ammesse = giornate_ammesse_lavoro_agile(
            richiesta, regime, giornate_agile_gia_riconosciute
        )
        return round(regime.massimali_giornalieri["lavoro_agile"] * ammesse, 2)
    if categoria == "trasferta_estero" and regime.scaglioni_estero:
        return _massimale_estero_progressivo(
            richiesta["giorni"], regime.scaglioni_estero
        )
    if categoria in regime.categorie_a_giornate:
        return round(regime.massimali_giornalieri[categoria] * richiesta["giorni"], 2)
    if categoria == "chilometrico":
        return round(regime.massimale_km * richiesta["km"], 2)
    if categoria == "alloggio":
        return round(regime.massimale_notte * richiesta["notti"], 2)
    raise ValueError(f"categoria non gestita: {categoria}")


def calcola(
    richiesta, esente_gia_riconosciuta, regime=None, giornate_agile_gia_riconosciute=0
):
    """Restituisce (quota_esente, quota_imponibile, dettaglio).

    `esente_gia_riconosciuta` è la quota esente già riconosciuta al dipendente
    nel mese della richiesta, ai fini del plafond mensile.
    `giornate_agile_gia_riconosciute` sono le giornate di lavoro agile già
    rimborsate nel mese, ai fini del limite mensile della categoria.
    """
    regime = _regime(richiesta, regime)
    importo = richiesta["importo"]
    teorico = massimale_teorico(richiesta, regime, giornate_agile_gia_riconosciute)
    esente_teorica = min(importo, teorico)
    capienza = max(regime.plafond_mensile - esente_gia_riconosciuta, 0.0)
    esente = round(min(esente_teorica, capienza), 2)
    imponibile = round(importo - esente, 2)
    dettaglio = {
        "massimale_teorico": teorico,
        "esente_teorica": round(esente_teorica, 2),
        "capienza_plafond": round(capienza, 2),
    }
    if richiesta["categoria"] == "lavoro_agile":
        dettaglio["giornate_ammesse"] = giornate_ammesse_lavoro_agile(
            richiesta, regime, giornate_agile_gia_riconosciute
        )
    return esente, imponibile, dettaglio
