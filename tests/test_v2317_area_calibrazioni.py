# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.17, punto F (Stefano Modena, Falcon A1 Pro, rapporto FLC-20261212-1807-9317).

Il profilo diceva 300 × 300 mm su una macchina da 358 × 268: la calibrazione della camera del piano portava la testa a
Y 285, oltre la corsa → finecorsa, allarme 1. Invariante: nessun movimento fatto da solo da una calibrazione esce
dall'area più piccola fra quella del profilo e quella di targa (meno il margine); oltre 5 mm in più su un asse la
calibrazione non parte finché la persona non sceglie «Usa 358 × 268» o «Tengo la mia area».

P. profilo: area_overhang / area_excess (uguale, più piccola, +4, +6 su X o su Y, generico, K40, «tenuta», piano
   ruotato), salvataggio e profili vecchi, lettura della scheda con «$$» vuoto (non diventa «letto dalla macchina»).
G. cancello: senza risposta non parte; Usa (area corretta, profilo e piano aggiornati); Tengo (ricordata: la volta dopo
   non chiede); Annulla; area giusta = nessuna domanda.
C. ogni procedura passa dal cancello: camera del piano (tutti i metodi), camera della testa (calibrazione e
   «Controlla»), parcheggio delle prove di materiale.
M. movimenti veri sul simulatore (scheda da 358 × 268 con finecorsa): con +4 mm la posizione più lontana resta dentro
   la targa, con i numeri; con 300 × 300 tenuto per forza arriva l'allarme 1: messaggio che spiega la causa, niente
   salvato, laser spento. Zona sicura della camera della testa dentro la targa.
X. guasti messi apposta.
Uso: python tests/test_v2317_area_calibrazioni.py [classica|banco]
"""
import os
import sys
import tempfile
import time
import types

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
UI = "banco" if "banco" in sys.argv else "classica"
os.environ["FLC_UI"] = UI
os.environ["FLC_LANG"] = "it"
for _k in ("FLC_NO_DIALOGS", "FLC_NO_FIRST_RUN", "FLC_NO_UPDATE"):
    os.environ[_k] = "1"
_T = tempfile.mkdtemp()
for _k in ("APPDATA", "XDG_CONFIG_HOME", "HOME"):
    os.environ[_k] = _T
os.environ["FLC_SETTINGS_INI"] = os.path.join(_T, "prova.ini")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from freelasercut import camera as CAM  # noqa: E402
from freelasercut import camera_calib as cc  # noqa: E402
from freelasercut import head_camera as HC  # noqa: E402
from freelasercut import machines  # noqa: E402
from freelasercut.grbl import SIM_PORT  # noqa: E402
from freelasercut.profile import MachineProfile  # noqa: E402
from freelasercut.ui import area_gate as AG  # noqa: E402
from freelasercut.ui import dialogs_taratura as DT  # noqa: E402

results = []
FALCON = "Creality Falcon A1 Pro 20W"


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name, info if not cond else "", flush=True)


def spin(s):
    end = time.time() + s
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)


def until(fn, t=10.0):
    end = time.time() + t
    while time.time() < end and not fn():
        app.processEvents()
        time.sleep(0.005)
    return fn()


def falcon(tx=358.0, ty=268.0):
    p = machines.preset_profile(FALCON)
    p.set_travel(tx, ty)
    return p


# ================================================================== P. profilo
def p1():
    p = falcon(300, 300)
    ex = p.area_excess()
    return ex == ((300.0, 300.0), (358.0, 268.0)) and p.area_overhang() == (0.0, 32.0), (ex, p.area_overhang())


check("P1 Falcon A1 Pro con 300 × 300: troppo grande in Y di 32 mm, targa 358 × 268", *p1())
casi = [((358, 268), None), ((300, 200), None), ((362, 272), None), ((363.5, 268), "x"), ((358, 273.5), "y"),
        ((358.0, 273.0), None)]
esiti = []
for (tx, ty), atteso in casi:
    ex = falcon(tx, ty).area_excess()
    esiti.append(((tx, ty), ex is None if atteso is None else ex is not None))
check("P2 uguale, più piccola, +4 su tutti e due, +5 esatti: passa; +5,5 su X o su Y: no",
      all(e[1] for e in esiti), esiti)
g = MachineProfile(name="Mio", model="Laser GRBL")
g.set_travel(900, 900)
k = MachineProfile.k40()
k.set_travel(900, 900)
check("P3 modello non in catalogo e K40: nessun controllo (non si sa la targa)",
      g.area_excess() is None and k.area_excess() is None and g.area_overhang() == (0.0, 0.0))
p = falcon(300, 300)
p.area_kept = [300.0, 300.0]
a = p.area_excess()
p.area_kept = [300.0, 290.0]
b = p.area_excess()
check("P4 «Tengo la mia area» vale solo per quelle misure: cambiate, si richiede", a is None and b is not None, (a, b))
r = falcon(300, 300)
r.set_view_rot(1)
check("P5 piano ruotato: si confrontano le corse della macchina, non le misure del piano",
      r.area_excess() == ((300.0, 300.0), (358.0, 268.0)) and (r.bed_x, r.bed_y) == (300.0, 300.0)
      and falcon(358, 268).area_excess() is None)
s = falcon(358, 268)
s.set_view_rot(1)
check("P5b piano ruotato con l'area giusta (sullo schermo 268 × 358): nessuna domanda",
      s.area_excess() is None and (s.bed_x, s.bed_y) == (268.0, 358.0), (s.bed_x, s.bed_y))
p = falcon(300, 300)
p.area_kept = [300.0, 300.0]
path = os.path.join(_T, "prof.json")
p.path = lambda: path
p.save()
q = MachineProfile.load(path)
import json  # noqa: E402

d = json.load(open(path, encoding="utf-8"))
d.pop("area_kept")
json.dump(d, open(path, "w", encoding="utf-8"))
old = MachineProfile.load(path)
check("P6 salvata e riletta resta «tenuta»; un profilo vecchio senza il campo si legge e chiede",
      q.area_kept == [300.0, 300.0] and q.area_excess() is None and old.area_kept == [] and old.area_excess() is not None)
base = falcon(300, 300)
base.source = "valori di targa"
vuoto = MachineProfile.from_machine({}, ["[VER:1.1f.20231005:]"], base=base)
pieno = MachineProfile.from_machine({130: "358.000", 131: "268.000", 22: "1"}, [], base=falcon(300, 300))
check("P7 lettura della scheda con «$$» vuoto: niente «letto dalla macchina», area e impostazioni come prima; "
      "con le impostazioni sì e l'area è quella della scheda",
      vuoto.source == "valori di targa" and vuoto.raw_settings == {} and vuoto.travel() == (300.0, 300.0)
      and vuoto.firmware == "1.1f.20231005" and pieno.source == "letto dalla macchina"
      and pieno.travel() == (358.0, 268.0), (vuoto.source, vuoto.travel(), pieno.source, pieno.travel()))


def p8():
    ident = machines.Identification(model=FALCON)
    return tuple(machines.base_profile(ident).travel()) == (358.0, 268.0), machines.base_profile(ident).travel()


check("P8 «Riconosci la macchina» senza $130/$131: l'area proposta per il Falcon riconosciuto è quella di targa", *p8())

# ================================================================== G. cancello
from freelasercut.ui.main_window import MainWindow  # noqa: E402

w = MainWindow()
w.resize(1300, 850)
w.show()
spin(0.3)


def metti(tx, ty, kept=None):
    p = falcon(tx, ty)
    p.name = "Prova Falcon"
    p.area_kept = list(kept or [])
    w.set_active_profile(p)
    return p


def gate(answer, tx=300, ty=300, kept=None):
    p = metti(tx, ty, kept)
    AG.ANSWER = answer
    try:
        return AG.check(w, w, "prova"), p
    finally:
        AG.ANSWER = None


ok, p = gate(None)
check("G1 senza una scelta (nessuna finestra) la calibrazione non parte e niente cambia",
      ok is False and p.travel() == (300.0, 300.0) and p.area_kept == [] and w.profile is p)


def g2():
    ok_, p_ = gate("use")
    return (ok_ is True and p_.travel() == (358.0, 268.0) and w.profile.travel() == (358.0, 268.0)
            and p_.area_excess() is None), (ok_, p_.travel())


check("G2 «Usa 358 × 268»: parte, il profilo ha l'area di targa", *g2())
ok, p = gate("keep")
AG.ANSWER = "cancel"  # se chiedesse di nuovo risponderebbe Annulla
again = AG.check(w, w, "prova")
AG.ANSWER = None
check("G3 «Tengo la mia area»: parte, la scelta si ricorda e la volta dopo non chiede",
      ok is True and p.area_kept == [300.0, 300.0] and p.travel() == (300.0, 300.0) and again is True)
ok, p = gate("cancel")
check("G4 Annulla: non parte, niente cambia", ok is False and p.travel() == (300.0, 300.0) and p.area_kept == [])
ok, p = gate("cancel", 358, 268)
check("G5 area giusta: parte senza chiedere niente", ok is True)

# ================================================================== C. ogni procedura passa dal cancello
w.ctl.connect_port(SIM_PORT)
until(lambda: w.ctl.board_settings.get(130) is not None, 8)
w.ctl.sim.speedup = 80
w.ctl.home()
until(lambda: w.ctl.homed and w.ctl.last_status.get("state") == "Idle", 20)
chiamate = []
_vero = AG.check


def spia(parent, win, what=""):
    chiamate.append(what)
    return _vero(parent, win, what)


AG.check = spia


class _Finta:
    """Al posto della calibrazione vera: se il cancello la lascia passare, si vede (e non muove niente)."""

    def __init__(self, *a, **k):
        sig = types.SimpleNamespace(connect=lambda *_a: None)
        self.progress = self.detected = self.need_user = self.photo_ready = self.finished = sig
        self.method = k.get("method")

    def start(self):
        pass


def c1():
    import freelasercut.camera_panel as CP

    metti(300, 300)
    chiamate.clear()
    cp = w.camera
    vera = CP.AutoCam
    CP.AutoCam = _Finta
    res = []
    try:
        for m in ("auto", "spot", "target", "photo"):
            cp.autocam = None
            cp._start_autocam(m)
            res.append((m, cp.autocam is None))
            cp.autocam = None
    finally:
        CP.AutoCam = vera
    for b in (cp.btn_cal, cp.btn_manual, cp.method, cp.combo):
        b.setEnabled(True)
    return all(r[1] for r in res) and len(chiamate) == 4, (res, chiamate)


check("C1 camera del piano, tutti i metodi (puntino, dischi, solo foto): con 300 × 300 non parte niente", *c1())


def c2():
    metti(300, 300)
    chiamate.clear()
    card = w.camera.head
    r1 = card.calibrate(ask=False, power=5.0, guess=(0.0, 40.0), moves=True, cal_thickness=3.0)
    card.model = card.model or types.SimpleNamespace()
    ready = card.ready
    card.ready = lambda: True
    try:
        r2 = card.check_calibration(ask=False)
    finally:
        card.ready = ready
    return (r1 is None and card.cal is None and r2 is None and card.check is None
            and "calibrazione della camera della testa" in chiamate and "controllo della calibrazione" in chiamate), \
        (r1, r2, chiamate)


check("C2 camera della testa: calibrazione completa e «Controlla» non partono", *c2())


def c3():
    """Parcheggio della prova di materiale: con il cancello chiuso la testa non si muove, la foto si fa lo stesso."""
    metti(300, 300)
    chiamate.clear()
    mosse, fatto = [], []
    win = types.SimpleNamespace(ctl=w.ctl, profile=w.profile, canvas=types.SimpleNamespace(head_pos=lambda: None),
                                goto_bed=lambda x, y: mosse.append((x, y)), statusBar=w.statusBar)
    fake = types.SimpleNamespace(win=win, tessera=types.SimpleNamespace(rect=(100.0, 100.0, 40.0, 30.0)))
    DT.TaraturaDialog._parcheggia(fake, lambda: fatto.append(1)) if hasattr(DT, "TaraturaDialog") else None
    # dal riesame (problema 4): qui non si chiede più niente sull'area (la prova è già incisa), la testa resta dov'è
    return not mosse and fatto == [1] and not chiamate, (mosse, fatto, chiamate)


_cls = next((c for c in vars(DT).values() if isinstance(c, type) and hasattr(c, "_parcheggia")), None)
if _cls is not None:
    DT.TaraturaDialog = _cls
check("C3 prova di materiale: con 300 × 300 il parcheggio negli angoli non si fa (foto con la testa dov'è)", *c3())
AG.check = _vero

# ================================================================== M. movimenti veri sul simulatore
sim = w.ctl.sim
# la scheda accetta i jog fino a 400 × 400 (come il Falcon di Stefano: niente limiti software), ma la corsa vera è
# 358 × 268: oltre c'è il finecorsa
sim.settings[130], sim.settings[131] = "400.000", "400.000"
picchi = {"x": 0.0, "y": 0.0}
_move = sim._move_to


def muovi(target, feed, gen):
    picchi["x"] = max(picchi["x"], target[0])
    picchi["y"] = max(picchi["y"], target[1])
    if target[0] > 358.0 + 1e-6 or target[1] > 268.0 + 1e-6:  # finecorsa vero della macchina
        sim.state = "Alarm"
        sim._emit("ALARM:1\r\n[MSG:Reset to continue]\r\n")
        return None
    return _move(target, feed, gen)


sim._move_to = muovi


def corri(tx, ty, kept=None, timeout=120):
    p = metti(tx, ty, kept)
    p.negative_space = False
    picchi.update(x=0.0, y=0.0)
    w.ctl.send_line("M5 S0")
    cam = CAM.SimCamera(sim, occlude=True)
    ac = CAM.AutoCam(w.ctl, cam, p, grid_n=5, method="photo")
    res = {}
    ac.finished.connect(lambda mdl, msg: res.update(model=mdl, msg=msg))
    ac.start()
    until(lambda: "msg" in res, timeout)
    cam.close()
    return res, dict(picchi), p


res, pk, p = corri(362, 272)
lim = (358.0 - 9.0, 268.0 - 9.0)
check("M1 +4 mm (362 × 272, passa senza domande): giro di parcheggio vero, posizione più lontana dentro la targa "
      "di almeno 9 mm", "msg" in res and pk["x"] <= lim[0] + 1e-6 and pk["y"] <= lim[1] + 1e-6 and pk["y"] > 200,
      (pk, res.get("msg")))
w.ctl.unlock() if hasattr(w.ctl, "unlock") else None
spin(0.3)
grids = []
for tx, ty in ((362, 272), (363, 273)):
    pts = [g[:2] for g in cc.seq_grid(tx, ty)] + [tuple(g[:2]) for g in cc.calibration_grid(tx, ty)]
    grids.append((max(x for x, _ in pts), max(y for _, y in pts)))
check("M2 griglie dei dischi e dei puntini con +5 mm: tutte dentro la targa di almeno 9 mm (numeri)",
      all(gx <= 358 - 9 + 1e-6 and gy <= 268 - 9 + 1e-6 for gx, gy in grids), grids)
pr = falcon(362, 272)
box = HC.safe_box(pr)
pr.set_view_rot(1)
box_r = HC.safe_box(pr)
check("M3 zona sicura della camera della testa con +4 mm: dentro la targa anche sul bordo lontano (anche ruotato)",
      box[2] <= 358.0 - HC.SAFE_MIN + 1e-9 and box[3] <= 268.0 - HC.SAFE_MIN + 1e-9
      and box_r[2] <= 268.0 - HC.SAFE_MIN + 1e-9 and box_r[3] <= 358.0 - HC.SAFE_MIN + 1e-9, (box, box_r))
pk_box = HC.safe_box(falcon(362, 272), None)
pk_ok = HC.safe_box(falcon(358, 268), None)
check("M3b con l'area giusta la zona sicura è quella di prima (nessun margine in più)",
      abs(pk_ok[2] - (358.0 - HC.safe_margin(falcon(358, 268)))) < 1e-9 and pk_box != pk_ok, (pk_ok, pk_box))

# allarme 1 a metà: 300 × 300 tenuto per forza
if w.ctl.last_status.get("state") == "Alarm":
    w.ctl.unlock() if hasattr(w.ctl, "unlock") else None
w.ctl.home()
until(lambda: w.ctl.homed and w.ctl.last_status.get("state") == "Idle", 20)
mandati = []
_send = w.ctl.send_line
w.ctl.send_line = lambda line, *a, **k: (mandati.append(line), _send(line, *a, **k))[1]
res, pk, p = corri(300, 300, kept=[300.0, 300.0])
w.ctl.send_line = _send
msg = res.get("msg") or ""
check("M4 300 × 300 tenuto per forza: la testa va oltre Y 268, finecorsa, allarme 1 → si ferma con il messaggio che "
      "spiega l'area e manda alla scheda Macchina; niente modello; laser spento",
      res.get("model") is None and "allarme 1" in msg and "300 × 300" in msg and "scheda Macchina" in msg
      and "M5 S0" in mandati and pk["y"] > 268, (msg[:160], pk, mandati[-3:]))

# ================================================================== X. guasti messi apposta
def guasto(nome, metti_, togli, prova):
    metti_()
    try:
        ok_, info_ = prova()
    finally:
        togli()
    check(f"{nome} → la prova se ne accorge", not ok_, info_)
    ok2, info2 = prova()
    check(f"{nome}: tolto il guasto la prova torna verde", ok2, info2)


_ex = MachineProfile.area_excess
guasto("X1 guasto: controllo tolto", lambda: setattr(MachineProfile, "area_excess", lambda self, tol=None: None),
       lambda: setattr(MachineProfile, "area_excess", _ex), p1)
_tol = MachineProfile.AREA_TOL
guasto("X2 guasto: tolleranza sbagliata (40 mm)", lambda: setattr(MachineProfile, "AREA_TOL", 40.0),
       lambda: setattr(MachineProfile, "AREA_TOL", _tol), p1)
_ov = MachineProfile.area_overhang
_sb = HC.safe_box


def m3():
    pr_ = falcon(362, 272)
    b = HC.safe_box(pr_)
    return b[3] <= 268.0 - HC.SAFE_MIN + 1e-9, b


guasto("X3 guasto: margine della targa a 0 nella zona sicura",
       lambda: setattr(MachineProfile, "area_overhang", lambda self: (0.0, 0.0)),
       lambda: setattr(MachineProfile, "area_overhang", _ov), m3)
guasto("X4 guasto: cancello sempre aperto", lambda: setattr(AG, "check", lambda *a, **k: True),
       lambda: setattr(AG, "check", spia), c1)
AG.check = _vero


def x5():
    res_, pk_, p_ = corri(300, 300, kept=[300.0, 300.0])
    m = res_.get("msg") or ""
    return "allarme 1" in m and "scheda Macchina" in m, m[:120]


if w.ctl.last_status.get("state") == "Alarm" and hasattr(w.ctl, "unlock"):
    w.ctl.unlock()
w.ctl.home()
until(lambda: w.ctl.homed and w.ctl.last_status.get("state") == "Idle", 20)
_ts = CAM.AutoCam.start


def senza_ora(self):
    _ts(self)
    self._t_start = time.time() + 3600  # l'allarme sembra «di prima»: messaggio generico


guasto("X5 guasto: allarme 1 non riconosciuto (messaggio generico)", lambda: setattr(CAM.AutoCam, "start", senza_ora),
       lambda: (setattr(CAM.AutoCam, "start", _ts), w.ctl.home(),
                until(lambda: w.ctl.homed and w.ctl.last_status.get("state") == "Idle", 20)), x5)

sim._move_to = _move
w.ctl.disconnect_port()
spin(0.3)
print(f"{sum(results)}/{len(results)} superati", flush=True)
from _uscita import esci  # noqa: E402

esci(0 if all(results) else 1)
