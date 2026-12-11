#!/bin/bash
# Copia nel worktree della sessione le connessioni MCP che l'utente ha già approvato nel checkout principale,
# perché l'Editor Unity aperto sul worktree non chieda di nuovo «New MCP Connection» a claude-code.
#
# Il pacchetto com.unity.ai.assistant salva le approvazioni in Library/AI.MCP/connections-v2.asset, una per
# progetto: ogni worktree ha la sua Library, e senza questa copia Unity ripropone il popup. Il controllo resta
# acceso: un client che non è mai stato approvato nel checkout principale chiede ancora il permesso.
#
# Lo lancia l'hook SessionStart del plugin (hooks/hooks.json) in ogni progetto. Il progetto è
# $CLAUDE_PROJECT_DIR, anche quando sta in una sottocartella del repo. Non fa nulla fuori da git, sul checkout
# principale, se il checkout principale non ha il file (un progetto che non è Unity, o senza approvazioni),
# o se il worktree ne ha già uno suo: non lo sovrascrive mai. Non fa nulla nemmeno se il worktree non ha
# ancora la sua Library: una Library con dentro solo AI.MCP fermerebbe la clonazione di quella del checkout
# principale (unity-check.sh, UNITY.md), che porta comunque con sé il file. Esce sempre con 0: una copia
# mancata vuol dire solo un clic su Allow.
#
# Uso:  CLAUDE_PROJECT_DIR=<progetto> hooks/approvazione-mcp.sh

set -u

FILE="Library/AI.MCP/connections-v2.asset"
PROGETTO=$(cd "${CLAUDE_PROJECT_DIR:-$PWD}" 2>/dev/null && pwd -P) || exit 0
ROOT=$(git -C "$PROGETTO" rev-parse --show-toplevel 2>/dev/null) || exit 0
ROOT=$(cd "$ROOT" && pwd -P) || exit 0
MAIN=$(git -C "$ROOT" worktree list --porcelain 2>/dev/null | sed -n '1s/^worktree //p')

[[ -n "$MAIN" ]] || exit 0
MAIN=$(cd "$MAIN" 2>/dev/null && pwd -P) || exit 0
[[ "$MAIN" != "$ROOT" ]] || exit 0

SOTTO=${PROGETTO#"$ROOT"}
DA="$MAIN$SOTTO/$FILE"
A="$PROGETTO/$FILE"

[[ -f "$DA" ]] || exit 0
[[ -d "$PROGETTO/Library" ]] || exit 0
[[ ! -e "$A" ]] || exit 0

mkdir -p "$(dirname "$A")" 2>/dev/null && cp "$DA" "$A" 2>/dev/null \
  && echo "Approvazioni MCP copiate dal checkout principale in $FILE"
exit 0
