# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18 (studio del Falcon A1, 17/12, punto D): dopo un riavvio NON chiesto della scheda, Contorno e Avvio
con la partenza dalle coordinate della macchina chiedono prima l'homing.

Rapporto 7DE2 (Roberto C., Falcon A1 10 W, 15/12): dopo un riavvio da sola ogni Contorno partiva con la posizione persa
(«homed» era già falso, ma l'Avvio dava solo un avviso e il Contorno non controllava niente). Ora ctl.lost_after_reboot:
vero con un saluto della scheda non chiesto dopo un homing di questo collegamento; falso dopo il prossimo homing
riuscito e a ogni collegamento nuovo. Lo Stop (reset chiesto da noi) non lo mette: dopo uno Stop si riparte come prima.

D1 riavvio a macchina ferma, durante un jog, durante un lavoro → bloccati Contorno e Avvio (assoluto), con «Homing».
D2 Stop → nessun blocco.   D3 homing riuscito → sblocco.   D4 collegamento nuovo → sblocco.
D5 profilo senza homing → nessun blocco.   D6 riavvio prima di ogni homing → nessun blocco (c'è già l'avviso di sempre).
D7 partenza dalla testa o dall'origine: solo un avviso, Contorno e Avvio partono.   D8 il pulsante «Homing».
F  guasti voluti: saluto chiesto trattato come spontaneo, segno non tolto dall'homing, blocco anche dalla testa.
Uso: python tests/test_v2318_riavvio_homing.py [banco]
"""
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["FLC_SETTINGS_INI"] = os.path.join(tempfile.mkdtemp(), "prova.ini")
os.environ["FLC_UI"] = sys.argv[1] if len(sys.argv) > 1 else "classica"
os.environ["FLC_NO_DIALOGS"] = "1"
os.environ["FLC_NO_FIRST_RUN"] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication([])
avvisi = []
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: (avvisi.append(a[2] if len(a) > 2 else ""), QMessageBox.Ok)[1])


def _exec(self):
    """La finestra «Avvio del lavoro»: si preme il primo pulsante che avvia."""
    for b in self.buttons():
        if self.buttonRole(b) == QMessageBox.AcceptRole:
            b.click()
            break
    return 0


QMessageBox.exec = _exec

from freelasercut.core.document import RectShape  # noqa: E402
from freelasercut.grbl import SIM_PORT  # noqa: E402
from freelasercut.profile import MachineProfile  # noqa: E402
from freelasercut.ui.main_window import MainWindow  # noqa: E402
from _uscita import esci  # noqa: E402

UI = os.environ["FLC_UI"]
results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name + (f"  [{info}]" if info and not cond else ""), flush=True)


def spin(t=0.05):
    end = time.time() + t
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)


def until(cond, t=10.0):
    end = time.time() + t
    while time.time() < end:
        if cond():
            return True
        spin(0.02)
    return cond()


w = MainWindow()
w.resize(1500, 950)
w.show()
spin(0.3)


def profilo(homing=True):
    return MachineProfile(name="Prova riavvio", model="Prova riavvio", bed_x=300.0, bed_y=200.0, homing=homing,
                          negative_space=False, origin_corner="fl", hard_limits=True)


w.set_active_profile(profilo())
w.laser.verify_first.setChecked(False)
r = RectShape(40, 30)
w.editor.add([r])
spin(0.1)
ctl = w.ctl
cornici, lavori = [], []
orig_frame = ctl.frame_path
ctl.frame_path = lambda *a, **k: (cornici.append(a), orig_frame(*a, **k))[1]
orig_run = w._run
w._run = lambda lines, *a, **k: lavori.append(len(lines))  # il lavoro non parte davvero: si conta e basta


def modo(k):
    i = w.laser.start_from.findData(k)
    w.laser.start_from.setCurrentIndex(i)
    spin(0.05)


def ferma():
    until(lambda: ctl.last_status.get("state") == "Idle", 10)
    spin(0.5)


def collega():
    if ctl.connected:
        ctl.disconnect_port()
        spin(0.3)
    ctl.connect_port(SIM_PORT)
    until(lambda: ctl.connected and ctl.last_status.get("state") == "Idle", 10)
    ctl.sim.speedup = 20
    spin(0.3)


def homing():
    ctl.home()
    ok = until(lambda: ctl.homed, 15)
    ferma()
    return ok


def prova(label_mode="absolute"):
    """-> (contorno partito, lavoro partito, blocco con il pulsante Homing nel testo)"""
    modo(label_mode)
    w._home_block_text = ""
    n_c, n_l = len(cornici), len(lavori)
    w.frame_job("box")
    spin(0.1)
    c = len(cornici) > n_c
    ferma()  # il Contorno finisce prima dell'Avvio
    testo_c = w._home_block_text
    w._home_block_text = ""
    w.start_job()
    spin(0.1)
    ferma()
    return c, len(lavori) > n_l, testo_c, w._home_block_text


MSG = "si è riavviata da sola dopo l'homing"


def riavvio():
    """La scheda si riavvia da sola, lontano dall'apertura della porta (che è un reset chiesto, 8 s)."""
    ctl._reset_asked_t = 0.0
    ctl.sim.reboot()

collega()
check("D0 collegamento nuovo: niente segno di riavvio", ctl.lost_after_reboot is False)
check("D0 homing riuscito", homing())
c, l, tc, tl = prova()
check("D0 dopo l'homing Contorno e Avvio partono come prima", c and l and not tc and not tl, (c, l, tc, tl))

# ------------------------------------------------------------------ D1 riavvio da solo in tre momenti
for momento in ("a macchina ferma", "durante un jog", "durante un lavoro"):
    if not ctl.homed:
        homing()
    if momento == "durante un jog":
        ctl.jog(0, 150, 300)
        until(lambda: ctl.last_status.get("state") == "Jog", 5)
    elif momento == "durante un lavoro":
        ctl.stream_job(["G90 G21", "M4 S0"] + [f"G1 X{10 + i % 2 * 50} Y{10 + i} F600 S0" for i in range(150)] + ["M5"])
        until(lambda: ctl.job_active and ctl.last_status.get("state") == "Run", 5)
    riavvio()
    until(lambda: ctl.lost_after_reboot, 5)
    ferma()
    check(f"D1 riavvio non chiesto {momento}: segno messo, homing perso", ctl.lost_after_reboot and not ctl.homed,
          (ctl.lost_after_reboot, ctl.homed))
    blk, _w = w.preflight(w.build_job())
    c, l, tc, tl = prova()
    check(f"D1 {momento}: Contorno e Avvio non partono e dicono di fare l'homing",
          not c and not l and MSG in tc and MSG in tl and any(MSG in b for b in blk), (c, l, tc[:60], tl[:60]))
    homing()
    check(f"D3 {momento}: l'homing riuscito toglie il segno", ctl.lost_after_reboot is False)
c, l, tc, tl = prova()
check("D3 dopo l'homing Contorno e Avvio ripartono", c and l and not tc and not tl, (c, l, tc, tl))

# ------------------------------------------------------------------ D2 Stop
ctl.jog(0, 150, 300)
until(lambda: ctl.last_status.get("state") == "Jog", 5)
ctl.soft_reset()  # lo Stop: reset chiesto da noi, la scheda risponde con il saluto
spin(1.0)
ferma()
check("D2 Stop (reset chiesto): nessun segno di riavvio", ctl.lost_after_reboot is False)
ctl.unlock()
ferma()
c, l, tc, tl = prova()
check("D2 dopo lo Stop Contorno e Avvio non sono bloccati dal riavvio (comportamento pubblicato)",
      not tc and not tl and c and l, (c, l, tc, tl))

# ------------------------------------------------------------------ D7 altri modi di partenza
homing()
riavvio()
until(lambda: ctl.lost_after_reboot, 5)
ferma()
for k in ("current", "origin"):
    modo(k)
    blk, wrn = w.preflight(w.build_job())
    check(f"D7 partenza «{k}»: nessun blocco per il riavvio, ma un avviso", not any(MSG in b for b in blk)
          and any(MSG in x for x in wrn), (blk, wrn))
    c, l, tc, tl = prova(k)
    check(f"D7 partenza «{k}»: il Contorno parte (lì conta dov'è la testa)", c and not tc, (c, tc))

# ------------------------------------------------------------------ D4 collegamento nuovo
modo("absolute")
check("D4 prima del collegamento nuovo il segno c'è", ctl.lost_after_reboot is True)
collega()
check("D4 collegamento nuovo: segno tolto", ctl.lost_after_reboot is False)

# ------------------------------------------------------------------ D6 riavvio prima dell'homing
riavvio()
spin(1.0)
ferma()
check("D6 riavvio da solo prima di ogni homing in questo collegamento: nessun segno (c'è già l'avviso «Non hai fatto "
      "l'homing»)", ctl.lost_after_reboot is False and ctl.reboots >= 1)
blk, wrn = w.preflight(w.build_job())
check("D6 l'avviso di sempre resta", any("Non hai fatto l'homing" in x for x in wrn), wrn)

# ------------------------------------------------------------------ D5 profilo senza homing
homing()
w.set_active_profile(profilo(homing=False))
spin(0.2)
riavvio()
until(lambda: ctl.lost_after_reboot, 5)
ferma()
c, l, tc, tl = prova()
check("D5 profilo senza homing: il riavvio non blocca (non c'è un homing da chiedere)", c and l and not tc and not tl,
      (c, l, tc, tl))
w.set_active_profile(profilo())
spin(0.2)

# ------------------------------------------------------------------ D8 il pulsante «Homing» della finestra
homing()
riavvio()
until(lambda: ctl.lost_after_reboot, 5)
ferma()
modo("absolute")
del os.environ["FLC_NO_DIALOGS"]
n_c = len(cornici)
w.frame_job("box")  # la finestra si apre; la prova preme il pulsante che accetta: «Homing»
os.environ["FLC_NO_DIALOGS"] = "1"
ok_h = until(lambda: ctl.homed, 15)
ferma()
check("D8 nella finestra del blocco il pulsante «Homing» fa l'homing (e il Contorno non è partito)",
      ok_h and not ctl.lost_after_reboot and len(cornici) == n_c, (ok_h, ctl.lost_after_reboot))

# ------------------------------------------------------------------ F guasti voluti
print("--- F. guasti voluti")
collega()
homing()
orig_handle = ctl._handle


def sordo(line):  # guasto 1: il saluto che segue un reset chiesto viene trattato come spontaneo
    if str(line).lower().startswith("grbl"):
        ctl._reset_asked_t = 0.0
    return orig_handle(line)


ctl._handle = sordo
ctl.soft_reset()
spin(1.0)
ferma()
check("F1 guasto «saluto chiesto trattato come spontaneo»: la prova D2 se ne accorge", ctl.lost_after_reboot is True)
ctl._handle = orig_handle
collega()
homing()
riavvio()
until(lambda: ctl.lost_after_reboot, 5)
ferma()


def rimetti(homed, _neg):  # guasto 2: l'homing non toglie il segno
    if homed:
        ctl.lost_after_reboot = True


ctl.homed_changed.connect(rimetti)
homing()
spin(0.2)
check("F2 guasto «segno non tolto dall'homing»: la prova D3 se ne accorge", ctl.lost_after_reboot is True)
ctl.homed_changed.disconnect(rimetti)
homing()
riavvio()
until(lambda: ctl.lost_after_reboot, 5)
ferma()
orig_blocks = w._lost_blocks
w._lost_blocks = lambda: True  # guasto 3: blocca anche con la partenza dalla testa
c, l, tc, tl = prova("current")
check("F3 guasto «blocco anche dalla testa»: la prova D7 se ne accorge", not c and MSG in tc, (c, tc))
w._lost_blocks = orig_blocks

w._run = orig_run
ctl.disconnect_port()
spin(0.2)
w.close()
ok = sum(results)
print(f"\n{ok}/{len(results)} superati")
esci(0 if ok == len(results) else 1)
