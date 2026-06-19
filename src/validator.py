"""Regole di validazione delle richieste di rimborso."""

from datetime import date

from src import rules, storage

_TRASFERTE = ("trasferta_italia", "trasferta_estero")


def valida(richiesta, regime=None):
    """Restituisce (True, "") se la richiesta è valida, altrimenti (False, motivazione).

    Il `regime` determina le categorie ammesse; se omesso è derivato dalla data
    della richiesta. La validità della data è verificata prima di derivare il regime.
    """
    if not richiesta.get("dipendente"):
        return False, "dipendente mancante"

    try:
        date.fromisoformat(richiesta.get("data") or "")
    except ValueError:
        return False, "data mancante o non valida"

    if regime is None:
        regime = rules.regime_per_data(richiesta["data"])

    categoria = richiesta.get("categoria")
    if categoria not in regime.categorie:
        return False, "categoria non riconosciuta"

    importo = richiesta.get("importo")
    if importo is None or importo <= 0:
        return False, "importo non positivo"

    if categoria in regime.categorie_a_giornate:
        giorni = richiesta.get("giorni")
        if not giorni or giorni <= 0:
            return False, "numero di giornate non valido"

    if categoria == "chilometrico":
        km = richiesta.get("km")
        if not km or km <= 0:
            return False, "numero di chilometri non valido"

    if categoria == "alloggio":
        notti = richiesta.get("notti")
        if not notti or notti <= 0:
            return False, "numero di notti non valido"

    return True, ""


def incompatibile(richiesta, richieste):
    """True se una giornata della richiesta si sovrappone a una richiesta valida incompatibile.

    Lavoro agile e trasferta non sono cumulabili nella stessa giornata per lo stesso
    dipendente (Circolare 18/2026, Sez. 5). Rilevano solo le richieste valide.
    """
    categoria = richiesta["categoria"]
    if categoria == "lavoro_agile":
        opposte = _TRASFERTE
    elif categoria in _TRASFERTE:
        opposte = ("lavoro_agile",)
    else:
        return False

    giornate = storage.giornate_coperte(richiesta)
    return any(
        r["dipendente"] == richiesta["dipendente"]
        and r["stato"] == "valida"
        and r["categoria"] in opposte
        and giornate & storage.giornate_coperte(r)
        for r in richieste
    )
