#!/bin/bash
# Il caricamento su itch.io: carica Builds/Web sul canale html5 del progetto itch.io con butler, con la
# versione del gioco (bundleVersion in ProjectSettings) come --userversion. Butler usa le credenziali di
# `butler login` dell'utente. Template della skill metodo-di-lavoro (UNITY.md); i passi del rilascio sono nella
# skill pubblicazione-itch-io.
#
# Uso:  tools/itch/push.sh <utente>/<progetto> [--prova] [--dry-run]
#   --prova    una build di prova, da un commit qualsiasi: versione <bundleVersion>-prova.<commit>
#   --dry-run  butler dice cosa caricherebbe, senza caricare niente
#
# Carica solo una build più recente di HEAD e fatta con la versione di ProjectSettings (tools/web-build.sh).
# Un rilascio vuole in più l'albero pulito e la versione non ancora rilasciata (il tag v<versione>, se c'è, è
# su HEAD). Esce con lo stato di butler, 64 per argomenti sbagliati, 3 se la build o il commit non vanno.
# Test: python3 -m unittest test_push, dalla cartella tools/itch.

set -u

ROOT=$(cd "$(dirname "$0")/../.." && pwd -P)
VERSION=$(sed -n 's/^  bundleVersion: //p' "$ROOT/ProjectSettings/ProjectSettings.asset")
BUILD="$ROOT/Builds/Web"

target=""
trial=0
dry_run=()
while (( $# > 0 )); do
  case $1 in
    --prova) trial=1 ;;
    --dry-run) dry_run=(--dry-run) ;;
    -h|--help) sed -n '2,14p' "$0"; exit 0 ;;
    -*) echo "[itch] argomento sconosciuto: $1" >&2; exit 64 ;;
    *)
      if [[ -n $target ]]; then
        echo "[itch] un target solo: $target o $1?" >&2
        exit 64
      fi
      target=$1
      ;;
  esac
  shift
done

if [[ ! $target =~ ^[A-Za-z0-9_-]+/[A-Za-z0-9_-]+$ ]]; then
  echo "[itch] uso: tools/itch/push.sh <utente>/<progetto> [--prova] [--dry-run]" >&2
  exit 64
fi
if [[ -z $VERSION ]]; then
  echo "[itch] manca bundleVersion in ProjectSettings/ProjectSettings.asset" >&2
  exit 3
fi

# La build deve venire dal commit che si carica: almeno più recente di HEAD, e con la sua versione.
if [[ ! -f $BUILD/index.html ]]; then
  echo "[itch] manca la build in $BUILD: lanciala con tools/web-build.sh" >&2
  exit 3
fi
if (( $(date -r "$BUILD/index.html" +%s) < $(git -C "$ROOT" log -1 --format=%ct HEAD) )); then
  echo "[itch] la build in $BUILD è più vecchia dell'ultimo commit: rifalla con tools/web-build.sh" >&2
  exit 3
fi
# La versione la scrive nella pagina il template Web del pacchetto build del kit (NaughtyLab.Build).
built=$(sed -n 's/.*<meta name="naughtylab-version" content="\([^"]*\)".*/\1/p' "$BUILD/index.html")
if [[ $built != "$VERSION" ]]; then
  echo "[itch] la build in $BUILD è della versione '${built}', ProjectSettings dice $VERSION:" \
       "rifalla con tools/web-build.sh" >&2
  exit 3
fi

if (( trial )); then
  userversion="$VERSION-prova.$(git -C "$ROOT" rev-parse --short HEAD)"
else
  # Un rilascio è il commit della versione così com'è: niente modifiche fuori dai commit, e una versione già
  # rilasciata (il tag su un altro commit) non si ricarica.
  if [[ -n $(git -C "$ROOT" status --porcelain --untracked-files=no) ]]; then
    echo "[itch] ci sono modifiche fuori dai commit: un rilascio si carica da un albero pulito" \
         "(per una prova: --prova)" >&2
    exit 3
  fi
  tagged=$(git -C "$ROOT" rev-parse -q --verify "refs/tags/v$VERSION^{commit}")
  if [[ -n $tagged && $tagged != "$(git -C "$ROOT" rev-parse HEAD)" ]]; then
    echo "[itch] la versione $VERSION è già rilasciata (tag v$VERSION su un altro commit):" \
         "alza bundleVersion col commit della versione (per una prova: --prova)" >&2
    exit 3
  fi
  userversion=$VERSION
fi

echo "[itch] carico $BUILD su $target:html5, versione $userversion ${dry_run[*]:-}" >&2
butler push "$BUILD" "$target:html5" --userversion "$userversion" ${dry_run[@]+"${dry_run[@]}"}
