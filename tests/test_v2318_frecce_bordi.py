# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18 (studio del Falcon A1, 17/12, punto C): i passi delle frecce restano dentro il piano dopo l'homing.

Registro di Roberto C. (Falcon A1 10 W, 08/12 15:26:32–37): dopo l'homing, sette passi Y−10 da Y 60; arrivata a Y 0 la
freccia ha mandato la testa a −3,7, sul finecorsa, e la scheda si è riavviata (allarme 3). La scheda ha i limiti
software spenti ($20=0). «Continuo» e il joystick avevano già il limite, i passi singoli no. Ora un aiuto solo
(jogpad.clamp_step) per le quattro strade che mandano un passo: croce delle frecce (scheda Movimento e Stampa e taglia),
frecce della tastiera sul piano, frecce della tastiera dal menu, telefono.

P  matrice sull'aiuto con la conversione vera verso la macchina (GrblController.jog): 4 angoli dello 0 × coordinate
   negative sì/no (assi invertiti sì/no) × piano ruotato 0/90/180/270 × testa al centro, a 0,2 mm dal bordo, oltre il
   margine × passi 0,1/1/10/50 mm × 8 direzioni. Si legge la riga $J= mandata e si riporta la testa sul piano: mai
   oltre [bordo + 0,5, bordo − 0,5], mai nel verso opposto, passo intero quando ci sta.
Q  quando non vale: senza homing, K40, galvo, rotativo → passo identico a prima. Limiti software più stretti del piano.
R  clic veloci con la posizione letta in ritardo (anche a zig-zag): la somma dei passi non passa il bordo.
S  con la finestra e il simulatore: le quattro strade, dopo l'homing e senza; la riga «Già al bordo».
F  guasti voluti: limite saltato, margine 0, segno invertito, homing ignorato, una strada che non usa l'aiuto.
Uso: python tests/test_v2318_frecce_bordi.py [banco]
"""
import itertools
import os
import re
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
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)

from freelasercut.grbl import SIM_PORT, GrblController  # noqa: E402
from freelasercut.profile import MachineProfile  # noqa: E402
from freelasercut.ui import jogpad  # noqa: E402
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


class Orologio:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


clock = Orologio()
jogpad._step_clock = clock


class CtlFinto:
    """Solo quello che l'aiuto legge della scheda."""

    def __init__(self, homed=True, lim=None, neg=None, port=None):
        self.connected, self.homed, self.port = True, homed, port
        self.rotary_y = self.rotary_z = False
        self._lim, self.negative_space = lim, neg

    def soft_limits(self):
        return self._lim


BX, BY = 300.0, 200.0  # piano non quadrato: un errore sulla rotazione si vede
M = jogpad.STEP_MARGIN
EPS = 0.0015  # la riga $J= ha tre decimali


def profilo(corner="fl", neg=False, rot=0, **kw):
    p = MachineProfile(name="prova", model="prova", bed_x=BX, bed_y=BY, homing=True, negative_space=neg,
                       origin_corner=corner, view_rot=rot, **kw)
    p.invert_x, p.invert_y = MachineProfile.corner_inversion(corner, neg)
    return p


conv = GrblController()  # solo la conversione piano → macchina di ctl.jog, senza porta
righe = []
conv.send_line = lambda line, *a, **k: righe.append(line)


def manda(prof, dx, dy):
    """La riga che ctl.jog manderebbe e lo spostamento della macchina che contiene."""
    conv.axis_sign, conv.axis_rot = prof.axis_sign(), prof.rot()
    righe.clear()
    conv.jog(dx, dy, 3000)
    if not righe:
        return None, (0.0, 0.0)
    ln = righe[-1]
    mx = re.search(r"X(-?[\d.]+)", ln)
    my = re.search(r"Y(-?[\d.]+)", ln)
    return ln, (float(mx.group(1)) if mx else 0.0, float(my.group(1)) if my else 0.0)


DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)]
PASSI = (0.1, 1.0, 10.0, 50.0)


def teste():
    return [(BX / 2, BY / 2), (0.2, 0.2), (BX - 0.2, BY - 0.2), (-0.3, BY + 0.3), (BX + 0.3, -0.3)]


def matrice(limite=10 ** 9):
    """Ritorna (casi, errori[:5])."""
    casi, male = 0, []
    for corner, neg, rot in itertools.product(("fl", "fr", "bl", "br"), (False, True), (0, 1, 2, 3)):
        prof = profilo(corner, neg, rot)
        ctl = CtlFinto(neg=neg)
        for (hx, hy), s, (ux, uy) in itertools.product(teste(), PASSI, DIRS):
            ctl._passi_in_viaggio = None
            clock.t += 100.0
            dx, dy = ux * s, uy * s
            ndx, ndy, why = jogpad.clamp_step(ctl, prof, (hx, hy), dx, dy, 3000)
            ln, (mdx, mdy) = manda(prof, ndx, ndy) if why != "bordo" else (None, (0.0, 0.0))
            m0 = prof.to_machine(hx, hy)
            ex, ey = prof.to_bed(m0[0] + mdx, m0[1] + mdy)  # dove va davvero la testa, sul piano
            casi += 1
            err = []
            for p, d, e, hi in ((hx, dx, ex, BX), (hy, dy, ey, BY)):
                if d > 0 and not (p - EPS <= e <= max(p, hi - M) + EPS):
                    err.append("oltre/verso")
                if d < 0 and not (min(p, M) - EPS <= e <= p + EPS):
                    err.append("oltre/verso")
                if d == 0 and abs(e - p) > EPS:
                    err.append("asse fermo mosso")
                if M <= p + d <= hi - M and M <= p <= hi - M and abs(e - (p + d)) > EPS:
                    err.append("passo intero non dato")
            if (why == "bordo") != (ln is None):
                err.append("perché incoerente")
            if err:
                male.append((corner, neg, rot, (hx, hy), (dx, dy), (round(ex, 3), round(ey, 3)), why, err))
                if len(male) >= limite:
                    break
    return casi, male[:5], len(male)


# ====================================================================== P. matrice
print("--- P. matrice sull'aiuto con la conversione vera verso la macchina")
casi, male, n_male = matrice()
check(f"P1 {casi} casi (angoli × coordinate negative × rotazioni × teste × passi × direzioni): la testa resta "
      "dentro [bordo + 0,5, bordo − 0,5], mai nel verso opposto, passo intero quando ci sta", casi == 5120 and n_male == 0,
      (casi, n_male, male))
ctl = CtlFinto()
prof = profilo()
clock.t += 100
r = jogpad.clamp_step(ctl, prof, (60.0, 0.0), 0.0, -10.0, 3000)
check("P2 il caso di Roberto: testa a Y 0 dopo l'homing, freccia Y−10 → niente da mandare («bordo»)",
      r == (0.0, 0.0, "bordo"), r)
clock.t += 100
ctl._passi_in_viaggio = None
r = jogpad.clamp_step(ctl, prof, (60.0, 6.3), 0.0, -10.0, 3000)
check("P3 da Y 6,3 una freccia Y−10 diventa Y−5,8 (si ferma a 0,5 mm), «corto»", abs(r[1] + 5.8) < 1e-9 and r[2] == "corto"
      and r[0] == 0.0, r)
clock.t += 100
ctl._passi_in_viaggio = None
r = jogpad.clamp_step(ctl, prof, (60.0, 100.0), 10.0, -10.0, 3000)
check("P4 lontano dai bordi il passo è identico (anche in diagonale), perché vuoto", r == (10.0, -10.0, ""), r)
ln, _ = manda(prof, 10.0, -10.0)
check("P5 riga mandata identica a quella della 0.23.17 lontano dai bordi", ln == "$J=G91 G21 X10.000 Y-10.000 F3000", ln)
clock.t += 100
ctl._passi_in_viaggio = None
r = jogpad.clamp_step(ctl, prof, (0.2, 100.0), -10.0, -10.0, 3000)
check("P6 in diagonale con X già al bordo: X ferma, Y va avanti intera", r == (0.0, -10.0, "corto"), r)

# ====================================================================== Q. quando non vale
print("--- Q. quando il limite non vale: passo identico a prima")
for label, c, p in (("senza homing (homed falso)", CtlFinto(homed=False), profilo()),
                    ("scollegata", type("C", (CtlFinto,), {})(homed=True), profilo()),
                    ("K40 (porta del ponte)", CtlFinto(port="K40"), profilo()),
                    ("K40 (scheda nel profilo)", CtlFinto(), profilo(k40_board="M2")),
                    ("galvo", CtlFinto(), profilo(galvo=True))):
    if label == "scollegata":
        c.connected = False
    clock.t += 100
    r = jogpad.clamp_step(c, p, (60.0, 0.0), 0.0, -10.0, 3000)
    check(f"Q {label}: Y−10 dallo 0 resta Y−10", r == (0.0, -10.0, ""), r)
for attr in ("rotary_y", "rotary_z"):
    c = CtlFinto()
    setattr(c, attr, True)
    clock.t += 100
    r = jogpad.clamp_step(c, profilo(), (60.0, 0.0), 0.0, -10.0, 3000)
    check(f"Q rotativo acceso ({attr}): passo identico", r == (0.0, -10.0, ""), r)
clock.t += 100
r = jogpad.clamp_step(CtlFinto(homed=True), profilo(), None, 0.0, -10.0, 3000)
check("Q posizione della testa non nota: passo identico", r == (0.0, -10.0, ""), r)
big = MachineProfile(name="g", model="g", bed_x=400.0, bed_y=400.0, homing=True, negative_space=False, origin_corner="fl")
cl = CtlFinto(lim=(300.0, 300.0), neg=False)
clock.t += 100
r = jogpad.clamp_step(cl, big, (290.0, 100.0), 50.0, 0.0, 3000)
check("Q piano del profilo (400) più grande della corsa con i limiti software (300): vale la corsa (X fino a 299,5)",
      abs(r[0] - 9.5) < 1e-9 and r[2] == "corto", r)
txt = jogpad.step_note("bordo", 0, -1, cl, big)
check("Q la riga «Già al bordo» dice il lato e le misure valide (300 × 300)", "300 × 300" in txt and "in basso" in txt, txt)

# ====================================================================== R. clic veloci
print("--- R. clic veloci con la posizione letta in ritardo")
ctl = CtlFinto()
prof = profilo()
ctl._passi_in_viaggio = None
clock.t += 100
somma = 0.0
for i in range(3):
    r = jogpad.clamp_step(ctl, prof, (60.0, 15.0), 0.0, -10.0, 3000)  # la scheda dice ancora Y 15
    somma += r[1]
    clock.t += 0.05
check("R1 tre clic Y−10 in 0,1 s con la testa letta ferma a Y 15: in tutto −14,5 (fino a 0,5 mm), non −30",
      abs(somma + 14.5) < 1e-9, somma)
clock.t += 30
r = jogpad.clamp_step(ctl, prof, (60.0, 0.5), 0.0, -10.0, 3000)
check("R2 a passi finiti, con la posizione vera (Y 0,5): «bordo»", r[2] == "bordo", r)
ctl._passi_in_viaggio = None
clock.t += 100
pos, vere = 50.0, [50.0]
for d in (-40.0, 30.0, -45.0, -45.0):
    r = jogpad.clamp_step(ctl, prof, (60.0, 50.0), 0.0, d, 3000)  # la scheda dice sempre Y 50
    pos += r[1]
    vere.append(pos)
    clock.t += 0.05
check("R3 zig-zag veloce (−40, +30, −45, −45) con la posizione letta ferma: la testa vera non scende mai sotto 0,5",
      min(vere) >= M - 1e-9, vere)
ctl._passi_in_viaggio = None
clock.t += 100
r1 = jogpad.clamp_step(ctl, prof, (60.0, 100.0), 0.0, -10.0, 600)
dur = ctl._passi_in_viaggio["t"] - clock.t
check("R4 il tempo del passo cresce al calare della velocità (10 mm a 600 mm/min: almeno 1 s)", dur >= 1.0, dur)

# ====================================================================== S. con la finestra e il simulatore
print("--- S. le quattro strade, con la finestra e il simulatore")
from freelasercut.ui.main_window import MainWindow  # noqa: E402

w = MainWindow()
w.resize(1500, 950)
w.show()
spin(0.3)
w.set_active_profile(MachineProfile(name="Prova bordi", model="Prova bordi", bed_x=BX, bed_y=BY, homing=True,
                                    negative_space=False, origin_corner="fl", hard_limits=True))
spin(0.1)
sent = []
orig_send = w.ctl.send_line
w.ctl.send_line = lambda line, *a, **k: (sent.append(line), orig_send(line, *a, **k))[1]
w.ctl.connect_port(SIM_PORT)
until(lambda: w.ctl.connected and w.ctl.last_status.get("state") == "Idle", 10)
w.ctl.sim.speedup = 20
w.move.pad.cont.setChecked(False)
w.move.pad.set_step(10.0)


def head():
    h = w.canvas.head_pos()
    return None if h is None else (round(h.x(), 3), round(h.y(), 3))


def ferma():
    until(lambda: w.ctl.last_status.get("state") == "Idle", 10)
    spin(0.9)


def jogs():
    return [s for s in sent if isinstance(s, str) and s.startswith("$J=")]


def vai(x, y):
    w.ctl.jog_to(*w.profile.to_machine(x, y), 6000)
    ferma()
    w.ctl._passi_in_viaggio = None


# senza homing: identico a prima
ferma()
vai(60.0, 3.0)
n0 = len(jogs())
w.kb_jog(0, -1)
ferma()
check("S1 senza homing la freccia della tastiera manda Y−10 come prima (non sappiamo dove siano i bordi)",
      jogs()[n0:] == ["$J=G91 G21 Y-10.000 F" + f"{w.move.feed.value():.0f}"], jogs()[n0:])
w.ctl.home()
check("S2 homing riuscito sul simulatore", until(lambda: w.ctl.homed, 15))
ferma()
strade = (("croce delle frecce (scheda Movimento)", lambda: w.move.pad.jog_press(0, -1)),
          ("frecce della tastiera sul piano", lambda: w.canvas.jog_requested.emit(0.0, -1.0)),
          ("frecce della tastiera (menu)", lambda: w.kb_jog(0, -1)),
          ("telefono", lambda: w.phone._do_step(0.0, -1.0, 10.0)))
w.phone.move_enabled = lambda: True
for label, fai in strade:
    vai(60.0, 6.3)
    n0 = len(jogs())
    fai()
    ferma()
    nuovi = jogs()[n0:]
    h = head()
    check(f"S3 {label}: da Y 6,3 un passo da 10 mm diventa Y−5,8 e la testa si ferma a Y 0,5",
          len(nuovi) == 1 and "Y-5.800" in nuovi[0] and h is not None and abs(h[1] - 0.5) < 0.01, (nuovi, h))
    n0 = len(jogs())
    fai()
    ferma()
    check(f"S4 {label}: al bordo un altro passo non manda niente", jogs()[n0:] == [], jogs()[n0:])
vai(60.0, 0.5)
w.move.pad.jog_press(0, -1)
nota = w.move.pad.readout.text()
check("S5a sotto la croce delle frecce compare «Già al bordo in basso…» con le misure", "Già al bordo" in nota
      and "in basso" in nota and f"{BX:g} × {BY:g}" in nota, nota)
w.kb_jog(0, -1)
msg = w.statusBar().currentMessage()
check("S5 la riga «Già al bordo» compare (barra di stato) con le misure del piano", "Già al bordo" in msg
      and f"{BX:g} × {BY:g}" in msg, msg)
dlg = None
try:
    from freelasercut.ui.dialogs_printcut import PrintCutDialog  # noqa: E402

    dlg = PrintCutDialog(w)
except Exception as exc:  # noqa: BLE001
    print("  (Stampa e taglia non aperta:", exc, ")")
if dlg is not None:
    dlg.pad.cont.setChecked(False)
    dlg.pad.set_step(10.0)
    vai(60.0, 6.3)
    n0 = len(jogs())
    dlg.jog(0, -1)
    ferma()
    check("S6 Stampa e taglia: stessa regola (Y−5,8)", any("Y-5.800" in j for j in jogs()[n0:]), jogs()[n0:])
    dlg.close()
vai(150.0, 100.0)
n0 = len(jogs())
w.kb_jog(1, 0)
ferma()
check("S7 lontano dai bordi la riga è identica alla 0.23.17", jogs()[n0:] == ["$J=G91 G21 X10.000 F"
                                                                            + f"{w.move.feed.value():.0f}"], jogs()[n0:])
w.ctl.sim.reboot()
until(lambda: not w.ctl.homed, 5)
ferma()
vai(60.0, 3.0)
n0 = len(jogs())
w.kb_jog(0, -1)
ferma()
check("S8 dopo un riavvio da sola (homing perso) il limite non vale più: Y−10 come prima",
      jogs()[n0:] == ["$J=G91 G21 Y-10.000 F" + f"{w.move.feed.value():.0f}"], jogs()[n0:])

# ====================================================================== F. guasti voluti
print("--- F. guasti voluti")
orig_axis, orig_guard = jogpad._step_axis, jogpad.step_guard_on
jogpad._step_axis = lambda d, *a, **k: d
check("F1 limite saltato: la matrice se ne accorge", matrice(1)[2] > 0)
jogpad._step_axis = lambda d, lo_p, hi_p, lo, hi, m=0.5: orig_axis(d, lo_p, hi_p, lo, hi, m=0.0)
check("F2 margine 0: la matrice se ne accorge", matrice(1)[2] > 0)
jogpad._step_axis = lambda d, lo_p, hi_p, lo, hi, m=0.5: -orig_axis(-d, lo_p, hi_p, lo, hi, m)
check("F3 segno invertito: la matrice se ne accorge", matrice(1)[2] > 0)
jogpad._step_axis = orig_axis
jogpad.step_guard_on = lambda c, p: bool(getattr(c, "connected", False))
clock.t += 100
r = jogpad.clamp_step(CtlFinto(homed=False), profilo(), (60.0, 0.0), 0.0, -10.0, 3000)
check("F4 homing ignorato: la prova Q (senza homing) se ne accorge", r != (0.0, -10.0, ""), r)
jogpad.step_guard_on = orig_guard


def strade_ok(srcs):
    """Ogni riga che manda un passo (ctl.jog) nelle quattro strade sta dopo clamp_step nella stessa funzione."""
    male = []
    for nome, testo, funz in srcs:
        corpo = testo.split(f"def {funz}(", 1)[1].split("\n    def ", 1)[0]
        if "ctl.jog(" not in corpo or "clamp_step(" not in corpo or corpo.index("clamp_step(") > corpo.index("ctl.jog("):
            male.append((nome, funz))
    return male


def src(*p):
    return open(os.path.join(ROOT, "freelasercut", *p), encoding="utf-8").read()


SRCS = [("jogpad", src("ui", "jogpad.py"), "jog_press"), ("main_window", src("ui", "main_window.py"), "_jog_passo"),
        ("phone_ui", src("ui", "phone_ui.py"), "_do_step")]
check("F5a le strade che mandano un passo usano l'aiuto prima di ctl.jog", strade_ok(SRCS) == [], strade_ok(SRCS))
mw = src("ui", "main_window.py")
fuori = [ln.strip() for ln in mw.splitlines() if "ctl.jog(" in ln and "self.ctl.jog(ddx, ddy, feed)" not in ln]
check("F5b nella finestra principale nessun altro ctl.jog (frecce sul piano e dal menu passano da _jog_passo)",
      fuori == [], fuori)
rotto = [(n, t.replace("clamp_step(", "nonfa(") if n == "phone_ui" else t, f) for n, t, f in SRCS]
check("F5c guasto: una strada che non usa l'aiuto viene vista", strade_ok(rotto) == [("phone_ui", "_do_step")],
      strade_ok(rotto))

w.ctl.disconnect_port() if hasattr(w.ctl, "disconnect_port") else None
w.close()
ok = sum(results)
print(f"\n{ok}/{len(results)} superati")
esci(0 if ok == len(results) else 1)
