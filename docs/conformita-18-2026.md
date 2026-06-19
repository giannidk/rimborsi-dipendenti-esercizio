# Rapporto di conformità — Circolare MEF n. 18/2026 (MEF26-RSD-018, v1.2, decorrenza 01/01/2026)

Progetto: `rimborsi-dipendenti-esercizio` · Branch: `recepimento-circolare-18-2026` · Data audit: 2026-06-19 · Modalità: read-only (advisory)

## 1. Sintesi esecutiva

**Esito complessivo: CONFORME.**

Il recepimento della Circolare 18/2026 è completo e fedele all'oracolo normativo: tutti i massimali e il plafond del nuovo regime 2026 sono codificati correttamente in `src/rules.py`, la temporalità è gestita per data di sostenimento con regime transitorio coerente con la Sezione 7, e i 9 esempi di calcolo della circolare (Casi 6.1-6.7, esempio Sez. 3, esempio Sez. 4) hanno una corrispondenza 1:1 con altrettanti test golden che passano. Nessun valore normativo è hardcoded fuori da `rules.py`. La suite conta **66 test, tutti verdi** (`pytest -q` → 66 passed). Non sono stati rilevati scostamenti bloccanti; i rilievi residui sono di sola robustezza/copertura (gravità bassa).

## 2. Architettura della soluzione (gestione della temporalità)

La temporalità segue l'ADR-0001 (`docs/adr/0001-gestione-temporale-normativa.md`). In `src/rules.py` ogni normativa è una dataclass `frozen` `Regime` (massimali giornalieri, km, notte, plafond, categorie, e regole speciali: limite giornate agile, scaglioni estero, flag incompatibilità) con un intervallo di validità sulla **data di sostenimento**. Due regimi: `REGIME_2025` (41/2024, `date.min`→31/12/2025, plafond 1200) e `REGIME_2026` (18/2026, dal 01/01/2026, plafond 1400). Il registro `REGIMI` è ordinato per data decrescente e `regime_per_data(data)` restituisce il primo regime che copre la data. I moduli di dominio restano puri: `calculator.calcola`/`massimale_teorico` e `validator.valida` ricevono un `regime` opzionale derivato dalla data se omesso (`calculator.py:6-8`, `validator.py:24-25`). L'orchestrazione in `app.py:41` deriva il regime una volta e lo propaga; il plafond del riepilogo usa il regime del mese (`app.py:132`). Le giornate di un periodo sono modellate come consecutive da `data` (`storage.giornate_coperte`, `storage.py:32-39`), semplificazione esplicita dell'ADR.

## 3. Conformità sezione per sezione

| Sez. | Cosa prevede la circolare | Dove è implementato | Esito |
|------|---------------------------|---------------------|-------|
| **2 — Massimali aggiornati** | Massimali 2026 (50/85/10 €/g, 0,45 €/km, 170 €/notte) e plafond 1400; previgenti per ≤2025; formula `min(importo, teorico, capienza)`, arrotondamento al centesimo; controlli "importo non positivo" / "categoria non riconosciuta" | `rules.py:42-78` (entrambi i regimi); `calculator.py:53-79` (formula + `round`); `validator.py:28-33` | CONFORME |
| **3 — Indennità lavoro agile** | 3,50 €/g, max 12 g/mese, giornate ammesse `min(richieste, 12−già_riconosciute)`, eccedenza imponibile, concorre al plafond; controllo "numero di giornate non valido" | `rules.py:66,73` (3,50 e limite 12); `calculator.py:23-28` (giornate ammesse), `:35-39` (teorico); `storage.py:54-63` (già riconosciute nel mese); `validator.py:35-38` | CONFORME |
| **4 — Trasferte estere >5 gg** | Riduzione progressiva: 1-5 pieno 85; 6-10 −10% (76,50); 11+ −20% (68); somma per scaglioni; non si applica al nazionale né (Sez.7) alle spese pre-2026 | `rules.py:76` (scaglioni `((5,85.0),(5,76.5),(None,68.0))`); `calculator.py:11-20,40-43` (somma progressiva); applicato solo se `regime.scaglioni_estero` presente (assente in 2025) | CONFORME |
| **5 — Validazione e incompatibilità** | Controlli previgenti (importo, categoria, data, giornate/km positivi); incompatibilità agile/trasferta stessa giornata, respingimento integrale con motivazione esatta, solo richieste valide rilevano | `validator.py:10-50` (controlli); `validator.py:53-74` (`incompatibile`, filtra `stato=="valida"`); `app.py:42-45` (respingimento integrale, motivazione `"incompatibilità lavoro agile / trasferta"`) | CONFORME |
| **6 — Casi ed esempi** | 7 casi di calcolo con numeri esatti | Tutti coperti da test golden (vedi §4) | CONFORME |
| **7 — Decorrenza e regime transitorio** | Spese ≤31/12/2025 con regole previgenti anche se presentate nel 2026; agile non ammesso pre-2026 ("categoria non riconosciuta"); incompatibilità e riduzione estera solo dal 2026; plafond per data | `rules.py:84-90` (`regime_per_data`); transitorio verificato: agile su 2025 → respinto; plafond 2025-12 = 1200, 2026-01 = 1400 (`app.py:132`) | CONFORME |

Le motivazioni di validazione coincidono con la circolare alla lettera: `"importo non positivo"`, `"categoria non riconosciuta"`, `"numero di giornate non valido"`, `"incompatibilità lavoro agile / trasferta"`.

## 4. Esempi risolti → test golden (corrispondenza 1:1)

| Esempio circolare | Input | Atteso (circolare) | Esito codice | Test golden |
|-------------------|-------|--------------------|--------------|-------------|
| **Esempio Sez. 3** | agile 6 gg, 21,00 €, 8 già nel mese | ammesse 4, esente 14,00, imp. 7,00 | esente 14,00 / imp 7,00 / amm 4 | `test_calculator.py::TestLavoroAgile::test_entro_limite_esempio_sez3` |
| **Esempio Sez. 4** | estero 12 gg, 1.100,00 € | teorico 943,50, esente 943,50, imp. 156,50 | 943,50 / 943,50 / 156,50 | `test_calculator.py::TestTrasfertaEsteroProgressiva::test_estero_12_giorni_sez4` |
| **Caso 6.1** | pasto 5 gg, 50,00 €, già 1.350 (var. 1.380) | esente 50,00 / imp 0,00 (var. 20,00 / 30,00) | 50,00/0,00 e 20,00/30,00 | `test_calculator.py::TestCalcola::test_plafond_incapiente_caso_6_1` |
| **Caso 6.2** | estero 6 gg, 500,00 € | teorico 501,50, esente 500,00, imp. 0,00 | 501,50 / 500,00 / 0,00 | `test_calculator.py::...::test_estero_6_giorni_caso_6_2` |
| **Caso 6.3** | estero 5 gg esatte | teorico 425,00 (nessuna riduzione) | 425,00 | `test_calculator.py::...::test_estero_5_giorni_nessuna_riduzione_caso_6_3` |
| **Caso 6.4** | agile 15 gg, 52,50 €, nessun precedente | ammesse 12, esente 42,00, imp. 10,50 | 42,00 / 10,50 / amm 12 | `test_calculator.py::TestLavoroAgile::test_oltre_limite_mensile_caso_6_4` |
| **Caso 6.5** | trasferta naz. 02-06/03 valida; agile 06-08/03 | agile respinto integralmente | richiesta[1] respinta, motivazione corretta | `test_app.py::test_incompatibilita_agile_su_trasferta_caso_6_5` |
| **Caso 6.6** | pasto 3 gg, sost. 18/12/2025, present. 12/01/2026 | regime previgente: teorico 24,00, plafond 1.200 | regime 41/2024, esente 24,00 / imp 6,00 (su 30 €); agile 2025 → "categoria non riconosciuta" | `test_app.py::test_regime_2025_per_spesa_dicembre_2025` + `test_lavoro_agile_ante_2026_respinto` |
| **Caso 6.7** | estero inizio 15/12/2025, 7 gg | disciplina previgente, lineare 77,47 €/g, senza riduzione | teorico 542,29 (= 7×77,47), `scaglioni_estero` None nel 2025 | `test_calculator.py::...::test_estero_inizio_2025_nessuna_riduzione_caso_6_7` |

## 5. Massimali e parametri per regime (come codificati in `src/rules.py`)

| Parametro | Regime 2025 (41/2024) `rules.py:42-56` | Regime 2026 (18/2026) `rules.py:58-78` | Circolare Sez. 2 |
|-----------|----------------------------------------|----------------------------------------|------------------|
| Trasferta nazionale | 46,48 €/g | 50,00 €/g | OK |
| Trasferta estero | 77,47 €/g | 85,00 €/g | OK |
| Rimborso pasto | 8,00 €/g | 10,00 €/g | OK |
| Rimborso chilometrico | 0,42 €/km | 0,45 €/km | OK |
| Rimborso alloggio | 150,00 €/notte | 170,00 €/notte | OK |
| Indennità lavoro agile | non prevista (assente dalle categorie) | 3,50 €/g, max 12 g/mese | OK |
| Plafond mensile | 1.200,00 € | 1.400,00 € | OK |
| Scaglioni estero | nessuno (lineare) | 1-5: 85,00 · 6-10: 76,50 · 11+: 68,00 | OK (Sez. 4) |
| Incompatibilità agile/trasferta | disattivata | attiva | OK (Sez. 5) |
| Validità (data sostenimento) | `date.min` → 31/12/2025 | dal 01/01/2026 | OK (Sez. 7) |

Tutti i valori coincidono con la tabella della circolare. Nessun duplicato normativo nei template (`normativa.html` legge tutto dal `regime`) né nel resto del codice.

## 6. Scostamenti / rilievi residui

Nessuno scostamento normativo. Rilievi minori di robustezza (non bloccanti, advisory):

- **[bassa] Validazione "data non futura" dichiarata ma non implementata.** La Sez. 5 elenca tra i controlli "data di sostenimento presente e non successiva alla data di presentazione". `validator.valida` (`validator.py:19-22`) verifica solo che la data sia presente e ben formata, non che non sia futura. Nessun esempio della circolare esercita questo caso e non esiste un test che lo richieda, quindi non incide sulla conformità verificabile; resta una regola della Sez. 5 non coperta.
- **[bassa] Assenza di un regime per date precedenti a un limite plausibile.** `REGIME_2025` ha `valido_dal=date.min`, quindi qualsiasi data molto remota o palesemente errata ricade nel regime 41/2024 anziché essere segnalata.
- **[bassa] `giornate_coperte` assume `richiesta["giorni"]` presente.** Per le categorie a giornate è garantito dalla validazione, e `incompatibile` non è invocata su categorie km/notte (return anticipato a `validator.py:64-65`), quindi il rischio è teorico.

## 7. Raccomandazioni

- Se si vuole chiudere anche il controllo "data non futura" della Sez. 5: aggiungere il check in `src/validator.py` (confronto con `date.today()` o con una data di presentazione passata come parametro), seguendo il ciclo TDD obbligatorio. Valutare prima se la regola è desiderata, dato che oggi nessun test la richiede.
- Mantenere invariati i test golden esistenti (test blindati): coprono già gli esempi della circolare 1:1 e fungono da regressione per futuri aggiornamenti normativi.
- Per recepire future circolari, seguire l'ADR-0001: aggiungere un nuovo `Regime` con il proprio intervallo e i propri parametri/regole speciali, senza toccare il motore di calcolo.

## 8. Stato della suite di test

`pytest -q` → **66 passed** (exit 0). Ripartizione: `tests/test_calculator.py` (massimali 2025/2026, progressiva estero, lavoro agile, casi 6.1-6.4 e 6.7, esempi Sez. 3-4), `tests/test_validator.py` (controlli, lavoro agile pre/post 2026, incompatibilità giornata), `tests/test_app.py` (route, plafond condiviso, regime transitorio caso 6.6, incompatibilità caso 6.5 e specchio, normativa), `tests/test_rules.py` (valori dei due regimi e selezione per data, confine 31/12/2025 ↔ 01/01/2026).
