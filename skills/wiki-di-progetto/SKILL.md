---
name: wiki-di-progetto
description: Dà a un progetto la sua wiki interna — una pagina HTML sola, generata dai Markdown del repo (CLAUDE.md, CONTEXT.md, GDD, ADR, docs/agents, note di rilascio), con ricerca, pagine per cartella, link fra i documenti e alle issue GitHub, che si apre col doppio clic e non esce dal computer. Usala quando si imposta un progetto nuovo o lo si porta sul metodo di lavoro, quando l'utente chiede una wiki o un modo comodo di consultare i documenti, e per rigenerarla dopo che i documenti sono cambiati.
---

# La wiki del progetto

Ogni progetto ha una wiki: una pagina HTML che mette insieme i Markdown che il repo ha già (glossario, design, ADR, convenzioni per gli agenti, note di rilascio) e li rende comodi da consultare. La scrive [wiki.py](wiki.py), copiato nel progetto come `tools/wiki.py`, secondo un `wiki.json` alla radice.

Non è la wiki mantenuta da un agente di cui parla `controllo-issue` ([WIKI.md](../controllo-issue/WIKI.md), dichiarata in `docs/agents/wiki.md`): quella è un repo di pagine scritte da un agente; questa è la vista dei documenti che ci sono già, e non si scrive. Se il progetto ha anche quella, `wiki.json` può includerne le pagine.

## Regole

- **Resta interna.** La pagina sta fuori da git (in Unity `Logs/wiki/`, che è già ignorata; altrove `.wiki/`, aggiunta al `.gitignore`) e non si carica da nessuna parte: né itch.io, né GitHub Pages, né un artifact, salvo che l'utente lo chieda per quella volta.
- **Niente da internet.** La pagina è un file solo, con stili e script dentro, e non chiede niente a nessun server: si apre col doppio clic anche offline. Ha `noindex`.
- **Non si ritocca.** Si cambiano i Markdown e si rigenera. Una correzione allo script si fa qui, in [wiki.py](wiki.py), e si ricopia nei progetti.
- Solo libreria standard di Python (3.9 o più nuovo): niente da installare.

## Impostarla

1. Copia [wiki.py](wiki.py) in `tools/wiki.py`.
2. Scrivi `wiki.json` alla radice del repo. Per un progetto Unity:

   ```json
   {
     "titolo": "<Nome del gioco>",
     "includi": ["*.md", "docs/**/*.md", "tools/**/*.md"],
     "home": "CLAUDE.md",
     "esci": "Logs/wiki/index.html",
     "repo_predefinito": "<owner>/<repo>",
     "repo": {"<repo>": "<owner>/<repo>"}
   }
   ```

   Per un monorepo API + web + mobile, `"includi": ["*.md", "docs/**/*.md", "apps/*/README.md", "packages/*/README.md"]` e `"esci": ".wiki/index.html"`, con `.wiki/` nel `.gitignore`.
3. Genera: `python3 tools/wiki.py`. Lo script dice quante pagine ha scritto e ogni link che non porta a niente: un link rotto in un documento si corregge nel documento.
4. Nel `CLAUDE.md`, sezione «Struttura», una riga:

   ```markdown
   - `tools/wiki.py` → la wiki interna del progetto, dai Markdown di `wiki.json`: `python3 tools/wiki.py --apri`. Esce in `<esci>`, fuori da git; non si pubblica (skill `antoniovirgone-skills:wiki-di-progetto`)
   ```

Fatto quando: `python3 tools/wiki.py` esce con 0 senza link rotti (o con quelli che l'utente ha deciso di lasciare), la pagina si apre e la ricerca trova un termine di `CONTEXT.md`, e `git status` non mostra la pagina generata.

## Rigenerarla

`python3 tools/wiki.py`, oppure `--apri` per aprirla subito nel browser. Va rigenerata quando l'utente la vuole consultare dopo che i documenti sono cambiati: dopo il merge di una PR che tocca `docs/`, `CONTEXT.md` o `CLAUDE.md`, e alla chiusura di una milestone. Da un worktree esce nel worktree: per consultarla, rigenerala dal checkout principale.

## Che cosa c'è nella pagina

- a sinistra le pagine, una sezione per cartella (i nomi delle sezioni si cambiano con `"gruppi"`), la prima è `home`;
- in alto la ricerca su titoli, tag, percorsi e testo, senza badare ad accenti e maiuscole (`/` la apre, Invio apre il primo risultato);
- per ogni pagina il frontmatter come scheda (i `tag` cercano le altre pagine col tag), l'indice delle sezioni nelle pagine lunghe e «Pagine che la citano»;
- i link fra i Markdown restano link nella wiki; i file che non sono Markdown (immagini, catture) si aprono dal disco;
- `<repo>#42` diventa il link all'issue o alla PR su GitHub, e con `repo_predefinito` anche `#42` da solo;
- tema chiaro e scuro, e si legge anche dal telefono.

## Configurazione

| Chiave | Che cosa dice | Se manca |
| --- | --- | --- |
| `titolo` | il nome in alto | il nome della cartella |
| `radice` | la cartella dei Markdown, relativa a `wiki.json` | la cartella di `wiki.json` |
| `includi` | glob dei Markdown, relativi alla radice | `**/*.md` |
| `escludi` | glob da togliere, in più di quelli fissi (`.git`, `node_modules`, `Library`, `Temp`, `Logs`, build, `.claude/worktrees`) | solo quelli fissi |
| `home` | la prima pagina | `INDICE.md`, `index.md` o `README.md` |
| `esci` | il file da scrivere, relativo a `wiki.json` | obbligatorio |
| `repo` | `{"nome": "owner/repo"}`: `nome#42` diventa il link all'issue o alla PR | niente link alle issue |
| `repo_predefinito` | `owner/repo` per un `#42` da solo | niente |
| `gruppi` | `{"cartella": "Nome della sezione"}` | il nome della cartella |

Un'altra configurazione si passa con `--config <file>`, un'altra uscita con `--esci <file>`.
