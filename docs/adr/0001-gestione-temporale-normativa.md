# 1. Gestione temporale della normativa (parametri per periodo)

- **Stato**: Accettata
- **Data**: 2026-06-19
- **Decisori**: Gianni
- **Contesto normativo**: recepimento della Circolare MEF n. 18/2026, che sostituisce dal 2026 la Circolare n. 41/2024 (vedi `docs/ITA_circolare_mef_18_2026.pdf`)

## Contesto

L'applicazione calcola la quota esente/imponibile dei rimborsi spese applicando i
massimali della **sola Circolare 41/2024**, codificati come **costanti uniche** in
`src/rules.py` (`MASSIMALI_GIORNALIERI`, `MASSIMALE_KM`, `MASSIMALE_NOTTE`,
`PLAFOND_MENSILE`). Non esiste alcuna nozione di tempo: ogni richiesta è valutata con
gli stessi parametri, indipendentemente dalla data.

La Circolare 18/2026 rompe questo presupposto: introduce **due regimi che coesistono**.
La discriminante non è la data di presentazione della richiesta ma la **data di
sostenimento** della spesa (per le trasferte, la data di inizio):

- spese fino al **31/12/2025** → massimali e plafond 41/2024 (plafond 1.200 €), anche se
  la richiesta è presentata nel 2026;
- spese dal **01/01/2026** → nuovi massimali, plafond 1.400 €, nuova categoria *lavoro
  agile*, riduzione progressiva delle trasferte estere > 5 giorni, incompatibilità
  lavoro agile / trasferta.

Serve quindi decidere **come modellare parametri normativi che dipendono dalla data**,
in modo da poter recepire la 18/2026 e le circolari future senza riscrivere il motore di
calcolo a ogni cambio di normativa.

Fatto utile: il campo `data` di una richiesta **è già** la data di sostenimento, e
`storage.mese()` ne deriva già il mese (`AAAA-MM`). La data necessaria al lookup è quindi
già nel modello dati.

## Decisione

Introdurre in `src/rules.py` il concetto di **regime normativo per periodo di validità**
e sostituire l'accesso diretto alle costanti con una **funzione di lookup per data**.

1. Ogni regime è un insieme di parametri (massimali giornalieri, km, notte, plafond
   mensile, categorie ammesse, regole speciali attive) associato a un **intervallo di
   validità** sulla data di sostenimento.
2. Si definisce una funzione `regime_per_data(data)` (o equivalente) che restituisce il
   regime applicabile a quella data. Esistono due regimi: `2025` (41/2024, fino al
   31/12/2025) e `2026` (18/2026, dal 01/01/2026).
3. `calculator` e `validator` **non leggono più costanti globali**: ricevono il regime
   applicabile (derivato dalla data della richiesta) e operano su quello. La firma delle
   funzioni di dominio viene estesa per ricevere i parametri attivi anziché importarli.
4. `rules.py` resta la **fonte unica** dei parametri: cambia da "tabella di costanti" a
   "registro di regimi + funzione di selezione". Nessun valore normativo viene duplicato
   altrove (template e calcoli inclusi).

Implicazioni di modellazione che questa decisione abilita e vincola:

- **Plafond per data**: la capienza mensile usa il plafond del regime della richiesta
  (1.200 € per i mesi 2025, 1.400 € per i mesi 2026). Il plafond non si somma tra regimi.
- **Periodo di una trasferta**: per applicare la riduzione progressiva estera e
  l'incompatibilità giorno-per-giorno serve l'insieme delle giornate coperte. Si deriva
  dalla **data di inizio + numero di giornate consecutive** (`data` … `data + giorni-1`).
  Questa è una semplificazione esplicita: si assume che le giornate di una trasferta/
  lavoro agile siano **consecutive** a partire da `data`.

## Alternative considerate

- **Costanti duplicate con suffisso d'anno** (`MASSIMALI_2025`, `MASSIMALI_2026`, con
  `if` sparsi nei moduli). Scartata: i confronti per data si spargono nel codice, ogni
  nuova circolare moltiplica gli `if`, e i moduli di dominio tornano a dipendere dalle
  date — il contrario della separazione attuale.
- **Modulo/classe-strategia per circolare** (un file per ogni versione di normativa con
  la propria logica di calcolo). Più potente, ma sovradimensionato per un'app di ~550
  righe con due regimi: introduce gerarchie e indirezione non giustificate dal volume di
  variazione. Riconsiderabile se in futuro le *regole di calcolo* (non solo i valori)
  divergessero molto tra circolari.
- **Lasciare le costanti uniche e parametrizzare solo i valori** senza nozione di
  periodo. Scartata: non gestisce il regime transitorio (spese 2025 presentate nel 2026),
  che è un requisito esplicito della circolare.

## Conseguenze

**Positive**
- Il regime transitorio è gestito in modo dichiarativo: la data della richiesta
  determina i parametri, senza rami sparsi.
- Recepire una futura circolare = aggiungere un regime e il suo intervallo di validità.
- I moduli di dominio restano puri: ricevono i parametri, non li cercano.

**Negative / costi**
- Refactor delle firme di `calculator.calcola`, `calculator.massimale_teorico` e
  `validator.valida`, che oggi importano direttamente da `rules`.
- **I test che verificano valori esatti** (`test_calculator.py`, `test_app.py`,
  `test_normativa_mostra_massimali_vigenti`) usano date 2025 e i massimali 41/2024: vanno
  aggiornati o resi espliciti sul regime atteso.
- L'assunzione "giornate consecutive da `data`" è una semplificazione: trasferte con
  giornate non contigue non sono rappresentabili senza estendere il modello dati. Da
  rivalutare se emergesse il bisogno (eventuale ADR successivo).

## Note

Decisioni di dettaglio rinviate all'implementazione (non vincolate da questo ADR): nome
esatto della funzione di lookup, forma del regime (dict vs dataclass), e se la categoria
*lavoro agile* e la regola di incompatibilità meritino un ADR separato qualora il modello
dati delle giornate dovesse cambiare in modo sostanziale.

### Esito dell'implementazione (recepimento 18/2026)

A recepimento completato, le decisioni di dettaglio si sono concretizzate così:

- **Forma del regime**: dataclass `frozen` `Regime` in `src/rules.py`; registro `REGIMI`
  ordinato per data decrescente e funzione di lookup `regime_per_data(data)`.
- **Firme di dominio**: `calculator.calcola`/`massimale_teorico` e `validator.valida`
  ricevono un `regime` opzionale, derivato dalla data della richiesta se omesso.
- **Modello delle giornate** (Task 5): confermata la semplificazione "giornate
  consecutive da `data`", implementata in `storage.giornate_coperte` e consumata da
  `validator.incompatibile`. **Non** si è reso necessario un ADR separato: il modello
  dati delle giornate non è cambiato (resta `data` + numero di giornate). Andrà
  riconsiderato solo se servissero trasferte con giornate non contigue.
