#!/usr/bin/env python3
"""Test dell'hook dei processi pesanti: python3 -m unittest test_blocca_pesanti, dalla cartella
tools/hooks."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from unittest import mock

import blocca_pesanti

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
UNITY = "/Applications/Unity/Hub/Editor/6000.5.3f1/Unity.app/Contents/MacOS/Unity"


def problems(command, cwd=ROOT):
    found = []
    blocca_pesanti.check(command, cwd, 2, set(), found)
    return found


def script(folder, name, text):
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


class Blocca(unittest.TestCase):
    def test_unity_in_batchmode(self):
        self.assertTrue(problems(f'"{UNITY}" -batchmode -runTests -projectPath .'))
        self.assertTrue(problems(f"{UNITY} -batchmode -quit -projectPath . -logFile -"))

    def test_unity_in_una_condizione(self):
        self.assertTrue(problems(f'if "{UNITY}" -batchmode -quit; then echo ok; fi'))
        self.assertTrue(problems(f"while ! {UNITY} -batchmode -quit; do sleep 1; done"))

    def test_unity_dentro_uno_script_shell(self):
        with tempfile.TemporaryDirectory() as folder:
            script(folder, "test.sh", f'#!/bin/bash\n# lancia i test\nUNITY="{UNITY}"\n"$UNITY" -batchmode -runTests\n')
            self.assertTrue(problems("bash test.sh", folder))
            self.assertTrue(problems("./test.sh", folder))

    def test_unity_dentro_uno_script_python(self):
        with tempfile.TemporaryDirectory() as folder:
            script(folder, "lancia.py", f'"""Lancia i test."""\nimport subprocess\n'
                                        f'subprocess.run(["{UNITY}", "-batchmode", "-runTests"])\n')
            self.assertTrue(problems("python3 lancia.py", folder))

    def test_due_livelli(self):
        with tempfile.TemporaryDirectory() as folder:
            script(folder, "dentro.sh", f"{UNITY} -batchmode -quit\n")
            script(folder, "fuori.sh", f"bash {folder}/dentro.sh\n")
            self.assertTrue(problems("bash fuori.sh", folder))

    def test_heredoc_a_un_interprete(self):
        # Un heredoc dato a bash o a python, o mandato a bash da cat, si esegue.
        self.assertTrue(problems(f"bash <<'EOF'\n{UNITY} -batchmode -quit\nEOF"))
        self.assertTrue(problems(f"python3 - <<EOF\nimport subprocess\nsubprocess.run(['{UNITY}', '-batchmode'])\nEOF"))
        self.assertTrue(problems(f"cat <<'EOF' | bash\n{UNITY} -batchmode -quit\nEOF"))

    def test_heredoc_in_un_file(self):
        # Un heredoc che finisce in un file può diventare uno script: resta letto.
        self.assertTrue(problems(f"cat > lancia.sh <<'EOF'\n{UNITY} -batchmode -quit\nEOF\nbash lancia.sh"))
        self.assertTrue(problems(f"tee lancia.sh <<'EOF'\n{UNITY} -batchmode -quit\nEOF"))

    def test_heredoc_senza_fine(self):
        # Senza la riga che lo chiude, l'heredoc resta tutto letto.
        self.assertTrue(problems(f"cat <<'EOF'\nciao\n{UNITY} -batchmode -quit"))

    def test_script_senza_estensione(self):
        with tempfile.TemporaryDirectory() as folder:
            script(folder, "lancia", f"#!/bin/bash\n{UNITY} -batchmode -quit\n")
            self.assertTrue(problems("./lancia", folder))

    def test_array_a_capo_lanciato_senza_pesante_sh(self):
        # L'array su più righe è un'assegnazione, ma il lancio che lo usa senza pesante.sh resta bloccato (#19).
        launch = f'UNITY="{UNITY}"\nargs=(-batchmode -quit\n      -executeMethod Gioco.Build)\n"$UNITY" "${{args[@]}}"\n'
        self.assertTrue(problems(launch))
        with tempfile.TemporaryDirectory() as folder:
            script(folder, "build.sh", "#!/bin/bash\n" + launch)
            self.assertTrue(problems("bash build.sh", folder))

    def test_array_che_non_si_chiude(self):
        # Senza la ) che lo chiude non è un array: le righe restano lette.
        self.assertTrue(problems(f"args=(\n{UNITY} -batchmode -quit\n"))

    def test_argomenti_di_una_funzione_a_capo(self):
        # Un argomento con nome che va a capo dentro una chiamata (Python) lancia davvero: non è un array.
        with tempfile.TemporaryDirectory() as folder:
            script(folder, "lancia.py", f'import subprocess\nsubprocess.run(args=(\n    "{UNITY}", "-batchmode"))\n')
            self.assertTrue(problems("python3 lancia.py", folder))

    def test_rifiuta_dal_json(self):
        data = {"tool_name": "Bash", "tool_input": {"command": f"{UNITY} -batchmode"}, "cwd": ROOT}
        with mock.patch.object(sys, "stdin", io.StringIO(json.dumps(data))), redirect_stderr(io.StringIO()):
            self.assertEqual(blocca_pesanti.main(), 2)


class Lascia(unittest.TestCase):
    def test_con_pesante_sh(self):
        self.assertFalse(problems(f'tools/pesante.sh "{UNITY}" -batchmode -runTests'))

    def test_unity_check(self):
        # Lo script dei test e della compilazione nel worktree passa da pesante.sh.
        self.assertFalse(problems("tools/unity-check.sh"))
        self.assertFalse(problems('tools/unity-check.sh --filter "Game.Tests"'))
        self.assertFalse(problems("tools/unity-check.sh --compile-only"))

    def test_array_a_capo(self):
        # Gli argomenti di Unity in un array che va a capo, poi lanciati con pesante.sh (#19).
        with tempfile.TemporaryDirectory() as folder:
            script(folder, "build.sh", f'#!/bin/bash\nUNITY="{UNITY}"\n'
                                       'args=(-batchmode -nographics -quit -projectPath "$ROOT"\n'
                                       '      -executeMethod Gioco.Build -logFile "$LOG")\n'
                                       'local altri=(\n  -runTests\n)\n'
                                       '"$ROOT/tools/pesante.sh" "$UNITY" "${args[@]}"\n')
            self.assertFalse(problems("bash build.sh", folder))

    @unittest.skipUnless(os.path.isfile(os.path.join(ROOT, "tools", "web-build.sh")), "un progetto senza build Web")
    def test_web_build(self):
        # Il template della build Web, con l'array degli argomenti che va a capo (#19).
        self.assertFalse(problems("tools/web-build.sh"))
        self.assertFalse(problems("tools/web-build.sh --serve 8001"))

    def test_ogni_script_dei_tools(self):
        # Nessuno script di tools/ (nella skill, quelli dei template) è bloccato dall'hook: un template nuovo, o
        # uno script nuovo del progetto, non si rompe contro l'hook (#19).
        found = []
        for folder, dirs, files in os.walk(os.path.join(ROOT, "tools")):
            dirs[:] = [name for name in dirs if name != "hooks"]
            found += [os.path.relpath(os.path.join(folder, name), ROOT) for name in files
                      if blocca_pesanti.is_script(os.path.join(folder, name))]
        self.assertIn(os.path.join("tools", "unity-check.sh"), found)
        for path in sorted(found):
            with self.subTest(path):
                self.assertFalse(problems(path))

    def test_aprire_l_editor(self):
        # La procedura «Worktree e Editor» apre l'Editor con open, non in batchmode.
        self.assertFalse(problems("open -na /Applications/Unity/Hub/Editor/6000.5.3f1/Unity.app --args "
                                  "-projectPath /Users/antonio/workspaces/unity/progetto"))

    def test_engine_check(self):
        self.assertFalse(problems("dotnet run --project tools/engine-check"))

    def test_lettori(self):
        self.assertFalse(problems("cat tools/unity-check.sh && sed -n 1,40p tools/pesante.sh"))
        self.assertFalse(problems(f"grep -n batchmode tools/unity-check.sh; ps -Axo pid=,args= | grep {UNITY}"))
        self.assertFalse(problems("git log -3 -- tools/hooks/blocca_pesanti.py && cat tools/hooks/blocca_pesanti.py"))

    def test_docstring_e_commenti(self):
        with tempfile.TemporaryDirectory() as folder:
            script(folder, "nota.py", f'"""Si lancia con:\n    {UNITY} -batchmode -runTests\n"""\n'
                                      f"import os  # oppure {UNITY} -batchmode\n")
            script(folder, "giro.sh", f"#!/bin/bash\n# prima: {UNITY} -batchmode\necho fatto\n")
            self.assertFalse(problems("python3 nota.py", folder))
            self.assertFalse(problems("bash giro.sh", folder))

    def test_l_hook_e_i_suoi_test(self):
        self.assertFalse(problems("python3 tools/hooks/blocca_pesanti.py < /dev/null"))
        self.assertFalse(problems("python3 tools/hooks/test_blocca_pesanti.py"))

    def test_l_hook_di_un_altro_worktree(self):
        # L'hook attivo può essere quello del checkout principale: la copia del worktree resta l'hook.
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(folder, "tools", "hooks"))
            for name in ("blocca_pesanti.py", "test_blocca_pesanti.py"):
                script(folder, f"tools/hooks/{name}", f'HEAVY = "MacOS/Unity"\nUNITY = "{UNITY} -batchmode"\n')
                self.assertFalse(problems(f"python3 tools/hooks/{name}", folder))

    def test_commit_che_nomina_la_wiki(self):
        # Il messaggio di commit in un heredoc nomina la pagina generata, che cita i comandi del CLAUDE.md (#160).
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(folder, "ProjectSettings"))
            os.makedirs(os.path.join(folder, "Logs", "wiki"))
            os.makedirs(os.path.join(folder, "tools"))
            script(folder, "Logs/wiki/index.html", f"<pre>{UNITY} -batchmode -executeMethod X</pre>\n")
            script(folder, "tools/wiki.py", '"""Scrive Logs/wiki/index.html."""\nprint("wiki")\n')
            command = ("git add tools/wiki.py && git commit -m \"$(cat <<'EOF'\n"
                       "La wiki interna (#139)\n\n"
                       "tools/wiki.py scrive Logs/wiki/index.html dai Markdown.\n"
                       "EOF\n)\"")
            self.assertFalse(problems(command, folder))
            self.assertFalse(problems("git add tools/wiki.py Logs/wiki/index.html && git commit -m wiki", folder))

    def test_heredoc_di_documentazione(self):
        # Il corpo di una PR o di un'issue cita i comandi, non li lancia.
        self.assertFalse(problems("gh pr create --title Hook --body \"$(cat <<'EOF'\n"
                                  f"Si lancia con `{UNITY} -batchmode -runTests`.\n"
                                  "EOF\n)\""))
        self.assertFalse(problems(f"cat <<-EOF\n\t{UNITY} -batchmode\n\tEOF\necho fatto"))

    def test_file_che_non_sono_script(self):
        with tempfile.TemporaryDirectory() as folder:
            script(folder, "pagina.html", f"<pre>{UNITY} -batchmode -quit</pre>\n")
            script(folder, "note.md", f"Si lancia con `{UNITY} -batchmode`.\n")
            script(folder, "dati.json", f'{{"comando": "{UNITY} -batchmode"}}\n')
            self.assertFalse(problems("open pagina.html", folder))
            self.assertFalse(problems("code note.md dati.json", folder))

    def test_cartelle_generate_di_unity(self):
        # Logs, Library e Temp di un progetto Unity hanno solo roba generata.
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(folder, "ProjectSettings"))
            for name in ("Logs", "Library", "Temp"):
                os.makedirs(os.path.join(folder, name))
                script(folder, f"{name}/giro.sh", f"#!/bin/bash\n{UNITY} -batchmode -quit\n")
                self.assertFalse(problems(f"open {name}/giro.sh", folder))

    def test_lascia_dal_json(self):
        data = {"tool_name": "Bash", "tool_input": {"command": "git status"}, "cwd": ROOT}
        with mock.patch.object(sys, "stdin", io.StringIO(json.dumps(data))):
            self.assertEqual(blocca_pesanti.main(), 0)


if __name__ == "__main__":
    unittest.main()
