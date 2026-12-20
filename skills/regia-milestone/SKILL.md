---
name: regia-milestone
description: Fa da regia a una milestone intera — smista le issue in ordine, ne fa lavorare una alla volta in una sottosessione dedicata, porta all'utente PR e prove da approvare e, dopo il merge, allinea main e cancella il worktree prima della successiva. Con il via per tutta la milestone la regia è autonoma — parte da sola con l'issue dopo e fa passare il lavoro a una sessione pulita quando il contesto di una sottosessione supera la soglia. Vale per ogni progetto che segue il metodo di lavoro.
disable-model-invocation: true
argument-hint: "M<n>"
---

# Regia di una milestone

Questa sessione è la **regia**: smista, avvia, controlla, riferisce. Il lavoro di ogni issue lo fa una sottosessione sua, nel suo worktree. Qui non si scrive codice. Le regole di issue, branch, PR e merge sono quelle della skill `metodo-di-lavoro`; nei progetti Unity vale anche il suo `UNITY.md` («Worktree e Editor»).

Il ciclo per ogni issue è: **proposta → via dell'utente → sottosessione → PR → merge dell'utente → pulizia**. Poi si ricomincia con la prossima, finché la milestone non è chiusa.

Se l'utente dà il via a **tutta la milestone** («lavorala da solo», «vai avanti da solo», «fai partire il regista»), la regia è **autonoma**: il ciclo è lo stesso, ma la regia parte da sola con l'issue dopo e una sottosessione che si avvicina al limite del contesto passa il lavoro a una sessione pulita. Le differenze sono nella sezione [7. Regia autonoma](#7-regia-autonoma).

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

Quando restano solo il rilascio e le issue dell'utente, la milestone si chiude con la skill `chiusura-milestone`. La skill ha `disable-model-invocation: true`: la lancia solo l'utente. Una sottosessione non può né avviarla né rifarne i passi a mano. Quindi:
- avvia la sottosessione del rilascio come al passo 2. La consegna le dice di leggere la skill, preparare la bozza della nota del rilascio e poi fermarsi ad aspettare il comando;
- nella stessa riga del link della sottosessione, dai all'utente il comando da scrivere **lì**: `/antoniovirgone-skills:chiusura-milestone M<n>` (o `patch`);
- i passi dell'utente restano suoi: l'ok al caricamento, la visibilità, la prova dal telefono.

Provato in Corsair il 20/12/2026 (AntonioVirgone/corsair#147). Il ciclo finisce quando la milestone è chiusa.

## 7. Regia autonoma

Provata in Grim Descent su due issue, con quattro passaggi di consegne, l'11/12/2026 (AntonioVirgone/grim-descent#116). Valgono i passi da 1 a 6, con queste differenze.

### Il via e le regole in più

- **Il via è uno, per tutta la milestone.** Il «via esplicito» del passo 2 non si chiede issue per issue: la regia avvia la prossima da sola, se è `ready-for-agent`, senza blocchi aperti e senza una PR aperta. Davanti a un'issue che non lo è (`ready-for-human`, `needs-triage`, bloccata), a una PR, al rilascio (passo 6) e ai limiti del piano si ferma e lo dice all'utente.
- **All'inizio chiedi una volta il permesso di archiviare le sottosessioni**: `archive_session` vuole il sì dell'utente, e senza le sottosessioni fermate col passaggio di consegne restano vive e tengono il loro worktree.
- **I limiti del piano**, prima di ogni sottosessione: `get_usage` su `self`. Se il limite delle 5 ore o quello settimanale è sopra l'80%, non avviare: dì all'utente a che punto sono e quando si liberano.
- **Il risveglio.** Con `wake_when_done: true` la regia riparte quando una sottosessione chiude un turno, anche senza un messaggio dell'utente. In prova l'app ha lasciato avviare sessioni anche al quarto risveglio di fila, e ne ha concessi almeno cinque. Una nota che dice solo che la sottosessione aspetta (una build, l'Editor) non chiede niente: riferiscila in una riga e aspetta la prossima.

### La consegna

Quella del passo 2, più:
- che la sottosessione lavora per la regia autonoma e, se le arriva l'avviso «Passaggio di consegne», fa quello che dice [Passaggio di consegne](#passaggio-di-consegne) qui sotto;
- che **non apre lei la sessione che la continua**: la apre la regia (una sessione avviata dal messaggio di un'altra può solo proporre una scheda, che l'utente deve cliccare);
- nel rapporto finale, anche a quanti token di contesto è arrivata.

### Il controllo della PR

Quello che la sottosessione dice fatto, la regia lo verifica da sola, prima di portare la PR all'utente:
- lo script di controllo del progetto lo **rilancia la regia** nel worktree della PR e deve uscire con 0 (in Unity `tools/unity-check.sh`): il log della sottosessione non basta;
- il diff, nei punti che contano, e le catture, se la modifica si vede.

Poi si ferma sulla PR, come al passo 4, e riparte con la prossima issue solo dopo il merge.

### La soglia del contesto

Il plugin ha un hook `PostToolUse` (`hooks/soglia_contesto.py`, in `hooks/hooks.json`) che gira in ogni sessione di ogni progetto. Dalla trascrizione legge i token del contesto all'ultimo messaggio dell'assistente e, sopra la soglia, aggiunge l'avviso del passaggio di consegne, una volta per superamento. Salta i subagenti e non blocca mai.

- La soglia è in **token**: **400000** di partenza. La cambia `SOGLIA_CONTESTO_TOKEN` nell'`env` di `~/.claude/settings.json`, una configurazione dell'utente, che vale subito anche per le sessioni già aperte.
- La soglia deve stare ben sopra il **costo d'apertura**: aprire una sessione e leggere un'issue col suo codice può costare 150000 token. Con una soglia così bassa una sessione arriva all'avviso solo leggendo, e ogni passaggio fa ripagare apertura e rilettura: in prova, a 150000, un'issue ha preso quattro sessioni.
- L'avviso arriva anche alla regia e alle sessioni che non lavorano per lei: dice loro di riferirlo all'utente in una riga e andare avanti.

### Passaggio di consegne

**La sottosessione** che riceve l'avviso:
1. finisce il passo in corso, senza cominciarne un altro;
2. fa commit e push del suo branch;
3. scrive sull'issue un commento che comincia con `## Passaggio di consegne`, con quattro parti: **Fatto** (con i commit e cosa non è ancora verificato), **Da fare** (i passi rimasti, nell'ordine), **Decisioni** (prese durante il lavoro, col perché, e quelle chieste all'utente con la risposta), **Branch** (il nome e l'ultimo commit);
4. chiude il turno con l'ultima riga del messaggio esattamente così: `PASSAGGIO DI CONSEGNE #<issue> <branch>`.

**La regia**, quando la nota di una sottosessione finisce con quella riga:
1. controlla che il commento ci sia (`gh issue view <n> --json comments`) e che il branch sia su `origin` all'ultimo commit che il commento dice;
2. apre una sessione `fresh` sullo stesso lavoro: `start_session` come al passo 2, con `source_branch` il branch della sottosessione. Quel branch resta preso dal suo worktree, quindi la continuazione lavora su un branch suo partito da lì, e la PR si apre da quello;
3. nella consegna mette il numero dell'issue, il link del commento da cui ripartire (e quelli prima, se ce ne sono), che il branch della sottosessione non si tocca più, e di **leggere con parsimonia**: fidarsi del commento, aprire i file solo nei punti da cambiare, guardare le ultime righe degli script;
4. archivia la sottosessione, col permesso chiesto all'inizio. Il suo worktree e il suo branch si puliscono dopo il merge, con quelli della continuazione: i suoi commit sono nella PR.

`hand_off_to_session` non serve qui: fa un fork della conversazione, e il contesto passa intero.

### Da sapere

- **L'utente può parlare direttamente con una sottosessione**: provare una build, chiedere un ritocco, chiederle il merge. La regia lo sa solo dalla nota dopo: prima di andare avanti guarda lo stato vero (la PR fusa, `main`), non quello che ricorda.
- Una sessione archiviata al merge può lasciare il worktree in *detached HEAD*: si pulisce come gli altri, dopo aver controllato che il commit sia in `main`.
- L'alternativa provata a parole e scartata è abbassare la compattazione automatica (`CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`): perde dettagli senza scriverli da nessuna parte, mentre il commento sull'issue resta e si rilegge.
