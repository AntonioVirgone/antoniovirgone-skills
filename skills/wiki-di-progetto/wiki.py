#!/usr/bin/env python3
"""Wiki HTML di un progetto: tutti i Markdown di una cartella in una sola pagina.

La pagina è un file solo, senza niente da internet: si apre col doppio clic e
resta sul computer. Si rigenera quando i Markdown cambiano; non si ritocca a mano.

Uso:
    python3 wiki.py                  legge wiki.json nella cartella corrente
    python3 wiki.py --config <file>  legge un'altra configurazione
    python3 wiki.py --apri           e poi apre la pagina nel browser

wiki.json (tutto facoltativo tranne "esci"):
    {
      "titolo": "Il mio gioco",
      "radice": ".",                          cartella dei Markdown, relativa al file
      "includi": ["*.md", "docs/**/*.md"],     glob relativi alla radice
      "escludi": ["Library/**", "**/node_modules/**"],
      "home": "README.md",                    la prima pagina
      "esci": "Logs/wiki/index.html",         dove scrivere la pagina
      "repo": {"mio-gioco": "owner/mio-gioco"},
      "repo_predefinito": "owner/mio-gioco"
    }

"repo" fa diventare `mio-gioco#42` un link all'issue o alla PR su GitHub;
"repo_predefinito" fa lo stesso per un `#42` da solo. "gruppi" dà un nome alle
sezioni: {"docs/adr": "Decisioni"}.

Esce con 1 se qualche link fra i documenti non porta a niente (la pagina la
scrive lo stesso, e stampa i link rotti), con 0 altrimenti.

Solo libreria standard, Python 3.9 o più nuovo.
"""

import argparse
import datetime
import fnmatch
import glob
import html
import json
import os
import re
import subprocess
import sys
import unicodedata
import webbrowser

# ---------------------------------------------------------------- configurazione

ESCLUDI_SEMPRE = [
    ".git/**", "**/node_modules/**", "Library/**", "Temp/**", "Logs/**",
    "obj/**", "Build/**", "Builds/**", "**/.venv/**", ".claude/worktrees/**",
]


def leggi_config(argv):
    p = argparse.ArgumentParser(description="Wiki HTML dei Markdown di un progetto")
    p.add_argument("--config", default="wiki.json")
    p.add_argument("--esci", help="dove scrivere la pagina (vince su wiki.json)")
    p.add_argument("--apri", action="store_true", help="apre la pagina dopo averla scritta")
    a = p.parse_args(argv)
    if not os.path.exists(a.config):
        sys.exit(f"wiki.py: manca {a.config}. Vedi l'esempio in cima allo script.")
    with open(a.config, encoding="utf-8") as f:
        cfg = json.load(f)
    base = os.path.dirname(os.path.abspath(a.config))
    cfg["radice"] = os.path.normpath(os.path.join(base, cfg.get("radice", ".")))
    esci = a.esci or cfg.get("esci")
    if not esci:
        sys.exit("wiki.py: wiki.json deve dire \"esci\", il file da scrivere.")
    cfg["esci"] = os.path.normpath(os.path.join(base, esci))
    cfg.setdefault("titolo", os.path.basename(cfg["radice"]))
    cfg.setdefault("includi", ["**/*.md"])
    cfg["escludi"] = ESCLUDI_SEMPRE + cfg.get("escludi", [])
    cfg.setdefault("repo", {})
    cfg["apri"] = a.apri
    return cfg


def trova_file(cfg):
    radice = cfg["radice"]
    trovati = set()
    for g in cfg["includi"]:
        for f in glob.glob(os.path.join(radice, g), recursive=True):
            if os.path.isfile(f) and f.endswith(".md"):
                trovati.add(os.path.relpath(f, radice).replace(os.sep, "/"))
    def escluso(rel):
        # in fnmatch '*' attraversa anche le '/': 'Library/**' prende tutto ciò che sta sotto
        return any(fnmatch.fnmatch(rel, e) or (e.startswith("**/") and fnmatch.fnmatch(rel, e[3:]))
                   for e in cfg["escludi"])
    return sorted(f for f in trovati if not escluso(f))


# ---------------------------------------------------------------- frontmatter

def leggi_frontmatter(testo):
    """Frontmatter YAML semplice: chiave: valore, liste [a, b] o righe '- x'."""
    if not testo.startswith("---\n"):
        return {}, testo
    fine = testo.find("\n---", 4)
    if fine < 0:
        return {}, testo
    blocco = testo[4:fine]
    resto = testo[fine + 4:]
    resto = resto[1:] if resto.startswith("\n") else resto
    meta, chiave = {}, None
    for riga in blocco.split("\n"):
        if not riga.strip() or riga.lstrip().startswith("#"):
            continue
        m = re.match(r"^([\w-]+):\s*(.*)$", riga)
        if m and not riga.startswith(" "):
            chiave, val = m.group(1), m.group(2).strip()
            if val.startswith("[") and val.endswith("]"):
                meta[chiave] = [x.strip().strip("'\"") for x in dividi_lista(val[1:-1]) if x.strip()]
            elif val == "":
                meta[chiave] = []
            else:
                meta[chiave] = togli_commento(val).strip("'\"")
        elif chiave and riga.strip().startswith("- "):
            if not isinstance(meta.get(chiave), list):
                meta[chiave] = []
            meta[chiave].append(riga.strip()[2:].strip().strip("'\""))
    return meta, resto


def dividi_lista(s):
    """Divide 'a, b, c' sulle virgole che non stanno fra parentesi o virgolette."""
    pezzi, cur, prof = [], "", 0
    for ch in s:
        if ch in "([{":
            prof += 1
        elif ch in ")]}":
            prof -= 1
        if ch == "," and prof == 0:
            pezzi.append(cur)
            cur = ""
        else:
            cur += ch
    pezzi.append(cur)
    return pezzi


def togli_commento(val):
    return re.sub(r"\s+#\s.*$", "", val) if not val.startswith(("'", '"')) else val


# ---------------------------------------------------------------- Markdown

def slug(testo):
    t = re.sub(r"<[^>]+>", "", testo).lower()
    t = re.sub(r"[^\w\- ]", "", t)
    return t.strip().replace(" ", "-")


RE_FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([\w+#.-]*)")
RE_TITOLO = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
RE_HR = re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$")
RE_VOCE = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])(\s+)(.*)$")
RE_SEP_TABELLA = re.compile(r"^\s*\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)*\|?\s*$")


def rientro(riga):
    return len(riga) - len(riga.lstrip(" "))


def inizia_blocco(riga):
    return bool(RE_FENCE.match(riga) or RE_TITOLO.match(riga) or RE_HR.match(riga)
                or riga.lstrip().startswith(">") or RE_VOCE.match(riga))


class Pagina:
    """Converte il Markdown di una pagina e raccoglie titoli e link."""

    def __init__(self, percorso, sito):
        self.percorso = percorso
        self.sito = sito
        self.titoli = []
        self.link = set()

    # -------- blocchi

    def blocchi(self, righe):
        out, i = [], 0
        while i < len(righe):
            r = righe[i]
            if not r.strip():
                i += 1
                continue
            m = RE_FENCE.match(r)
            if m:
                segno, lingua, codice = m.group(2), m.group(3), []
                i += 1
                while i < len(righe) and not righe[i].strip().startswith(segno):
                    codice.append(righe[i][len(m.group(1)):] if righe[i].startswith(m.group(1)) else righe[i])
                    i += 1
                i += 1
                cls = f' class="lang-{html.escape(lingua)}"' if lingua else ""
                out.append(f"<pre><code{cls}>{html.escape(chr(10).join(codice))}</code></pre>")
                continue
            m = RE_TITOLO.match(r)
            if m:
                livello, testo = len(m.group(1)), self.inline(m.group(2))
                ident = slug(testo)
                self.titoli.append((livello, ident, re.sub(r"<[^>]+>", "", testo)))
                out.append(f'<h{livello} id="{ident}">{testo}</h{livello}>')
                i += 1
                continue
            if RE_HR.match(r):
                out.append("<hr>")
                i += 1
                continue
            if r.lstrip().startswith(">"):
                dentro = []
                while i < len(righe) and righe[i].strip() and (righe[i].lstrip().startswith(">") or dentro):
                    if righe[i].lstrip().startswith(">"):
                        dentro.append(re.sub(r"^\s*> ?", "", righe[i]))
                    elif inizia_blocco(righe[i]):
                        break
                    else:
                        dentro.append(righe[i])
                    i += 1
                out.append(f"<blockquote>{self.blocchi(dentro)}</blockquote>")
                continue
            if "|" in r and i + 1 < len(righe) and RE_SEP_TABELLA.match(righe[i + 1]) and "-" in righe[i + 1]:
                i = self.tabella(righe, i, out)
                continue
            if RE_VOCE.match(r):
                i = self.lista(righe, i, out)
                continue
            par = [r.strip()]
            i += 1
            while i < len(righe) and righe[i].strip() and not inizia_blocco(righe[i]):
                if "|" in righe[i] and i + 1 < len(righe) and RE_SEP_TABELLA.match(righe[i + 1]):
                    break
                par.append(righe[i].strip())
                i += 1
            out.append(f"<p>{self.inline_righe(par)}</p>")
        return "\n".join(out)

    def inline_righe(self, righe):
        pezzi = []
        for n, r in enumerate(righe):
            a_capo = r.endswith("\\") or r.endswith("  ")
            pezzi.append(self.inline(r.rstrip("\\").rstrip()) + ("<br>" if a_capo and n < len(righe) - 1 else ""))
        return " ".join(pezzi)

    def celle(self, riga):
        r = riga.strip()
        if r.startswith("|"):
            r = r[1:]
        if r.endswith("|") and not r.endswith("\\|"):
            r = r[:-1]
        celle, cur, in_codice = [], "", False
        for j, ch in enumerate(r):
            if ch == "`":
                in_codice = not in_codice
            if ch == "|" and not in_codice and (j == 0 or r[j - 1] != "\\"):
                celle.append(cur)
                cur = ""
            else:
                cur += ch
        celle.append(cur)
        return [c.strip().replace("\\|", "|") for c in celle]

    def tabella(self, righe, i, out):
        testa = self.celle(righe[i])
        allinea = []
        for c in self.celle(righe[i + 1]):
            allinea.append("center" if c.startswith(":") and c.endswith(":")
                           else "right" if c.endswith(":") else "")
        i += 2
        corpo = []
        while i < len(righe) and righe[i].strip() and "|" in righe[i]:
            corpo.append(self.celle(righe[i]))
            i += 1
        def cella(tag, testo, k):
            st = f' style="text-align:{allinea[k]}"' if k < len(allinea) and allinea[k] else ""
            return f"<{tag}{st}>{self.inline(testo)}</{tag}>"
        h = "<tr>" + "".join(cella("th", c, k) for k, c in enumerate(testa)) + "</tr>"
        b = "".join("<tr>" + "".join(cella("td", c, k) for k, c in enumerate(r)) + "</tr>" for r in corpo)
        out.append(f'<div class="tabella"><table><thead>{h}</thead><tbody>{b}</tbody></table></div>')
        return i

    def lista(self, righe, i, out):
        m = RE_VOCE.match(righe[i])
        base = rientro(righe[i])
        ordinata = m.group(2)[0].isdigit()
        voci, stretta = [], True
        while i < len(righe):
            r = righe[i]
            mv = RE_VOCE.match(r)
            if mv and rientro(r) <= base + 1 and mv.group(2)[0].isdigit() == ordinata:
                offset = len(mv.group(1)) + len(mv.group(2)) + len(mv.group(3))
                voci.append({"righe": [mv.group(4)], "offset": offset,
                             "inizio": mv.group(2)[:-1] if ordinata else None})
                i += 1
                continue
            if mv and rientro(r) <= base + 1:
                break  # cambia il tipo di lista
            if not r.strip():
                j = i + 1
                while j < len(righe) and not righe[j].strip():
                    j += 1
                if j < len(righe) and (rientro(righe[j]) > base or
                                       (RE_VOCE.match(righe[j]) and rientro(righe[j]) <= base + 1
                                        and RE_VOCE.match(righe[j]).group(2)[0].isdigit() == ordinata)):
                    stretta = False  # una riga vuota dentro la lista: voci come paragrafi
                    voci[-1]["righe"].extend([""] * (j - i))
                    i = j
                    continue
                break
            if rientro(r) > base:
                o = voci[-1]["offset"]
                voci[-1]["righe"].append(r[min(rientro(r), o):])
                i += 1
                continue
            if inizia_blocco(r):
                break
            voci[-1]["righe"].append(r.strip())  # continuazione pigra
            i += 1
        tag = "ol" if ordinata else "ul"
        primo = voci[0]["inizio"] if ordinata and voci else None
        attr = f' start="{primo}"' if primo and primo != "1" else ""
        pezzi = []
        for v in voci:
            pezzi.append(f"<li>{self.voce(v['righe'], stretta)}</li>")
        out.append(f"<{tag}{attr}>" + "".join(pezzi) + f"</{tag}>")
        return i

    def voce(self, righe, stretta):
        while righe and not righe[-1].strip():
            righe.pop()
        testa = []
        k = 0
        while k < len(righe) and righe[k].strip() and not (k > 0 and inizia_blocco(righe[k])):
            testa.append(righe[k].strip())
            k += 1
        resto = righe[k:]
        compito = ""
        if testa:
            mc = re.match(r"^\[([ xX])\]\s+", testa[0])
            if mc:
                compito = '<input type="checkbox" disabled%s> ' % (" checked" if mc.group(1) != " " else "")
                testa[0] = testa[0][mc.end():]
        lead = compito + self.inline_righe(testa) if testa else ""
        if not stretta and lead:
            lead = f"<p>{lead}</p>"
        return lead + (self.blocchi(resto) if any(x.strip() for x in resto) else "")

    # -------- inline

    def inline(self, s):
        segnaposto = []

        def metti(h):
            segnaposto.append(h)
            return f"\x00{len(segnaposto) - 1}\x00"

        def solo_testo(t):  # per gli attributi, come l'alt di un'immagine: il codice senza tag
            return re.sub(r"\x00(\d+)\x00",
                          lambda m: html.unescape(re.sub(r"<[^>]+>", "", segnaposto[int(m.group(1))])), t)

        s = re.sub(r"(`+)(.+?)\1", lambda m: metti(f"<code>{html.escape(m.group(2).strip())}</code>"), s)
        s = re.sub(r"<(https?://[^>\s]+)>", lambda m: metti(self.ancora(m.group(1), html.escape(m.group(1)))), s)
        s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)",
                   lambda m: metti(self.immagine(m.group(2), solo_testo(m.group(1)))), s)
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)",
                   lambda m: metti(self.ancora(m.group(2), self.enfasi(html.escape(m.group(1), quote=False)))), s)
        s = re.sub(r"(?<![\w(\"'=/])(https?://[^\s<>()]+[^\s<>().,;:!?'\"])",
                   lambda m: metti(self.ancora(m.group(1), html.escape(m.group(1)))), s)
        s = html.escape(s, quote=False)
        s = self.enfasi(s)
        s = self.riferimenti(s)

        # Un segnaposto può contenerne altri: il codice dentro il testo di un link.
        def ripristina(t):
            return re.sub(r"\x00(\d+)\x00", lambda m: ripristina(segnaposto[int(m.group(1))]), t)

        return ripristina(s)

    def enfasi(self, s):
        s = re.sub(r"\*\*(?!\s)(.+?)(?<!\s)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w])__(?!\s)(.+?)(?<!\s)__(?![\w])", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w*])\*(?![\s*])(.+?)(?<![\s*])\*(?![\w*])", r"<em>\1</em>", s)
        s = re.sub(r"(?<![\w])_(?![\s_])(.+?)(?<![\s_])_(?![\w])", r"<em>\1</em>", s)
        s = re.sub(r"~~(.+?)~~", r"<del>\1</del>", s)
        return s

    def riferimenti(self, s):
        repo = self.sito.cfg["repo"]
        if repo:
            nomi = "|".join(re.escape(n) for n in sorted(repo, key=len, reverse=True))
            s = re.sub(r"(?<![\w/-])(%s)#(\d+)" % nomi,
                       lambda m: f'<a class="rif" href="https://github.com/{repo[m.group(1)]}/issues/{m.group(2)}" '
                                 f'target="_blank" rel="noopener">{m.group(0)}</a>', s)
        pred = self.sito.cfg.get("repo_predefinito")
        if pred:
            s = re.sub(r"(?<![\w/#&-])#(\d+)\b",
                       lambda m: f'<a class="rif" href="https://github.com/{pred}/issues/{m.group(1)}" '
                                 f'target="_blank" rel="noopener">{m.group(0)}</a>', s)
        return s

    # -------- link

    def risolvi(self, href):
        """Ritorna (url, tipo): tipo è 'esterno', 'pagina', 'file' o 'rotto'."""
        if re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I):
            return href, "esterno"
        if href.startswith("#"):
            return f"#/{self.percorso}{href}", "pagina"
        perc, _, frammento = href.partition("#")
        perc = perc.replace("%20", " ")
        if perc.startswith("~/"):
            assoluto = os.path.expanduser(perc)
        else:
            assoluto = os.path.normpath(os.path.join(self.sito.cfg["radice"], os.path.dirname(self.percorso), perc))
        rel = os.path.relpath(assoluto, self.sito.cfg["radice"]).replace(os.sep, "/")
        candidati = [rel] + [f"{rel}/{n}" for n in ("README.md", "index.md", "INDICE.md")]
        for c in candidati:
            if c in self.sito.percorsi:
                self.link.add(c)
                return f"#/{c}" + (f"#{frammento}" if frammento else ""), "pagina"
        if os.path.exists(assoluto):
            dalla_pagina = os.path.relpath(assoluto, os.path.dirname(self.sito.cfg["esci"]))
            return dalla_pagina.replace(os.sep, "/").replace(" ", "%20"), "file"
        return href, "rotto"

    def ancora(self, href, testo):
        url, tipo = self.risolvi(href)
        u = html.escape(url)
        if tipo == "esterno" or tipo == "file":
            return f'<a href="{u}" target="_blank" rel="noopener">{testo}</a>'
        if tipo == "rotto":
            self.sito.rotti.append((self.percorso, href))
            return f'<a class="rotto" title="Link che non porta a niente: {html.escape(href)}">{testo}</a>'
        return f'<a href="{u}">{testo}</a>'

    def immagine(self, src, alt):
        url, tipo = self.risolvi(src)
        if tipo == "pagina":
            url = src
        return f'<img src="{html.escape(url)}" alt="{html.escape(alt)}" loading="lazy">'


# ---------------------------------------------------------------- sito

class Sito:
    def __init__(self, cfg):
        self.cfg = cfg
        self.percorsi = trova_file(cfg)
        self.rotti = []

    def costruisci(self):
        pagine = []
        for perc in self.percorsi:
            with open(os.path.join(self.cfg["radice"], perc), encoding="utf-8") as f:
                testo = f.read().replace("\r\n", "\n")
            meta, corpo = leggi_frontmatter(testo)
            p = Pagina(perc, self)
            corpo_html = p.blocchi(corpo.split("\n"))
            titolo = meta.get("titolo") or meta.get("title")
            if not titolo:
                primo = next((t for t in p.titoli if t[0] == 1), None)
                titolo = primo[2] if primo else os.path.splitext(os.path.basename(perc))[0]
            if isinstance(titolo, list):
                titolo = " ".join(titolo)
            meta_html = {k: (self.meta_valore(p, v)) for k, v in meta.items()}
            testo_piano = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", corpo_html))
            pagine.append({
                "p": perc,
                "t": titolo,
                "g": os.path.dirname(perc),
                "m": meta_html,
                "tag": meta.get("tag") if isinstance(meta.get("tag"), list) else [],
                "h": corpo_html,
                "x": html.unescape(testo_piano)[:20000],
                "toc": [[l, i, t] for l, i, t in p.titoli if l in (2, 3)],
                "l": sorted(p.link),
            })
        entranti = {x["p"]: [] for x in pagine}
        for x in pagine:
            for dest in x["l"]:
                if dest in entranti and dest != x["p"]:
                    entranti[dest].append(x["p"])
        for x in pagine:
            x["b"] = sorted(entranti[x["p"]])
            del x["l"]
        return pagine

    def meta_valore(self, p, v):
        if isinstance(v, list):
            return [p.inline(str(x)) for x in v]
        return p.inline(str(v))

    def home(self, pagine):
        voluta = self.cfg.get("home")
        nomi = [voluta] if voluta else []
        nomi += ["INDICE.md", "index.md", "README.md", "wiki/index.md"]
        for n in nomi:
            if n in self.percorsi:
                return n
        return pagine[0]["p"] if pagine else ""

    def commit(self):
        try:
            return subprocess.run(["git", "-C", self.cfg["radice"], "log", "-1", "--format=%h %cs"],
                                  capture_output=True, text=True, timeout=10).stdout.strip()
        except Exception:
            return ""


def scrivi(cfg):
    sito = Sito(cfg)
    pagine = sito.costruisci()
    dati = {
        "titolo": cfg["titolo"],
        "home": sito.home(pagine),
        "generata": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "commit": sito.commit(),
        "gruppi": cfg.get("gruppi", {}),
        "pagine": pagine,
    }
    js = json.dumps(dati, ensure_ascii=False).replace("</", "<\\/")
    pagina = MODELLO.replace("__TITOLO__", html.escape(cfg["titolo"])).replace("__DATI__", js)
    os.makedirs(os.path.dirname(cfg["esci"]), exist_ok=True)
    with open(cfg["esci"], "w", encoding="utf-8") as f:
        f.write(pagina)
    print(f"wiki: {len(pagine)} pagine in {cfg['esci']}")
    for perc, href in sito.rotti:
        print(f"  link rotto in {perc}: {href}")
    if cfg["apri"]:
        webbrowser.open("file://" + cfg["esci"])
    return 1 if sito.rotti else 0


# ---------------------------------------------------------------- pagina

MODELLO = r"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>__TITOLO__ · wiki</title>
<style>
:root {
  --sfondo: #f7f6f2; --carta: #ffffff; --testo: #1f2420; --tenue: #5d665f; --bordo: #e2e0d8;
  --accento: #2f6b3a; --accento-tenue: #e6efe4; --codice: #f0eee7; --rotto: #b3261e; --ombra: rgba(0,0,0,.06);
  --largo-lato: 300px;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --sfondo: #141714; --carta: #1b1f1b; --testo: #e4e8e3; --tenue: #9aa59b; --bordo: #2c332d;
    --accento: #8fc98f; --accento-tenue: #233025; --codice: #232823; --rotto: #f2867d; --ombra: rgba(0,0,0,.3);
  }
}
:root[data-theme="dark"] {
  --sfondo: #141714; --carta: #1b1f1b; --testo: #e4e8e3; --tenue: #9aa59b; --bordo: #2c332d;
  --accento: #8fc98f; --accento-tenue: #233025; --codice: #232823; --rotto: #f2867d; --ombra: rgba(0,0,0,.3);
}
* { box-sizing: border-box; }
html, body { margin: 0; background: var(--sfondo); color: var(--testo); }
body { font: 16px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif; }
a { color: var(--accento); text-decoration: none; }
a:hover { text-decoration: underline; }
a.rotto { color: var(--rotto); text-decoration: underline dotted; cursor: help; }
code, pre { font: 0.88em/1.5 ui-monospace, SFMono-Regular, Menlo, monospace; }
header {
  position: sticky; top: 0; z-index: 5; display: flex; gap: 12px; align-items: center;
  padding: 10px 16px; background: var(--carta); border-bottom: 1px solid var(--bordo);
}
header .nome { font-weight: 650; white-space: nowrap; color: var(--testo); }
header .nome small { color: var(--tenue); font-weight: 400; margin-left: 6px; }
#cerca {
  flex: 1; min-width: 0; max-width: 520px; padding: 7px 12px; border: 1px solid var(--bordo); border-radius: 8px;
  background: var(--sfondo); color: var(--testo); font: inherit; font-size: 15px;
}
#cerca:focus { outline: 2px solid var(--accento); outline-offset: -1px; }
button.icona {
  border: 1px solid var(--bordo); background: var(--sfondo); color: var(--testo); border-radius: 8px;
  padding: 6px 10px; font: inherit; font-size: 14px; cursor: pointer;
}
#menu { display: none; }
.corpo { display: grid; grid-template-columns: var(--largo-lato) minmax(0, 1fr); min-height: calc(100vh - 56px); }
nav {
  border-right: 1px solid var(--bordo); padding: 12px 8px 40px; position: sticky; top: 56px;
  height: calc(100vh - 56px); overflow-y: auto; font-size: 14px;
}
nav details { margin-bottom: 4px; }
nav summary {
  cursor: pointer; padding: 5px 8px; border-radius: 6px; font-weight: 600; color: var(--tenue);
  text-transform: uppercase; font-size: 12px; letter-spacing: .04em; list-style: none;
}
nav summary::-webkit-details-marker { display: none; }
nav summary::before { content: "▸ "; }
nav details[open] summary::before { content: "▾ "; }
nav summary .n { font-weight: 400; opacity: .7; }
nav a { display: block; padding: 4px 8px 4px 18px; border-radius: 6px; color: var(--testo); line-height: 1.35; }
nav a:hover { background: var(--accento-tenue); text-decoration: none; }
nav a.qui { background: var(--accento-tenue); color: var(--accento); font-weight: 600; }
nav a.radice { padding-left: 8px; font-weight: 600; }
main { padding: 24px 40px 80px; min-width: 0; }
article { max-width: 820px; margin: 0 auto; }
.percorso { color: var(--tenue); font-size: 13px; margin-bottom: 6px; word-break: break-all; }
article h1 { font-size: 1.75em; line-height: 1.25; margin: 0 0 12px; }
article h2 { font-size: 1.3em; margin: 1.8em 0 .5em; padding-bottom: 4px; border-bottom: 1px solid var(--bordo); }
article h3 { font-size: 1.08em; margin: 1.4em 0 .4em; }
article p, article li { overflow-wrap: anywhere; }
article :not(pre) > code { background: var(--codice); padding: 1px 5px; border-radius: 4px; }
article pre { background: var(--codice); padding: 12px 14px; border-radius: 8px; overflow-x: auto; }
article blockquote { margin: 1em 0; padding: 4px 16px; border-left: 3px solid var(--accento); color: var(--tenue); }
article img { max-width: 100%; height: auto; image-rendering: pixelated; border-radius: 4px; }
article hr { border: 0; border-top: 1px solid var(--bordo); margin: 2em 0; }
.tabella { overflow-x: auto; margin: 1em 0; }
table { border-collapse: collapse; font-size: 14px; }
th, td { border: 1px solid var(--bordo); padding: 6px 10px; vertical-align: top; text-align: left; }
th { background: var(--codice); }
.meta { background: var(--carta); border: 1px solid var(--bordo); border-radius: 10px; padding: 10px 14px; margin: 0 0 20px; font-size: 14px; }
.meta .riga { display: flex; gap: 8px; margin: 3px 0; }
.meta .k { color: var(--tenue); min-width: 92px; }
.meta ul { margin: 0; padding-left: 18px; }
.chip {
  display: inline-block; padding: 1px 9px; margin: 0 4px 4px 0; border-radius: 999px; font-size: 12.5px;
  background: var(--accento-tenue); color: var(--accento); border: 0; cursor: pointer; font-family: inherit;
}
.indice-pagina { font-size: 13.5px; border-left: 2px solid var(--bordo); padding-left: 12px; margin: 0 0 20px; }
.indice-pagina a { display: block; color: var(--tenue); }
.indice-pagina a.l3 { padding-left: 14px; }
.entranti { margin-top: 48px; padding-top: 14px; border-top: 1px solid var(--bordo); font-size: 14px; }
.entranti h4 { margin: 0 0 6px; color: var(--tenue); font-weight: 600; }
.risultati .ris { display: block; padding: 10px 12px; border: 1px solid var(--bordo); border-radius: 8px; margin-bottom: 8px; background: var(--carta); color: var(--testo); }
.risultati .ris:hover { border-color: var(--accento); text-decoration: none; }
.risultati .ris b { color: var(--accento); }
.risultati .ris small { display: block; color: var(--tenue); margin-top: 2px; }
.risultati mark { background: var(--accento-tenue); color: inherit; }
footer { color: var(--tenue); font-size: 12.5px; text-align: center; margin-top: 60px; }
@media (max-width: 860px) {
  #menu { display: inline-block; }
  .corpo { grid-template-columns: 1fr; }
  nav { display: none; position: fixed; inset: 56px 0 0 0; z-index: 4; background: var(--carta); height: auto; border: 0; }
  body.menu-aperto nav { display: block; }
  main { padding: 18px 16px 60px; }
  header .nome small { display: none; }
  header { gap: 8px; padding: 10px 12px; }
}
@media print { header, nav { display: none; } .corpo { display: block; } }
</style>
</head>
<body>
<header>
  <button class="icona" id="menu" aria-label="Pagine">☰</button>
  <a class="nome" href="#/">__TITOLO__<small>wiki</small></a>
  <input id="cerca" type="search" placeholder="Cerca (premi /)" autocomplete="off" aria-label="Cerca">
  <button class="icona" id="tema" title="Chiaro o scuro" aria-label="Chiaro o scuro">◐</button>
</header>
<div class="corpo">
  <nav id="lato" aria-label="Pagine"></nav>
  <main><article id="pagina"></article><footer id="piede"></footer></main>
</div>
<script>
const DATI = __DATI__;
const P = new Map(DATI.pagine.map(p => [p.p, p]));
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const piatto = s => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const nomeGruppo = g => DATI.gruppi[g] || (g ? g.split("/").map(x => x.replace(/^_/, "").replace(/-/g, " ")).join(" · ") : "");

function costruisciLato() {
  const gruppi = new Map();
  for (const p of DATI.pagine) {
    if (!gruppi.has(p.g)) gruppi.set(p.g, []);
    gruppi.get(p.g).push(p);
  }
  const ordine = [...gruppi.keys()].sort((a, b) => {
    const k = g => (g === "" ? "0" : g.startsWith("_") ? "2" : "1") + g;
    return k(a).localeCompare(k(b));
  });
  let h = "";
  for (const g of ordine) {
    const pp = gruppi.get(g).sort((a, b) => (a.p === DATI.home ? -1 : b.p === DATI.home ? 1 : a.t.localeCompare(b.t, "it")));
    if (g === "") {
      h += pp.map(p => `<a class="radice" href="#/${esc(p.p)}" data-p="${esc(p.p)}">${esc(p.t)}</a>`).join("");
      continue;
    }
    h += `<details data-g="${esc(g)}"><summary>${esc(nomeGruppo(g))} <span class="n">${pp.length}</span></summary>`
       + pp.map(p => `<a href="#/${esc(p.p)}" data-p="${esc(p.p)}">${esc(p.t)}</a>`).join("") + `</details>`;
  }
  $("#lato").innerHTML = h;
}

function mostraPagina(perc, frammento) {
  const p = P.get(perc) || P.get(DATI.home);
  if (!p) { $("#pagina").innerHTML = "<p>Nessuna pagina.</p>"; return; }
  document.title = `${p.t} · ${DATI.titolo}`;
  let meta = "";
  const chiavi = Object.keys(p.m).filter(k => !["titolo", "title"].includes(k));
  if (chiavi.length) {
    meta = `<div class="meta">` + chiavi.map(k => {
      const v = p.m[k];
      let val;
      if (k === "tag" && Array.isArray(v)) val = v.map(t => `<button class="chip" data-tag="${esc(t.replace(/<[^>]+>/g, ""))}">${t}</button>`).join("");
      else if (Array.isArray(v)) val = v.length > 2 ? `<ul>${v.map(x => `<li>${x}</li>`).join("")}</ul>` : v.join(", ");
      else val = v;
      return `<div class="riga"><span class="k">${esc(k)}</span><span>${val}</span></div>`;
    }).join("") + `</div>`;
  }
  const toc = p.toc.length >= 4 && p.x.length > 6000 ? `<div class="indice-pagina">` + p.toc.map(([l, id, t]) =>
      `<a class="l${l}" href="#/${esc(p.p)}#${esc(id)}">${esc(t)}</a>`).join("") + `</div>` : "";
  const haH1 = /^\s*<h1/.test(p.h);
  const testa = haH1 ? "" : `<h1>${esc(p.t)}</h1>`;
  const back = p.b.length ? `<div class="entranti"><h4>Pagine che la citano</h4>` +
      p.b.map(b => `<a href="#/${esc(b)}">${esc((P.get(b) || {t: b}).t)}</a>`).join("<br>") + `</div>` : "";
  let corpo = p.h;
  if (haH1) { const i = corpo.indexOf("</h1>") + 5; corpo = corpo.slice(0, i) + meta + toc + corpo.slice(i); }
  else corpo = testa + meta + toc + corpo;
  $("#pagina").innerHTML = `<div class="percorso">${esc(p.p)}</div>` + corpo + back;
  document.querySelectorAll("#lato a").forEach(a => a.classList.toggle("qui", a.dataset.p === p.p));
  document.querySelectorAll("#lato details").forEach(d => { if (d.dataset.g === p.g) d.open = true; });
  const qui = document.querySelector("#lato a.qui");
  if (qui) qui.scrollIntoView({block: "nearest"});
  if (frammento) {
    const el = document.getElementById(decodeURIComponent(frammento));
    if (el) { el.scrollIntoView(); return; }
  }
  window.scrollTo(0, 0);
}

function cerca(q) {
  const termini = piatto(q).split(/\s+/).filter(Boolean);
  if (!termini.length) { instrada(); return; }
  const ris = [];
  for (const p of DATI.pagine) {
    const titolo = piatto(p.t), tag = piatto(p.tag.join(" ")), testo = piatto(p.x), perc = piatto(p.p);
    let punti = 0, ok = true;
    for (const t of termini) {
      const inT = titolo.includes(t), inTag = tag.includes(t), inX = testo.includes(t), inP = perc.includes(t);
      if (!(inT || inTag || inX || inP)) { ok = false; break; }
      const volte = inX ? testo.split(t).length - 1 : 0;
      punti += (inT ? 10 : 0) + (inTag ? 6 : 0) + (inP ? 3 : 0) + Math.min(volte, 40) / 4;
    }
    if (ok) ris.push([punti, p]);
  }
  ris.sort((a, b) => b[0] - a[0]);
  const evid = s => {
    let h = esc(s);
    for (const t of termini) {
      const re = new RegExp(t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi");
      h = h.replace(re, m => `<mark>${m}</mark>`);
    }
    return h;
  };
  const brano = p => {
    const x = piatto(p.x), i = x.indexOf(termini[0]);
    const da = Math.max(0, i - 70);
    return (da > 0 ? "…" : "") + p.x.slice(da, da + 200) + "…";
  };
  $("#pagina").innerHTML = `<h1>Ricerca</h1><p>${ris.length} pagine per «${esc(q)}»</p><div class="risultati">` +
    ris.slice(0, 80).map(([, p]) => `<a class="ris" href="#/${esc(p.p)}"><b>${evid(p.t)}</b>` +
      `<small>${esc(p.p)}</small><small>${evid(brano(p))}</small></a>`).join("") + `</div>`;
  document.querySelectorAll("#lato a").forEach(a => a.classList.remove("qui"));
}

function instrada() {
  const h = decodeURI(location.hash.replace(/^#\/?/, ""));
  const i = h.indexOf("#");
  const perc = i >= 0 ? h.slice(0, i) : h, fr = i >= 0 ? h.slice(i + 1) : "";
  mostraPagina(perc || DATI.home, fr);
  document.body.classList.remove("menu-aperto");
}

$("#cerca").addEventListener("input", e => cerca(e.target.value));
$("#cerca").addEventListener("keydown", e => {
  if (e.key === "Enter") { const a = document.querySelector(".risultati .ris"); if (a) { location.hash = a.getAttribute("href"); e.target.value = ""; } }
  if (e.key === "Escape") { e.target.value = ""; instrada(); e.target.blur(); }
});
document.addEventListener("keydown", e => {
  if (e.key === "/" && document.activeElement !== $("#cerca")) { e.preventDefault(); $("#cerca").focus(); }
});
document.addEventListener("click", e => {
  const c = e.target.closest(".chip[data-tag]");
  if (c) { $("#cerca").value = c.dataset.tag; cerca(c.dataset.tag); window.scrollTo(0, 0); }
  if (e.target.closest("#lato a")) { $("#cerca").value = ""; }
});
$("#menu").addEventListener("click", () => document.body.classList.toggle("menu-aperto"));
$("#tema").addEventListener("click", () => {
  const scuro = document.documentElement.dataset.theme
    ? document.documentElement.dataset.theme === "dark"
    : matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = scuro ? "light" : "dark";
  try { localStorage.setItem("wiki-tema", document.documentElement.dataset.theme); } catch (e) {}
});
try { const t = localStorage.getItem("wiki-tema"); if (t) document.documentElement.dataset.theme = t; } catch (e) {}
window.addEventListener("hashchange", () => { $("#cerca").value = ""; instrada(); });
$("#piede").textContent = `${DATI.pagine.length} pagine · generata il ${DATI.generata}` + (DATI.commit ? ` · commit ${DATI.commit}` : "");
costruisciLato();
instrada();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    sys.exit(scrivi(leggi_config(sys.argv[1:])))
