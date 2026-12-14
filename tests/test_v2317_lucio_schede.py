# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.17: le sei schede nuove di Lucio (doppio clic sulla foto, centine della Scultura 3D, K40 con le linee
veloci, macro su un altro computer, costi presi dal disegno, calibrazione che va contro il finecorsa).

L1 domande vere nelle tre lingue di Lucio → la scheda giusta.   L2 stesse schede, stesso ordine, senza doppioni.
L3 parole senza senso → nessuna di queste schede.   F. guasto voluto: una scheda tolta, la prova se ne accorge.
Uso: python tests/test_v2317_lucio_schede.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from freelasercut.lucio import schede_de, schede_en, schede_it  # noqa: E402
from freelasercut.lucio.motore import Lucio  # noqa: E402
from _uscita import esci  # noqa: E402

results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + name, info if not cond else "", flush=True)


NUOVE = ["foto_doppio_clic", "scultura_centine", "k40_linee_veloci", "macro_esporta", "costi_dal_disegno",
         "calibrazione_finecorsa"]
VERE = {
    "it": (("doppio clic sulla foto non apre niente",), ("come faccio le centine di un'ala ogni 50 mm?",),
           ("la k40 resta ferma con il laser acceso",), ("come porto le macro sul portatile?",),
           ("la finestra dei costi conta i pezzi?", "a cosa serve la monetina in basso a sinistra?"),
           ("la testa sbatte durante la calibrazione della camera", "allarme 1 mentre calibro la camera")),
    "en": (("double click on the photo does nothing",), ("how do I make wing ribs every 50 mm?",),
           ("the k40 stays still with the laser on",), ("how do I export my macros?",),
           ("does the cost window count the pieces?",), ("the head hits the edges during camera calibration",)),
    "de": (("doppelklick auf das foto öffnet nichts",), ("wie mache ich flügelrippen alle 50 mm?",),
           ("die k40 bewegt sich nicht aber der laser ist an",), ("wie exportiere ich meine makros?",),
           ("zählt das kostenfenster die teile?",), ("der kopf stößt bei der kalibrierung an",)),
}


def prima(lg, domanda):
    esito, schede = Lucio(lingua=lg).rispondi(domanda)
    return esito, (schede[0]["id"] if schede else None)


def l1():
    male = []
    for lg, gruppi in VERE.items():
        for attesa, domande in zip(NUOVE, gruppi):
            for d in domande:
                e, sid = prima(lg, d)
                if e != "risposta" or sid != attesa:
                    male.append((lg, d, e, sid))
    return not male, male


ok, info = l1()
check("L1 le domande vere nelle tre lingue hanno la loro scheda", ok, info)
ids = [[s["id"] for s in m_.SCHEDE] for m_ in (schede_it, schede_en, schede_de)]
check("L2 le sei schede ci sono nelle tre lingue, nello stesso ordine, senza doppioni",
      all(n in ids[0] for n in NUOVE) and ids[0] == ids[1] == ids[2] and len(set(ids[0])) == len(ids[0]))
strane = [prima(lg, d) for lg, d in (("it", "zorpo flimbo garunda"), ("en", "blorf quix zanderwomp"))]
check("L3 parole senza senso: nessuna delle schede nuove", all(sid not in NUOVE for _e, sid in strane), strane)
vecchie = schede_it.SCHEDE
schede_it.SCHEDE = [s for s in vecchie if s["id"] != "macro_esporta"]
try:
    import importlib

    from freelasercut.lucio import motore

    importlib.reload(motore)
    ok_g = motore.Lucio(lingua="it").rispondi("come porto le macro sul portatile?")
    ok_g = bool(ok_g[1]) and ok_g[1][0]["id"] == "macro_esporta"
finally:
    schede_it.SCHEDE = vecchie
    importlib.reload(motore)
check("F guasto: scheda delle macro tolta → la domanda non la trova più, la prova se ne accorge", not ok_g)
print(f"{sum(results)}/{len(results)} superati", flush=True)
esci(0 if all(results) else 1)
