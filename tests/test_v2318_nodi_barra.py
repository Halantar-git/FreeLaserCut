# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18: barretta dei comandi dei nodi (richiesta di Ale, 16/12/2026).

Passando con il mouse sul pulsante «Modifica nodi» compare una barretta con tutti i comandi dei nodi; la puntina la
tiene aperta mentre lo strumento Nodi è attivo. Comandi nuovi: «Togli le maniglie», «Maniglie simmetriche», «Rendi
curvo il tratto», «Seleziona tutti i nodi». Dalla barretta i comandi dei tratti valgono per ogni tratto con tutti e due
i nodi selezionati.

Il dato: nodi (x, y in mm sul piano) con due maniglie facoltative (punti in mm) e il segno «morbido». Strade che lo
cambiano: i comandi per nome (`NodeTool.run`, dalla barretta e dal tasto destro), le lettere (invariate), il mouse.
Invarianti: un comando = un solo Annulla, e l'Annulla rimette il tracciato identico; aggiungere nodi o dare le maniglie
a un tratto dritto non cambia la forma; un comando che non si può fare non lascia passi di Annulla; durante l'incisione
nel Banco il piano in lavoro non si tocca nemmeno da qui.

A. I conti sui nodi.   B. I comandi per nome nello strumento.   C. La barretta.   F. Guasti messi apposta.
Uso: python tests/test_v2318_nodi_barra.py [classica|banco]
"""
import math
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
UI = "banco" if ("banco" in sys.argv or os.environ.get("FLC_UI") == "banco") else "classica"
os.environ["FLC_UI"] = UI
for _k in ("FLC_NO_DIALOGS", "FLC_NO_FIRST_RUN", "FLC_NO_UPDATE"):
    os.environ[_k] = "1"
_T = tempfile.mkdtemp()
os.environ["APPDATA"] = _T
os.environ["XDG_CONFIG_HOME"] = _T
os.environ["FLC_SETTINGS_INI"] = os.path.join(_T, "prova.ini")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QPainterPath  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from freelasercut import i18n  # noqa: E402

i18n.set_language("it")
import json  # noqa: E402

from freelasercut.core import nodes as N  # noqa: E402
from freelasercut.core.document import PathShape, RectShape  # noqa: E402
from freelasercut.ui import help_texts, main_window as mw, nodi_barra, tools  # noqa: E402
from _uscita import esci  # noqa: E402

results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name, info if not cond else "", flush=True)


def spin(t=0.05):
    end = time.time() + t
    while time.time() < end:
        app.processEvents()
        time.sleep(0.004)


def elementi(path):
    return [(int(path.elementAt(i).type.value), round(path.elementAt(i).x, 6), round(path.elementAt(i).y, 6))
            for i in range(path.elementCount())]


def campioni(path, n=200):
    return [path.pointAtPercent(k / n) for k in range(n + 1)]


def _poli(path, n=120):
    out = []
    for sp in N.from_path(QPainterPath(path)):
        for i, j in sp.segments():
            p0, p1, p2, p3 = sp.bezier(i, j)
            curva = sp.is_curve(i, j)
            out.append([N.bez_point(p0, p1, p2, p3, k / n) if curva else N._lerp(p0, p3, k / n) for k in range(n + 1)])
    return out


def _dist_seg(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    L2 = vx * vx + vy * vy
    t = 0.0 if L2 < 1e-18 else max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / L2))
    return math.hypot(p[0] - a[0] - vx * t, p[1] - a[1] - vy * t)


def stessa_forma(p, q, tol=2e-3):
    """Stessa curva: ogni punto dell'una (conto esatto di Bézier, 120 punti per tratto) sta sull'altra entro 2 micron,
    nei due versi, e la lunghezza è la stessa. Vale anche con un numero diverso di nodi."""
    if abs(p.length() - q.length()) > 1e-3:
        return False
    A, B = _poli(p), _poli(q)
    for X, Y in ((A, B), (B, A)):
        tratti = [(pts[k], pts[k + 1]) for pts in Y for k in range(len(pts) - 1)]
        for pts in X:
            for pt in pts[::4]:
                if min(_dist_seg(pt, a, b) for a, b in tratti) > tol:
                    return False
    return True


def onda():
    """Aperto, 4 nodi: curva, curva (nodo 1 morbido con maniglie di lunghezza diversa), tratto dritto."""
    p = QPainterPath()
    p.moveTo(10, 10)
    p.cubicTo(20, 30, 40, 30, 50, 10)
    p.cubicTo(55, 0, 80, -10, 90, 10)
    p.lineTo(90, 50)
    return p


def quadro():
    p = QPainterPath()
    p.moveTo(0, 0)
    for x, y in ((40, 0), (40, 30), (0, 30)):
        p.lineTo(x, y)
    p.closeSubpath()
    return p


# ------------------------------------------------------------------ A. i conti
def a_togli_maniglie():
    sp = N.from_path(onda())[0]
    nd = sp.nodes[1]
    N.remove_handles(nd)
    if not (nd.cin is None and nd.cout is None and nd.smooth is False and nd.pt() == (50.0, 10.0)):
        return False
    again = N.from_path(N.to_path([sp]))[0]  # andata e ritorno dal tracciato: stessa forma, nodo sempre a spigolo
    n1 = again.nodes[1]
    fermo = all(h is None or math.dist(h, n1.pt()) < 1e-9 for h in (n1.cin, n1.cout))
    return fermo and not n1.smooth and elementi(N.to_path([again])) == elementi(N.to_path([sp]))


def a_simmetriche():
    sp = N.from_path(onda())[0]
    nd = sp.nodes[1]
    li, lo = math.dist(nd.cin, nd.pt()), math.dist(nd.cout, nd.pt())
    d0 = (nd.cout[0] - nd.cin[0], nd.cout[1] - nd.cin[1])
    if not (nd.smooth and abs(li - lo) > 1):
        return False  # la figura di prova deve partire da maniglie diverse
    N.set_symmetric(sp, 1)
    a, b = math.dist(nd.cin, nd.pt()), math.dist(nd.cout, nd.pt())
    cross = (nd.x - nd.cin[0]) * (nd.cout[1] - nd.y) - (nd.y - nd.cin[1]) * (nd.cout[0] - nd.x)
    stesso_verso = d0[0] * (nd.cout[0] - nd.cin[0]) + d0[1] * (nd.cout[1] - nd.cin[1]) > 0
    return (abs(a - b) < 1e-9 and abs(a - (li + lo) / 2) < 1e-9 and abs(cross) < 1e-9 and stesso_verso and nd.smooth
            and nd.pt() == (50.0, 10.0))


def a_punti_medi():
    sp = N.from_path(onda())[0]
    prima = N.to_path([sp])
    attesi = []
    for i, j in sp.segments():
        p0, p1, p2, p3 = sp.bezier(i, j)
        attesi.append(N.bez_point(p0, p1, p2, p3, 0.5) if sp.is_curve(i, j) else N._lerp(p0, p3, 0.5))
    n = N.insert_midpoints(sp, sp.segments())
    trovati = [sp.nodes[k].pt() for k in (1, 3, 5)]
    return (n == 3 and len(sp.nodes) == 7 and stessa_forma(prima, N.to_path([sp]))
            and all(math.dist(a, b) < 1e-9 for a, b in zip(attesi, trovati)))


print("A. I conti sui nodi")
check("A1 togli le maniglie: nessuna maniglia, spigolo, nodo fermo; regge l'andata e ritorno dal tracciato",
      a_togli_maniglie())
sp = N.from_path(onda())[0]
N.remove_handles(sp.nodes[0])
N.remove_handles(sp.nodes[1])
el = elementi(N.to_path([sp]))
check("A2 tolte le maniglie ai due nodi di un tratto: il tratto è una retta", el[1][0] == 1 and el[1][1:] == (50.0, 10.0), el[:3])
check("A3 maniglie simmetriche su un nodo morbido: in linea, lunghe uguali (la media di prima), stesso verso",
      a_simmetriche())
sp = N.from_path(onda())[0]
N.set_corner(sp.nodes[1])
sp.nodes[1].cout = (50, 25)  # spigolo vero: le maniglie non sono in linea
N.set_symmetric(sp, 1)
nd = sp.nodes[1]
check("A4 simmetriche su uno spigolo con maniglie: diventa morbido, lunghe uguali, in linea",
      nd.smooth and abs(math.dist(nd.cin, nd.pt()) - math.dist(nd.cout, nd.pt())) < 1e-9
      and abs((nd.x - nd.cin[0]) * (nd.cout[1] - nd.y) - (nd.y - nd.cin[1]) * (nd.cout[0] - nd.x)) < 1e-9)
sp = N.from_path(quadro())[0]
N.set_symmetric(sp, 1)
nd = sp.nodes[1]
check("A5 simmetriche su un nodo senza maniglie: le crea, lunghe uguali, nella direzione fra i due nodi vicini",
      nd.cin is not None and nd.cout is not None
      and abs(math.dist(nd.cin, nd.pt()) - math.dist(nd.cout, nd.pt())) < 1e-9
      and abs((nd.cout[0] - nd.cin[0]) * 30 - (nd.cout[1] - nd.cin[1]) * 40) < 1e-6,  # parallela a (0,0)→(40,30)
      (nd.cin, nd.cout))
sp = N.from_path(onda())[0]
N.set_symmetric(sp, 0)
N.set_symmetric(sp, 3)
check("A6 simmetriche sugli estremi di una linea aperta: nessun errore, mai una maniglia verso il vuoto",
      sp.nodes[0].cin is None and sp.nodes[3].cout is None and sp.nodes[0].pt() == (10.0, 10.0))
sp_o, sp_c = N.from_path(onda())[0], N.from_path(quadro())[0]
check("A7 tratti fra i nodi scelti: solo quelli con tutti e due i nodi; la chiusura solo nei tracciati chiusi",
      N.selected_segments(sp_o, [1, 2]) == [(1, 2)] and N.selected_segments(sp_o, [0, 2]) == []
      and N.selected_segments(sp_o, [1]) == [] and N.selected_segments(sp_o, [0, 3]) == []
      and N.selected_segments(sp_c, [0, 3]) == [(3, 0)] and N.selected_segments(sp_c, range(4)) == sp_c.segments()
      and N.selected_segments(sp_o, range(4)) == [(0, 1), (1, 2), (2, 3)])
check("A8 un nodo a metà di ogni tratto: forma identica, un nodo nuovo esattamente a metà di ognuno", a_punti_medi())
sp = N.from_path(quadro())[0]
prima = N.to_path([sp])
n = N.insert_midpoints(sp, sp.segments())
check("A9 lo stesso su un tracciato chiuso, compreso il tratto di chiusura", n == 4 and len(sp.nodes) == 8 and sp.closed
      and stessa_forma(prima, N.to_path([sp]))
      and sorted(nd.pt() for nd in sp.nodes) == sorted([(0, 0), (20, 0), (40, 0), (40, 15), (40, 30), (20, 30), (0, 30), (0, 15)]))
sp = N.from_path(onda())[0]
prima = N.to_path([sp])
N.curve_segment(sp, 2, 3)
check("A10 rendi curvo un tratto dritto: ha le maniglie e la forma non cambia", sp.is_curve(2, 3)
      and stessa_forma(prima, N.to_path([sp])))

# ------------------------------------------------------------------ B. lo strumento
print("B. I comandi per nome nello strumento Nodi")
win = mw.MainWindow()
win.resize(1280, 800)
win.show()
spin(0.3)
ed, cv = win.editor, win.canvas
messaggi = []
cv.status.connect(messaggi.append)


def fresh(*paths):
    cv.set_tool("select")
    ed.select(list(ed.doc.shapes))
    if ed.doc.shapes:
        ed.delete()
    shapes = [p if not isinstance(p, QPainterPath) else PathShape(p, layer=1) for p in paths]
    ed.add(shapes, "prova")
    ed.select(shapes)
    cv.set_tool("nodes")
    spin(0.05)
    messaggi.clear()
    return cv.tool


def nodi(nt, k=0, si=0):
    return nt.items[k].subs[si].nodes


def passi():
    return len(ed.undo_stack)


def b_un_annulla(cmd, sel):
    """Il comando fa un passo solo di Annulla e l'Annulla rimette il tracciato identico."""
    nt = fresh(onda())
    prima = elementi(nt.items[0].shape.path())
    u = passi()
    nt.sel = list(sel)
    nt.run(cmd)
    cambiato = elementi(ed.doc.shapes[0].path()) != prima
    uno = passi() == u + 1
    ed.undo()
    spin(0.03)
    return cambiato and uno and len(ed.doc.shapes) == 1 and elementi(ed.doc.shapes[0].path()) == prima


for cmd, sel in (("nohandles", [(0, 0, 1)]), ("symmetric", [(0, 0, 1)]), ("corner", [(0, 0, 1)]), ("delete", [(0, 0, 1)]),
                 ("straight", [(0, 0, 0), (0, 0, 1)]), ("curve", [(0, 0, 2), (0, 0, 3)]), ("mid", [(0, 0, 2), (0, 0, 3)]),
                 ("cut_seg", [(0, 0, 0), (0, 0, 1)]), ("break", [(0, 0, 1)])):
    if cmd == "corner":  # «angolo» su un nodo morbido non cambia il tracciato: cambia come si muovono le maniglie
        nt = fresh(onda())
        prima = elementi(nt.items[0].shape.path())
        u = passi()
        nt.sel = list(sel)
        nt.run(cmd)
        nd = nodi(nt)[1]
        check("B1 «corner» su un nodo morbido: resta ad angolo, il tracciato è identico, nessun passo di Annulla a vuoto",
              nd.smooth is False and elementi(ed.doc.shapes[0].path()) == prima and passi() == u)
        cin = nd.cin
        nt._ensure_path([0])
        N.move_handle(nd, "out", 70.0, 30.0)
        nt._push([0])
        nt._finish()
        nd = nodi(nt)[1]
        check("B1b poi la maniglia d'uscita si sposta da sola (quella d'entrata resta ferma): lo spigolo è nel disegno",
              math.dist(nd.cin, cin) < 1e-9 and math.dist(nd.cout, (70.0, 30.0)) < 1e-9 and nd.smooth is False
              and elementi(ed.doc.shapes[0].path()) != prima)
        cv.set_tool("select")
        cv.set_tool("nodes")
        spin(0.03)
        check("B1c e resta ad angolo anche rientrando nello strumento", nodi(cv.tool)[1].smooth is False)
        continue
    check(f"B1 «{cmd}»: cambia il tracciato, un solo Annulla, l'Annulla lo rimette identico", b_un_annulla(cmd, sel))

nt = fresh(onda())
nt.sel = [(0, 0, 1)]
nt.run("nohandles")
nd = nodi(nt)[1]
check("B2 togli le maniglie dal comando: il nodo resta dov'è e non ha più maniglie che sporgono",
      nd.pt() == (50.0, 10.0) and all(h is None or math.dist(h, nd.pt()) < 1e-9 for h in (nd.cin, nd.cout)) and not nd.smooth)
nt.sel = [(0, 0, 1)]
h = nt._hit(cv.bed_to_view_tf().map(QPointF(50, 10)), cv.bed_to_view_tf())
check("B3 dopo, un clic sul nodo prende il nodo (non una maniglia nascosta sotto)", h is not None and h[0] == "node", h)

nt = fresh(onda())
nt.sel = [(0, 0, 0), (0, 0, 1), (0, 0, 3)]
nt.run("straight")
sp = nt.items[0].subs[0]
check("B4 raddrizza con tre nodi scelti: solo il tratto fra i due vicini (0-1); il tratto 1-2 resta curvo",
      not sp.is_curve(0, 1) and sp.is_curve(1, 2))
nt = fresh(onda(), quadro())
nt.select_all_nodes()
n_prima = sum(len(s.nodes) for it in nt.items for s in it.subs)
forme = [QPainterPath(it.shape.path()) for it in nt.items]
u = passi()
nt.run("mid")
n_dopo = sum(len(s.nodes) for it in nt.items for s in it.subs)
check("B5 tutti i nodi scelti su due forme + «nodo a metà»: un nodo per tratto (3 + 4), forme identiche, un Annulla",
      n_dopo == n_prima + 7 and passi() == u + 1
      and all(stessa_forma(f, it.shape.path()) for f, it in zip(forme, nt.items)), (n_prima, n_dopo))
nt = fresh(quadro())
nt.sel = [(0, 0, 3), (0, 0, 0)]
nt.run("cut_seg")
sp = nt.items[0].subs[0]
check("B6 togli il tratto di chiusura fra i due nodi scelti: il tracciato si apre lì, 4 nodi, 3 tratti",
      not sp.closed and len(sp.nodes) == 4 and len(sp.segments()) == 3 and len(ed.doc.shapes) == 1)
nt = fresh(onda())
nt.sel = [(0, 0, 1), (0, 0, 2)]
nt.run("cut_seg")
check("B7 togli un tratto in mezzo a una linea aperta: restano due linee separate", len(ed.doc.shapes) == 2)

for cmd, sel, testo in (("delete", [], "Seleziona uno o più nodi"), ("nohandles", [], "Seleziona uno o più nodi"),
                        ("break", [(0, 0, 1), (0, 0, 2)], "Seleziona un nodo solo"),
                        ("fillet", [(0, 0, 1), (0, 0, 2)], "Seleziona un nodo solo"),
                        ("straight", [(0, 0, 1)], "Seleziona i due nodi alle estremità"),
                        ("mid", [(0, 0, 0), (0, 0, 2)], "Seleziona i due nodi alle estremità"),
                        ("cut_seg", [(0, 0, 0), (0, 0, 1), (0, 0, 2)], "un tratto solo"),
                        ("join", [(0, 0, 1)], "seleziona due estremi")):
    nt = fresh(onda())
    prima = elementi(nt.items[0].shape.path())
    u = passi()
    nt.sel = list(sel)
    ok = nt.run(cmd)
    check(f"B8 «{cmd}» senza la selezione giusta: lo dice, non tocca il disegno, nessun passo di Annulla",
          ok is True and passi() == u and elementi(ed.doc.shapes[0].path()) == prima
          and any(testo in m for m in messaggi), messaggi)
check("B9 un comando che non esiste: False, niente di fatto", fresh(onda()).run("pippo") is False)

a, b = QPainterPath(), QPainterPath()
a.moveTo(10, 10)
a.lineTo(40, 10)
b.moveTo(60, 10)
b.lineTo(90, 10)
nt = fresh(a, b)
nt.sel = [(0, 0, 1), (1, 0, 0)]
u = passi()
nt.run("connect")
check("B10 «collega» per nome: le due linee diventano una, estremi fermi, un Annulla", len(ed.doc.shapes) == 1
      and passi() == u + 1 and abs(ed.doc.shapes[0].path().length() - 80) < 1e-6)
nt = fresh(a, b)
nt.sel = [(0, 0, 1), (1, 0, 0)]
nt.run("join")
check("B11 «unisci» per nome: fuse in un punto a metà strada (x = 50)", len(ed.doc.shapes) == 1
      and any(abs(nd.x - 50) < 1e-6 for nd in nodi(cv.tool)))

r = RectShape(40, 30, 0.0, layer=1)
nt = fresh(r)
u = passi()
nt.sel = [(0, 0, 0)]
nt.run("symmetric")
check("B12 su un rettangolo (non ancora tracciato): diventa tracciato e il comando vale, un solo Annulla",
      isinstance(ed.doc.shapes[0], PathShape) and passi() == u + 1 and nodi(cv.tool)[0].cin is not None)
ed.undo()
spin(0.03)
check("B13 l'Annulla rimette il rettangolo", isinstance(ed.doc.shapes[0], RectShape))

# tasto destro: il comando vale per il nodo o il tratto del clic, non per la selezione di prima
nt = fresh(onda())
tf = cv.bed_to_view_tf()
nt.sel = [(0, 0, 2)]
on_node, on_seg = nt.context_target(tf.map(QPointF(50, 10)))
keys = win.context_menu_keys(tf.map(QPointF(50, 10)))
check("B14 tasto destro su un nodo: nel menu ci sono «Maniglie simmetriche» e «Togli le maniglie»",
      on_node and "node_symmetric" in keys and "node_nohandles" in keys and "node_curve" not in keys, keys)
nt.context_target(tf.map(QPointF(50, 10)))
win.acts["node_nohandles"].trigger()
spin(0.03)
nd1, nd2 = nodi(cv.tool)[1], nodi(cv.tool)[2]
check("B15 «Togli le maniglie» dal tasto destro: vale per il nodo del clic (1), non per quello scelto prima (2)",
      all(h is None or math.dist(h, nd1.pt()) < 1e-9 for h in (nd1.cin, nd1.cout)) and nd2.cin is not None
      and math.dist(nd2.cin, nd2.pt()) > 1)
nt = fresh(onda())
nt.sel = [(0, 0, 0), (0, 0, 1)]
keys = win.context_menu_keys(tf.map(QPointF(90, 30)))
check("B16 tasto destro su un tratto: nel menu c'è «Rendi curvo il tratto»", "node_curve" in keys
      and "node_nohandles" not in keys, keys)
nt.context_target(tf.map(QPointF(90, 30)))
win.acts["node_curve"].trigger()
spin(0.03)
sp = cv.tool.items[0].subs[0]
check("B17 «Rendi curvo» dal tasto destro: vale per il tratto del clic (2-3)", sp.is_curve(2, 3))
cv.set_tool("select")
check("B18 fuori dallo strumento Nodi i comandi nuovi non fanno niente e lo dicono", win._node_run("nohandles") is False)

# le lettere di prima funzionano come prima dopo aver usato i comandi per nome
nt = fresh(onda())
nt.sel = [(0, 0, 1)]
nt.run("symmetric")
nt.sel = [(0, 0, 1)]
QTest.keyClick(cv.viewport(), Qt.Key_C)
spin(0.03)
check("B19 la lettera C dopo un comando per nome: il nodo scelto torna ad angolo", nodi(cv.tool)[1].smooth is False)
nt.sel = [(0, 0, 1)]
QTest.keyClick(cv.viewport(), Qt.Key_D)
spin(0.03)
check("B20 la lettera D: elimina il nodo scelto", len(nodi(cv.tool)) == 3)

# ------------------------------------------------------------------ C. la barretta
print("C. La barretta")
bar = win.node_bar if UI == "classica" else win.banco.node_bar
altra = win.banco.node_bar if (UI == "classica" and win.banco is not None) else (win.node_bar if UI == "banco" else None)
nomi = [c for _t, items in nodi_barra.commands() for c, _x, _k in items]
check("C1 la barretta ha tutti e soli i comandi dello strumento, una volta sola",
      sorted(nomi) == sorted(tools.NodeTool.ALL_CMDS) and len(set(nomi)) == len(nomi), nomi)
check("C2 all'avvio è nascosta e il pulsante Nodi si vede", not bar.isVisible() and bar.button.isVisible())


def entra(w):
    QApplication.sendEvent(w, QEvent(QEvent.Enter))


def esce(w):
    QApplication.sendEvent(w, QEvent(QEvent.Leave))


nt = fresh(onda())
entra(bar.button)
spin(0.08)
check("C3 passando di corsa sul pulsante non compare subito", not bar.isVisible())
spin(nodi_barra.SHOW_MS / 1000 + 0.15)
check("C4 restando sul pulsante compare", bar.isVisible())
g, w = bar.geometry(), win.rect()
check("C5 sta tutta dentro la finestra e non copre il pulsante", w.contains(g)
      and not g.intersects(bar.button.geometry().translated(bar.button.mapTo(win, bar.button.rect().topLeft())
                                                           - bar.button.geometry().topLeft())), g)
esce(bar.button)
entra(bar)
spin(nodi_barra.HIDE_MS / 1000 + 0.2)
check("C6 passando dal pulsante alla barretta resta aperta", bar.isVisible())
esce(bar)
spin(nodi_barra.HIDE_MS / 1000 + 0.2)
check("C7 uscendo si chiude", not bar.isVisible())

bar.open()
st = nt.panel_state()
check("C8 niente scelto: grigi i comandi dei nodi e dei tratti, attivo «Seleziona tutti i nodi», e dicono cosa fare",
      not any(bar.buttons[c].isEnabled() for c in nomi if c != "select_all") and bar.buttons["select_all"].isEnabled()
      and all(bar.buttons[c].toolTip() for c in nomi if c != "select_all") and not st["delete"][0])
nt.sel = [(0, 0, 1)]
bar.refresh()
check("C9 un nodo scelto: attivi i comandi del nodo, grigi quelli dei tratti e dei due estremi",
      all(bar.buttons[c].isEnabled() for c in tools.NodeTool.NODE_CMDS)
      and not any(bar.buttons[c].isEnabled() for c in tools.NodeTool.SEG_CMDS + ("join", "connect")))
nt.sel = [(0, 0, 1), (0, 0, 2)]
bar.refresh()
check("C10 due nodi vicini: attivi i comandi dei tratti; grigi «spezza» e «raccorda» (un nodo solo) e «unisci»",
      all(bar.buttons[c].isEnabled() for c in tools.NodeTool.SEG_CMDS)
      and not bar.buttons["break"].isEnabled() and not bar.buttons["fillet"].isEnabled()
      and not bar.buttons["join"].isEnabled() and bar.buttons["delete"].isEnabled())
nt.sel = [(0, 0, 0), (0, 0, 3)]
bar.refresh()
check("C11 i due estremi di una linea aperta: attivi «unisci» e «collega», grigi i comandi dei tratti",
      bar.buttons["join"].isEnabled() and bar.buttons["connect"].isEnabled() and not bar.buttons["straight"].isEnabled())
nt.sel = [(0, 0, 0), (0, 0, 1), (0, 0, 2)]
bar.refresh()
check("C12 tre nodi di fila: «togli il tratto» è grigio (i tratti sono due) e lo dice",
      not bar.buttons["cut_seg"].isEnabled() and "un tratto solo" in bar.buttons["cut_seg"].toolTip()
      and bar.buttons["straight"].isEnabled())

nt.sel = [(0, 0, 1)]
bar.refresh()
cv.viewport().setFocus()
u = passi()
QTest.mouseClick(bar.buttons["nohandles"], Qt.LeftButton)
spin(0.05)
nd = nodi(cv.tool)[1]
check("C13 un clic vero sul pulsante «Togli le maniglie»: fatto, un Annulla", passi() == u + 1
      and all(h is None or math.dist(h, nd.pt()) < 1e-9 for h in (nd.cin, nd.cout)))
check("C14 dopo il clic le lettere vanno ancora al disegno (il pulsante non si prende la tastiera)",
      not bar.buttons["nohandles"].hasFocus() and bar.buttons["nohandles"].focusPolicy() != Qt.StrongFocus
      and bar.buttons["nohandles"].focusPolicy() != Qt.ClickFocus)
check("C15 la riga in fondo dice quanti nodi sono scelti", "1" in bar.hint.text(), bar.hint.text())

# puntina
bar.close_bar()
check("C16 la puntina parte spenta", not bar.pinned() and not nodi_barra.pin_saved())
bar.open()
bar.pin.setChecked(True)
esce(bar)
spin(nodi_barra.HIDE_MS / 1000 + 0.2)
check("C17 con la puntina resta aperta anche uscendo, e la scelta è salvata", bar.isVisible() and nodi_barra.pin_saved())
cv.set_tool("select")
spin(0.05)
check("C18 cambiando strumento si chiude", not bar.isVisible())
cv.set_tool("nodes")
spin(0.05)
check("C19 tornando allo strumento Nodi si riapre da sola", bar.isVisible())
if altra is not None:
    check("C20 la barretta dell'altra interfaccia (pulsante non in vista) non si apre", not altra.isVisible())
bar.pin.setChecked(False)
esce(bar)
spin(nodi_barra.HIDE_MS / 1000 + 0.2)
check("C21 tolta la puntina si richiude uscendo, e la scelta è salvata", not bar.isVisible() and not nodi_barra.pin_saved())

# dallo strumento Selezione
fresh(onda())
cv.set_tool("select")
spin(0.03)
bar.open()
check("C22 con lo strumento Selezione: attivo solo «Seleziona tutti i nodi»",
      [c for c in nomi if bar.buttons[c].isEnabled()] == ["select_all"])
u = passi()
check("C23 un comando grigio chiamato lo stesso non tocca il disegno", bar.do("delete") is not None and passi() == u
      and len(ed.doc.shapes) == 1)
cv.set_tool("select")
bar.do("select_all")
spin(0.05)
check("C24 «Seleziona tutti i nodi» attiva lo strumento Nodi con tutti i nodi scelti", cv.tool.name == "nodes"
      and len(cv.tool.sel) == 4)
bar.close_bar()

# a metà di un trascinamento la barretta non ricarica i nodi
nt = fresh(onda())
nt.sel = [(0, 0, 1)]
oggetti = list(nt.items)
nt.drag = ("node", 0, 0, 1)
nt._txn = True
vero_stale = nt._stale
nt._stale = lambda: True
nt.panel_state()
check("C25 durante un trascinamento lo stato si legge senza ricaricare i nodi", nt.items == oggetti
      and all(a is b for a, b in zip(nt.items, oggetti)))
nt._stale = vero_stale
nt.drag = None
nt._txn = False


# Banco: durante l'incisione il piano in lavoro non si tocca
def c_blocco():
    nt = fresh(onda())
    nt.sel = [(0, 0, 1)]
    prima = elementi(nt.items[0].shape.path())
    u = passi()
    win.banco.locked = lambda: True  # solo su questo oggetto: il resto del Banco resta quello vero
    try:
        bar.open()
        grigi = not any(b.isEnabled() for b in bar.buttons.values())
        dice = "incisione" in bar.buttons["delete"].toolTip()
        fatto = bar.do("delete")
        QTest.mouseClick(bar.buttons["nohandles"], Qt.LeftButton)
        spin(0.03)
    finally:
        del win.banco.locked
        bar.close_bar()
    return grigi and dice and fatto is False and passi() == u and elementi(ed.doc.shapes[0].path()) == prima


if UI == "banco":
    check("C26 piano in lavoro durante l'incisione (Banco): tutto grigio, lo dice, nessun comando passa", c_blocco())
    check("C26b finita l'incisione i comandi tornano", not bar.locked())
else:
    check("C26 nella Classica il blocco del Banco non c'è: la barretta non si spegne da sola", not bar.locked())

# testi: aiuto e traduzioni
for k in ("node_symmetric", "node_nohandles", "node_curve"):
    check(f"C27 «{k}»: c'è il comando e la sua scheda d'aiuto", k in win.acts and k in help_texts.HELP
          and len(help_texts.HELP[k][1]) > 40)
frasi = [t for t, _i in nodi_barra.commands() if t] + [x for _t, items in nodi_barra.commands() for _c, x, _k in items]
frasi += ["Comandi dei nodi", "Tieni aperta questa barretta mentre usi lo strumento Nodi",
          "Seleziona i nodi sul disegno, poi scegli il comando", "Nodi selezionati: {0}", "Nodi aggiunti: {0}",
          "Durante l'incisione il piano in lavoro non si modifica", "Seleziona un nodo solo",
          "Seleziona i due nodi alle estremità del tratto", "Seleziona i due nodi di un tratto solo",
          "Seleziona due estremi di linee aperte", "Seleziona prima le forme da modificare",
          "Seleziona uno o più nodi (clic, Ctrl+clic o rettangolo)"]
for lang in [l for l in i18n.LANGUAGES if l != "it"]:  # anche le lingue aggiunte dopo (polacco)
    d = json.load(open(os.path.join(ROOT, "freelasercut", "locale", lang + ".json"), encoding="utf-8"))
    manca = [f for f in frasi if not d.get(f)]
    segn = [f for f in frasi if "{0}" in f and "{0}" not in d.get(f, "")]
    check(f"C28 {lang}: tutte le frasi della barretta tradotte, segnaposto conservati", not manca and not segn, manca + segn)
check("C29 l'icona della puntina c'è ed è un disegno nostro",
      "fringuello79" in open(os.path.join(ROOT, "freelasercut", "assets", "icons", "pin.svg"), encoding="utf-8").read())

# ------------------------------------------------------------------ F. guasti messi apposta
print("F. Guasti messi apposta: la prova se ne deve accorgere")


def con_guasto(modulo, nome, finto, prova):
    vero = getattr(modulo, nome)
    setattr(modulo, nome, finto)
    try:
        try:
            return prova()
        except Exception:
            return False
    finally:
        setattr(modulo, nome, vero)


def _rh_guasto(nd):
    nd.cin = None  # dimentica la maniglia d'uscita


def _sym_guasto(sp, ni):
    N.set_smooth(sp, ni)  # in linea, ma le lunghezze restano diverse


def _mid_guasto(sp, segs):
    n = 0
    for i, j in sorted(segs, key=lambda s: s[0]):  # dal primo all'ultimo: gli indici dopo non valgono più
        N.insert_node(sp, i, j, 0.5)
        n += 1
    return n


def _segs_guasto(sp, chosen):
    return sp.segments()  # tutti i tratti, non solo quelli fra i nodi scelti


def b4():
    nt = fresh(onda())
    nt.sel = [(0, 0, 0), (0, 0, 1), (0, 0, 3)]
    nt.run("straight")
    sp = nt.items[0].subs[0]
    return not sp.is_curve(0, 1) and sp.is_curve(1, 2)


check("F0 senza guasti le prove usate qui sotto passano", a_togli_maniglie() and a_simmetriche() and a_punti_medi()
      and b4() and (UI != "banco" or c_blocco()) and b_un_annulla("nohandles", [(0, 0, 1)]))
check("F1 «togli le maniglie» che ne lascia una → A1 se ne accorge",
      not con_guasto(N, "remove_handles", _rh_guasto, a_togli_maniglie))
check("F2 «simmetriche» che non pareggia le lunghezze → A3 se ne accorge",
      not con_guasto(N, "set_symmetric", _sym_guasto, a_simmetriche))
check("F3 nodi a metà inseriti nell'ordine sbagliato → A8 se ne accorge",
      not con_guasto(N, "insert_midpoints", _mid_guasto, a_punti_medi))
check("F4 comandi dei tratti che prendono tutti i tratti → B4 se ne accorge",
      not con_guasto(N, "selected_segments", _segs_guasto, b4))
if UI == "banco":
    check("F5 barretta che non guarda il blocco dell'incisione → C26 se ne accorge",
          not con_guasto(nodi_barra.NodeBar, "locked", lambda self: False, c_blocco))


def _op_guasto(self, fn, ks=None):
    self._ensure_path(ks)
    fn()
    self._push(ks)
    self._finish()
    self.ed.begin("in più")  # un secondo passo di Annulla per lo stesso comando
    sh = self.items[0].shape
    sh.set_path(sh.path().translated(1.0, 0.0))
    self.ed.commit()
    return True


check("F6 un comando che lascia due passi di Annulla → B1 se ne accorge",
      not con_guasto(tools.NodeTool, "_op", _op_guasto, lambda: b_un_annulla("nohandles", [(0, 0, 1)])))

ok = sum(results)
print(f"\n[{UI}] {ok}/{len(results)} controlli superati")
esci(0 if ok == len(results) else 1)
