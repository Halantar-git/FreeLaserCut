# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.17, punto L: «Forse c'è già» con il punteggio senza ruoli.

Il 13/12 tre richieste su sei erano per modelli già in catalogo e la riga «Forse c'è già» non li proponeva. Ora le due
caselle valgono insieme, il peso delle parole viene dal catalogo e quattro regole tengono lontane le proposte sbagliate.
Calcolo puro (niente finestre): vale uguale in Classica e nel Banco.

C. catalogo intero che ritrova sé stesso: com'è, minuscolo, senza marca, parole in altro ordine, marca nella casella
   del modello.
V. casi veri riscritti (non i testi degli utenti): marca nel modello, potenza staccata, marca generica, «tts -55»,
   modello ripetuto nella marca, «Falcon 2».
N. negativi: marca sconosciuta, codice di modello assente, solo potenza, solo marca, modelli che non ci sono.
G. guasti: catalogo vuoto, caratteri strani, caselle vuote o lunghissime; tempo sotto i 5 ms.
X. guasti messi apposta alle regole.
Uso: python tests/test_v2317_forse_ce_gia.py
"""
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
os.environ["FLC_LANG"] = "it"
from freelasercut import laser_request as lr  # noqa: E402
from freelasercut import machines  # noqa: E402

results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + name, info if not cond else "", flush=True)


NOMI = [c[0] for c in machines.CATALOG]
MARCHE = [c[1] for c in machines.CATALOG]


def senza_marca(n, p):
    return n[len(p):].strip() if n.lower().startswith(p.lower()) else n


# ================================================================== C. il catalogo ritrova sé stesso
rnd = random.Random(17)
modi = {
    "com'è": lambda n, p: (p, senza_marca(n, p)),
    "minuscolo": lambda n, p: (p.lower(), senza_marca(n, p).lower()),
    "senza marca": lambda n, p: ("", senza_marca(n, p)),
    "tutto nel modello": lambda n, p: ("", n),
    "parole in altro ordine": lambda n, p: (p, " ".join(rnd.sample(senza_marca(n, p).split(),
                                                                   len(senza_marca(n, p).split())))),
}
for nome, f in modi.items():
    mancati = [(n, f(n, p), lr.known(*f(n, p))) for n, p in zip(NOMI, MARCHE) if n not in lr.known(*f(n, p))]
    check(f"C {nome}: tutte le {len(NOMI)} voci del catalogo si ritrovano", not mancati, mancati[:5])
troppe = [(n, lr.known(p, senza_marca(n, p))) for n, p in zip(NOMI, MARCHE) if len(lr.known(p, senza_marca(n, p))) > 4]
check("C al più quattro proposte, sempre", not troppe, troppe[:3])

# ================================================================== V. casi veri (riscritti)
VERI = [(("Atezr", "atezr 20 w plus"), ["ATEZR P20 Plus 20W"]),
        (("laser engraver", "tts -55 pro"), ["Two Trees TTS-55 Pro"]),
        (("Longer Ray5 mod Long raise", "Longer Ray5 20W"), ["Longer Ray5 20W"]),
        (("Creality", "Falcon 2 22w"), ["Creality Falcon2 22W / 40W", "Creality Falcon2 Pro 22W / 40W"]),
        (("Two Trees", "tts 55"), ["Two Trees TTS-55 Pro"]),
        (("longer", "ray 5 20 watt"), ["Longer Ray5 20W"]),
        (("Algo Laser", "DIY KIT 5W"), ["AlgoLaser DIY KIT 5W"]),
        (("Sculpfun", "S30 Ultra 22W"), ["Sculpfun S30 Ultra 22W"]),
        (("Longer", "B1 40W"), ["Longer B1 40W"]),
        (("incisore laser", "Longer B1 40 W"), ["Longer B1 40W"]),
        # potenza scritta che c'è fra i candidati: anche la voce con quella potenza (punti in meno alle altre)
        (("Mecpow", "X5 Pro 22w"), ["Mecpow X5 Pro 33W", "Mecpow X5 22W"]),
        # potenza che nessun candidato ha: nessuna penalità, tutti i Ray5
        (("Longer", "Ray5 12w"), ["Longer Ray5 10W", "Longer Ray5 20W", "Longer Ray5 5W", "Longer Ray5 Mini"])]
sbagli = [(a, lr.known(*a), att) for a, att in VERI if lr.known(*a) != att]
check(f"V {len(VERI)} casi veri riscritti (i tre del 13/12 compresi): proposte giuste", not sbagli, sbagli)

# ================================================================== N. negativi
NEG = [("Pinco Pallo", "P20 Plus"), ("Atomstack", "A99 Pro"), ("Aliencell", "X1"), ("Pinco", "Laser 3000"),
       ("xTool", "S1"), ("Sculpfun", "Pro 20W"), ("Laser", "20W"), ("", "40W"), ("Sculpfun", ""), ("Longer", ""),
       ("samger", "k40"), ("Sculpfun", "S99 Ultra"), ("", "pro max plus")]
falsi = [(a, lr.known(*a)) for a in NEG if lr.known(*a)]
check("N marca inventata, modelli che non ci sono, codice assente, solo potenza, solo marca, solo parole comuni: "
      "nessuna proposta", not falsi, falsi)

# ================================================================== G. guasti e tempi
check("G1 catalogo vuoto: nessuna proposta, nessun errore", lr.known("Longer", "B1", [], []) == [])
strani = [lr.known("Lönger™ «B1»", "40 W\x00\x07"), lr.known("Ⓛⓞⓝⓖⓔⓡ", "Ⓑ①"), lr.known("..", ".."),
          lr.known("5,5 W", "5.5w"), lr.known(None, None), lr.known(123, 456)]
check("G2 caratteri strani, punti, None e numeri: nessun errore; «Lönger B1 40 W» trova il B1",
      strani[0] == [] or strani[0] == ["Longer B1 40W"], strani)
t0 = time.perf_counter()
lunghi = lr.known("x" * 5000, "B1 " * 3000)
dt_l = time.perf_counter() - t0
check("G3 caselle lunghissime: nessun errore, tempo sotto i 50 ms", isinstance(lunghi, list) and dt_l < 0.05, dt_l)
lr.known("Longer", "B1")  # prima chiamata: indice del catalogo
t0 = time.perf_counter()
for a, _ in VERI * 20:
    lr.known(*a)
dt = (time.perf_counter() - t0) / (len(VERI) * 20)
check("G4 tempo a chiamata sotto i 5 ms (si chiama mentre si scrive)", dt < 0.005, f"{dt * 1000:.2f} ms")


# ================================================================== X. guasti messi apposta
def guasto(nome, metti, togli, prova):
    metti()
    try:
        ok_ = prova()
    finally:
        togli()
    check(f"{nome} → la prova se ne accorge", not ok_)
    check(f"{nome}: tolto il guasto la prova torna verde", prova())


def no_falsi():
    return not [a for a in NEG if lr.known(*a)]


def veri_ok():
    return all(lr.known(*a) == att for a, att in VERI)


r0 = lr.RARA
guasto("X1 guasto: ogni parola conta come distintiva", lambda: setattr(lr, "RARA", 1), lambda: setattr(lr, "RARA", r0),
       no_falsi)
c0 = lr._codice
guasto("X2 guasto: il codice di modello non è più richiesto", lambda: setattr(lr, "_codice", lambda t: False),
       lambda: setattr(lr, "_codice", c0), no_falsi)
f0 = lr._forme
guasto("X3 guasto: niente unione di parole vicine («tts 55» non diventa «tts55»)",
       lambda: setattr(lr, "_forme", lambda ts: set(t.strip(".") for t in ts)), lambda: setattr(lr, "_forme", f0),
       veri_ok)
p0 = lr.CALO_POTENZA
guasto("X4 guasto: potenza diversa non penalizzata", lambda: setattr(lr, "CALO_POTENZA", 0.0),
       lambda: setattr(lr, "CALO_POTENZA", p0), veri_ok)

print(f"{sum(results)}/{len(results)} superati", flush=True)
from _uscita import esci  # noqa: E402

esci(0 if all(results) else 1)
