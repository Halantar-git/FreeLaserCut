# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18: Genmitsu Kortek nel catalogo (richiesta LASER-20261216-2248-EC21, 10 W, 200 × 150 mm).

Fonte: pagina ufficiale SainSmart (https://sainsmart.com/products/kortek-laser, letta il 17/12/2026): area 200 × 150 mm,
moduli da 2,5 / 5 / 10 W, velocità 5000 mm/min nel testo e 7000 nella tabella: si tiene la più bassa.
(A) voce del catalogo e fonte; (B) profilo pronto: area, velocità, laser; (C) la marca scritta «Genmitsu» porta a
SainSmart; (D) guasto voluto: con la velocità più alta della pagina la prova A se ne accorge.
Uso: python tests/test_v2318_catalogo_kortek.py
"""
import os
import sys
import tempfile

TMP = tempfile.mkdtemp()
os.environ["APPDATA"] = TMP
os.environ["XDG_CONFIG_HOME"] = TMP
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + name, info if not cond else "", flush=True)


from freelasercut import machines as M  # noqa: E402

NOME = "Genmitsu Kortek 2,5W / 5W / 10W"
ATTESO = (NOME, "SainSmart", 200, 150, "2,5–10 W", 5000)


def voce():
    righe = [c for c in M.CATALOG if c[0] == NOME]
    return righe[0] if len(righe) == 1 else None


# ------------------------------------------------------------------ A
check("A1 una voce sola con i dati della pagina ufficiale", voce() == ATTESO, voce())
check("A2 fonte scritta: pagina SainSmart in https", M.SOURCES.get(NOME) == "https://sainsmart.com/products/kortek-laser",
      M.SOURCES.get(NOME))
check("A3 nel catalogo che vede l'utente", NOME in M.catalog_names())
check("A4 nome unico (nessun altro modello con lo stesso nome scritto in altro modo)",
      sum(1 for c in M.CATALOG if c[0].lower().replace(" ", "") == NOME.lower().replace(" ", "")) == 1)

# ------------------------------------------------------------------ B
p = M.preset_profile(NOME)
check("B1 area 200 × 150 mm", (p.bed_x, p.bed_y) == (200.0, 150.0), (p.bed_x, p.bed_y))
check("B2 velocità massima 5000 mm/min in X e Y (la più bassa della pagina)",
      (p.max_rate_x, p.max_rate_y) == (5000.0, 5000.0), (p.max_rate_x, p.max_rate_y))
check("B3 modo laser e potenza 0–1000 come gli altri diodi", p.laser_mode and p.s_max == 1000.0, (p.laser_mode, p.s_max))
check("B4 nessun «non usare G55» inventato", NOME not in M.NO_G55)

# ------------------------------------------------------------------ C
alias = dict(M.VENDORS).get("SainSmart")
check("C1 «Genmitsu» scritto dall'utente porta alla marca SainSmart", alias is not None and "GENMITSU" in alias, alias)

# ------------------------------------------------------------------ D guasto voluto
vero = M.CATALOG
M.CATALOG = tuple(ATTESO[:5] + (7000,) if c == ATTESO else c for c in vero)
check("D1 guasto voluto (7000 mm/min della tabella): la prova A1 se ne accorge", voce() != ATTESO)
M.CATALOG = vero

ok = sum(results)
print(f"\n{ok}/{len(results)} superati")
from _uscita import esci  # noqa: E402

esci(0 if ok == len(results) else 1)
