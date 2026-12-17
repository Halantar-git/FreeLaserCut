# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18 (K2): rapporti FLC-20261213-2009-9A10 e FLC-20261214-2033-F057 di Salvatore.

Il Banco si chiudeva dentro win.show() (crash nativo), anche con un solo schermo e anche con la 0.23.17. La rete della
0.22.2 passava subito alla Classica, senza mai provare il Banco senza la disposizione salvata. Ora, solo dopo una chiusura
registrata, si prova il Banco a gradini (uno per avvio):
  1 come sempre · 2 senza disposizione salvata (messa da parte, non cancellata) · 3 come il 2 e senza l'Officina sul
  secondo monitor · poi Classica per sempre (motivo «scala»), con «Riprova il Banco» che ricomincia dal gradino 1.
Parte A: la scala dentro il processo. Parte B: avvii veri (python -m freelasercut) con il crash nativo nella fase in cui
la finestra compare (FLC_PROVA_GUASTO=nativo:mostra) e con l'avvio riuscito (FLC_PROVA_GUASTO=esci).
Uso: python tests/test_v2318_banco_scala.py [classica|banco]
"""
import os
import subprocess
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["FLC_SETTINGS_INI"] = os.path.join(tempfile.mkdtemp(), "prova.ini")
LABEL = sys.argv[1] if len(sys.argv) > 1 else "classica"
os.environ.pop("FLC_UI", None)  # la rete vale solo quando l'interfaccia viene dalla scelta salvata
os.environ["FLC_NO_DIALOGS"] = "1"
os.environ["FLC_NO_FIRST_RUN"] = "1"
os.environ["FLC_NO_UPDATE"] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PySide6.QtCore import QByteArray, QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton  # noqa: E402

app = QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)

from freelasercut import startup_guard  # noqa: E402
from freelasercut.ui import banco  # noqa: E402

results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{LABEL}] " + name, info if not cond else "", flush=True)


qs = banco.settings()
MARK = banco._guard_path()
GEOM, STATE = QByteArray(b"G" * 66), QByteArray(b"S" * 621)  # come nel rapporto F057: win_state_v5=621


def mark():
    return open(MARK, encoding="utf-8").read().strip() if os.path.exists(MARK) else None


def start():
    reason = banco.guard_start()
    return reason, banco.ui_mode(), banco.guard_step()


def crash():
    """Il programma muore prima che il Banco sia confermato: resta il segno, la memoria del processo si perde."""
    banco._guard.update(forced=None, open=False, reason=None, step=1)


def saved_layout():
    qs.setValue("win_geom", GEOM)
    qs.setValue("win_state_v5", STATE)


def clean():
    for k in ("win_geom", "win_state_v5", "officina_second_screen") + tuple(banco.ASIDE + k for k in
                                                                          ("win_geom", "win_state_v5", "officina_second_screen")):
        qs.remove(k)
    banco.guard_clear()
    crash()


# ================================================================ A1. chi non ha mai avuto la chiusura: niente di nuovo
clean()
banco.save_mode("banco")
saved_layout()
check("A1 primo avvio nel Banco: gradino 1, segno «1» come prima della 0.23.18", start() == (None, "banco", 1)
      and mark() == "1", (mark(),))
check("A2 …la disposizione salvata resta dov'è, niente messo da parte", qs.value("win_state_v5") == STATE
      and qs.value(banco.ASIDE + "win_state_v5") is None)
banco.guard_ok()
check("A3 il Banco regge: segno tolto", mark() is None)
for _ in range(4):
    start()
    banco.guard_ok()
check("A4 tanti avvii buoni: mai un gradino oltre il primo, disposizione intatta", start() == (None, "banco", 1)
      and qs.value("win_geom") == GEOM and qs.value(banco.ASIDE + "win_geom") is None)
banco.guard_ok()

# ================================================================ A5. la scala completa
qs.setValue("officina_second_screen", True)
start()
crash()
r = start()
check("A5 dopo una chiusura: gradino 2 nel Banco (non più la Classica), motivo «gradino2», segno «2 gradino=2»",
      r == ("gradino2", "banco", 2) and mark() == "2 gradino=2", (r, mark()))
check("A6 …la disposizione salvata è messa da parte, non cancellata (stessi byte)",
      qs.value("win_geom") is None and qs.value("win_state_v5") is None
      and qs.value(banco.ASIDE + "win_geom") == GEOM and qs.value(banco.ASIDE + "win_state_v5") == STATE)
check("A7 …l'Officina sul secondo monitor non si tocca al gradino 2", banco.second_screen_on(qs)
      and qs.value(banco.ASIDE + "officina_second_screen") is None)
crash()
r = start()
check("A8 chiuso di nuovo: gradino 3, segno «3 gradino=3», Officina sul secondo monitor spenta (valore di prima da parte)",
      r == ("gradino3", "banco", 3) and mark() == "3 gradino=3" and not banco.second_screen_on(qs)
      and qs.value(banco.ASIDE + "officina_second_screen") in (True, "true"), (r, mark()))
check("A9 …la copia messa da parte è sempre la prima (non sovrascritta)", qs.value(banco.ASIDE + "win_state_v5") == STATE)
crash()
r = start()
check("A10 chiuso anche al gradino 3: Classica per sempre, motivo «scala», segno tolto",
      r == ("scala", "classica", 1) and qs.value("ui_mode") == "classica" and mark() is None, (r, mark(), qs.value("ui_mode")))
crash()
check("A11 da lì in poi Classica normale, senza motivo (nessun ciclo)", start() == (None, "classica", 1) and mark() is None)

# ================================================================ A12. un gradino che riesce
clean()
banco.save_mode("banco")
saved_layout()
start()
crash()
r = start()
banco.guard_ok()
check("A12 gradino 2 riuscito: segno tolto, l'avvio dopo torna al gradino 1", r[0] == "gradino2" and mark() is None
      and start() == (None, "banco", 1) and mark() == "1")
banco.guard_ok()
check("A13 …e la disposizione di prima resta da parte finché qualcuno non la rimette", qs.value(banco.ASIDE + "win_state_v5") == STATE)
n = banco.guard_put_back(qs)
check("A14 guard_put_back: la disposizione torna com'era e la copia da parte sparisce", n == 2
      and qs.value("win_state_v5") == STATE and qs.value("win_geom") == GEOM and qs.value(banco.ASIDE + "win_state_v5") is None)

# ================================================================ A15. segni lasciati dalle versioni di prima
for old, step, why in (("1", 2, "«1» (Banco chiuso al primo tentativo)"),
                       ("1 classica", 2, "«1 classica» (la 0.23.17 aveva appena ripiegato sulla Classica)"),
                       ("2", 3, "«2» (chiuso due volte)")):
    clean()
    banco.save_mode("banco")
    with open(MARK, "w", encoding="utf-8") as fh:
        fh.write(old + "\n")
    r = start()
    check(f"A15 segno vecchio {why}: si continua la scala dal gradino {step}", r[1] == "banco" and r[2] == step, r)
for junk in ("", "abc", "-3", "7 classica extra", "1 gradino=x", "1 gradino=99", "9 gradino=0"):
    clean()
    banco.save_mode("banco")
    with open(MARK, "w", encoding="utf-8") as fh:
        fh.write(junk)
    try:
        r = start()
        ok = r[1] in ("banco", "classica") and 1 <= r[2] <= banco.GUARD_STEPS
    except Exception as exc:  # noqa: BLE001
        ok, r = False, exc
    results.append(ok)
    if not ok:
        print("  KO  segno rovinato", repr(junk), r)
check("A16 segni rovinati: letti senza errori, gradino sempre fra 1 e 3", all(results[-7:]))

# ================================================================ A17. FLC_UI, Classica, segno che non si scrive, Riprova
clean()
banco.save_mode("banco")
saved_layout()
banco._guard_write(2, False, 2)
os.environ["FLC_UI"] = "banco"
check("A17 FLC_UI=banco: la rete non interviene, niente messo da parte", start() == (None, "banco", 1)
      and qs.value("win_state_v5") == STATE and mark() == "2 gradino=2")
os.environ.pop("FLC_UI")
banco.save_mode("classica")
start()
check("A18 scelta Classica con un segno rimasto: il segno si toglie e niente si sposta", mark() is None
      and qs.value("win_state_v5") == STATE)
banco.save_mode("banco")
real_path = banco._guard_path
banco._guard_path = lambda: os.path.join(tempfile.gettempdir(), "cartella-che-non-esiste-flc", "x", "segno.txt")
check("A19 segno che non si scrive: Banco al gradino 1, senza errori", start() == (None, "banco", 1))
banco._guard_path = real_path
crash()
banco.save_mode("classica")
banco.guard_retry(qs)
check("A20 «Riprova il Banco»: scelta Banco e segno tolto, l'avvio dopo ricomincia dal gradino 1",
      qs.value("ui_mode") == "banco" and mark() is None and start() == (None, "banco", 1))
crash()

# ================================================================ A21. la fascia e la riga d'avvio
from freelasercut.ui.main_window import MainWindow  # noqa: E402

clean()
banco.save_mode("banco")
start()
crash()
reason = banco.guard_start()
w = MainWindow()
line = startup_guard.start_line(w)
check("A21 la finestra del gradino 2 nasce nel Banco, senza pannelli salvati da ripristinare",
      reason == "gradino2" and w.ui_mode == "banco" and w.banco is not None and w.panels_restored is None, (reason, w.ui_mode))
check("A22 la riga d'avvio dice il gradino", "rete del Banco: gradino 2 (senza disposizione salvata)" in line, line)
w.banco_fallback_banner(reason)
labels = [b.text() for b in w.banner.findChildren(QPushButton) if b.isVisibleTo(w.banner)]
check("A23 fascia del gradino 2: «Manda un rapporto», senza «Riprova il Banco» (è già nel Banco)",
      w.banco_fallback == "gradino2" and any("Manda un rapporto" in t for t in labels)
      and not any("Riprova il Banco" in t for t in labels), labels)
w.banco_fallback_banner("scala")
labels = [b.text() for b in w.banner.findChildren(QPushButton) if b.isVisibleTo(w.banner)]
check("A24 fascia «scala»: «Manda un rapporto» e «Riprova il Banco»", any("Riprova il Banco" in t for t in labels)
      and any("Manda un rapporto" in t for t in labels), labels)
w.editor.dirty = False
w.banco.shutdown()
check("A25 chiusura normale al gradino 2: segno tolto", mark() is None)
from freelasercut import i18n  # noqa: E402

missing = []
for k in ("L'ultima volta l'interfaccia Banco non si è aperta: questa volta l'ho aperta senza la disposizione "
          "salvata della finestra (quella di prima è messa da parte). Mandaci un rapporto, così capiamo perché.",
          "L'interfaccia Banco non si apriva: questa volta l'ho aperta senza la disposizione salvata e con "
          "l'Officina sul secondo monitor spenta (la riaccendi da Impostazioni). Mandaci un rapporto, così "
          "capiamo perché.",
          "FreeLaserCut non è riuscito ad aprirsi con l'interfaccia Banco, nemmeno senza la disposizione "
          "salvata: da ora usa la Classica. Mandaci un rapporto, così capiamo perché."):
    import json

    for lang in ("en", "es", "fr", "pt", "de"):
        with open(os.path.join(ROOT, "freelasercut", "locale", f"{lang}.json"), encoding="utf-8") as fh:
            if not json.load(fh).get(k):
                missing.append((lang, k[:30]))
check("A26 le tre frasi della fascia sono tradotte in en, es, fr, pt, de", not missing, missing)

# ================================================================ X. guasti messi apposta
real_steps = banco.GUARD_STEPS
clean()
banco.save_mode("banco")
banco.GUARD_STEPS = 1  # gradini saltati: si va subito in Classica come prima
start()
crash()
r = start()
check("X1 guasto voluto (gradini saltati): dopo una chiusura subito Classica — A5 lo coglie", r[0] == "scala", r)
banco.GUARD_STEPS = real_steps
real_aside = banco._set_aside
clean()
banco.save_mode("banco")
saved_layout()
banco._set_aside = lambda q, s: [q.remove(k) for k in banco.ASIDE_KEYS]  # cancella invece di mettere da parte
start()
crash()
start()
check("X2 guasto voluto (disposizione cancellata): la copia da parte manca — A6 lo coglie",
      qs.value(banco.ASIDE + "win_state_v5") is None)
banco._set_aside = real_aside
clean()
banco.save_mode("banco")
real_parse = banco._guard_parse
banco._guard_parse = lambda: (min(real_parse()[0], 1), False, 1)  # il gradino non avanza mai: ciclo senza fine
seen = []
for _ in range(6):
    seen.append(start()[0])
    crash()
check("X3 guasto voluto (gradino che non avanza): mai la Classica dopo 6 chiusure — A10 lo coglie", "scala" not in seen, seen)
banco._guard_parse = real_parse
clean()

# ================================================================ B. avvii veri
TMP = tempfile.mkdtemp()


def launch(data, fault):
    env = dict(os.environ, APPDATA=data, XDG_CONFIG_HOME=data, FLC_SETTINGS_INI=os.path.join(data, "p.ini"),
               QT_QPA_PLATFORM="offscreen", FLC_NO_FIRST_RUN="1", FLC_NO_UPDATE="1", FLC_MULTI="1", FLC_NO_DIALOGS="1",
               PYTHONUTF8="1", PYTHONIOENCODING="utf-8", FLC_PROVA_GUASTO=fault)
    env.pop("FLC_UI", None)
    env.pop("PYTHONFAULTHANDLER", None)
    try:
        r = subprocess.run([sys.executable, "-m", "freelasercut"], cwd=ROOT, env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=240)
        return r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return "TEMPO SCADUTO", ""


def ini(data):
    q = QSettings(os.path.join(data, "p.ini"), QSettings.IniFormat)
    q.sync()
    return q


def bmark(data):
    p = os.path.join(data, "FreeLaserCut", banco.GUARD_FILE)
    return open(p, encoding="utf-8").read().strip() if os.path.exists(p) else None


def crashlog(data):
    p = os.path.join(data, "FreeLaserCut", "flc_crash.log")
    return open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""


if LABEL == "classica":  # gli avvii veri una volta sola (la scelta dell'interfaccia la fa il programma)
    data = os.path.join(TMP, "scala")
    os.makedirs(data)
    q = ini(data)
    q.setValue("ui_mode", "banco")
    q.setValue("win_geom", GEOM)
    q.setValue("win_state_v5", STATE)
    q.setValue("officina_second_screen", True)
    q.sync()
    rc1, out1 = launch(data, "nativo:mostra")
    check("B1 avvio vero, crash nativo mentre la finestra compare: il programma muore, segno «1»",
          rc1 not in (0, "TEMPO SCADUTO") and bmark(data) == "1", (rc1, bmark(data), out1[-300:]))
    rc2, out2 = launch(data, "nativo:mostra")
    q = ini(data)
    check("B2 secondo avvio: gradino 2, muore ancora, segno «2 gradino=2», disposizione messa da parte",
          rc2 not in (0, "TEMPO SCADUTO") and bmark(data) == "2 gradino=2" and q.value("win_state_v5") is None
          and q.value(banco.ASIDE + "win_state_v5") is not None, (rc2, bmark(data)))
    check("B3 …la riga d'avvio scritta prima del crash dice il gradino 2", "rete del Banco: gradino 2" in crashlog(data),
          crashlog(data)[-500:])
    rc3, out3 = launch(data, "nativo:mostra")
    q = ini(data)
    check("B4 terzo avvio: gradino 3, Officina sul secondo monitor spenta, segno «3 gradino=3»",
          rc3 not in (0, "TEMPO SCADUTO") and bmark(data) == "3 gradino=3"
          and q.value("officina_second_screen") in (False, "false"), (rc3, bmark(data), q.value("officina_second_screen")))
    rc4, out4 = launch(data, "esci")
    q = ini(data)
    check("B5 quarto avvio: si apre in Classica, esce con 0, scelta salvata Classica, segno tolto",
          rc4 == 0 and q.value("ui_mode") == "classica" and bmark(data) is None, (rc4, q.value("ui_mode"), bmark(data), out4[-300:]))

    data = os.path.join(TMP, "riesce")
    os.makedirs(data)
    q = ini(data)
    q.setValue("ui_mode", "banco")
    q.setValue("win_state_v5", STATE)
    q.sync()
    launch(data, "nativo:mostra")
    rc, out = launch(data, "esci")
    q = ini(data)
    check("B6 crash una volta, poi il gradino 2 si apre: esce con 0, resta nel Banco, segno tolto",
          rc == 0 and q.value("ui_mode") == "banco" and bmark(data) is None, (rc, q.value("ui_mode"), bmark(data), out[-300:]))
    rc, out = launch(data, "esci")
    check("B7 l'avvio dopo è di nuovo normale (gradino 1)", rc == 0 and bmark(data) is None
          and "rete del Banco: gradino" not in crashlog(data).split("=== avvio")[-1], crashlog(data)[-400:])

    data = os.path.join(TMP, "sano")
    os.makedirs(data)
    q = ini(data)
    q.setValue("ui_mode", "banco")
    q.setValue("win_state_v5", STATE)
    q.sync()
    rc, out = launch(data, "esci")
    q = ini(data)
    check("B8 Banco sano: un avvio, nessun gradino, disposizione mai toccata, niente messo da parte",
          rc == 0 and bmark(data) is None and q.value(banco.ASIDE + "win_state_v5") is None, (rc, out[-300:]))

print(f"\n{sum(results)}/{len(results)} superati")
sys.exit(0 if all(results) else 1)
