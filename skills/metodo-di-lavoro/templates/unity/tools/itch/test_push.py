#!/usr/bin/env python3
"""Test del caricamento su itch.io: python3 -m unittest test_push, dalla cartella tools/itch.

Lo script gira in un repo git temporaneo con una sua copia, e al posto di butler c'è un butler finto nel PATH
che scrive i suoi argomenti in un file."""

import os
import shutil
import subprocess
import tempfile
import time
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "push.sh")
SETTINGS = "PlayerSettings:\n  productName: Gioco\n  bundleVersion: {version}\n  preloadedAssets: []\n"
PAGE = '<!DOCTYPE html>\n<head>\n    <meta name="naughtylab-version" content="{version}">\n</head>\n'


class Push(unittest.TestCase):
    def setUp(self):
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "test")
        os.makedirs(os.path.join(self.repo, "tools", "itch"))
        shutil.copy(SCRIPT, os.path.join(self.repo, "tools", "itch", "push.sh"))
        self.write(".gitignore", "/Builds/\n/fake-bin/\n/butler-calls\n")
        self.write("ProjectSettings/ProjectSettings.asset", SETTINGS.format(version="0.0.1"))
        self.git("add", ".")
        self.git("commit", "-q", "-m", "Versione 0.0.1 (M1)")
        self.bin = os.path.join(self.repo, "fake-bin")
        self.calls = os.path.join(self.repo, "butler-calls")
        self.write("fake-bin/butler", f'#!/bin/bash\necho "$*" >> "{self.calls}"\n')
        os.chmod(os.path.join(self.bin, "butler"), 0o755)

    def git(self, *args):
        subprocess.run(["git", "-C", self.repo, *args], check=True, capture_output=True)

    def write(self, path, text):
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)

    def build(self, age=0, version="0.0.1"):
        """Una build in Builds/Web della versione `version`, fatta adesso o `age` secondi fa."""
        self.write("Builds/Web/index.html", PAGE.format(version=version))
        stamp = time.time() - age
        os.utime(os.path.join(self.repo, "Builds/Web/index.html"), (stamp, stamp))

    def run_push(self, *args):
        env = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}")
        return subprocess.run(["bash", "tools/itch/push.sh", *args], cwd=self.repo, env=env,
                              capture_output=True, text=True)

    def butler_calls(self):
        if not os.path.exists(self.calls):
            return []
        with open(self.calls, encoding="utf-8") as handle:
            return handle.read().splitlines()

    def push_line(self, version, *extra):
        return " ".join([f"push {self.repo}/Builds/Web autore/gioco:html5 --userversion {version}", *extra])

    def test_carica_la_build_sul_canale_html5_con_la_versione(self):
        self.build()
        result = self.run_push("autore/gioco")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.butler_calls(), [self.push_line("0.0.1")])

    def test_carica_anche_dal_commit_col_tag_della_versione(self):
        self.git("tag", "v0.0.1")
        self.build()
        self.assertEqual(self.run_push("autore/gioco").returncode, 0)
        self.assertEqual(self.butler_calls(), [self.push_line("0.0.1")])

    def test_rifiuta_un_target_mancante_o_sbagliato(self):
        self.build()
        for args in ([], ["gioco"], ["autore/gioco:html5"], ["autore/il gioco"],
                     ["autore/a", "autore/b"]):
            with self.subTest(args=args):
                self.assertEqual(self.run_push(*args).returncode, 64)
        self.assertEqual(self.butler_calls(), [])

    def test_rifiuta_un_argomento_sconosciuto(self):
        self.build()
        result = self.run_push("autore/gioco", "--dryrun")
        self.assertEqual(result.returncode, 64)
        self.assertIn("--dryrun", result.stderr)
        self.assertEqual(self.butler_calls(), [])

    def test_rifiuta_senza_build(self):
        result = self.run_push("autore/gioco")
        self.assertEqual(result.returncode, 3)
        self.assertIn("web-build.sh", result.stderr)
        self.assertEqual(self.butler_calls(), [])

    def test_rifiuta_una_build_piu_vecchia_del_commit(self):
        self.build(age=3600)
        for args in (["autore/gioco"], ["autore/gioco", "--prova"]):
            with self.subTest(args=args):
                result = self.run_push(*args)
                self.assertEqual(result.returncode, 3)
                self.assertIn("web-build.sh", result.stderr)
        self.assertEqual(self.butler_calls(), [])

    def test_rifiuta_una_build_di_un_altra_versione(self):
        self.build(version="0.0.0")
        for args in (["autore/gioco"], ["autore/gioco", "--prova"]):
            with self.subTest(args=args):
                result = self.run_push(*args)
                self.assertEqual(result.returncode, 3)
                self.assertIn("0.0.0", result.stderr)
        self.assertEqual(self.butler_calls(), [])

    def test_un_rilascio_rifiuta_le_modifiche_fuori_dai_commit(self):
        self.write("ProjectSettings/ProjectSettings.asset", SETTINGS.format(version="0.0.1") + "  altro: 1\n")
        self.build()
        result = self.run_push("autore/gioco")
        self.assertEqual(result.returncode, 3)
        self.assertIn("--prova", result.stderr)
        self.assertEqual(self.butler_calls(), [])

    def test_un_rilascio_rifiuta_una_versione_gia_rilasciata(self):
        self.git("tag", "v0.0.1")
        self.git("commit", "-q", "--allow-empty", "-m", "dopo il rilascio")
        self.build()
        result = self.run_push("autore/gioco")
        self.assertEqual(result.returncode, 3)
        self.assertIn("v0.0.1", result.stderr)
        self.assertEqual(self.butler_calls(), [])

    def test_una_prova_si_carica_da_ogni_commit_col_suo_numero(self):
        self.git("tag", "v0.0.1")
        self.git("commit", "-q", "--allow-empty", "-m", "dopo il rilascio")
        head = subprocess.run(["git", "-C", self.repo, "rev-parse", "--short", "HEAD"], check=True,
                              capture_output=True, text=True).stdout.strip()
        self.write("ProjectSettings/ProjectSettings.asset", SETTINGS.format(version="0.0.1") + "  altro: 1\n")
        self.build()
        result = self.run_push("autore/gioco", "--prova")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.butler_calls(), [self.push_line(f"0.0.1-prova.{head}")])

    def test_dry_run_lo_chiede_a_butler(self):
        self.build()
        result = self.run_push("autore/gioco", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.butler_calls(), [self.push_line("0.0.1", "--dry-run")])


if __name__ == "__main__":
    unittest.main()
