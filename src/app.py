"""Webapp Flask per la gestione dei rimborsi spese dei dipendenti."""

from datetime import date

from flask import Flask, redirect, render_template, request, url_for

from src import calculator, rules, storage, validator

app = Flask(__name__)


def _numero(valore):
    try:
        return float(valore)
    except (TypeError, ValueError):
        return None


def _intero(valore):
    try:
        return int(valore)
    except (TypeError, ValueError):
        return None


def _registra(form):
    """Valida, calcola e registra una nuova richiesta. Restituisce la richiesta salvata."""
    richieste = storage.carica()
    richiesta = {
        "id": storage.prossimo_id(richieste),
        "dipendente": (form.get("dipendente") or "").strip(),
        "data": form.get("data") or "",
        "categoria": form.get("categoria") or "",
        "importo": _numero(form.get("importo")),
        "giorni": _intero(form.get("giorni")),
        "km": _numero(form.get("km")),
        "notti": _intero(form.get("notti")),
    }
    ok, motivazione = validator.valida(richiesta)
    if ok:
        regime = rules.regime_per_data(richiesta["data"])
        if regime.incompatibilita_agile_trasferta and validator.incompatibile(
            richiesta, richieste
        ):
            ok, motivazione = False, "incompatibilità lavoro agile / trasferta"
    if ok:
        gia_riconosciuta = storage.esente_riconosciuta_nel_mese(
            richieste, richiesta["dipendente"], storage.mese(richiesta)
        )
        giornate_agile_gia = storage.giornate_agile_riconosciute_nel_mese(
            richieste, richiesta["dipendente"], storage.mese(richiesta)
        )
        esente, imponibile, dettaglio = calculator.calcola(
            richiesta, gia_riconosciuta, regime, giornate_agile_gia
        )
        richiesta.update(
            stato="valida",
            motivazione="",
            quota_esente=esente,
            quota_imponibile=imponibile,
            dettaglio=dettaglio,
        )
    else:
        richiesta.update(
            stato="respinta",
            motivazione=motivazione,
            quota_esente=0.0,
            quota_imponibile=0.0,
            dettaglio=None,
        )
    richieste.append(richiesta)
    storage.salva(richieste)
    return richiesta


@app.get("/")
def home():
    return redirect(url_for("elenco"))


@app.route("/nuova", methods=["GET", "POST"])
def nuova_richiesta():
    esito = None
    if request.method == "POST":
        esito = _registra(request.form)
    regime = rules.regime_per_data(date.today().isoformat())
    return render_template(
        "nuova_richiesta.html", categorie=regime.categorie, esito=esito
    )


@app.get("/richieste")
def elenco():
    richieste = storage.carica()
    dipendente = request.args.get("dipendente", "")
    mese = request.args.get("mese", "")
    filtrate = [
        r
        for r in richieste
        if (not dipendente or r["dipendente"] == dipendente)
        and (not mese or storage.mese(r) == mese)
    ]
    filtrate.sort(key=lambda r: (r["data"], r["id"]), reverse=True)
    regime = rules.regime_per_data(date.today().isoformat())
    return render_template(
        "elenco.html",
        richieste=filtrate,
        categorie=regime.categorie,
        dipendenti=sorted({r["dipendente"] for r in richieste}),
        mesi=sorted({storage.mese(r) for r in richieste}, reverse=True),
        filtro_dipendente=dipendente,
        filtro_mese=mese,
    )


@app.get("/riepilogo")
def riepilogo():
    richieste = storage.carica()
    gruppi = {}
    for r in richieste:
        if r["stato"] != "valida":
            continue
        chiave = (storage.mese(r), r["dipendente"])
        gruppo = gruppi.setdefault(
            chiave, {"esente": 0.0, "imponibile": 0.0, "richieste": 0}
        )
        gruppo["esente"] = round(gruppo["esente"] + r["quota_esente"], 2)
        gruppo["imponibile"] = round(gruppo["imponibile"] + r["quota_imponibile"], 2)
        gruppo["richieste"] += 1
    righe = []
    for (mese, dipendente), dati in sorted(gruppi.items(), reverse=True):
        plafond_mese = rules.regime_per_data(f"{mese}-01").plafond_mensile
        righe.append(
            {
                "mese": mese,
                "dipendente": dipendente,
                "esente": dati["esente"],
                "imponibile": dati["imponibile"],
                "richieste": dati["richieste"],
                "percentuale_plafond": min(
                    round(dati["esente"] / plafond_mese * 100), 100
                ),
            }
        )
    plafond_corrente = rules.regime_per_data(date.today().isoformat()).plafond_mensile
    return render_template("riepilogo.html", righe=righe, plafond=plafond_corrente)


@app.get("/normativa")
def normativa():
    regime = rules.regime_per_data(date.today().isoformat())
    return render_template("normativa.html", regime=regime)


if __name__ == "__main__":
    app.run(debug=True)
