# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Lingua

**Codice** (nomi di funzioni/variabili, commenti, docstring): segui la lingua del codice già scritto. In questo repo l'esistente è in **italiano** (`carica`, `valida`, `massimale_teorico`, ...), quindi continua in italiano per coerenza — non introdurre identificatori inglesi in mezzo a codice italiano, e non riscrivere l'esistente. (La preferenza generale è inglese per il codice, ma qui prevale la consistenza con l'esistente.)

**Testo rivolto all'utente e documentazione**: UI dei template e messaggi di validazione restano in italiano (è uno strumento HR italiano).

## Comandi

```bash
source .venv/bin/activate          # ambiente virtuale già presente in .venv
pip install -r requirements.txt    # flask>=3.0, pytest>=8.0

flask --app src.app run            # avvia la webapp su http://127.0.0.1:5000

pytest                             # tutti i test
pytest -v                          # come li esegue la CI
pytest tests/test_calculator.py    # un singolo file
pytest tests/test_app.py::test_plafond_mensile_condiviso_tra_richieste  # un singolo test
```

`pyproject.toml` imposta `pythonpath = ["."]` e `testpaths = ["tests"]`, quindi gli import `from src import ...` funzionano senza installare il package e `pytest` trova i test da solo. Non c'è uno script di build: è un'app Flask eseguita direttamente.

## Testing

- **Metodo — TDD obbligatorio**: ciclo **Rosso → Implementazione → Verde**. Scrivi prima il test che fallisce, poi il codice minimo che lo fa passare. Vale per bugfix, feature e aggiornamenti normativi.
- **Test blindati**: una volta scritto, un test **non si modifica per farlo passare**. È modificabile solo se è (a) **buggato** o (b) **non più valido** (es. normativa cambiata); in quei casi correggilo esplicitamente, motivando il perché. Quando un test fallisce, l'ipotesi di default è che sia sbagliato il codice, non il test.
- **Framework**: pytest. I test stanno in `tests/`, un file per modulo di dominio: `test_calculator.py`, `test_validator.py`, `test_app.py`.
- **"Passing"**: la suite passa quando `pytest` esce con codice 0 e tutti i test sono verdi; la CI (`.github/workflows/ci.yml`) esegue `pytest -v` su **Python 3.12** a ogni push su `main` e a ogni pull request. Considera "fatto" un cambiamento solo dopo che `pytest` passa in locale.
- I test del calcolo (`test_calculator.py`) e di `test_app.py` verificano **valori monetari esatti** contro i massimali di `rules.py` (es. `46.48`, `77.47`, `1200.00`): cambiare i parametri normativi **richiede aggiornare gli assert corrispondenti**, altrimenti la suite si rompe.
- I test delle route fanno il monkeypatch di `storage.PERCORSO_DATI` su `tmp_path`, quindi **non toccano** `data/richieste.json` reale. Mantieni questo isolamento in ogni nuovo test che scrive su disco.
- Quando aggiungi logica di dominio, aggiungi il test nel file del modulo corrispondente.

## Structure

Webapp Flask monolitica per il calcolo dei rimborsi spese dei dipendenti, senza database: la persistenza è un singolo file JSON (`data/richieste.json`). La logica di dominio è separata dalle route in moduli puri e facilmente testabili.

```
src/
├── app.py          # route Flask + orchestrazione (_registra)
├── rules.py        # parametri normativi vigenti (massimali, plafond, categorie)
├── calculator.py   # calcolo quota esente / imponibile (puro)
├── validator.py    # regole di validazione (puro)
├── storage.py      # persistenza JSON + concetto di "mese"
├── templates/      # pagine Jinja (estendono base.html)
└── static/         # CSS e JavaScript
data/richieste.json # archivio richieste
tests/              # test pytest, un file per modulo
```

**Flusso di una richiesta** (`src/app.py::_registra`): la route raccoglie il form → `validator.valida` decide se è valida → se valida, `storage.esente_riconosciuta_nel_mese` calcola quanta esenzione il dipendente ha già consumato nel mese → `calculator.calcola` produce quota esente, quota imponibile e dettaglio → la richiesta (con `stato` "valida"/"respinta") viene aggiunta e l'intero elenco riscritto su disco.

**Moduli di dominio** (nessuna dipendenza da Flask):
- `src/rules.py` — unica fonte dei parametri normativi: massimali giornalieri, massimale km/notte, `PLAFOND_MENSILE`, categorie. Modificare qui per aggiornamenti normativi. `CATEGORIE_A_GIORNATE` distingue le categorie che si calcolano per giornate dalle altre (chilometrico → km, alloggio → notti).
- `src/calculator.py` — calcolo puro. `massimale_teorico` dipende dalla categoria; `calcola` applica `esente = min(importo, massimale_teorico, capienza_plafond_residua)` e mette il resto come imponibile.
- `src/validator.py` — restituisce sempre `(bool, motivazione)`; le richieste non valide vengono comunque salvate con `stato="respinta"`, non scartate.
- `src/storage.py` — load/save JSON, `prossimo_id`, e il concetto di "mese" (`AAAA-MM`, derivato da `data[:7]`) usato per raggruppare e per il plafond mensile.

**Concetto chiave — plafond mensile**: ogni dipendente ha un tetto di esenzione mensile (`PLAFOND_MENSILE`) condiviso tra tutte le sue richieste valide dello stesso mese. La quota esente di una nuova richiesta è limitata dalla capienza residua del plafond, quindi **l'ordine e lo stato delle richieste esistenti influenzano il calcolo** di quelle successive.

**Route** (`src/app.py`): `/nuova` (GET/POST), `/richieste` (elenco filtrabile per dipendente/mese), `/riepilogo` (totali per mese+dipendente con % plafond), `/normativa` (massimali vigenti). Template Jinja in `src/templates/` (estendono `base.html`), asset statici in `src/static/`.

## Code style

- **Nessun linter o formatter configurato** nel repo (niente ruff/black/flake8). Segui per imitazione lo stile dei file esistenti, non introdurre tool nuovi senza richiesta.
- Convenzioni osservate da rispettare:
  - Ogni modulo e funzione pubblica ha una **docstring in italiano** (riga singola dove basta).
  - Naming `snake_case` in italiano per funzioni e variabili; helper privati prefissati con `_` (es. `_registra`, `_numero`, `_intero`).
  - Le funzioni di dominio sono **pure**: niente I/O in `calculator.py`/`validator.py`; la persistenza vive solo in `storage.py` e l'orchestrazione in `app.py`.
  - `validator.valida` restituisce sempre la tupla `(bool, motivazione)`; mantieni questo contratto.
  - Gli importi monetari si **arrotondano al centesimo** con `round(x, 2)` al momento del calcolo.
  - Indentazione a 4 spazi, stringhe con virgolette doppie, import raggruppati (stdlib, terze parti, `from src import ...`).
- **Non duplicare i parametri normativi**: ogni massimale/plafond deve venire da `src/rules.py`, mai hardcoded altrove (template e calcoli inclusi).

## Git workflow

- Commit **piccoli e tematici**, messaggi in **italiano** con la prima lettera maiuscola, in stile descrittivo come quelli esistenti (es. `Configura pytest: aggiungi la radice del progetto al pythonpath`).
- Branch principale: `main` (la CI gira su push a `main` e su ogni PR). **Non committare né fare push direttamente su `main`**: crea un branch e apri una PR.
- Committa o fai push **solo se l'utente lo chiede esplicitamente**. Termina i messaggi di commit con il trailer `Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>`.
- Apri una PR solo quando i test passano localmente. Usa `gh` per le operazioni GitHub.
- Non committare artefatti ignorati da `.gitignore` (`.venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`).

## Boundaries — cosa l'app fa e cosa NON fa

Stato attuale e limiti da conoscere prima di intervenire:

- **Normativa**: sono recepite **due circolari coesistenti**, selezionate per **data di sostenimento** (`regime_per_data` in `src/rules.py`): la **41/2024** (massimali 2025, plafond 1.200 €) per le spese fino al 31/12/2025 e la **18/2026** (massimali 2026, plafond 1.400 €) dal 01/01/2026. La logica temporale è implementata come **regimi per periodo** (vedi `docs/adr/0001-gestione-temporale-normativa.md`): il regime transitorio (spese 2025 presentate nel 2026) è gestito. Sono recepite anche le novità della 18/2026: **categoria lavoro agile** (3,50 €/g, max 12 g/mese), **riduzione progressiva delle trasferte estere > 5 giorni** (scaglioni 85/76,50/68) e **incompatibilità lavoro agile/trasferta** (respingimento integrale sulla giornata sovrapposta). Le date di una trasferta/lavoro agile sono assunte **consecutive** a partire da `data` (semplificazione di ADR-0001). Per recepire una circolare futura: aggiungi un regime e il suo intervallo di validità in `rules.py`.
- **Persistenza**: file JSON letto e riscritto interamente a ogni operazione. **Niente concorrenza**: scritture simultanee si sovrascrivono; va bene solo per uso interno mono-utente.
- **Nessuna autenticazione, nessun database, nessun servizio esterno.**
- **`data/richieste.json` è un file dati reale**: non modificarlo o cancellarlo a mano; i test usano `tmp_path` apposta per non toccarlo.
- Le richieste non valide **non vengono scartate**: si salvano con `stato="respinta"` e una `motivazione`. Mantieni questo comportamento.

Indicazioni per Claude:
- Per un aggiornamento normativo, parti da `src/rules.py` e aggiorna in parallelo gli assert dei test che verificano valori esatti.
- Non aggiungere dipendenze, framework o tool (linter, DB, ORM) senza che l'utente lo chieda.
- Avvia il server o esegui i test pure quando serve verificare; chiedi conferma prima di azioni distruttive o di commit/push.
