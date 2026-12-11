#!/usr/bin/env python3
"""Hook PostToolUse: quando il contesto della sessione supera una soglia in token, aggiunge al contesto
l'avviso di fare il passaggio di consegne della regia autonoma (skill regia-milestone, «Passaggio di
consegne»). È un hook del plugin (hooks/hooks.json): gira in ogni sessione di ogni progetto.
Gli hook non vedono il contesto: lo si ricava dalla trascrizione, dall'ultimo messaggio dell'assistente
(non di un subagente) con un usage, sommando input_tokens, cache_creation_input_tokens e
cache_read_input_tokens. La soglia è in token, non in percentuale della finestra: di partenza 400000,
cambiabile con SOGLIA_CONTESTO_TOKEN. Legge il JSON dell'hook su stdin, scrive l'avviso su stdout; non
blocca mai niente ed esce sempre con 0.
I test: python3 -m unittest test_soglia_contesto, dalla cartella hooks del plugin."""

import json
import os
import re
import sys
import tempfile

DEFAULT_THRESHOLD = 400_000
FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def context_tokens(transcript_path):
    """I token del contesto all'ultimo messaggio dell'assistente, o None se non ce n'è uno con un usage."""
    try:
        with open(transcript_path, encoding="utf-8") as handle:
            lines = handle.readlines()
    except (OSError, TypeError):
        return None
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict) or entry.get("type") != "assistant" or entry.get("isSidechain"):
            continue
        message = entry.get("message")
        usage = message.get("usage") if isinstance(message, dict) else None
        if not isinstance(usage, dict):
            continue
        total = sum(value for value in (usage.get(field) for field in FIELDS) if isinstance(value, int))
        if total > 0:
            return total
    return None


def threshold(env):
    try:
        return int(env.get("SOGLIA_CONTESTO_TOKEN", DEFAULT_THRESHOLD))
    except ValueError:
        return DEFAULT_THRESHOLD


def warning(tokens, limit):
    return (
        f"Passaggio di consegne: il contesto di questa sessione è a {tokens} token, sopra la soglia di "
        f"{limit}. Se lavori un'issue per il regista (skill antoniovirgone-skills:regia-milestone, «Passaggio di consegne»): "
        "finisci il passo in corso, fai commit e push del branch, scrivi sull'issue il commento "
        "«Passaggio di consegne» (fatto, da fare, decisioni, branch) e chiudi il turno con la riga "
        "`PASSAGGIO DI CONSEGNE #<issue> <branch>`. Se non lavori per il regista, dillo all'utente in una "
        "riga e vai avanti."
    )


def marker(data, env):
    """Il file che dice che la sessione ha già avuto l'avviso per questo superamento."""
    folder = env.get("SOGLIA_CONTESTO_STATO") or os.path.join(tempfile.gettempdir(), "soglia_contesto")
    session = re.sub(r"[^\w-]", "_", str(data.get("session_id") or "senza-sessione"))
    return os.path.join(folder, session)


def hook(data, env):
    """Il testo da scrivere su stdout per questo evento, o None se non c'è niente da dire. Un avviso solo
    per superamento: torna quando il contesto è sceso sotto la soglia (una compattazione) e risale.
    Gli strumenti di un subagente (agent_id nel JSON) non contano: l'avviso andrebbe a lui, che ha la
    trascrizione della sessione principale, e la sessione principale non lo avrebbe più."""
    if data.get("agent_id"):
        return None
    tokens = context_tokens(data.get("transcript_path"))
    if tokens is None:
        return None
    limit = threshold(env)
    path = marker(data, env)
    if tokens <= limit:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        # Creato solo se non c'è: con due strumenti in parallelo l'avviso lo dà uno solo.
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    except FileExistsError:
        return None
    os.write(handle, str(tokens).encode())
    os.close(handle)
    return json.dumps({"hookSpecificOutput": {
        "hookEventName": "PostToolUse", "additionalContext": warning(tokens, limit)}}, ensure_ascii=False)


def main():
    try:
        data = json.load(sys.stdin)
        output = hook(data if isinstance(data, dict) else {}, os.environ)
    except Exception:  # Un hook che si rompe non deve fermare la sessione.
        return 0
    if output:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
