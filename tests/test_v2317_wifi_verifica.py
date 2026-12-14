# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.17 — I. Wi-Fi: una riga arrivata rovinata durante la Verifica (rapporto FLC-20261213-1340-FBC3).

In rete il modulo Wi-Fi di alcune schede ogni tanto rovina una riga in viaggio: la scheda risponde error:1 o error:2 a
una riga che è giusta. Nel lavoro la protezione c'era dalla 0.20.6; nella Verifica no: bastava una riga rovinata e il
lavoro non partiva mai. Ora (proposta approvata il 14/12/2026):
I1. ogni riga rifiutata in verifica va nel registro (numero, codice, riga);
I2. porta di rete, prima passata, solo errori 1 o 2 → una riga per volta e si rifà la verifica delle stesse righe, UNA
    volta sola;
I3. seconda passata pulita → il lavoro parte (una riga per volta fino alla disconnessione); stessa riga e stesso codice
    → errore vero, finestra di sempre; righe diverse → collegamento non affidabile: il lavoro NON parte.
Invarianti: con il cavo niente cambia (stesse righe mandate, una passata sola); durante la verifica niente si muove e
il laser non si accende; al più una ripetizione; la regola di G55 viene prima; Stop, Disconnetti, risposte perse come
prima.

A. riga rovinata una volta (codice 1 e 2, verifica rapida e completa, «Verifica e avvia» e sola «Verifica»);
B. stessa riga sempre rifiutata; righe diverse; stessa riga più un'altra;
C. cavo: nessuna ripetizione, righe mandate identiche;
D. altri codici d'errore in rete;
G. G55 rifiutato, Stop e Disconnetti a metà della seconda passata, «ok» perso, «$C» rovinato, piano cambiato;
H. una riga per volta nella seconda passata e nel lavoro che segue, fino alla disconnessione; finestra di invio;
R. registro;
X. guasti messi apposta.
Uso: python tests/test_v2317_wifi_verifica.py [classica|banco]
"""
import os
import sys
import tempfile
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = tempfile.mkdtemp()
for _k in ("APPDATA", "XDG_CONFIG_HOME", "HOME"):
    os.environ[_k] = TMP
os.environ["FLC_SETTINGS_INI"] = os.path.join(TMP, "prova.ini")
os.environ["FLC_UI"] = "banco" if "banco" in sys.argv else "classica"
os.environ["FLC_LANG"] = "it"
for _k in ("FLC_NO_DIALOGS", "FLC_NO_FIRST_RUN", "FLC_NO_UPDATE"):
    os.environ[_k] = "1"
os.environ.pop("FLC_SIM_NEGATIVE", None)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
UI = os.environ["FLC_UI"]
results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name, info if not cond else "", flush=True)


from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication([])
avvisi = []  # testi delle finestre di avviso (QMessageBox con exec)
QMessageBox.exec = lambda self: avvisi.append(self.text()) or 0
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)

from freelasercut import grbl, netport  # noqa: E402
from freelasercut.core.document import RectShape  # noqa: E402
from freelasercut.grbl import SIM_PORT, GrblController  # noqa: E402
from freelasercut.ui import main_window  # noqa: E402

esiti = []  # ogni finestra «Verifica del lavoro»: l'elenco degli errori mostrato


class _Esito:
    def __init__(self, errors, total, parent=None):
        esiti.append(list(errors or []))

    def exec(self):
        return 0


main_window.CheckResultDialog = _Esito
main_window.apply_look(app)
RETE = "tcp://192.168.1.50:8080"


def until(fn, t=10.0):
    e = time.time() + t
    while time.time() < e and not fn():
        app.processEvents()
        time.sleep(0.005)
    app.processEvents()
    return fn()


def fermo(w, t=20.0):
    """La scheda è ferma, fuori dalla modalità di prova, senza verifiche in corso."""
    c = w.ctl
    return until(lambda: c.connected and not c.checking and not c.sim.check_mode and not c.stale_check_exit
                 and c.last_status.get("state") == "Idle", t)


class Banco:
    """Una finestra con il simulatore collegato e la «rete» finta: il simulatore risponde error:N alle righe scelte da
    una regola, senza eseguirle (come una scheda che riceve una riga rovinata)."""

    def __init__(self):
        self.w = w = main_window.MainWindow()
        w.resize(1200, 800)
        w.show()
        w.editor.doc.add(RectShape(20, 10))
        w.ctl.connect_port(SIM_PORT)
        w.ctl.sim.speedup = 50
        until(lambda: w.ctl.board_settings and w.ctl.last_status.get("state") == "Idle")
        w.profile.negative_space = False
        w.profile.no_g55 = False
        w.ctl.homed = True
        self.partiti = []
        w._run = lambda lines, plate=None: self.partiti.append(list(lines))
        self.note = []
        w.ctl.note.connect(self.note.append)
        self.detti = []  # tutto quello che è passato sulla barra di stato
        w.statusBar().messageChanged.connect(lambda t: self.detti.append(t) if t else None)
        self.regola = None
        self.passata = 0
        self.k = 0
        self.righe = []  # (passata, riga) arrivate alla scheda in modalità di prova, «$C» compresi
        self.in_viaggio = {}  # passata -> massimo delle righe di verifica mandate e non ancora confermate
        self.al_passo = None  # funzione chiamata a ogni riga di verifica (per Stop e Disconnetti a metà)
        sim = w.ctl.sim
        vero = sim._process

        def processo(line, gen):
            up = line.upper().replace(" ", "")
            if up == "$C" and not sim.check_mode:
                self.passata += 1
                self.k = 0
                self.righe.append((self.passata, "$C"))
                if self.regola and self.regola(self.passata, 0, "$C"):
                    return sim._emit(f"error:{self.regola(self.passata, 0, '$C')}\r\n")
                return vero(line, gen)
            if sim.check_mode:
                self.righe.append((self.passata, line.strip()))
                if up != "$C":
                    self.k += 1
                    n = sum(1 for c in list(w.ctl._inflight) if c.tag == "check")
                    self.in_viaggio[self.passata] = max(self.in_viaggio.get(self.passata, 0), n)
                    if self.al_passo:
                        self.al_passo(self.passata, self.k)
                    cod = self.regola(self.passata, self.k, line.strip()) if self.regola else None
                    if cod:
                        return sim._emit(f"error:{cod}\r\n")
            return vero(line, gen)

        sim._process = processo

    def rete(self, si=True):
        self.w.ctl.port = RETE if si else SIM_PORT

    def azzera(self):
        fermo(self.w)
        self.partiti.clear()
        self.note.clear()
        self.detti.clear()
        self.righe.clear()
        self.in_viaggio.clear()
        self.passata = self.k = 0
        self.al_passo = None
        esiti.clear()
        avvisi.clear()
        c = self.w.ctl
        c.net_lines = grbl.NET_LINES
        c.garbled_lines = 0
        c.no_g55 = False
        self.w.profile.no_g55 = False
        self.w._net_recheck = None
        self.w.statusBar().clearMessage()

    def avvia(self, regola, parti=True, completa=False, attesa=40.0, pronto=None):
        """«Verifica e avvia» (parti) o solo «Verifica», con la regola degli errori. Aspetta la fine di tutto."""
        w = self.w
        self.azzera()
        self.regola = regola
        w.ctl.check_full = completa
        self.pos0 = list(w.ctl.sim.pos)
        if parti:  # come MainWindow dopo la conferma dell'avvio con «Verifica prima» spuntata
            job = w.build_job()
            w._start_ctx = (w.editor.doc.plate.uid, tuple(s.id for s in w.editor.selection))
            w._pending_start = job
            w._pending_plate = w.editor.doc.plate.uid
            w._check_lines = list(job.lines)
            w._net_recheck = None
            w.laser.start_progress("check")
            w.ctl.check_job(job.lines)
        else:
            w.verify_job()
        fine = pronto or (lambda: self.partiti or esiti or avvisi)
        ok = until(fine, attesa)
        until(lambda: False, 0.4)
        fermo(w)
        self.regola = None
        return ok

    def messaggio(self):
        return " | ".join(self.detti)

    def chiudi(self):
        w = self.w
        w.ctl.port = SIM_PORT
        w.ctl.disconnect_port()
        w.editor.dirty = False
        w.qs.setValue("autosave_pending", False)
        w.close()


def una_volta(riga, codice=2):
    """La riga numero `riga` della prima passata arriva rovinata; poi più niente."""
    return lambda passata, k, line: codice if (passata == 1 and k == riga) else None


def sempre(riga, codice=2):
    return lambda passata, k, line: codice if k == riga else None


b = Banco()
w = b.w
N_RIGHE = len(w.build_job().lines)
check("il lavoro di prova ha abbastanza righe e usa G55", N_RIGHE >= 12 and "G55" in w.build_job().lines, N_RIGHE)

# ================================================================== A. riga rovinata una volta
b.rete()
for codice in (2, 1):
    for completa in (False, True):
        tipo = f"error:{codice}, verifica {'completa' if completa else 'rapida'}"
        ok = b.avvia(una_volta(6, codice), completa=completa)
        check(f"A1 rete, una riga rovinata una volta ({tipo}): la verifica si rifà e il lavoro parte",
              ok and len(b.partiti) == 1 and b.passata == 2 and not esiti and not avvisi,
              (len(b.partiti), b.passata, esiti, avvisi))
        check(f"A2 ({tipo}) …da ora una riga per volta, e la riga rovinata è contata",
              w.ctl.net_lines == 1 and w.ctl.window()[1] == 1 and w.ctl.garbled_lines == 1,
              (w.ctl.net_lines, w.ctl.window(), w.ctl.garbled_lines))
        check(f"A3 ({tipo}) …le due passate verificano le stesse righe",
              [r for p, r in b.righe if p == 1] == [r for p, r in b.righe if p == 2] and len(b.righe) > 2 * 10,
              len(b.righe))
        check(f"A4 ({tipo}) …e la seconda passata va una riga per volta (mai più di una in viaggio)",
              b.in_viaggio.get(2, 9) <= 1, b.in_viaggio)
        check(f"A5 ({tipo}) …niente si è mosso e il laser non si è acceso", list(w.ctl.sim.pos) == b.pos0
              and not w.ctl.sim.burn_marks, (w.ctl.sim.pos, b.pos0, len(w.ctl.sim.burn_marks)))
        check(f"A6 ({tipo}) …il lavoro avviato è quello verificato",
              b.partiti and b.partiti[0] == list(w._check_lines), None)
check("A7 la barra di stato dice che il Wi-Fi ha rovinato 1 riga e consiglia il cavo",
      "Wi-Fi ha rovinato 1 righe" in b.messaggio() and "cavo USB" in b.messaggio(), b.messaggio())
check("A8 nella prima passata, in rete, viaggiano più righe insieme (la misura vede la differenza)",
      b.in_viaggio.get(1, 0) >= 2, b.in_viaggio)
ok = b.avvia(una_volta(6), parti=False)
check("A9 sola «Verifica» (senza avvio): si rifà, alla fine «Verifica superata» e niente parte",
      ok and b.passata == 2 and esiti == [[]] and not b.partiti and not avvisi and w.ctl.net_lines == 1,
      (b.passata, esiti, len(b.partiti)))
check("A10 …con il messaggio sulle righe rovinate", "Wi-Fi ha rovinato 1 righe" in b.messaggio(), b.messaggio())
ok = b.avvia(lambda p, k, l: 2 if (p == 1 and k in (3, 7, 9)) else None)
check("A11 tre righe rovinate nella prima passata: seconda pulita, il lavoro parte, tre contate",
      ok and len(b.partiti) == 1 and b.passata == 2 and w.ctl.garbled_lines == 3 and "rovinato 3 righe" in b.messaggio(),
      (len(b.partiti), b.passata, w.ctl.garbled_lines))

# ================================================================== B. errori veri e collegamento non affidabile
ok = b.avvia(sempre(6))
check("B1 la stessa riga rifiutata due volte è un errore vero: finestra degli errori di sempre, il lavoro non parte",
      ok and not b.partiti and b.passata == 2 and len(esiti) == 1 and len(esiti[0]) == 1 and esiti[0][0][2] == 2
      and not avvisi, (len(b.partiti), b.passata, esiti, avvisi))
until(lambda: False, 4.5)
check("B2 …e non c'è una terza passata (una sola ripetizione)", b.passata == 2 and len(esiti) == 1, (b.passata, esiti))
ok = b.avvia(lambda p, k, l: 2 if ((p == 1 and k == 4) or (p == 2 and k == 9)) else None)
check("B3 righe diverse nelle due passate: collegamento non affidabile, il lavoro NON parte, avviso che consiglia il cavo",
      ok and not b.partiti and b.passata == 2 and not esiti and len(avvisi) == 1 and "due volte" in avvisi[0]
      and "non è stato avviato" in avvisi[0], (len(b.partiti), b.passata, esiti, avvisi))
until(lambda: False, 4.5)
check("B4 …e nessuna terza passata", b.passata == 2 and not b.partiti, b.passata)
ok = b.avvia(lambda p, k, l: 2 if ((p == 1 and k == 4) or (p == 2 and k in (4, 9))) else None)
check("B5 seconda passata con la stessa riga più un'altra: errore vero (finestra degli errori), niente parte",
      ok and not b.partiti and len(esiti) == 1 and len(esiti[0]) == 2 and not avvisi, (esiti, avvisi))
ok = b.avvia(lambda p, k, l: (2 if p == 1 else 1) if k == 6 else None)
check("B6 stessa riga ma codice diverso (2 poi 1): non è «la stessa», quindi collegamento non affidabile, niente parte",
      ok and not b.partiti and len(avvisi) == 1 and not esiti, (esiti, avvisi))
ok = b.avvia(lambda p, k, l: 2 if ((p == 1 and k == 4) or (p == 2 and k == 9)) else None, parti=False)
check("B7 sola «Verifica», righe diverse: avviso del collegamento, niente parte", ok and len(avvisi) == 1
      and not b.partiti and not esiti, (esiti, avvisi))

# ================================================================== C. cavo
b.rete(False)
ok = b.avvia(una_volta(6))
check("C1 cavo, error:2 su una riga: nessuna ripetizione, finestra degli errori come sempre, niente parte",
      ok and b.passata == 1 and len(esiti) == 1 and len(esiti[0]) == 1 and not b.partiti and not avvisi
      and w.ctl.net_lines == grbl.NET_LINES, (b.passata, esiti, w.ctl.net_lines))
until(lambda: False, 4.5)
check("C2 …nemmeno dopo qualche secondo", b.passata == 1 and not b.partiti, b.passata)
ok = b.avvia(None, completa=True)
attese = ["$C"] + grbl._clean_lines(w._check_lines) + ["$C"]  # senza commenti e righe vuote, come le manda il programma
check("C3 cavo, nessun errore: alla scheda arrivano «$C», le righe del lavoro e «$C», una passata sola; il lavoro parte",
      ok and len(b.partiti) == 1 and b.passata == 1 and [r for _p, r in b.righe] == attese,
      (b.passata, len(b.righe), len(attese)))
b.rete()
ok = b.avvia(None, completa=True)
check("C4 rete, nessun errore: una passata sola, le stesse righe, 4 righe per volta come prima",
      ok and len(b.partiti) == 1 and b.passata == 1 and [r for _p, r in b.righe] == attese
      and w.ctl.net_lines == grbl.NET_LINES, (b.passata, w.ctl.net_lines))

# ================================================================== D. altri codici in rete
ok = b.avvia(una_volta(6, 20))
check("D1 rete, error:20 (comando non supportato): non è una riga rovinata, nessuna ripetizione",
      ok and b.passata == 1 and len(esiti) == 1 and not b.partiti and w.ctl.net_lines == grbl.NET_LINES,
      (b.passata, esiti))
ok = b.avvia(lambda p, k, l: {4: 2, 8: 33}.get(k) if p == 1 else None)
check("D2 rete, error:2 insieme a un altro errore: nessuna ripetizione (non sono tutti «da riga rovinata»)",
      ok and b.passata == 1 and len(esiti) == 1 and len(esiti[0]) == 2 and not b.partiti, (b.passata, esiti))

# ================================================================== G. insieme ad altro
w.ctl.sim.g55_stalls = True
ok = b.avvia(None, attesa=60.0)
w.ctl.sim.g55_stalls = False
check("G1 rete, la scheda rifiuta G55 e poi tace: vale la regola di G55 (lavoro rifatto senza G55 e avviato), come prima",
      ok and len(b.partiti) == 1 and "G55" not in b.partiti[0] and w.profile.no_g55 is True and not avvisi,
      (len(b.partiti), w.profile.no_g55, esiti, avvisi))
fermo(w)
# Stop a metà della seconda passata
b.azzera()
b.al_passo = None
visto = []
b.regola = una_volta(6)
job = w.build_job()
w._start_ctx = (w.editor.doc.plate.uid, tuple(s.id for s in w.editor.selection))
w._pending_start = job
w._pending_plate = w.editor.doc.plate.uid
w._check_lines = list(job.lines)
w._net_recheck = None
arrivata, via = threading.Event(), threading.Event()


def a_meta(passata, k):  # la scheda finta si ferma alla terza riga della seconda passata, finché la prova non agisce
    if passata == 2 and k == 3 and not arrivata.is_set():
        arrivata.set()
        via.wait(8)


b.al_passo = a_meta
w.laser.start_progress("check")
w.ctl.check_job(job.lines)
until(arrivata.is_set, 40)
n_stop = len(b.righe)
w.ctl.stop_job()
via.set()
until(lambda: not w.ctl.checking, 10)
until(lambda: False, 2.5)
b.al_passo = None
b.regola = None
check("G2 Stop a metà della seconda passata: verifica interrotta, niente parte, nessuna finestra",
      arrivata.is_set() and b.passata == 2 and not b.partiti and not esiti and not avvisi and w._net_recheck is None
      and "interrotta" in b.messaggio().lower() and len([r for p, r in b.righe if p == 2]) < N_RIGHE - 4,
      (b.passata, len(b.partiti), esiti, avvisi, b.messaggio()[-200:], len(b.righe)))
fermo(w)
ok = b.avvia(una_volta(6))
check("G3 …e la verifica dopo riparte da capo (prima passata, poi seconda, poi il lavoro)",
      ok and len(b.partiti) == 1 and b.passata == 2, (len(b.partiti), b.passata))
# «ok» perso in rete
w.ctl.sim.drop_check_after = 6
ok = b.avvia(None, attesa=40.0)
w.ctl.sim.drop_check_after = None
check("G4 rete, risposte perse a metà verifica: nessuna ripetizione, errore come prima, niente parte",
      ok and b.passata == 1 and not b.partiti and len(esiti) == 1 and any(e[2] == "NO_RISPOSTA" for e in esiti[0]),
      (b.passata, esiti))
until(lambda: not w.ctl.sim.check_mode and w.ctl.last_status.get("state") == "Idle" and not w.ctl.stale_check_exit, 15)
# il «$C» stesso arriva rovinato
ok = b.avvia(lambda p, k, l: 2 if (p == 1 and k == 0) else None)
check("G5 rete, «$C» arrivato rovinato: nessuna riga mandata, nessuna ripetizione, niente parte",
      ok and not b.partiti and len(esiti) == 1 and esiti[0][0][2] == "NON_PRONTA" and len(b.righe) == 1,
      (esiti, b.righe[:3]))
# piano o selezione cambiati fra le due passate
b.azzera()
b.regola = una_volta(6)
job = w.build_job()
w._start_ctx = (w.editor.doc.plate.uid, tuple(s.id for s in w.editor.selection))
w._pending_start = job
w._pending_plate = w.editor.doc.plate.uid
w._check_lines = list(job.lines)
w._net_recheck = None
w.laser.start_progress("check")
w.ctl.check_job(job.lines)
until(lambda: w._net_recheck is not None, 20)
w.editor.select_all()  # la selezione non è più quella confermata
until(lambda: False, 5.0)
b.regola = None
check("G6 selezione cambiata fra le due passate: la seconda non parte da sola e niente viene avviato",
      b.passata == 1 and not b.partiti and w._net_recheck is None and "riavviato" in b.messaggio(),
      (b.passata, len(b.partiti), b.messaggio()))
w.editor.clear_selection()
# Disconnetti a metà della seconda passata
b.azzera()
b.regola = una_volta(6)
job = w.build_job()
w._start_ctx = (w.editor.doc.plate.uid, tuple(s.id for s in w.editor.selection))
w._pending_start = job
w._pending_plate = w.editor.doc.plate.uid
w._check_lines = list(job.lines)
w._net_recheck = None
arrivata, via = threading.Event(), threading.Event()
b.al_passo = a_meta
w.laser.start_progress("check")
w.ctl.check_job(job.lines)
until(arrivata.is_set, 40)
w.ctl.port = SIM_PORT
w.ctl.disconnect_port()
via.set()
until(lambda: False, 2.5)
b.al_passo = None
check("G7 Disconnetti a metà della seconda passata: niente parte, nessun errore del programma",
      arrivata.is_set() and not b.partiti and not w.ctl.connected and w._net_recheck is None, (len(b.partiti), w.ctl.connected))
b.regola = None
b.chiudi()

# ================================================================== H. una riga per volta fino alla disconnessione
b = Banco()
w = b.w
b.rete()
ok = b.avvia(una_volta(6))
check("H1 dopo la seconda passata e l'uscita dalla modalità di prova (reset morbido) si resta a una riga per volta",
      ok and w.ctl.net_lines == 1 and w.ctl.window()[1] == 1, (w.ctl.net_lines, w.ctl.window()))
w.ctl.port = SIM_PORT
w.ctl.disconnect_port()
until(lambda: not w.ctl.connected, 5)
w.ctl.connect_port(SIM_PORT)
w.ctl.sim.speedup = 50
until(lambda: w.ctl.board_settings and w.ctl.last_status.get("state") == "Idle")
check("H2 a una nuova connessione si riparte da 4 righe", w.ctl.net_lines == grbl.NET_LINES and w.ctl.garbled_lines == 0,
      (w.ctl.net_lines, w.ctl.garbled_lines))
b.chiudi()


class _Porta:
    is_open = True
    in_waiting = 0

    def write(self, d):
        pass


def ctl_finto(porta, fidato=False, prudente=True, righe=None):
    c = GrblController()
    c.port = porta
    c.trusted_buffer = fidato
    c.net_prudent = prudente
    if righe is not None:
        c.net_lines = righe
    return c


c1 = ctl_finto(RETE)
c2 = ctl_finto(RETE, fidato=True)
c3 = ctl_finto(RETE, fidato=True, righe=1)
c4 = ctl_finto(RETE, prudente=False, righe=1)
c5 = ctl_finto("COM3", righe=1)
check("H3 finestra di invio: rete prudente 4 righe; scheda con il buffer provato tutto il buffer, ma una riga per volta "
      "dopo una riga rovinata; prudenza spenta dall'utente e cavo: come prima",
      c1.window()[1] == grbl.NET_LINES and c2.window()[1] is None and c3.window()[1] == 1 and c4.window()[1] is None
      and c5.window()[1] is None, (c1.window(), c2.window(), c3.window(), c4.window(), c5.window()))

# ================================================================== R. registro
b = Banco()
w = b.w
b.rete()
ok = b.avvia(una_volta(6))
riga6 = grbl._clean_lines(w._check_lines)[5]
until(lambda: any("seconda passata pulita" in n for n in b.note), 3)
check("R1 la riga rifiutata va nel registro con numero, codice e testo; poi la decisione e l'esito",
      any("verifica: riga" in n and "error:2" in n and riga6[:20] in n for n in b.note)
      and any("la rifaccio una riga per volta" in n for n in b.note)
      and any("seconda passata pulita" in n for n in b.note), [n[-60:] for n in b.note])
ok = b.avvia(lambda p, k, l: 20 if k >= 1 else None)
n_note = sum(1 for n in b.note if n.startswith("verifica: riga"))
check(f"R2 tante righe rifiutate: nel registro al più {grbl.CHECK_NOTES} righe e poi il conto",
      0 < n_note <= grbl.CHECK_NOTES and any("verifica finita:" in n for n in b.note), (n_note, b.note[-1:]))
ok = b.avvia(lambda p, k, l: 2 if ((p == 1 and k == 4) or (p == 2 and k == 9)) else None)
check("R3 collegamento non affidabile: scritto nel registro", any("non affidabile" in n for n in b.note), b.note[-3:])

# ================================================================== X. guasti messi apposta
MW = main_window.MainWindow
vero = MW._net_check_again
MW._net_check_again = lambda self, errors, job: False  # come la 0.23.16: nessuna seconda passata
ok = b.avvia(una_volta(6))
MW._net_check_again = vero
check("X1 guasto (com'era la 0.23.16): una riga rovinata e la verifica dà 1 errore, il lavoro non parte → A1 se ne accorge",
      not b.partiti and len(esiti) == 1 and len(esiti[0]) == 1 and b.passata == 1, (len(b.partiti), esiti, b.passata))
vero_k = MW.__dict__["_check_key"]
MW._check_key = staticmethod(lambda errors: {("x", str(id(errors)), 0)})  # guasto: «stessa riga» non riconosciuta
ok = b.avvia(sempre(6))
MW._check_key = vero_k
check("X2 guasto: errore vero scambiato per collegamento disturbato → B1 se ne accorge (avviso al posto degli errori)",
      len(avvisi) == 1 and not esiti, (esiti, avvisi))
vero_done = MW._check_done


def done_guasto(self, errors):  # guasto: errori della seconda passata ignorati, il lavoro parte lo stesso
    if getattr(self, "_net_recheck", None) is not None and self._net_recheck.get("sent"):
        errors = []
    return vero_done(self, errors)


w.ctl.check_finished.disconnect(w._check_done)
MW._check_done = done_guasto
w.ctl.check_finished.connect(w._check_done)
ok = b.avvia(sempre(6))
w.ctl.check_finished.disconnect(w._check_done)
MW._check_done = vero_done
w.ctl.check_finished.connect(w._check_done)
check("X3 guasto: seconda passata contata buona senza esserlo, il lavoro parte → B1 se ne accorge",
      len(b.partiti) == 1, (len(b.partiti), esiti))
vero_end = GrblController._end_check


def end_guasto(self, result):  # guasto: all'uscita dalla verifica si torna a 4 righe
    self.net_lines = grbl.NET_LINES
    return vero_end(self, result)


GrblController._end_check = end_guasto
ok = b.avvia(una_volta(6))
GrblController._end_check = vero_end
check("X4 guasto: net_lines rimesso a 4 all'uscita dalla verifica → A2/A4/H1 se ne accorgono",
      w.ctl.net_lines != 1 or b.in_viaggio.get(2, 0) > 1, (w.ctl.net_lines, b.in_viaggio))


def again_senza_guardia(self, errors, job):  # guasto: la ripetizione non si ferma alla prima
    self._net_recheck = None
    return vero(self, errors, job)


MW._net_check_again = again_senza_guardia


def done_ciclo(self, errors):
    self._net_recheck = None
    return vero_done(self, errors)


w.ctl.check_finished.disconnect(w._check_done)
MW._check_done = done_ciclo
w.ctl.check_finished.connect(w._check_done)
b.avvia(sempre(6), pronto=lambda: b.passata >= 3, attesa=25.0)
passate = b.passata
w.ctl.check_finished.disconnect(w._check_done)
MW._check_done = vero_done
w.ctl.check_finished.connect(w._check_done)
MW._net_check_again = vero
until(lambda: False, 3.0)
fermo(w)
check("X5 guasto: ripetizione senza limite → B2 se ne accorge (terza passata)", passate >= 3, passate)
fermo(w)
vera_rete = netport.is_net
netport.is_net = lambda port: True  # guasto: la strada nuova anche sul cavo
b.rete(False)
ok = b.avvia(una_volta(6))
netport.is_net = vera_rete
check("X6 guasto: ripetizione anche sul cavo → C1 se ne accorge", b.passata == 2, b.passata)
b.rete()
era = grbl.CHECK_NOTES
grbl.CHECK_NOTES = 0  # guasto: niente righe rifiutate nel registro
ok = b.avvia(una_volta(6))
grbl.CHECK_NOTES = era
check("X7 guasto: righe rifiutate non scritte nel registro → R1 se ne accorge",
      not any(n.startswith("verifica: riga") for n in b.note), b.note[:2])
ok = b.avvia(una_volta(6))
check("X8 tolti i guasti, tutto torna a posto (seconda passata, lavoro avviato, una riga per volta)",
      ok and len(b.partiti) == 1 and b.passata == 2 and w.ctl.net_lines == 1 and not esiti and not avvisi,
      (len(b.partiti), b.passata, esiti, avvisi))
import re as _re  # noqa: E402

with open(os.path.join(ROOT, "freelasercut", "ui", "main_window.py"), encoding="utf-8") as fh:
    src = fh.read()
check("le tre strade che fanno partire una verifica ricordano le righe (per rifarla identica)",
      len(_re.findall(r"self\._check_lines = list\(job\.lines\)", src)) == 3)
b.chiudi()

ok = sum(results)
print(f"\n{ok}/{len(results)} superati [{UI}]")
from _uscita import esci  # noqa: E402

esci(0 if ok == len(results) else 1)
