#!/bin/bash
# La build per il browser, quella che esce su itch.io: Unity in batchmode sul checkout o sul worktree in cui
# sta questo script, con -buildTarget WebGL e la build del pacchetto build del kit
# (NaughtyLab.Build.WebBuild.Build). Mai passando a WebGL l'Editor del checkout principale: reimporterebbe
# tutto. Passa da tools/pesante.sh.
# Template della skill metodo-di-lavoro (UNITY.md).
#
# Uso:  tools/web-build.sh [--serve [porta]]
#   --serve  finita la build, la serve su http://localhost:<porta>/ (8000 se non la dici) per provarla
#
# La build va in Builds/Web (fuori da git), il log in Logs/web-build/unity.log. Esce con 0 se la build è
# riuscita, 1 se no, 64 per argomenti sbagliati, 3 per ogni altro problema (Editor aperto qui, modulo WebGL
# mancante, Unity che non parte).
#
# Dal pacchetto build vuole: WebBuild.Build che scrive in Builds/Web ed esce con 0 o 1, il riepilogo nel log
# con il prefisso [WebBuild], e il template Web che mette la versione nel meta naughtylab-version (push.sh).

set -u

ROOT=$(cd "$(dirname "$0")/.." && pwd -P)
MAIN=$(git -C "$ROOT" worktree list --porcelain | sed -n '1s/^worktree //p')
VERSION=$(sed -n 's/^m_EditorVersion: //p' "$ROOT/ProjectSettings/ProjectVersion.txt")
UNITY="/Applications/Unity/Hub/Editor/$VERSION/Unity.app/Contents/MacOS/Unity"
OUT="$ROOT/Logs/web-build"
LOG="$OUT/unity.log"

serve=0
port=8000
while (( $# > 0 )); do
  case $1 in
    --serve) serve=1; [[ ${2:-} =~ ^[0-9]+$ ]] && { port=$2; shift; } ;;
    -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
    *) echo "[web-build] argomento sconosciuto: $1" >&2; exit 64 ;;
  esac
  shift
done

if [[ ! -x $UNITY ]]; then
  echo "[web-build] manca Unity $VERSION in $UNITY" >&2
  exit 3
fi
if [[ ! -d /Applications/Unity/Hub/Editor/$VERSION/PlaybackEngines/WebGLSupport ]]; then
  echo "[web-build] manca il modulo WebGL di Unity $VERSION: aggiungilo dall'Hub" >&2
  exit 3
fi

# Come in unity-check.sh: un Editor aperto su questo stesso progetto blocca il batchmode.
if /bin/ps -Axo args= | grep -F "MacOS/Unity" | grep -v -- -batchmode | grep -v AssetImportWorker \
    | sed 's/$/ /' | grep -i -q -F -- "-projectPath $ROOT "; then
  echo "[web-build] l'Editor è aperto su $ROOT: chiudilo o usa un worktree" \
       "(metodo-di-lavoro, UNITY.md, «Worktree e Editor»)" >&2
  exit 3
fi

if [[ ! -d $ROOT/Library && -n $MAIN && $MAIN != "$ROOT" && -d $MAIN/Library ]]; then
  echo "[web-build] clono la Library da $MAIN" >&2
  cp -cR "$MAIN/Library" "$ROOT/Library" || { echo "[web-build] clonazione della Library fallita" >&2; exit 3; }
fi

mkdir -p "$OUT"
rm -f "$LOG"

args=(-batchmode -nographics -quit -projectPath "$ROOT" -buildTarget WebGL
      -executeMethod NaughtyLab.Build.WebBuild.Build -logFile "$LOG")

echo "[web-build] Unity $VERSION in batchmode su $ROOT (log: $LOG)" >&2
started=$(date +%s)
"$ROOT/tools/pesante.sh" "$UNITY" "${args[@]}"
status=$?
echo "[web-build] Unity è uscito con $status dopo $(( $(date +%s) - started )) s" >&2

grep -E "error CS[0-9]+" "$LOG" 2>/dev/null | sed -E 's/^[[:space:]]+//' | sort -u | head -30
grep -F "[WebBuild]" "$LOG" 2>/dev/null | tail -1

# WebBuild.Build esce con 1 se la build non riesce; ogni altro stato è Unity che non parte o non finisce.
case $status in
  0) ;;
  1) echo "[web-build] build fallita: guarda $LOG" >&2; exit 1 ;;
  *) echo "[web-build] Unity non ha finito bene ($status): guarda $LOG" >&2; exit 3 ;;
esac

# Unity riscrive da sé qualche asset durante la build (in ProjectSettings, e il prefiltro degli shader URP in
# Assets/Settings, dove il template URP mette i suoi asset): sono modifiche sue, non della build, e restano
# fuori dai commit.
rewritten=$(git -C "$ROOT" status --short -- ProjectSettings Assets/Settings)
if [[ -n $rewritten ]]; then
  echo "[web-build] Unity ha riscritto questi file; se non li avevi cambiati tu, rimettili com'erano con" \
       "git checkout:" >&2
  echo "$rewritten" >&2
fi

if (( serve )); then
  # I file .gz hanno la decompressione nel loader (decompressionFallback): basta un server statico.
  echo "[web-build] servo $ROOT/Builds/Web su http://localhost:$port/ (Ctrl-C per fermare)" >&2
  exec python3 -m http.server "$port" --bind 127.0.0.1 --directory "$ROOT/Builds/Web"
fi
