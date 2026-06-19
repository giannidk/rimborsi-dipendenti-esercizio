from src import calculator


def richiesta(**campi):
    base = {
        "dipendente": "Maria Rossi",
        "data": "2025-10-06",
        "categoria": "pasto",
        "importo": 10.0,
        "giorni": 1,
        "km": None,
        "notti": None,
    }
    base.update(campi)
    return base


class TestMassimaleTeorico:
    def test_trasferta_italia(self):
        r = richiesta(categoria="trasferta_italia", giorni=4)
        assert calculator.massimale_teorico(r) == 185.92

    def test_trasferta_estero(self):
        r = richiesta(categoria="trasferta_estero", giorni=3)
        assert calculator.massimale_teorico(r) == 232.41

    def test_pasto(self):
        r = richiesta(categoria="pasto", giorni=5)
        assert calculator.massimale_teorico(r) == 40.0

    def test_chilometrico(self):
        r = richiesta(categoria="chilometrico", km=250)
        assert calculator.massimale_teorico(r) == 105.0

    def test_alloggio(self):
        r = richiesta(categoria="alloggio", notti=2)
        assert calculator.massimale_teorico(r) == 300.0


class TestMassimaleTeorico2026:
    """Massimali del regime 2026 (Circolare 18/2026, Sez. 2), selezionato per data."""

    def test_trasferta_italia_2026(self):
        r = richiesta(categoria="trasferta_italia", giorni=4, data="2026-03-01")
        assert calculator.massimale_teorico(r) == 200.00

    def test_pasto_2026(self):
        r = richiesta(categoria="pasto", giorni=5, data="2026-03-01")
        assert calculator.massimale_teorico(r) == 50.00

    def test_chilometrico_2026(self):
        r = richiesta(categoria="chilometrico", km=250, data="2026-03-01")
        assert calculator.massimale_teorico(r) == 112.50

    def test_alloggio_2026(self):
        r = richiesta(categoria="alloggio", notti=2, data="2026-03-01")
        assert calculator.massimale_teorico(r) == 340.00

    def test_trasferta_estero_2026_entro_5_giorni(self):
        r = richiesta(categoria="trasferta_estero", giorni=3, data="2026-03-01")
        assert calculator.massimale_teorico(r) == 255.00


class TestTrasfertaEsteroProgressiva:
    """Riduzione progressiva estero > 5 giorni (Circolare 18/2026, Sez. 4), regime 2026."""

    def test_estero_5_giorni_nessuna_riduzione_caso_6_3(self):
        # Caso 6.3: 5 giornate esatte → massimale pieno, 5 × 85,00.
        r = richiesta(categoria="trasferta_estero", giorni=5, data="2026-03-01")
        assert calculator.massimale_teorico(r) == 425.00

    def test_estero_6_giorni_caso_6_2(self):
        # Caso 6.2: 6 giornate → (5 × 85,00) + (1 × 76,50) = 501,50; importo 500 → esente 500.
        r = richiesta(
            categoria="trasferta_estero", giorni=6, importo=500.00, data="2026-03-01"
        )
        assert calculator.massimale_teorico(r) == 501.50
        esente, imponibile, _ = calculator.calcola(r, esente_gia_riconosciuta=0.0)
        assert esente == 500.00
        assert imponibile == 0.00

    def test_estero_12_giorni_sez4(self):
        # Sez. 4: 12 giornate → 425 + 382,50 + 136 = 943,50; importo 1100 → imponibile 156,50.
        r = richiesta(
            categoria="trasferta_estero", giorni=12, importo=1100.00, data="2026-03-01"
        )
        assert calculator.massimale_teorico(r) == 943.50
        esente, imponibile, _ = calculator.calcola(r, esente_gia_riconosciuta=0.0)
        assert esente == 943.50
        assert imponibile == 156.50

    def test_estero_inizio_2025_nessuna_riduzione_caso_6_7(self):
        # Caso 6.7: trasferta iniziata nel 2025 → disciplina previgente, lineare 77,47 €/g.
        r = richiesta(categoria="trasferta_estero", giorni=7, data="2025-12-15")
        assert calculator.massimale_teorico(r) == 542.29


class TestLavoroAgile:
    """Indennità lavoro agile (Circolare 18/2026, Sez. 3): 3,50 €/g, max 12 g/mese."""

    def test_massimale_teorico_limitato_dalle_giornate_ammesse(self):
        # Già 8 giornate nel mese, richieste 6 → ammesse min(6, 12-8) = 4 → 3,50 × 4.
        r = richiesta(categoria="lavoro_agile", giorni=6, data="2026-03-01")
        assert (
            calculator.massimale_teorico(r, giornate_agile_gia_riconosciute=8) == 14.00
        )

    def test_entro_limite_esempio_sez3(self):
        # Sez. 3: già 8 giornate, richiesta 6 (21,00) → ammesse 4, esente 14, imponibile 7.
        r = richiesta(
            categoria="lavoro_agile", giorni=6, importo=21.00, data="2026-03-01"
        )
        esente, imponibile, dettaglio = calculator.calcola(
            r, esente_gia_riconosciuta=0.0, giornate_agile_gia_riconosciute=8
        )
        assert esente == 14.00
        assert imponibile == 7.00
        assert dettaglio["giornate_ammesse"] == 4

    def test_oltre_limite_mensile_caso_6_4(self):
        # Caso 6.4: 15 giornate, nessun precedente (52,50) → ammesse 12, esente 42, imponibile 10,50.
        r = richiesta(
            categoria="lavoro_agile", giorni=15, importo=52.50, data="2026-03-01"
        )
        esente, imponibile, dettaglio = calculator.calcola(
            r, esente_gia_riconosciuta=0.0, giornate_agile_gia_riconosciute=0
        )
        assert esente == 42.00
        assert imponibile == 10.50
        assert dettaglio["giornate_ammesse"] == 12


class TestCalcola:
    def test_importo_sotto_massimale_tutto_esente(self):
        r = richiesta(categoria="pasto", giorni=5, importo=35.0)
        esente, imponibile, _ = calculator.calcola(r, esente_gia_riconosciuta=0.0)
        assert esente == 35.0
        assert imponibile == 0.0

    def test_importo_sopra_massimale_eccedenza_imponibile(self):
        r = richiesta(categoria="trasferta_italia", giorni=2, importo=120.0)
        esente, imponibile, _ = calculator.calcola(r, esente_gia_riconosciuta=0.0)
        assert esente == 92.96
        assert imponibile == 27.04

    def test_plafond_incapiente_limita_la_quota_esente(self):
        r = richiesta(categoria="alloggio", notti=2, importo=300.0)
        esente, imponibile, _ = calculator.calcola(r, esente_gia_riconosciuta=1100.0)
        assert esente == 100.0
        assert imponibile == 200.0

    def test_plafond_incapiente_caso_6_1(self):
        # Caso 6.1: pasto 5g, importo 50,00, regime 2026 (plafond 1.400).
        # Capienza residua 1.400 − 1.350 = 50 → esente 50,00, imponibile 0,00.
        r = richiesta(categoria="pasto", giorni=5, importo=50.0, data="2026-03-01")
        esente, imponibile, _ = calculator.calcola(r, esente_gia_riconosciuta=1350.0)
        assert esente == 50.0
        assert imponibile == 0.0
        # Variante della circolare: già riconosciuta 1.380 → capienza 20 → esente 20, imponibile 30.
        esente, imponibile, _ = calculator.calcola(r, esente_gia_riconosciuta=1380.0)
        assert esente == 20.0
        assert imponibile == 30.0

    def test_plafond_esaurito_tutto_imponibile(self):
        r = richiesta(categoria="pasto", giorni=1, importo=8.0)
        esente, imponibile, _ = calculator.calcola(r, esente_gia_riconosciuta=1200.0)
        assert esente == 0.0
        assert imponibile == 8.0

    def test_dettaglio_del_calcolo(self):
        r = richiesta(categoria="trasferta_estero", giorni=2, importo=200.0)
        _, _, dettaglio = calculator.calcola(r, esente_gia_riconosciuta=1100.0)
        assert dettaglio == {
            "massimale_teorico": 154.94,
            "esente_teorica": 154.94,
            "capienza_plafond": 100.0,
        }
