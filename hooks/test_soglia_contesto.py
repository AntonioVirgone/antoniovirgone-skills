#!/usr/bin/env python3
"""Test dell'hook della soglia del contesto: python3 -m unittest test_soglia_contesto, dalla cartella
hooks del plugin."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

import soglia_contesto

HERE = os.path.dirname(os.path.abspath(__file__))


def assistant(input_tokens, cache_creation=0, cache_read=0, sidechain=False):
    return {"type": "assistant", "isSidechain": sidechain, "message": {"role": "assistant", "usage": {
        "input_tokens": input_tokens, "cache_creation_input_tokens": cache_creation,
        "cache_read_input_tokens": cache_read, "output_tokens": 100}}}


class Soglia(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.transcript = os.path.join(self.folder.name, "sessione.jsonl")
        self.env = {"SOGLIA_CONTESTO_TOKEN": "1000",
                    "SOGLIA_CONTESTO_STATO": os.path.join(self.folder.name, "stato")}

    def write(self, *entries):
        with open(self.transcript, "a", encoding="utf-8") as handle:
            for entry in entries:
                handle.write((entry if isinstance(entry, str) else json.dumps(entry)) + "\n")

    def run_hook(self, session="sessione-1"):
        data = {"session_id": session, "transcript_path": self.transcript,
                "hook_event_name": "PostToolUse", "tool_name": "Bash"}
        output = soglia_contesto.hook(data, self.env)
        if not output:
            return None
        parsed = json.loads(output)
        self.assertEqual(parsed["hookSpecificOutput"]["hookEventName"], "PostToolUse")
        return parsed["hookSpecificOutput"]["additionalContext"]

    def test_sopra_soglia_avvisa(self):
        self.write(assistant(2, cache_creation=300, cache_read=800))
        warning = self.run_hook()
        self.assertIsNotNone(warning)
        self.assertIn("Passaggio di consegne", warning)
        self.assertIn("1102", warning)

    def test_un_avviso_solo_per_superamento(self):
        self.write(assistant(1500))
        self.assertIsNotNone(self.run_hook())
        self.write(assistant(1600))
        self.assertIsNone(self.run_hook())
        self.assertIsNone(self.run_hook())

    def test_nuovo_avviso_dopo_essere_sceso(self):
        # Dopo una compattazione il contesto scende: al superamento dopo l'avviso torna.
        self.write(assistant(1500))
        self.assertIsNotNone(self.run_hook())
        self.write(assistant(400))
        self.assertIsNone(self.run_hook())
        self.write(assistant(1200))
        self.assertIsNotNone(self.run_hook())

    def test_sotto_soglia_tace(self):
        self.write(assistant(2, cache_creation=300, cache_read=600))
        self.assertIsNone(self.run_hook())

    def test_alla_soglia_tace(self):
        self.write(assistant(1000))
        self.assertIsNone(self.run_hook())

    def test_trascrizione_vuota_o_mancante(self):
        self.assertIsNone(self.run_hook())
        self.write()
        self.assertIsNone(self.run_hook())

    def test_trascrizione_senza_usage(self):
        self.write({"type": "user", "message": {"role": "user", "content": "ciao"}},
                   {"type": "assistant", "message": {"role": "assistant", "content": []}},
                   "riga non json", {"type": "assistant", "message": "testo"})
        self.assertIsNone(self.run_hook())

    def test_conta_l_ultimo_messaggio_della_sessione(self):
        # Dopo l'ultimo messaggio vero vengono righe senza usage, un subagente e un messaggio sintetico a zero.
        self.write(assistant(1500), assistant(200),
                   {"type": "user", "message": {"role": "user", "content": "risultato"}},
                   assistant(5000, sidechain=True), assistant(0), "{rotta")
        self.assertIsNone(self.run_hook())

    def test_soglia_di_partenza(self):
        del self.env["SOGLIA_CONTESTO_TOKEN"]
        self.write(assistant(2, cache_read=399_000))
        self.assertIsNone(self.run_hook())
        self.write(assistant(2, cache_read=401_000))
        self.assertIn("401002", self.run_hook())

    def test_dallo_stdin(self):
        # Il processo vero: JSON su stdin, avviso su stdout, uscita 0 anche col JSON rotto.
        self.write(assistant(1500))
        data = json.dumps({"session_id": "s", "transcript_path": self.transcript})
        env = dict(os.environ, **self.env)
        script = os.path.join(HERE, "soglia_contesto.py")
        done = subprocess.run([sys.executable, script], input=data, capture_output=True, text=True, env=env)
        self.assertEqual(done.returncode, 0)
        self.assertIn("Passaggio di consegne", json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"])
        broken = subprocess.run([sys.executable, script], input="{", capture_output=True, text=True, env=env)
        self.assertEqual((broken.returncode, broken.stdout), (0, ""))

    def test_gli_strumenti_dei_subagenti_non_prendono_l_avviso(self):
        # Un subagente ha la trascrizione e il session_id della sessione principale: l'avviso andrebbe a
        # lui, e la sessione principale non lo avrebbe più.
        self.write(assistant(1500))
        data = {"session_id": "sessione-1", "transcript_path": self.transcript, "agent_id": "a1"}
        self.assertIsNone(soglia_contesto.hook(data, self.env))
        self.assertIsNotNone(self.run_hook())

    def test_ogni_sessione_ha_il_suo_avviso(self):
        self.write(assistant(1500))
        self.assertIsNotNone(self.run_hook("sessione-1"))
        self.assertIsNotNone(self.run_hook("sessione-2"))


if __name__ == "__main__":
    unittest.main()
