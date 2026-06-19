"""Persistenza delle richieste su file JSON."""

import json
from datetime import date, timedelta
from pathlib import Path

PERCORSO_DATI = Path(__file__).resolve().parent.parent / "data" / "richieste.json"


def carica():
    if not PERCORSO_DATI.exists():
        return []
    with open(PERCORSO_DATI, encoding="utf-8") as f:
        return json.load(f)


def salva(richieste):
    PERCORSO_DATI.parent.mkdir(parents=True, exist_ok=True)
    with open(PERCORSO_DATI, "w", encoding="utf-8") as f:
        json.dump(richieste, f, ensure_ascii=False, indent=2)


def prossimo_id(richieste):
    return max((r["id"] for r in richieste), default=0) + 1


def mese(richiesta):
    """Mese di riferimento di una richiesta, nel formato AAAA-MM."""
    return richiesta["data"][:7]


def giornate_coperte(richiesta):
    """Insieme delle giornate coperte: data di inizio + giornate consecutive.

    Semplificazione di ADR-0001: le giornate di una trasferta o di un periodo
    di lavoro agile sono consecutive a partire da `data`.
    """
    inizio = date.fromisoformat(richiesta["data"])
    return {inizio + timedelta(days=i) for i in range(richiesta["giorni"])}


def esente_riconosciuta_nel_mese(richieste, dipendente, mese_riferimento):
    """Somma delle quote esenti delle richieste valide del dipendente nel mese."""
    totale = sum(
        r["quota_esente"]
        for r in richieste
        if r["dipendente"] == dipendente
        and r["stato"] == "valida"
        and mese(r) == mese_riferimento
    )
    return round(totale, 2)


def giornate_agile_riconosciute_nel_mese(richieste, dipendente, mese_riferimento):
    """Giornate di lavoro agile ammesse nelle richieste valide del dipendente nel mese."""
    return sum(
        r["dettaglio"]["giornate_ammesse"]
        for r in richieste
        if r["dipendente"] == dipendente
        and r["stato"] == "valida"
        and r["categoria"] == "lavoro_agile"
        and mese(r) == mese_riferimento
    )
