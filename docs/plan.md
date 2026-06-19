# Piano di implementazione — Circolare MEF n. 18/2026

Recepimento della Circolare MEF 18/2026 (`docs/ITA_circolare_mef_18_2026.pdf`), che
sostituisce dal 2026 la 41/2024. Questo è un **piano**, non sviluppo: descrive cosa
fare, in che ordine e con quali strumenti.

## Principio di atomicità

Ogni task è **atomico**: una fetta verticale di lavoro che, da sola,

- lascia la suite di test **verde** (è la prova oggettiva dell'atomicità),
- non lascia il sistema in uno stato incoerente o a metà,
- è autonomamente committabile / rilasciabile (un commit o PR per task),
- ha un confine di responsabilità chiaro, inclusi i propri casi al confine
  temporale (regime transitorio): ogni feature possiede le proprie eccezioni, non
  esiste un task "calderone" che le raccoglie tutte.

## Strumenti da usare

- **Skill `recepisci-circolare`** — workflow guida per ogni task di recepimento.
- **Skill `calcolo-rimborso`** — regole di calcolo canoniche da applicare.
- **Agente `compliance-normativa`** — audit read-only codice ↔ circolare (Task 7 e a
  fine di ogni task con valori monetari).
- **Agente `orchestrator`** — coordina i task, fa rispettare TDD ed esegue `pytest`.
- **ADR-0001** (`docs/adr/0001-gestione-temporale-normativa.md`) — decisione
  architetturale di riferimento per la gestione temporale.

## Disciplina trasversale (vale per ogni task)

- **TDD obbligatorio**: ciclo Rosso → Implementazione → Verde. I test si scrivono
  prima del codice.
- **Test blindati**: i test golden derivati dalla circolare non si modificano per
  far passare il codice; si toccano solo se buggati o non più validi, con
  motivazione.
- **Fonte unica dei valori**: ogni massimale/plafond/soglia vive in `src/rules.py`,
  mai hardcoded altrove.
- **Lingua**: il codice segue la lingua dell'esistente (qui **italiano**:
  identificatori, commenti, docstring); UI e messaggi di validazione in italiano.
  Nessun identificatore inglese in codice italiano.
- **Definition of Done** di ogni task: `pytest -v` verde (come la CI, Python 3.12),
  inclusi i nuovi test golden.

## Pre-flight (gate bloccante)

**Ratifica dell'ADR-0001.** L'ADR è in stato *Proposta*. La direzione architetturale
(regime per periodo + lookup per data di sostenimento) condiziona tutti i task.
Prima di iniziare il Task 1, l'utente deve approvarlo (stato → *Accettata*) o
indicare una direzione diversa.

## Mappa dei task e dipendenze

```
Task 1 (refactor: infrastruttura regime, comportamento invariato)
   └─> Task 2 (regime 2026: valori + plafond + transitorio standard)
          ├─> Task 3 (lavoro agile, fetta verticale completa)
          └─> Task 4 (riduzione progressiva estero)
                 └─> Task 5 (incompatibilità + modello date)   [richiede 3 e 4]
Task 2..5 ──> Task 6 (finalizzazione documentazione)
Tutti ─────> Task 7 (audit di conformità finale)
```

Task 3 e Task 4 sono indipendenti tra loro: parallelizzabili dall'`orchestrator`
dopo il Task 2.

---

## Task 1 — Infrastruttura del regime per periodo (refactor a comportamento invariato)

**Obiettivo**: trasformare `src/rules.py` da costanti uniche a un **unico regime**
(quello attuale 41/2024) esposto tramite una funzione di selezione per data, e far
sì che `calculator`/`validator` ricevano il regime invece di importare costanti.
Nessun cambiamento di comportamento: serve solo la struttura.
**Dipendenze**: pre-flight. **Strumenti**: `recepisci-circolare` (Passi 2-3), ADR-0001.

- **Atomicità**: è un refactor puro. La prova è che **tutti i test esistenti restano
  verdi senza modifiche** ai loro assert.
- **Analisi**: forma del regime (dict vs dataclass) e firma della selezione (es.
  `regime_per_data(data)`, che in questo task restituisce sempre l'unico regime);
  mappare i call site che oggi importano costanti (`calculator`, `validator`, `app`,
  template `normativa.html`); confermare che la data di riferimento è
  `richiesta["data"]`.
- **Implementazione (TDD)**: definire l'unico regime con i valori 41/2024 odierni;
  rifattorizzare le firme di `calcola`, `massimale_teorico`, `valida` perché ricevano
  il regime; `app` lo deriva con `regime_per_data(richiesta["data"])`.
- **Test (scritti prima)**: `regime_per_data` restituisce il regime atteso per una
  data qualsiasi; i test esistenti continuano a passare invariati.
- **Verifica**: `pytest` verde; nessun valore normativo letto fuori da `rules.py`.

---

## Task 2 — Regime 2026: massimali, plafond e transitorio delle categorie standard

**Obiettivo**: introdurre il regime 2026 con i nuovi valori per le categorie a
calcolo lineare (trasferta Italia, pasto, chilometrico, alloggio, e trasferta estero
≤ 5 giorni) e attivare la selezione per data. Le regole speciali (lavoro agile,
riduzione progressiva, incompatibilità) sono fuori scope: arrivano nei task dedicati.
**Dipendenze**: Task 1. **Strumenti**: `recepisci-circolare` (Passi 3-6),
`calcolo-rimborso`.

Valori 2026 (Sez. 2): trasferta Italia 50,00 €/g; estero 85,00 €/g; pasto 10,00 €/g;
km 0,45 €/km; alloggio 170,00 €/notte; plafond 1.400 €/mese.

- **Atomicità**: la formula di calcolo non cambia (solo i numeri e il regime per
  data). Dopo questo task l'app è corretta per tutte le categorie senza regole
  speciali, e i casi a cavallo d'anno per queste categorie sono gestiti.
- **Analisi**: confermare i call site rifirmati nel Task 1; definire il confine di
  validità (≤ 31/12/2025 → 2025; ≥ 01/01/2026 → 2026) sulla data di sostenimento.
- **Implementazione (TDD)**: popolare il regime 2026; `regime_per_data` discrimina per
  data; la pagina `normativa.html` mostra il regime vigente (valori da `rules.py`).
- **Test (scritti prima)**
  - Golden dalla tabella 2026: un caso per categoria a calcolo lineare (regime 2026),
    inclusa una trasferta estero ≤ 5 giorni (85,00 €/g).
  - Transitorio Caso 6.6: pasto 3 giorni, sostenimento 18/12/2025, presentato
    12/01/2026 → regole 2025, teorico 24,00, plafond di riferimento 1.200,00.
  - **Aggiornare** gli assert esistenti che usano valori 2025 rendendoli espliciti sul
    regime (date 2025 → valori 41/2024). *(Modifica legittima: non più validi nella
    forma attuale perché il valore "vigente" ora dipende dalla data.)*
  - `/normativa` mostra i valori 2026.
- **Verifica**: `pytest` verde; audit rapido con `compliance-normativa` sui valori.

---

## Task 3 — Categoria indennità lavoro agile (fetta verticale completa)

**Obiettivo**: introdurre la categoria lavoro agile end-to-end: regole, calcolo,
validazione, form di inserimento, incluso il confine temporale. **Dipendenze**:
Task 2. **Strumenti**: `recepisci-circolare`, `calcolo-rimborso` (Sez. 3).

Regole (Sez. 3): esente 3,50 €/giornata, massimo 12 giornate/mese; le giornate oltre
la 12ª interamente imponibili; concorre al plafond mensile; **ammessa solo dal
01/01/2026**.

- **Atomicità**: tutto ciò che riguarda il lavoro agile (calcolo, validazione, UI,
  divieto ante-2026) è in questo task; nessun altro task lo tocca.
- **Analisi**: giornate ammesse
  `min(giornate_richieste, max(12 - giornate_già_rimborsate_nel_mese, 0))`; conteggio
  delle giornate già rimborsate nel mese (estende la logica di
  `storage.esente_riconosciuta_nel_mese`); il divieto ante-2026 deriva dal fatto che
  la categoria non esiste nel regime 2025.
- **Implementazione (TDD)**: categoria nel regime 2026 (`CATEGORIE`,
  `CATEGORIE_A_GIORNATE`); logica del limite mensile; validazione giornate > 0; opzione
  nel form `nuova_richiesta.html`.
- **Test (scritti prima)**
  - Esempio Sez. 3: già 8 giornate, richiesta 6 (21,00) → ammesse 4, esente 14,00,
    imponibile 7,00.
  - Caso 6.4: 15 giornate, nessun precedente (52,50) → ammesse 12, esente 42,00,
    imponibile 10,50.
  - Confine temporale: lavoro agile con data 2025 → respinto `"categoria non
    riconosciuta"`.
  - Route: `/nuova` registra una richiesta di lavoro agile valida.
- **Verifica**: `pytest` verde.

---

## Task 4 — Riduzione progressiva trasferte estere > 5 giorni

**Obiettivo**: massimale teorico a scaglioni per le trasferte estere oltre 5 giornate
nel regime 2026, incluso il comportamento al confine d'anno. **Dipendenze**: Task 2.
**Strumenti**: `recepisci-circolare`, `calcolo-rimborso` (Sez. 4).

Scaglioni (Sez. 4, regime 2026): giorni 1-5 → 85,00 €; 6-10 → 76,50 € (-10%); 11+ →
68,00 € (-20%). Massimale teorico = somma degli scaglioni. Non si applica alle
trasferte nazionali.

- **Atomicità**: completa la correttezza delle trasferte estere (il Task 2 copriva
  solo ≤ 5 giorni); nessun altro task tocca questo calcolo.
- **Analisi**: formalizzare gli scaglioni (`G1=min(G,5)`, `G2=min(max(G-5,0),5)`,
  `G3=max(G-10,0)`); la riduzione vale solo dal 01/01/2026 (data di inizio della
  trasferta), quindi una trasferta iniziata nel 2025 segue il regime 2025 senza
  scaglioni.
- **Implementazione (TDD)**: estendere `massimale_teorico` per `trasferta_estero` nel
  regime 2026; trasferta nazionale invariata.
- **Test (scritti prima)**
  - Caso 6.2: 6 giorni (500,00) → teorico 501,50, esente 500,00, imponibile 0.
  - Sez. 4: 12 giorni (1.100,00) → teorico 943,50, esente 943,50, imponibile 156,50.
  - Caso 6.3: 5 giorni esatti → nessuna riduzione, teorico 425,00.
  - Caso 6.7: trasferta estera iniziata nel 2025 → disciplina previgente (77,47 €/g,
    senza scaglioni).
- **Verifica**: `pytest` verde.

---

## Task 5 — Incompatibilità lavoro agile / trasferta (+ modello date)

**Obiettivo**: respingere integralmente una richiesta se una sua giornata si
sovrappone a una richiesta valida incompatibile dello stesso dipendente.
**Dipendenze**: Task 3 e Task 4 (servono entrambe le categorie coinvolte).
**Strumenti**: `recepisci-circolare`, `calcolo-rimborso` (Sez. 5).

- **Atomicità**: il modello delle giornate coperte e la regola di incompatibilità
  sono un'unica feature inscindibile (l'helper sulle date non ha valore senza il suo
  unico consumatore, la validazione di incompatibilità). Vale solo dal 01/01/2026.
- **Analisi**: derivare l'insieme delle giornate coperte da `data` + giornate
  consecutive (`data` … `data + giorni-1`), secondo la semplificazione di ADR-0001
  (valutare un ADR di dettaglio se servissero giornate non contigue); confronto solo
  con richieste **valide** già registrate.
- **Implementazione (TDD)**: helper per l'insieme di giornate; controllo in
  `validator`; respingimento integrale con motivazione `"incompatibilità lavoro agile
  / trasferta"`.
- **Test (scritti prima)**
  - Caso 6.5: trasferta nazionale 02→06/03/2026 valida; lavoro agile 06→08/03/2026 →
    respinto (sovrapposizione sul 06/03).
  - Caso speculare: lavoro agile valido poi trasferta che lo include → respinta.
  - Controprova: una richiesta respinta preesistente NON genera incompatibilità.
- **Verifica**: `pytest` verde.

---

## Task 6 — Finalizzazione della documentazione

**Obiettivo**: allineare la documentazione allo stato finale del codice.
**Dipendenze**: Task 2-5. **Strumenti**: `recepisci-circolare` (Passo 7).

- **Atomicità**: tocca solo documentazione, nessun codice; isolato e a basso rischio.
- **Analisi**: individuare le sezioni da aggiornare.
- **Implementazione**: `CLAUDE.md` sezione **Boundaries** (la 18/2026 diventa
  "implementata"; rimuovere i limiti superati); aggiornare l'ADR-0001 con eventuali
  decisioni emerse (es. modello date del Task 5); aggiornare il README se necessario.
- **Test/Verifica**: la suite resta verde (nessuna modifica al codice); coerenza tra
  documentazione e comportamento implementato.

---

## Task 7 — Audit di conformità finale

**Obiettivo**: prova oggettiva che il codice implementa fedelmente l'intera 18/2026.
**Dipendenze**: Task 1-6. **Strumenti**: agente `compliance-normativa`.

- **Atomicità**: task di sola verifica; eventuali correzioni emerse si gestiscono come
  loro micro-cicli TDD prima di chiudere.
- **Analisi**: lanciare `compliance-normativa` sull'intera circolare, usando tutti i
  Casi 6.1-6.7 e gli esempi delle Sez. 3-4 come oracolo.
- **Implementazione**: correggere gli scostamenti del rapporto (ognuno col proprio
  ciclo Rosso→Verde se richiede codice).
- **Test**: ogni esempio risolto della circolare ha un test golden verde
  corrispondente.
- **Verifica**: rapporto di conformità con esito **CONFORME**; `pytest -v` verde.

---

## Chiusura

Commit tematici in italiano su branch dedicato + PR (solo su richiesta dell'utente),
un commit per task, con i test golden a dimostrazione della conformità.
