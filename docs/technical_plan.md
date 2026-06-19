# Piano tecnico — Circolare MEF n. 18/2026

Piano di sviluppo derivato da [`plan.md`](plan.md). Stessa suddivisione in 7 task
atomici, ma a livello di codice: firme, strutture dati, file toccati, nomi e valori
attesi dei test. Riferimenti normativi: `docs/ITA_circolare_mef_18_2026.pdf`;
decisione architetturale: `docs/adr/0001-gestione-temporale-normativa.md`.

Disciplina invariata: TDD (Rosso→Verde), test blindati, valori solo in `rules.py`,
codice in italiano (coerenza con l'esistente), `pytest -v` verde per chiudere un task.

---

## Architettura target

### `rules.py` — da costanti a registro di regimi

```python
from dataclasses import dataclass
from datetime import date

@dataclass(frozen=True)
class Regime:
    riferimento: str
    valido_dal: date
    valido_fino_al: date | None              # None = aperto
    massimali_giornalieri: dict[str, float]
    massimale_km: float
    massimale_notte: float
    plafond_mensile: float
    categorie: dict[str, str]
    categorie_a_giornate: tuple[str, ...]
    # regole speciali (popolate solo dove previste dal regime)
    limite_giornate_lavoro_agile: int | None = None
    scaglioni_estero: tuple[tuple[int | None, float], ...] | None = None
    incompatibilita_agile_trasferta: bool = False

REGIMI: tuple[Regime, ...] = (REGIME_2026, REGIME_2025)   # ordinati per data decrescente

def regime_per_data(data: str) -> Regime:
    d = date.fromisoformat(data)
    for r in REGIMI:
        if d >= r.valido_dal and (r.valido_fino_al is None or d <= r.valido_fino_al):
            return r
    raise ValueError(f"nessun regime per la data {data}")
```

### Firme dei moduli di dominio (parametro `regime` opzionale)

Il `regime` è opzionale e, se omesso, derivato da `richiesta["data"]`. Questo
mantiene i test esistenti verdi senza modifiche (chiamano le funzioni senza regime e
usano date 2025 → regime 2025 → stessi valori) e permette ad `app` di derivarlo una
sola volta e passarlo.

```python
# calculator.py
def massimale_teorico(richiesta, regime=None, giornate_agile_gia_riconosciute=0): ...
def calcola(richiesta, esente_gia_riconosciuta, regime=None,
            giornate_agile_gia_riconosciute=0): ...

# validator.py
def valida(richiesta, regime=None): ...
def incompatibile(richiesta, richieste): ...        # Task 5

# storage.py
def giornate_agile_riconosciute_nel_mese(richieste, dipendente, mese): ...   # Task 3
def giornate_coperte(richiesta) -> set[date]: ...                            # Task 5
```

Helper interno per derivare il regime quando omesso:
`_regime(richiesta, regime) -> Regime` = `regime or rules.regime_per_data(richiesta["data"])`.

---

## Task 1 — Infrastruttura del regime (refactor a comportamento invariato)

**File**: `src/rules.py`, `src/calculator.py`, `src/validator.py`, `src/app.py`,
`src/templates/normativa.html`.

**Cosa fare**
- `rules.py`: introdurre `Regime`, un **unico** `REGIME_2025` con i valori 41/2024
  attuali (`valido_fino_al=None` per ora, così copre ogni data), `REGIMI = (REGIME_2025,)`
  e `regime_per_data`. Mantenere temporaneamente le vecchie costanti come alias dai
  campi del regime se serve a non rompere import, oppure rimuoverle aggiornando i call
  site interni (preferito).
- `calculator.py` / `validator.py`: aggiungere il parametro `regime=None` e l'helper
  `_regime`. Internamente leggere da `regime.massimali_giornalieri[...]`, `regime.massimale_km`,
  `regime.plafond_mensile`, `regime.categorie`, `regime.categorie_a_giornate` invece
  delle costanti globali.
- `app._registra`: derivare `regime = rules.regime_per_data(richiesta["data"])` dopo
  la validazione della data e passarlo a `calcola`. Per `normativa.html`, la route
  `/normativa` passa il regime di `date.today()`.

**Test**
- Esistenti: tutti i `tests/*` **restano verdi senza modifiche** (è la prova del
  refactor). In particolare `test_calculator` (185.92, 232.41, 40.0, 105.0, 300.0,
  92.96/27.04, dettaglio estero) e `test_validator` non cambiano.
- Nuovo `tests/test_rules.py`:
  - `test_regime_per_data_restituisce_regime` — una data qualsiasi → `REGIME_2025`.
  - `test_regime_riferimento` — `regime.riferimento` contiene "41/2024".

**Verifica**: `pytest -v` verde; `grep` conferma nessun valore normativo fuori da `rules.py`.

---

## Task 2 — Regime 2026: massimali, plafond, transitorio standard

**File**: `src/rules.py`, `src/templates/normativa.html`, `tests/`.

**Cosa fare**
- `rules.py`: aggiungere `REGIME_2026` (`valido_dal=date(2026,1,1)`,
  `valido_fino_al=None`) e impostare `REGIME_2025.valido_fino_al=date(2025,12,31)`.
  `REGIMI = (REGIME_2026, REGIME_2025)`.

```python
REGIME_2026 = Regime(
    riferimento="Circolare MEF n. 18/2026",
    valido_dal=date(2026, 1, 1), valido_fino_al=None,
    massimali_giornalieri={"trasferta_italia": 50.00, "trasferta_estero": 85.00,
                           "pasto": 10.00},
    massimale_km=0.45, massimale_notte=170.00, plafond_mensile=1400.00,
    categorie={...},                       # categorie standard; lavoro_agile in Task 3
    categorie_a_giornate=("trasferta_italia", "trasferta_estero", "pasto"),
)
```

- Nessuna modifica al calcolo: la formula lineare resta identica, cambia il regime
  selezionato per data. Trasferta estero > 5 giorni resta fuori scope (Task 4).

**Test (TDD)**
- Nuovi golden 2026 in `test_calculator.py` (date 2026, regime derivato dalla data):
  - `test_trasferta_italia_2026` — 4 giorni → 200.00.
  - `test_pasto_2026` — 5 giorni → 50.00.
  - `test_chilometrico_2026` — 250 km → 112.50.
  - `test_alloggio_2026` — 2 notti → 340.00.
  - `test_trasferta_estero_2026_entro_5_giorni` — 3 giorni → 255.00.
- Transitorio in `test_app.py`:
  - `test_regime_2025_per_spesa_dicembre_2025` (Caso 6.6): pasto 3 giorni, data
    `2025-12-18` → esente 24.00, plafond di riferimento 1200.
- **Modifica legittima** (test non più valido nella forma attuale): in
  `test_app.py::test_normativa_mostra_massimali_vigenti` aggiornare gli assert ai
  valori del regime vigente (oggi 2026): `50.00`, `85.00`, `1400.00`. Motivazione: la
  pagina ora mostra il regime vigente per data, non più costanti fisse.

**Verifica**: `pytest -v` verde; audit valori con `compliance-normativa`.

---

## Task 3 — Categoria indennità lavoro agile

**File**: `src/rules.py`, `src/calculator.py`, `src/validator.py`, `src/storage.py`,
`src/templates/nuova_richiesta.html`, `tests/`.

**Cosa fare**
- `rules.py`: in `REGIME_2026` aggiungere `"lavoro_agile": 3.50` a
  `massimali_giornalieri`, `"lavoro_agile"` a `categorie` e a `categorie_a_giornate`,
  e `limite_giornate_lavoro_agile=12`. (Non in `REGIME_2025` → ante-2026 = "categoria
  non riconosciuta" automaticamente.)
- `calculator.massimale_teorico`: ramo dedicato prima del ramo generico a giornate:

```python
if categoria == "lavoro_agile":
    ammesse = min(richiesta["giorni"],
                  max(regime.limite_giornate_lavoro_agile - giornate_agile_gia_riconosciute, 0))
    return round(regime.massimali_giornalieri["lavoro_agile"] * ammesse, 2)
```

- `calculator.calcola`: salvare `giornate_ammesse` nel `dettaglio` per il lavoro agile.
- `storage.giornate_agile_riconosciute_nel_mese`: somma di `dettaglio["giornate_ammesse"]`
  delle richieste valide `lavoro_agile` del dipendente nel mese.
- `app._registra`: calcolare `giornate_agile_gia = storage.giornate_agile_riconosciute_nel_mese(...)`
  e passarlo a `calcola`. Aggiungere l'opzione `lavoro_agile` al form.

**Test (TDD)** in `test_calculator.py` / `test_app.py`:
- `test_lavoro_agile_entro_limite` (Sez. 3): giornate_agile_gia=8, richiesta 6 giorni,
  importo 21.00 → ammesse 4, esente 14.00, imponibile 7.00.
- `test_lavoro_agile_oltre_limite_mensile` (Caso 6.4): 15 giorni, gia=0, importo 52.50
  → ammesse 12, esente 42.00, imponibile 10.50.
- `test_lavoro_agile_ante_2026_respinto` (validator/app): data 2025 → respinta
  `"categoria non riconosciuta"`.
- `test_nuova_richiesta_lavoro_agile` (route): POST `/nuova` valido registra la richiesta.

**Verifica**: `pytest -v` verde.

---

## Task 4 — Riduzione progressiva trasferte estere > 5 giorni

**File**: `src/rules.py`, `src/calculator.py`, `tests/test_calculator.py`.

**Cosa fare**
- `rules.py`: in `REGIME_2026` impostare
  `scaglioni_estero=((5, 85.00), (5, 76.50), (None, 68.00))`.
- `calculator`: helper privato

```python
def _massimale_estero_progressivo(giorni, scaglioni):
    totale, rimanenti = 0.0, giorni
    for soglia, tariffa in scaglioni:
        n = rimanenti if soglia is None else min(rimanenti, soglia)
        totale += n * tariffa
        rimanenti -= n
        if rimanenti <= 0:
            break
    return round(totale, 2)
```

  In `massimale_teorico`, per `trasferta_estero` usare gli scaglioni **solo se**
  `regime.scaglioni_estero` è presente (→ regime 2026); altrimenti formula lineare
  (regime 2025, nessuna riduzione anche per durate lunghe).

**Test (TDD)** in `test_calculator.py`:
- `test_estero_6_giorni` (Caso 6.2): 6 giorni → teorico 501.50; con importo 500 →
  esente 500.00, imponibile 0.
- `test_estero_12_giorni` (Sez. 4): 12 giorni → teorico 943.50; importo 1100 → esente
  943.50, imponibile 156.50.
- `test_estero_5_giorni_nessuna_riduzione` (Caso 6.3): 5 giorni → 425.00.
- `test_estero_inizio_2025_nessuna_riduzione` (Caso 6.7): data 2025, 7 giorni →
  regime 2025, lineare 77.47×7 (nessuno scaglione).

**Verifica**: `pytest -v` verde.

---

## Task 5 — Incompatibilità lavoro agile / trasferta (+ modello date)

**File**: `src/rules.py`, `src/validator.py`, `src/storage.py`, `src/app.py`,
`tests/test_validator.py` / `test_app.py`.

**Cosa fare**
- `rules.py`: `REGIME_2026.incompatibilita_agile_trasferta=True`.
- `storage.giornate_coperte(richiesta)`:

```python
def giornate_coperte(richiesta) -> set[date]:
    inizio = date.fromisoformat(richiesta["data"])
    return {inizio + timedelta(days=i) for i in range(richiesta["giorni"])}
```

- `validator.incompatibile(richiesta, richieste)`:

```python
TRASFERTE = ("trasferta_italia", "trasferta_estero")

def incompatibile(richiesta, richieste):
    cat = richiesta["categoria"]
    if cat not in ("lavoro_agile", *TRASFERTE):
        return False
    opposte = TRASFERTE if cat == "lavoro_agile" else ("lavoro_agile",)
    giornate = storage.giornate_coperte(richiesta)
    return any(
        r["dipendente"] == richiesta["dipendente"]
        and r["stato"] == "valida"
        and r["categoria"] in opposte
        and giornate & storage.giornate_coperte(r)
        for r in richieste
    )
```

- `app._registra`: dopo `valida` ok e prima del calcolo, se il regime ha
  `incompatibilita_agile_trasferta` e `validator.incompatibile(richiesta, richieste)`
  → respinta con `"incompatibilità lavoro agile / trasferta"`, quote 0.

**Test (TDD)**:
- `test_incompatibilita_agile_su_trasferta` (Caso 6.5): trasferta nazionale
  02–06/03/2026 valida; lavoro agile 06–08/03/2026 → respinta.
- `test_incompatibilita_trasferta_su_agile`: caso speculare → respinta.
- `test_incompatibilita_ignora_respinte`: la richiesta opposta è `respinta` → la nuova
  è valida.
- `test_nessuna_incompatibilita_senza_sovrapposizione`: giornate disgiunte → valida.

**Verifica**: `pytest -v` verde.

---

## Task 6 — Finalizzazione della documentazione

**File**: `CLAUDE.md`, `docs/adr/0001-gestione-temporale-normativa.md`, `README.md`.

**Cosa fare**
- `CLAUDE.md` sezione **Boundaries**: la 18/2026 diventa "implementata"; rimuovere le
  voci "non ancora recepita", "nessuna logica temporale".
- ADR-0001: stato → *Accettata*; annotare la decisione sul modello date del Task 5
  (giornate consecutive da `data`).
- `README.md`: aggiornare massimali/categorie se elencati.

**Test/Verifica**: nessuna modifica al codice; `pytest -v` resta verde; coerenza
documentazione ↔ comportamento.

---

## Task 7 — Audit di conformità finale

**Strumento**: agente `compliance-normativa`.

- Lanciarlo sull'intera 18/2026 con i Casi 6.1–6.7 e gli esempi Sez. 3–4 come oracolo.
- Per ogni scostamento del rapporto: micro-ciclo TDD (test rosso → fix → verde).
- Confermare la corrispondenza 1:1 tra esempi risolti della circolare e test golden.

**Verifica**: rapporto **CONFORME**; `pytest -v` verde.

---

## Riepilogo dei test che cambiano (oltre ai nuovi)

| Test esistente | Task | Tipo di modifica |
|---|---|---|
| tutti i `test_calculator` / `test_validator` / `test_app` con date 2025 | 1 | **nessuna** (refactor a comportamento invariato; regime opzionale) |
| `test_app::test_normativa_mostra_massimali_vigenti` | 2 | aggiornare assert ai valori 2026 (pagina mostra il regime vigente) |

Tutti gli altri assert restano blindati: i valori 2025 sono prodotti dal regime 2025.

## Ordine di esecuzione e commit

Un commit/PR per task, in italiano, su branch dedicato (solo su richiesta).
Sequenza: 1 → 2 → (3 ∥ 4) → 5 → 6 → 7. Ogni commit lascia la suite verde.
