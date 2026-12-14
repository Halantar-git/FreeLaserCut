# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.17, punto F: i quattro problemi del riesame (`pareri/2026-12-14-riesame-0.23.17-F.md`).

1. «Usa X × Y» non reggeva alla rilettura di «$$»: l'area tornava quella della scheda, anche a calibrazione partita
   (con «motori alimentati da fermi» la procedura rilegge «$$» prima del primo movimento). Ora la scelta vale finché
   la scheda ripete gli stessi $130/$131, e mentre una procedura muove la testa l'area non cambia.
2. «Allinea con la camera della testa» non passava né dal cancello né dalla zona sicura.
3. Profilo rinominato in «Riconosci la macchina»: il modello prendeva il nome scritto e il controllo spariva.
4. Parcheggio delle prove di materiale: angolo calcolato prima del cancello e area cambiata a prova già incisa. Ora
   lì non si chiede niente: con l'area in eccesso la testa resta dov'è.

Il simulatore qui fa la scheda vera: la porta del controllore viene rinominata, così i valori di «$$» entrano nel
profilo (con il nome del simulatore il programma li scarta apposta, e il difetto 1 non si vedrebbe). Corsa vera della
macchina finta: 358 × 268 mm, oltre c'è il finecorsa (allarme 1); la scheda dichiara $130 = $131 = 300.
Uso: python tests/test_v2317_area_riesame.py [classica|banco]
"""
import json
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

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from freelasercut import camera as CAM  # noqa: E402
from freelasercut import head_camera as HC  # noqa: E402
from freelasercut import head_grid as HG  # noqa: E402
from freelasercut import machines, motori_fermi  # noqa: E402
from freelasercut.grbl import SIM_PORT  # noqa: E402
from freelasercut.profile import MachineProfile  # noqa: E402
from freelasercut.ui import area_gate as AG  # noqa: E402
from freelasercut.ui import dialogs_taratura as DT  # noqa: E402

results = []
FALCON = "Creality Falcon A1 Pro 20W"
VERA = (358.0, 268.0)  # corsa vera della macchina finta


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


def guasto(nome, metti_, togli, prova):
    metti_()
    try:
        ok_, info_ = prova()
    finally:
        togli()
    check(f"{nome} → la prova se ne accorge", not ok_, info_)
    ok2, info2 = prova()
    check(f"{nome}: tolto il guasto la prova torna verde", ok2, info2)


S300 = {130: "300.000", 131: "300.000"}


# ================================================================== 1. la scelta regge alla rilettura (calcolo)
def u1():
    p = MachineProfile.from_machine(S300, [], base=falcon())
    prima = (p.travel(), p.area_excess() is not None)
    p.area_board_ignored = [300.0, 300.0]  # quello che scrive il cancello con «Usa 358 × 268»
    p.set_travel(*VERA)
    for _ in range(3):
        p = MachineProfile.from_machine(S300, [], base=p)
    return (prima == ((300.0, 300.0), True) and p.travel() == VERA and p.area_excess() is None
            and p.area_board_ignored == [300.0, 300.0]), (prima, p.travel(), p.area_board_ignored)


check("1.1 scheda che dice 300 × 300, scelta «Usa 358 × 268»: tre riletture di «$$» e l'area resta 358 × 268", *u1())
p = falcon()
p.area_board_ignored = [300.0, 300.0]
p = MachineProfile.from_machine({130: "320.000", 131: "300.000"}, [], base=p)
check("1.2 la scheda cambia valore ($130 da 300 a 320): la scelta decade, si torna a seguirla e si richiede",
      p.travel() == (320.0, 300.0) and p.area_board_ignored == [] and p.area_excess() is not None,
      (p.travel(), p.area_board_ignored))
p = falcon()
p.area_board_ignored = [0.0, 0.0]  # scelta fatta quando la scheda non aveva detto niente (il caso di Stefano)
a = MachineProfile.from_machine({}, ["[VER:1.1f.20231005:]"], base=p)
t_a, i_a = a.travel(), list(a.area_board_ignored)
b = MachineProfile.from_machine(S300, [], base=a)
t_b, i_b = b.travel(), list(b.area_board_ignored)
c = MachineProfile.from_machine(S300, [], base=b)
d = MachineProfile.from_machine({130: "310.000", 131: "300.000"}, [], base=c)
check("1.3 scelta fatta con la scheda muta: «$$» vuoto non cambia niente; i primi valori che dice si ricordano e "
      "l'area resta; quando cambiano la scelta decade",
      t_a == VERA and i_a == [0.0, 0.0] and t_b == VERA and i_b == [300.0, 300.0] and d.travel() == (310.0, 300.0)
      and d.area_board_ignored == [], (t_a, i_a, t_b, i_b, d.travel()))
p = falcon()
p.area_board_ignored = [0.0, 300.0]
p = MachineProfile.from_machine({130: "234500.000", 131: "300.000"}, [], base=p)
check("1.4 valore non credibile su un asse ($130 = 234500): non conta, la scelta resta e quell'asse resta da sapere",
      p.travel() == VERA and p.area_board_ignored == [0.0, 300.0], (p.travel(), p.area_board_ignored))
p = MachineProfile(name="Mio", model="Laser GRBL")
p.set_travel(410, 410)
q = MachineProfile.from_machine(S300, [], base=p)
check("1.5 senza una scelta tutto come prima: l'area segue la scheda", q.travel() == (300.0, 300.0)
      and q.area_board_ignored == [])
p = falcon(400, 400)
p.model = "Sculpfun S30 Ultra 22W"  # un modello qualunque con la targa più piccola della scheda
nom = p.nominal_area()
big = {130: f"{nom[0] + 10:.3f}", 131: f"{nom[1] + 10:.3f}"}
p = MachineProfile.from_machine(big, [], base=p)
chiede = p.area_excess() is not None
p.area_board_ignored = [nom[0] + 10, nom[1] + 10]
p.set_travel(*nom)
p = MachineProfile.from_machine(big, [], base=p)  # collegamento successivo
check("1.6 scheda con corse più grandi della targa di 10 mm: dopo «Usa» la domanda non torna al collegamento dopo",
      chiede and p.area_excess() is None and p.travel() == tuple(nom), (chiede, p.travel(), nom))
p = falcon(*VERA)
p.area_board_ignored = [300.0, 300.0]
p.negative_space = True
off0 = tuple(p.bed_offset) if hasattr(p, "bed_offset") and not callable(p.bed_offset) else p.travel()
p = MachineProfile.from_machine(S300, [], base=p)
off1 = tuple(p.bed_offset) if hasattr(p, "bed_offset") and not callable(p.bed_offset) else p.travel()
check("1.7 coordinate negative: dopo la rilettura il piano non si sposta (stesse corse)", off0 == off1
      and p.travel() == VERA, (off0, off1))
path = os.path.join(_T, "prof.json")
p.path = lambda: path
p.save()
q = MachineProfile.load(path)
dd = json.load(open(path, encoding="utf-8"))
dd.pop("area_board_ignored")
json.dump(dd, open(path, "w", encoding="utf-8"))
old = MachineProfile.load(path)
check("1.8 la scelta si salva con il profilo; un profilo vecchio senza il campo si legge (nessuna scelta)",
      q.area_board_ignored == [300.0, 300.0] and old.area_board_ignored == [] and old.travel() == VERA)
p = MachineProfile(name="Mio", model="Laser GRBL")
p.set_travel(300, 300)
h = MachineProfile.from_machine({130: "250.000", 131: "250.000", 30: "500"}, [], base=p, hold_area=True)
fermo = (h.travel(), h.s_max)
h = MachineProfile.from_machine({130: "250.000", 131: "250.000", 30: "500"}, [], base=h)
check("1.9 area ferma durante una procedura (hold_area): le corse restano, il resto si aggiorna; finita, si segue "
      "la scheda", fermo == ((300.0, 300.0), 500.0) and h.travel() == (250.0, 250.0), (fermo, h.travel()))

# ================================================================== finestra vera + scheda finta
from freelasercut.ui.main_window import MainWindow  # noqa: E402

w = MainWindow()
w.resize(1300, 850)
w.show()
spin(0.3)
w.ctl.connect_port(SIM_PORT)
until(lambda: w.ctl.board_settings.get(130) is not None, 8)
sim = w.ctl.sim
sim.speedup = 80
w.ctl.home()
until(lambda: w.ctl.homed and w.ctl.last_status.get("state") == "Idle", 20)
w.ctl.port = "COM7"  # da qui il programma la tratta come una scheda vera: «$$» entra nel profilo
picchi = {"x": 0.0, "y": 0.0}
allarmi = []
_move = sim._move_to


def muovi(target, feed, gen):
    picchi["x"] = max(picchi["x"], target[0])
    picchi["y"] = max(picchi["y"], target[1])
    if target[0] > VERA[0] + 1e-6 or target[1] > VERA[1] + 1e-6:  # finecorsa vero
        allarmi.append(tuple(target[:2]))
        sim.state = "Alarm"
        sim._emit("ALARM:1\r\n[MSG:Reset to continue]\r\n")
        return None
    return _move(target, feed, gen)


sim._move_to = muovi
mandati = []
_send_line = w.ctl.send_line
_write = w.ctl.write_setting
w.ctl.write_setting = lambda n, v, *a, **k: (mandati.append(f"${n}={v}"), _write(n, v, *a, **k))[1]


def rileggi():
    n = w.ctl.settings_reads
    w.ctl.request_settings()
    until(lambda: w.ctl.settings_reads > n, 8)
    spin(0.15)


def scheda(tx, ty):
    sim.settings[130], sim.settings[131] = f"{tx:.3f}", f"{ty:.3f}"


def pronta():
    if w.ctl.last_status.get("state") == "Alarm":
        w.ctl.unlock()
        spin(0.3)
    w.ctl.home()
    until(lambda: w.ctl.homed and w.ctl.last_status.get("state") == "Idle", 20)
    picchi.update(x=0.0, y=0.0)
    allarmi.clear()
    mandati.clear()


def profilo_dalla_scheda():
    """Falcon A1 Pro appena collegato a una scheda che dice 300 × 300: il profilo diventa 300 × 300."""
    p = falcon()
    p.name = "Prova Falcon"
    p.negative_space = False
    w.set_active_profile(p)
    scheda(300, 300)
    rileggi()
    return w.profile


def calibra(keep, rilettura=False):
    """Cancello con «Usa», poi la calibrazione della camera del piano (giro di parcheggio vero)."""
    pronta()
    p = profilo_dalla_scheda()
    partenza = p.travel()
    AG.ANSWER = "use"
    try:
        ok = AG.check(w, w, "prova")
    finally:
        AG.ANSWER = None
    dopo_usa = w.profile.travel()
    if rilettura:
        rileggi()
    letture0 = w.ctl.settings_reads
    cam = CAM.SimCamera(sim, occlude=True)
    ac = CAM.AutoCam(w.ctl, cam, w.profile, grid_n=5, method="photo")
    ac.keep_motors = keep
    res = {}
    ac.finished.connect(lambda mdl, msg: res.update(model=mdl, msg=msg))
    ac.start()
    until(lambda: "msg" in res, 120)
    cam.close()
    spin(0.3)
    return dict(ok=ok, partenza=partenza, dopo_usa=dopo_usa, fine=w.profile.travel(), msg=res.get("msg") or "",
                letture=w.ctl.settings_reads - letture0, picchi=dict(picchi), allarmi=list(allarmi),
                motori="$1=255" in mandati, ignorati=list(w.profile.area_board_ignored))


def f1(keep=True, rilettura=False):
    r = calibra(keep, rilettura)
    bene = (r["ok"] and r["partenza"] == (300.0, 300.0) and r["dopo_usa"] == VERA and r["fine"] == VERA
            and not r["allarmi"] and "allarme" not in r["msg"] and 200 < r["picchi"]["y"] <= VERA[1] - 14
            and r["picchi"]["x"] <= VERA[0] - 14 and r["ignorati"] == [300.0, 300.0]
            and (not keep or (r["motori"] and r["letture"] >= 1)))
    return bene, r


check("1.10 con «motori alimentati da fermi»: la procedura scrive $1=255 e rilegge «$$» prima di muoversi, l'area "
      "resta 358 × 268, il parcheggio resta a 14 mm dai bordi veri, nessun allarme", *f1(True))
check("1.11 senza «motori alimentati da fermi», con una rilettura di «$$» fra la scelta e la partenza: lo stesso",
      *f1(False, True))


def f_hold():
    """Profilo generico (nessuna domanda): la scheda cambia $130 a procedura in corso, l'area non si muove."""
    pronta()
    p = MachineProfile(name="Telaio", model="Laser GRBL")
    p.set_travel(300, 250)
    w.set_active_profile(p)
    scheda(300, 250)
    rileggi()
    motori_fermi.occupa()
    try:
        scheda(280, 240)
        rileggi()
        durante = w.profile.travel()
    finally:
        motori_fermi.libera()
    rileggi()
    return durante == (300.0, 250.0) and w.profile.travel() == (280.0, 240.0), (durante, w.profile.travel())


check("1.12 procedura in corso e la scheda dice un'altra area: resta quella della partenza; finita la procedura la "
      "lettura dopo la aggiorna", *f_hold())
pronta()
profilo_dalla_scheda()
AG.ANSWER = "use"
AG.check(w, w, "prova")
AG.ANSWER = None
w.use_board_travel(300.0, 300.0)
rileggi()
check("1.13 «Usa le misure della macchina» dopo la scelta: si torna a seguire la scheda (300 × 300)",
      w.profile.travel() == (300.0, 300.0) and w.profile.area_board_ignored == [], w.profile.area_board_ignored)

# guasti del problema 1
_fb = MachineProfile.follows_board
guasto("X1 guasto: la scelta non vale contro «$$» (com'era)", lambda: setattr(MachineProfile, "follows_board",
                                                                             lambda self, bx, by: True),
       lambda: setattr(MachineProfile, "follows_board", _fb), lambda: f1(False, True))
_bs = AG.board_says
guasto("X2 guasto: il cancello non ricorda che cosa diceva la scheda", lambda: setattr(AG, "board_says",
                                                                                        lambda win, p: []),
       lambda: setattr(AG, "board_says", _bs), lambda: f1(False, True))
_oc = motori_fermi.occupate
guasto("X3 guasto: l'area non resta ferma durante la procedura", lambda: setattr(motori_fermi, "occupate", lambda: 0),
       lambda: setattr(motori_fermi, "occupate", _oc), f_hold)
# il difetto del riesame, tale e quale: senza le due protezioni la rilettura fatta dalla procedura stessa riporta
# l'area a 300 × 300 e la testa va contro il finecorsa (allarme 1)
guasto("X0 i due guasti insieme, con «motori alimentati da fermi»: torna lo scenario del riesame",
       lambda: (setattr(MachineProfile, "follows_board", lambda self, bx, by: True),
                setattr(motori_fermi, "occupate", lambda: 0)),
       lambda: (setattr(MachineProfile, "follows_board", _fb), setattr(motori_fermi, "occupate", _oc)), f1)

# ================================================================== 2. «Allinea con la camera della testa»
SIZE = (640, 480)
TM = HG.camera_model(SIZE, 0.0625, offset=(60.0, 0.0))  # camera 60 mm a destra del laser, vista 40 × 30 mm


TM2 = HG.camera_model(SIZE, 0.0625, offset=(0.0, -13.0))  # camera 13 mm «sotto» il laser: la testa sale oltre il punto


def punti(tx, ty, kept=None):
    p = falcon(tx, ty)
    p.area_kept = list(kept or [])
    pts = HG.bed_align_points((0.0, 0.0, p.bed_x, p.bed_y), TM2, p)
    teste = [TM2.head_for_camera(P) for P in pts]
    return pts, (max(t[0] for t in teste) if teste else 0.0, max(t[1] for t in teste) if teste else 0.0)


def a1():
    pts, mx = punti(362, 272)  # +4 mm: nessuna domanda
    return len(pts) >= 4 and mx[1] <= VERA[1] - HC.SAFE_MIN + 1e-9 and mx[0] <= VERA[0] - HC.SAFE_MIN + 1e-9, (len(pts), mx)


check("2.1 punti dell'allineamento con +4 mm: la testa resta dentro l'area di targa meno il margine (numeri)", *a1())
pts0, mx0 = punti(358, 268)
check("2.2 con l'area giusta: stessi punti di prima tranne quelli a filo del bordo (margine 1,5 mm)",
      len(pts0) >= 4 and mx0[1] <= 268 - HC.SAFE_MIN + 1e-9, (len(pts0), mx0))


class FintaCamPiano:
    def __init__(self, img):
        self.img = img

    def frames(self, n, after=0):
        return [self.img.copy() for _ in range(n)]


class FintoModelloPiano:
    valid = None

    def rectify(self, frame, ppm):
        return frame


def allinea(tx=362.0, ty=272.0, park=(15.0, 290.0)):
    """Il lavoro vero sul simulatore con il finecorsa a 358 × 268; parcheggio salvato fuori dall'area."""
    pronta()
    scheda(400, 400)  # la scheda non limita: conta solo il finecorsa
    rileggi()
    p = falcon(tx, ty)
    p.negative_space = False
    w.set_active_profile(p)
    cam = HC.SimHeadCamera(sim, profile=p, model=TM, size=SIZE, seed=9)
    top = cv2.resize(cam.material, (int(round(p.bed_x * HG.BED_PPM)), int(round(p.bed_y * HG.BED_PPM))),
                     interpolation=cv2.INTER_AREA)
    job = HG.BedAlignJob(w.ctl, cam, p, TM, FintaCamPiano(top), FintoModelloPiano(), park=park)
    out = {}
    job.finished.connect(lambda corr, msg: out.update(corr=corr, msg=msg))
    job.start()
    until(lambda: "msg" in out, 240)
    cam.close()
    spin(0.3)
    return out.get("msg") or "", dict(picchi), list(allarmi), len(job.found)


def a3():
    msg, pk, al, visti = allinea()
    lim = (VERA[0] - HC.SAFE_MIN, VERA[1] - HC.SAFE_MIN)
    return (not al and "interrotto" not in msg and visti >= 4 and pk["y"] <= lim[1] + 1e-6 and pk["x"] <= lim[0] + 1e-6
            and pk["y"] > 200), (msg[:90], pk, al, visti)


check("2.3 allineamento vero sul simulatore (+4 mm, parcheggio salvato fuori dall'area): posizione più lontana dentro "
      "la targa meno il margine, parcheggio compreso; nessun allarme", *a3())


class _FintoLavoro:
    creati = []

    def __init__(self, *a, **k):
        sig = types.SimpleNamespace(connect=lambda *_a: None)
        self.progress = self.finished = sig
        _FintoLavoro.creati.append(1)

    def start(self):
        pass

    def cancel(self):
        pass


def a4():
    """Il comando della finestra: con 300 × 300 non parte niente e la domanda è quella del cancello."""
    card = w.camera.head
    p = falcon(300, 300)
    w.set_active_profile(p)
    chiamate = []
    vero = AG.check
    AG.check = lambda parent, win, what="": (chiamate.append(what), vero(parent, win, what))[1]
    cm, ca, bj = card._can_move, card.panel.can_align, HG.BedAlignJob
    card._can_move = lambda *a, **k: ""
    card.panel.can_align = lambda *a, **k: ""
    HG.BedAlignJob = _FintoLavoro
    _FintoLavoro.creati.clear()
    try:
        r = card.align_bed_photo()
    finally:
        AG.check = vero
        card._can_move, card.panel.can_align, HG.BedAlignJob = cm, ca, bj
        card.job = None
        card.align_job = None
    return (r is None and not _FintoLavoro.creati and chiamate == ["allineamento con la camera della testa"]), \
        (r, _FintoLavoro.creati, chiamate)


check("2.4 «Allinea con la camera della testa» con il profilo a 300 × 300: passa dal cancello e non parte", *a4())
_ins = HC.in_safe
guasto("X4 guasto: punti accettati fino al bordo del profilo (com'era)", lambda: setattr(HC, "in_safe",
                                                                                         lambda *a, **k: True),
       lambda: setattr(HC, "in_safe", _ins), a1)
_cs = HC.clamp_safe
guasto("X5 guasto: spostamenti tagliati sul bordo del piano e non sulla zona sicura (com'era)",
       lambda: setattr(HC, "clamp_safe", lambda profile, x, y, ctl=None: HC.clamp_to_bed(profile, x, y)),
       lambda: setattr(HC, "clamp_safe", _cs), a3)
_gate = AG.check
guasto("X6 guasto: l'allineamento salta il cancello", lambda: setattr(AG, "check", lambda *a, **k: True),
       lambda: setattr(AG, "check", _gate), a4)


# ================================================================== 3. profilo rinominato
def r3():
    ident = machines.Identification(model=FALCON)
    p = machines.build_profile(ident, dict(S300), ["[VER:1.1f.20231005:]"], "Falcon di Stefano")
    w.set_active_profile(p)
    senza_risposta = AG.check(w, w, "prova")  # nessuna finestra nelle prove: se chiede, non parte
    return (p.name == "Falcon di Stefano" and p.model == FALCON and p.nominal_area() == VERA
            and p.area_overhang() == (0.0, 32.0) and p.area_excess() is not None and senza_risposta is False), \
        (p.name, p.model, p.nominal_area(), senza_risposta)


check("3.1 macchina riconosciuta e profilo chiamato «Falcon di Stefano»: il modello resta il Falcon A1 Pro, l'area di "
      "targa si conosce e la calibrazione chiede", *r3())
u = machines.build_profile(machines.Identification(model=""), dict(S300), [], "Mio telaio")
s_ = machines.build_profile(machines.Identification(model="Longer B1 40W"), {}, [], "Simulatore")
n_ = machines.build_profile(machines.Identification(model=FALCON), {}, [], None)
check("3.2 macchina non riconosciuta: nome e modello sono quelli scritti, nessun controllo (come prima); senza nome "
      "resta il nome del modello; il profilo «Simulatore» tiene il suo modello",
      (u.name, u.model) == ("Mio telaio", "Mio telaio") and u.area_excess() is None
      and (n_.name, n_.model) == (FALCON, FALCON) and (s_.name, s_.model) == ("Simulatore", "Longer B1 40W"),
      ((u.name, u.model), (n_.name, n_.model), (s_.name, s_.model)))
_bp = machines.build_profile


def vecchio(ident, settings, info, name=None):
    p = _bp(ident, settings, info, name)
    if name:
        p.model = name
    return p


guasto("X7 guasto: il modello prende il nome scritto (com'era)", lambda: setattr(machines, "build_profile", vecchio),
       lambda: setattr(machines, "build_profile", _bp), r3)

# ================================================================== 4. parcheggio delle prove di materiale
_cls = next(c for c in vars(DT).values() if isinstance(c, type) and hasattr(c, "_parcheggia"))


def parcheggia(tx, ty):
    p = falcon(tx, ty)
    mosse, fatto, detto, chiesto = [], [], [], []
    bar = types.SimpleNamespace(showMessage=lambda t, ms=0: detto.append(t))
    win = types.SimpleNamespace(ctl=w.ctl, profile=p, canvas=types.SimpleNamespace(head_pos=lambda: None),
                                goto_bed=lambda x, y: mosse.append((x, y)), statusBar=lambda: bar)
    fake = types.SimpleNamespace(win=win, tessera=types.SimpleNamespace(rect=(100.0, 100.0, 40.0, 30.0)))
    vero = AG.check
    AG.check = lambda *a, **k: (chiesto.append(1), False)[1]
    try:
        _cls._parcheggia(fake, lambda: fatto.append(1))
    finally:
        AG.check = vero
    return mosse, fatto, detto, chiesto


def p4():
    mosse, fatto, detto, chiesto = parcheggia(300, 300)
    return (not mosse and fatto == [1] and not chiesto and len(detto) == 1 and "Non sposto la testa" in detto[0]), \
        (mosse, fatto, detto, chiesto)


check("4.1 prova già incisa e area a 300 × 300: la testa non si sposta, la foto si fa subito, nessuna domanda "
      "sull'area (resta com'è), lo dice sulla barra", *p4())
m_ok, f_ok, d_ok, _c = parcheggia(358, 268)
m_4, f_4, d_4, _c = parcheggia(362, 272)
check("4.2 area giusta o +4 mm: la testa va nell'angolo più lontano, a 15 mm dai bordi del profilo e dentro la targa "
      "di almeno 10 mm", m_ok == [(343.0, 253.0)] and m_4 == [(347.0, 257.0)] and not d_ok and not d_4
      and m_4[0][0] <= VERA[0] - 10 and m_4[0][1] <= VERA[1] - 10, (m_ok, m_4))
_ex = MachineProfile.area_excess
guasto("X8 guasto: il parcheggio non guarda l'area (testa mandata a 285 × 285)",
       lambda: setattr(MachineProfile, "area_excess", lambda self, tol=None: None),
       lambda: setattr(MachineProfile, "area_excess", _ex), p4)

sim._move_to = _move
w.ctl.write_setting = _write
w.ctl.disconnect_port()
spin(0.3)
print(f"{sum(results)}/{len(results)} superati", flush=True)
from _uscita import esci  # noqa: E402

esci(0 if all(results) else 1)
