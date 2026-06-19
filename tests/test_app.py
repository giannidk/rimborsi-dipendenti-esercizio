import pytest

from src import storage
from src.app import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "PERCORSO_DATI", tmp_path / "richieste.json")
    app.config["TESTING"] = True
    return app.test_client()


def nuova_richiesta_pasto(client, **campi):
    dati = {
        "dipendente": "Maria Rossi",
        "data": "2025-10-06",
        "categoria": "pasto",
        "importo": "24.00",
        "giorni": "3",
    }
    dati.update(campi)
    return client.post("/nuova", data=dati)


def test_home_reindirizza_a_elenco(client):
    risposta = client.get("/")
    assert risposta.status_code == 302
    assert "/richieste" in risposta.headers["Location"]


def test_pagine_principali_raggiungibili(client):
    for percorso in ("/richieste", "/nuova", "/riepilogo", "/normativa"):
        assert client.get(percorso).status_code == 200


def test_registrazione_richiesta_valida(client):
    risposta = nuova_richiesta_pasto(client)
    assert risposta.status_code == 200
    assert "registrata" in risposta.get_data(as_text=True)

    richieste = storage.carica()
    assert len(richieste) == 1
    assert richieste[0]["stato"] == "valida"
    assert richieste[0]["quota_esente"] == 24.0
    assert richieste[0]["quota_imponibile"] == 0.0


def test_registrazione_richiesta_respinta(client):
    risposta = nuova_richiesta_pasto(client, importo="-10")
    assert "respinta" in risposta.get_data(as_text=True)
    assert "importo non positivo" in risposta.get_data(as_text=True)

    richieste = storage.carica()
    assert richieste[0]["stato"] == "respinta"
    assert richieste[0]["quota_esente"] == 0.0


def test_eccedenza_oltre_massimale_diventa_imponibile(client):
    nuova_richiesta_pasto(client, importo="30.00", giorni="3")
    richieste = storage.carica()
    assert richieste[0]["quota_esente"] == 24.0
    assert richieste[0]["quota_imponibile"] == 6.0


def test_plafond_mensile_condiviso_tra_richieste(client):
    nuova_richiesta_pasto(
        client, categoria="alloggio", notti="8", importo="1150.00", giorni=""
    )
    nuova_richiesta_pasto(client, importo="80.00", giorni="10")
    richieste = storage.carica()
    assert richieste[0]["quota_esente"] == 1150.0
    # Capienza residua: 1200 - 1150 = 50, quindi del pasto sono esenti solo 50.
    assert richieste[1]["quota_esente"] == 50.0
    assert richieste[1]["quota_imponibile"] == 30.0


def test_elenco_filtra_per_dipendente(client):
    nuova_richiesta_pasto(client, dipendente="Maria Rossi")
    nuova_richiesta_pasto(client, dipendente="Luca Bianchi")
    testo = client.get("/richieste?dipendente=Luca+Bianchi").get_data(as_text=True)
    assert "Luca Bianchi" in testo
    assert "Maria Rossi" not in testo.split("</thead>")[1].split("Clicca")[0]


def test_riepilogo_mostra_totali(client):
    nuova_richiesta_pasto(client)
    nuova_richiesta_pasto(client, importo="16.00", giorni="2")
    testo = client.get("/riepilogo").get_data(as_text=True)
    assert "Maria Rossi" in testo
    assert "40.00" in testo


def test_regime_2025_per_spesa_dicembre_2025(client):
    # Caso 6.6: spesa sostenuta nel 2025 ma presentata nel 2026 → regole previgenti.
    # Pasto 3 giorni, importo 30.00: regime 2025 → teorico 24.00 (8,00 × 3),
    # quindi esente 24.00 e imponibile 6.00 (non 30.00, come darebbe il regime 2026).
    nuova_richiesta_pasto(client, data="2025-12-18", importo="30.00", giorni="3")
    richieste = storage.carica()
    assert richieste[0]["stato"] == "valida"
    assert richieste[0]["quota_esente"] == 24.00
    assert richieste[0]["quota_imponibile"] == 6.00


def nuova_richiesta_lavoro_agile(client, **campi):
    dati = {
        "dipendente": "Maria Rossi",
        "data": "2026-03-10",
        "categoria": "lavoro_agile",
        "importo": "10.50",
        "giorni": "3",
    }
    dati.update(campi)
    return client.post("/nuova", data=dati)


def test_nuova_richiesta_lavoro_agile(client):
    risposta = nuova_richiesta_lavoro_agile(client)
    assert risposta.status_code == 200
    richieste = storage.carica()
    assert len(richieste) == 1
    assert richieste[0]["stato"] == "valida"
    assert richieste[0]["quota_esente"] == 10.50
    assert richieste[0]["dettaglio"]["giornate_ammesse"] == 3


def test_lavoro_agile_limite_mensile_condiviso_tra_richieste(client):
    # 8 giornate già rimborsate nel mese; una seconda richiesta di 6 giornate
    # (Sez. 3) ne ha ammesse solo 4 → esente 14,00, imponibile 7,00.
    nuova_richiesta_lavoro_agile(client, giorni="8", importo="28.00")
    nuova_richiesta_lavoro_agile(client, giorni="6", importo="21.00")
    richieste = storage.carica()
    assert richieste[0]["dettaglio"]["giornate_ammesse"] == 8
    assert richieste[1]["dettaglio"]["giornate_ammesse"] == 4
    assert richieste[1]["quota_esente"] == 14.00
    assert richieste[1]["quota_imponibile"] == 7.00


def test_lavoro_agile_ante_2026_respinto(client):
    nuova_richiesta_lavoro_agile(client, data="2025-12-31")
    richieste = storage.carica()
    assert richieste[0]["stato"] == "respinta"
    assert richieste[0]["motivazione"] == "categoria non riconosciuta"


def nuova_trasferta(client, **campi):
    dati = {
        "dipendente": "Maria Rossi",
        "data": "2026-03-02",
        "categoria": "trasferta_italia",
        "importo": "200.00",
        "giorni": "5",
    }
    dati.update(campi)
    return client.post("/nuova", data=dati)


def test_incompatibilita_agile_su_trasferta_caso_6_5(client):
    # Caso 6.5: trasferta nazionale 02-06/03/2026 valida; lavoro agile 06-08/03 → respinto.
    nuova_trasferta(client, data="2026-03-02", giorni="5")
    nuova_richiesta_lavoro_agile(client, data="2026-03-06", giorni="3", importo="10.50")
    richieste = storage.carica()
    assert richieste[0]["stato"] == "valida"
    assert richieste[1]["stato"] == "respinta"
    assert richieste[1]["motivazione"] == "incompatibilità lavoro agile / trasferta"


def test_incompatibilita_trasferta_su_agile(client):
    # Caso speculare: lavoro agile valido poi trasferta che lo include → respinta.
    nuova_richiesta_lavoro_agile(client, data="2026-03-06", giorni="1", importo="3.50")
    nuova_trasferta(client, data="2026-03-04", giorni="5")  # 04-08 include il 06
    richieste = storage.carica()
    assert richieste[0]["stato"] == "valida"
    assert richieste[1]["stato"] == "respinta"
    assert richieste[1]["motivazione"] == "incompatibilità lavoro agile / trasferta"


def test_incompatibilita_ignora_richieste_respinte(client):
    # Una trasferta respinta preesistente non genera incompatibilità.
    nuova_trasferta(client, data="2026-03-02", giorni="5", importo="-1")
    nuova_richiesta_lavoro_agile(client, data="2026-03-06", giorni="3", importo="10.50")
    richieste = storage.carica()
    assert richieste[0]["stato"] == "respinta"
    assert richieste[1]["stato"] == "valida"


def test_nessuna_incompatibilita_senza_sovrapposizione(client):
    nuova_trasferta(client, data="2026-03-02", giorni="3", importo="150.00")  # 02,03,04
    nuova_richiesta_lavoro_agile(client, data="2026-03-06", giorni="2", importo="7.00")
    richieste = storage.carica()
    assert richieste[0]["stato"] == "valida"
    assert richieste[1]["stato"] == "valida"


def test_normativa_mostra_massimali_vigenti(client):
    # La pagina mostra il regime vigente alla data odierna (2026 → Circolare 18/2026).
    testo = client.get("/normativa").get_data(as_text=True)
    assert "50.00" in testo
    assert "85.00" in testo
    assert "1400.00" in testo
