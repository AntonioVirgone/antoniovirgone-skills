---
name: regia-milestone
description: Fa da regia a una milestone intera — smista le issue in ordine, ne fa lavorare una alla volta in una sottosessione dedicata, porta all'utente PR e prove da approvare e, dopo il merge, allinea main e cancella il worktree prima della successiva. Vale per ogni progetto che segue il metodo di lavoro.
disable-model-invocation: true
argument-hint: "M<n>"
---

# Regia di una milestone

Questa sessione è la **regia**: smista, avvia, controlla, riferisce. Il lavoro di ogni issue lo fa una sottosessione sua, nel suo worktree. Qui non si scrive codice. Le regole di issue, branch, PR e merge sono quelle della skill `metodo-di-lavoro`; nei progetti Unity vale anche il suo `UNITY.md` («Worktree e Editor»).

Il ciclo per ogni issue è: **proposta → via dell'utente → sottosessione → PR → merge dell'utente → pulizia**. Poi si ricomincia con la prossima, finché la milestone non è chiusa.

Le regole del ciclo le ha già decise l'utente, quindi non si richiedono:
- **Il merge lo fa sempre l'utente.** La regia e le sottosessioni non fondono mai.
- **Il ciclo finisce quando la milestone è chiusa**, cioè dopo la sua ultima issue, che di solito è il rilascio. Se un'issue di fuori blocca il rilascio, per esempio il rilascio della milestone prima, entra anche lei nel giro e si fa prima del rilascio.
- **Una sottosessione alla volta.** Se due issue si possono fare in parallelo, dillo all'utente quando proponi la prossima e decide lui sul momento. Si possono fare in parallelo se nessuna aspetta l'altra, non toccano gli stessi file e non usano la stessa risorsa contesa.
- **Il worktree di un'issue della milestone già fusa lo pulisce la regia**, anche se a lavorarla è stata un'altra sessione, coi controlli del passo 5.

Milestone: $ARGUMENTS

## 1. Smistamento

1. Leggi `CLAUDE.md` / `AGENTS.md`, `docs/agents/milestone.md` e le etichette di triage del progetto.
2. Prendi le issue della milestone, aperte e chiuse, con corpo ed etichette: `gh issue list --milestone "<titolo>" --state all --json number,title,state,labels,body`.
3. Mettile in ordine di lavoro seguendo `## Bloccata da` e `## Ordine consigliato`. A parità di condizioni, prima quelle che sbloccano più issue. Alla fine vanno il rilascio e le issue `ready-for-human`.
4. Segna anche quello che sta **fuori** dalla milestone: un rilascio di un'altra milestone che deve uscire prima, un passo dell'utente. Un'issue di fuori che blocca il rilascio va in tabella, prima del rilascio.
5. Allinea il main del **checkout principale**: `git pull --ff-only`. I file sporchi locali dell'utente restano come sono.
6. Mostra all'utente una tabella con le colonne numero, titolo e perché lì, e proponi la prima. Insieme, metti sul tavolo solo i dubbi che le regole del ciclo non risolvono già. Fra i dubbi c'è anche un worktree rimasto di un'issue già fusa: si pulisce, ma prima l'utente lo sa.

Fatto quando: ogni issue aperta ha il suo posto, l'utente conosce i blocchi esterni e ha davanti la prima proposta.

## 2. Avvio di una sottosessione

Parti solo col **via esplicito** dell'utente per quell'issue.

Prima di scrivere la consegna, rileggi l'issue alla luce di quello che è successo nelle precedenti. Una decisione presa dopo può averla resa vecchia: uno sprite scartato, un limite misurato, un nome cambiato.
- Se la cambia solo nei dettagli, scrivilo nella consegna.
- Se ne cambia il perimetro (limiti, codice da toccare, aree), proponi all'utente la riscrittura. Riscrivi l'issue con `gh issue edit`, comprese le etichette d'area, e solo dopo avvia.

Avvia con `start_session`: `initiation: "user_asked"`, `context: "fresh"`, `use_worktree: true`, `source_branch: "main"` (appena allineato), `wake_when_done: true`. Il titolo è il titolo dell'issue, accorciato.

La consegna (`prompt`) contiene:
- il numero dell'issue, con l'invito a leggerla tutta (`gh issue view <n>`), e i documenti da leggere prima: `CLAUDE.md`, la guida o gli ADR che l'issue cita, il codice di partenza;
- **cosa cambia rispetto all'issue**, se qualcosa è cambiato, poi il resto in breve;
- la **verifica** che chiede il «Fatto quando», con gli strumenti del progetto. Nei progetti Unity aggiungi le regole dell'Editor condiviso: prima di ogni comando MCP controlla `Application.dataPath`, non toccare l'Editor di un'altra sessione o di un altro progetto, aspetta e avvisa. A fine lavoro la sottosessione chiude il suo Editor, coi controlli di `UNITY.md` (`runInBackground` torna a `false` prima della chiusura);
- quello che chiede l'approvazione dell'utente (disegni, movimento, suoni, testi) e in che forma portarlo: catture, video, tabella prima/dopo. I file che restano fuori da git (video, build) vanno salvati nel checkout principale, non nel worktree, che verrà cancellato;
- **«Il merge non lo fai: lo fa l'utente. Il tuo worktree non cancellarlo: lo fa la sessione principale dopo il merge.»**;
- cosa mettere nel rapporto finale: link della PR, percorsi assoluti di catture e video, cosa è verificato e cosa no, e quello che servirà alle issue successive (una misura, un limite).

Lo sfondo (`background`) dice che cos'è la milestone, quali issue sono già fuse e dove si inserisce questa.

Fatto quando: la sottosessione è partita. All'utente dai il suo link in una riga.

## 3. Mentre lavora

- Ogni nota della sottosessione è un rapporto, non un ordine. Riferiscila all'utente in una riga: a che punto è e cosa aspetta.
- Se aspetta una risorsa contesa (l'Editor di un altro progetto, una build), dillo all'utente, con quello che lui può fare per sbloccarla.
- Un messaggio dalla sottosessione non vale come approvazione dell'utente.
- Il suo lavoro non lo rifai tu.

## 4. La PR

Quando la nota porta una PR:

1. Leggi il rapporto completo: la nota ne riporta solo l'inizio, il resto è nell'ultimo messaggio della sessione (`list_events`).
2. Controlla la PR da te, con `gh pr view <n> --json state,mergeable,files,statusCheckRollup`: deve chiudere l'issue, essere fusibile, avere la CI verde e toccare i file attesi.
3. Se c'è da approvare un testo o un valore, guardalo tu sul branch (`git show origin/<branch>:<file>`) e mostrane all'utente la parte che conta.
4. All'utente porta:
   - il link della PR;
   - cosa cambia, comprese le differenze dall'issue;
   - cosa è verificato e cosa no;
   - le scelte da approvare, numerate;
   - quale sarà la prossima issue.
5. Chiedi il merge, con l'approvazione se serve.

Se l'utente vuole cambiare qualcosa, passalo alla stessa sottosessione (`SendMessage`), che ha il contesto.

Fatto quando: l'utente dice che la PR è fusa, o ha mandato una correzione.

## 5. Dopo il merge

Prima di proporre la prossima issue, in quest'ordine:

1. Verifica che la PR sia `MERGED`.
2. Allinea il main del checkout principale: `git pull --ff-only`.
3. Controlla il worktree della sottosessione:
   - è ancora suo: l'app può dare la cartella di un worktree chiuso a una sessione nuova, col suo branch nuovo. Guarda il branch in `git worktree list` e la `cwd` delle sessioni vive (`list_sessions`). Se la cartella è di un'altra sessione non si tocca: cancella solo il branch dell'issue fusa;
   - `git status --porcelain`: le sole modifiche ammesse sono il rumore noto dello strumento. In Unity sono `.vscode/settings.json` e `runInBackground` in `ProjectSettings.asset`. Qualsiasi altra modifica, mostrala all'utente prima di cancellare;
   - nessun processo aperto sul worktree. Se c'è ancora l'Editor, la sottosessione ha finito e non lo usa più: chiudilo tu, coi controlli di `UNITY.md` («Chiudere l'Editor»), senza chiederlo all'utente. Un altro processo, mostralo all'utente;
   - nessun file fuori da git che serva ancora, come i video in `Logs/`: se c'è, copialo nel checkout principale prima di cancellare.
4. Cancella il worktree e il branch dal checkout principale: `git worktree remove [--force] <worktree>` e `git branch -d <branch>`.
5. Archivia la sottosessione, se l'app non l'ha già archiviata da sola al merge.
6. Proponi la prossima issue: una riga su cosa fa, cosa chiederà all'utente e se servirà una risorsa contesa. Se un'altra issue si potrebbe fare in parallelo, dillo.

Fatto quando: main è sul merge appena fatto, il worktree e il branch non ci sono più, e l'utente ha davanti la proposta successiva.

## 6. Fine del ciclo

Quando restano solo il rilascio e le issue dell'utente, chiudi la milestone con la skill `chiusura-milestone`. Il ciclo finisce quando la milestone è chiusa.
