# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.17 (Ale, 12/12/2026): due comodità sul piano.

1. Doppio clic con Selezione su una foto = «Prepara foto» (anche sulla foto ritagliata con una forma). Passa dal
   comando del menu. Tutto il resto resta com'era: testo → si modifica, altra forma → Modifica nodi, gruppo qualsiasi
   → niente. Una foto bloccata non si apre.
2. Lo strumento di disegno usato «in serie» (due clic rapidi sul pulsante) ha una linguetta colorata in alto sul
   pulsante. Solo aspetto: lo stato resta `Canvas.tool_lock`.

Prove con i gesti veri (eventi del mouse sul piano e sui pulsanti):
A. doppio clic: foto, Annulla, Applica (un solo Annulla), foto ritagliata, gruppo qualsiasi, gruppo con una foto,
   testo, rettangolo, vuoto, foto bloccata, foto nascosta, forma sopra la foto, altro strumento attivo, tasto destro,
   la foto non si sposta.
B. linguetta: nessuna all'avvio, un clic solo, due clic, colore dei pixel, resta dopo una forma, Esc, altro strumento,
   passaggio da uno strumento all'altro, tutti gli strumenti che si bloccano, quelli che non si bloccano, il clic passa
   attraverso la linguetta, la linguetta segue il pulsante, colore con il tema verde, strumento cambiato dal programma.
X. guasti messi apposta: ogni prova deve accorgersene.
Uso: python tests/test_v2317_foto_doppio_clic_serie.py [classica|banco]
"""
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
UI = "banco" if "banco" in sys.argv else "classica"
os.environ["FLC_UI"] = UI
os.environ["FLC_LANG"] = "it"
os.environ["FLC_ACCENT"] = "blu"
for _k in ("FLC_NO_DIALOGS", "FLC_NO_FIRST_RUN", "FLC_NO_UPDATE"):
    os.environ[_k] = "1"
_T = tempfile.mkdtemp()
os.environ["APPDATA"] = _T
os.environ["XDG_CONFIG_HOME"] = _T
os.environ["FLC_SETTINGS_INI"] = os.path.join(_T, "prova.ini")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPainterPath, QTransform  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox  # noqa: E402

app = QApplication.instance() or QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
from freelasercut import theme  # noqa: E402
from freelasercut.core.document import GroupShape, ImageShape, PathShape, TextShape  # noqa: E402
from freelasercut.ui import main_window, tool_lock_tab  # noqa: E402
from freelasercut.ui.dialogs_photo import PhotoDialog  # noqa: E402

results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name, info if not cond else "", flush=True)


def spin(t=0.05):
    end = time.time() + t
    while time.time() < end:
        app.processEvents()
        time.sleep(0.003)


main_window.apply_look(app)
w = main_window.MainWindow()
w.resize(1400, 900)
w.show()
spin(0.4)
ed, cv = w.editor, w.canvas
doc, vp = ed.doc, cv.viewport()

# ------------------------------------------------------------------ gesti
aperte = []  # le finestre «Prepara foto» aperte: (foto, che cosa si è fatto)
ESITO = {"come": "annulla"}


def _exec(self):
    aperte.append(self.shape if hasattr(self, "shape") else None)
    if ESITO["come"] == "applica":
        self.show()
        spin(0.05)
        self.con.setValue(self.con.value() + 10)
        self._timer.stop()
        self._refresh()
        self._accept()
        return QDialog.Accepted
    return QDialog.Rejected


PhotoDialog.exec = _exec


def manda(kind, v, btn, btns):
    QApplication.sendEvent(vp, QMouseEvent(kind, v, QPointF(vp.mapToGlobal(v.toPoint())), btn, btns, Qt.NoModifier))


def clic(bed, btn=Qt.LeftButton):
    v = cv.to_view(QPointF(bed))
    manda(QEvent.MouseButtonPress, v, btn, btn)
    manda(QEvent.MouseButtonRelease, v, btn, Qt.NoButton)
    spin(0.02)


def doppio_clic(bed, btn=Qt.LeftButton):
    """Il doppio clic come lo manda Qt: premi, lascia, doppio clic, lascia."""
    v = cv.to_view(QPointF(bed))
    manda(QEvent.MouseButtonPress, v, btn, btn)
    manda(QEvent.MouseButtonRelease, v, btn, Qt.NoButton)
    manda(QEvent.MouseButtonDblClick, v, btn, btn)
    manda(QEvent.MouseButtonRelease, v, btn, Qt.NoButton)
    spin(0.08)


def pulisci():
    ed.clear_selection()
    for s in list(doc.shapes):
        doc.shapes.remove(s)
    ed.changed.emit()
    cv.set_tool("select")
    aperte.clear()
    ESITO["come"] = "annulla"
    spin(0.03)


def foto(x=60.0, y=50.0, w_mm=80.0, h_mm=60.0, nome="prova"):
    arr = (np.random.default_rng(7).random((300, 400)) * 255).astype(np.uint8)
    doc.images[nome] = Image.fromarray(arr, "L")
    im = ImageShape(nome, w_mm, h_mm, layer=2)
    im.set_transform(QTransform().translate(x, y))
    doc.add(im)
    doc.layer(2).mode = "image"
    ed.changed.emit()
    spin(0.05)
    return im


def rettangolo(x, y, a, b, layer=1):
    p = QPainterPath()
    p.addRect(x, y, a, b)
    s = PathShape(p, layer=layer)
    doc.add(s)
    ed.changed.emit()
    spin(0.03)
    return s


def centro(s):
    return s.bounds().center()


def bordo(s):
    b = s.bounds()
    return QPointF(b.center().x(), b.top())


def riquadro(s):
    b = s.bounds()
    return tuple(round(v, 4) for v in (b.x(), b.y(), b.width(), b.height()))


def strumento():
    return next(k for k, t in cv.tools.items() if t is cv.tool)


# ================================================================== A. doppio clic sulla foto
def a1():
    pulisci()
    im = foto()
    n0, q0 = len(ed.undo_stack), riquadro(im)
    doppio_clic(centro(im))
    return (aperte == [im] and ed.selection == [im] and strumento() == "select" and len(ed.undo_stack) == n0
            and riquadro(im) == q0), (aperte, ed.selection, strumento(), len(ed.undo_stack) - n0, riquadro(im), q0)


ok, info = a1()
check("A1 doppio clic sulla foto: si apre «Prepara foto» su quella foto, una volta sola; Annulla lascia tutto com'era e "
      "la foto non si è spostata", ok, info)
check("A2 è passato dal comando del menu: «Prepara foto» è fra le ultime azioni",
      any("Prepara foto" in c for c in list(w.crumbs)[-3:]), list(w.crumbs)[-3:])

pulisci()
im = foto()
n0 = len(ed.undo_stack)
ESITO["come"] = "applica"
doppio_clic(centro(im))
ora = [s for s in doc.shapes if isinstance(s, ImageShape)]
check("A3 doppio clic, tocco il contrasto, Applica: la foto è preparata, con un solo passo da annullare",
      len(aperte) == 1 and len(ora) == 1 and ora[0].contrast == 10.0 and len(ed.undo_stack) == n0 + 1,
      (len(aperte), [s.contrast for s in ora], len(ed.undo_stack) - n0))
ed.undo()
spin(0.05)
ora = [s for s in doc.shapes if isinstance(s, ImageShape)]
check("A4 Annulla (Ctrl+Z) riporta la foto di prima", len(ora) == 1 and ora[0].contrast == 0.0, [s.contrast for s in ora])

pulisci()
im = foto()
p_ = QPainterPath()
p_.addEllipse(70.0, 55.0, 50.0, 40.0)
sag = PathShape(p_, layer=1)
doc.add(sag)
ed.select([im, sag])
w.acts["photo_clip"].trigger()
spin(0.1)
gr = [s for s in doc.shapes if isinstance(s, GroupShape)]
check("A5 (preparazione) la foto ritagliata con una forma è un gruppo", len(gr) == 1 and w._clip_group_photo_ok(gr), doc.shapes)


def a6(dove=(95.0, 75.0)):
    aperte.clear()
    ed.clear_selection()
    doppio_clic(QPointF(*dove))
    return len(aperte) == 1 and isinstance(aperte[0], ImageShape) and ed.selection == gr, (aperte, ed.selection)


ok, info = a6()
check("A6 doppio clic in mezzo alla foto ritagliata con una forma: si apre «Prepara foto» sulla sua foto, con il gruppo "
      "selezionato", ok, info)
ok, info = a6((70.0, 75.0))
check("A6b lo stesso sul bordo della sagoma", ok, info)
aperte.clear()
ed.clear_selection()
doppio_clic(QPointF(71.5, 57.5))  # dentro il riquadro della sagoma (70..120 × 55..95) ma fuori dall'ellisse
check("A6c fuori dalla sagoma (dove la foto non si vede) il doppio clic non apre niente", aperte == [] and ed.selection == [],
      (aperte, ed.selection))
gr[0].hidden = True
ed.changed.emit()
spin(0.03)
doppio_clic(QPointF(95.0, 75.0))
gr[0].hidden = False
check("A6d foto ritagliata nascosta: niente", aperte == [], aperte)
gr[0].locked = True
ed.changed.emit()
spin(0.03)
doppio_clic(QPointF(95.0, 75.0))
gr[0].locked = False
check("A6e foto ritagliata bloccata: non si apre", aperte == [] and "bloccata" in w.statusBar().currentMessage().lower(),
      (aperte, w.statusBar().currentMessage()))
doc.layers[2].show = False
ed.changed.emit()
spin(0.03)
ed.clear_selection()
aperte.clear()
doppio_clic(QPointF(95.0, 75.0))
doc.layers[2].show = True
ed.changed.emit()
check("A6f livello della foto nascosto: il doppio clic in mezzo non apre niente", aperte == [], aperte)

pulisci()
r1, r2 = rettangolo(40, 40, 30, 20), rettangolo(80, 40, 30, 20)
ed.select([r1, r2])
w.acts["group"].trigger()
spin(0.05)
g = [s for s in doc.shapes if isinstance(s, GroupShape)][0]
ed.clear_selection()
doppio_clic(bordo(g))
check("A7 doppio clic su un gruppo qualsiasi: niente finestra, resta Selezione (come prima)",
      aperte == [] and strumento() == "select", (aperte, strumento()))

pulisci()
im, r1 = foto(), rettangolo(150, 50, 30, 20)
ed.select([im, r1])
w.acts["group"].trigger()
spin(0.05)
ed.clear_selection()
doppio_clic(centro(im))
check("A8 doppio clic su un gruppo che contiene una foto e altro (non un ritaglio): niente finestra",
      aperte == [] and strumento() == "select", (aperte, strumento()))

pulisci()
testi = []
cv.edit_text.connect(testi.append)
t = TextShape("MMMM", size=20.0, layer=1)
t.set_transform(QTransform().translate(60, 60))
doc.add(t)
ed.changed.emit()
spin(0.05)
b = t.bounds()
trovato = None
for fx in (0.08, 0.12, 0.2, 0.3, 0.5):  # un punto sul segno della lettera
    for fy in (0.5, 0.3, 0.7):
        q = QPointF(b.x() + b.width() * fx, b.y() + b.height() * fy)
        if cv.hit_shape(q) is t:
            trovato = q
            break
    if trovato:
        break
if trovato is not None:
    doppio_clic(trovato)
check("A9 doppio clic su un testo: si modifica il testo, come prima; niente «Prepara foto»",
      trovato is not None and testi == [t] and aperte == [], (trovato, testi, aperte))

pulisci()
r1 = rettangolo(40, 40, 30, 20)
doppio_clic(bordo(r1))
check("A10 doppio clic su un rettangolo: passa a Modifica nodi, come prima", strumento() == "nodes" and aperte == []
      and ed.selection == [r1], (strumento(), aperte))

pulisci()
im = foto()
doppio_clic(QPointF(300.0, 300.0))
check("A11 doppio clic sul vuoto: niente", aperte == [] and strumento() == "select" and ed.selection == [], (aperte, ed.selection))


def a12():
    pulisci()
    im = foto()
    im.locked = True
    ed.changed.emit()
    spin(0.03)
    doppio_clic(centro(im))
    return aperte == [] and "bloccata" in w.statusBar().currentMessage().lower(), (aperte, w.statusBar().currentMessage())


ok, info = a12()
check("A12 foto bloccata: non si apre, e la barra di stato dice di sbloccarla", ok, info)
im = [s for s in doc.shapes if isinstance(s, ImageShape)][0]
im.locked = False
ed.changed.emit()
ed.clear_selection()
spin(0.03)
doppio_clic(centro(im))
check("A13 sbloccata: si apre", aperte == [im], aperte)

pulisci()
im = foto()
im.hidden = True
ed.changed.emit()
spin(0.03)
doppio_clic(centro(im))
check("A14 foto nascosta: niente", aperte == [], aperte)

pulisci()
im = foto()
r1 = rettangolo(80, 60, 30, 20)
doppio_clic(bordo(r1))
check("A15 una forma sopra la foto: il doppio clic sulla forma passa ai nodi della forma, non apre la foto",
      aperte == [] and strumento() == "nodes" and ed.selection == [r1], (aperte, strumento(), ed.selection))

pulisci()
im = foto()
n0 = len(doc.shapes)
cv.set_tool("rect")
doppio_clic(centro(im))
check("A16 con un altro strumento attivo (Rettangolo) il doppio clic sulla foto non apre niente", aperte == [], aperte)

pulisci()
im = foto()
ed.select([im])
doppio_clic(centro(im), Qt.RightButton)
check("A17 doppio clic con il tasto destro: niente «Prepara foto»", aperte == [], aperte)

pulisci()
im = foto()
im2 = foto(x=200.0, y=200.0, nome="altra")
ed.select([im2])
doppio_clic(centro(im))
check("A18 con un'altra foto selezionata: si apre quella su cui ho fatto doppio clic", aperte == [im] and ed.selection == [im],
      (aperte, ed.selection))


# ================================================================== B. linguetta dello strumento in serie
def pulsanti(nome):
    return [b for b in tool_lock_tab.buttons(w.tool_actions[nome]) if b.isVisible()]


def con_linguetta():
    """I nomi degli strumenti che hanno una linguetta in vista su un pulsante in vista."""
    out = []
    for nome in w.tool_actions:
        for b in pulsanti(nome):
            t = tool_lock_tab.tab_of(b)
            if t is not None and t.isVisible():
                out.append(nome)
    return out


def coerente():
    """La linguetta c'è esattamente sullo strumento bloccato (uno per pulsante in vista), e su nessun altro."""
    atteso = [cv.tool_lock] * len(pulsanti(cv.tool_lock)) if cv.tool_lock else []
    return con_linguetta() == atteso


def premi(nome, volte=1, dove=None):
    """Clic veri sul pulsante dello strumento."""
    b = pulsanti(nome)[0]
    for _ in range(volte):
        QTest.mouseClick(b, Qt.LeftButton, Qt.NoModifier, dove if dove is not None else b.rect().center())
        app.processEvents()
    spin(0.03)
    return b


def tasto(k):
    QApplication.sendEvent(cv, QKeyEvent(QEvent.KeyPress, k, Qt.NoModifier))
    spin(0.03)


def lento():
    w._tool_pick = (w._tool_pick[0], w._tool_pick[1] - 5.0) + tuple(w._tool_pick[2:])


def colore_in_alto(b):
    """Il colore del pulsante al centro della linguetta (3 px sotto il bordo alto)."""
    im_ = b.grab().toImage()
    return QColor(im_.pixel(im_.width() // 2, int(3 * im_.height() / b.height())))


def simile(c, esadecimale, tol=40):
    d = QColor(esadecimale)
    return abs(c.red() - d.red()) + abs(c.green() - d.green()) + abs(c.blue() - d.blue()) <= tol


pulisci()
check("B1 all'avvio ogni strumento ha il suo pulsante in vista e nessuno ha la linguetta",
      all(len(pulsanti(n)) == 1 for n in cv.LOCKABLE) and con_linguetta() == [] and cv.tool_lock is None,
      ({n: len(pulsanti(n)) for n in cv.LOCKABLE}, con_linguetta()))


def b2():
    pulisci()
    premi("rect")
    return strumento() == "rect" and cv.tool_lock is None and con_linguetta() == [], (strumento(), cv.tool_lock, con_linguetta())


ok, info = b2()
check("B2 un clic su Rettangolo: strumento attivo, niente linguetta", ok, info)
prima = colore_in_alto(pulsanti("rect")[0])


def b3():
    pulisci()
    b = premi("rect", 2)
    t = tool_lock_tab.tab_of(b)
    g = t.geometry() if t is not None else None
    return (cv.tool_lock == "rect" and con_linguetta() == ["rect"] and g is not None and g.y() == 0
            and g.height() == tool_lock_tab.HEIGHT and 10 <= g.width() < b.width()
            and abs(g.center().x() - b.rect().center().x()) <= 1), (cv.tool_lock, con_linguetta(), g, b.size())


ok, info = b3()
check("B3 due clic rapidi su Rettangolo: lo strumento è in serie e sul suo pulsante c'è la linguetta, in alto al centro, "
      "dentro il pulsante; su nessun altro", ok, info)
dopo = colore_in_alto(pulsanti("rect")[0])
check("B4 si vede: in alto il pulsante è verde (prima era del colore del pulsante scelto)",
      simile(dopo, tool_lock_tab.GREEN) and not simile(prima, tool_lock_tab.GREEN), (dopo.name(), prima.name()))


def trascina(a, b_):
    va, vb = cv.to_view(QPointF(*a)), cv.to_view(QPointF(*b_))
    for kind, pt, btn, btns in ((QEvent.MouseButtonPress, va, Qt.LeftButton, Qt.LeftButton),
                                (QEvent.MouseMove, vb, Qt.NoButton, Qt.LeftButton),
                                (QEvent.MouseButtonRelease, vb, Qt.LeftButton, Qt.NoButton)):
        QApplication.sendEvent(vp, QMouseEvent(kind, pt, QPointF(vp.mapToGlobal(pt.toPoint())), btn, btns, Qt.AltModifier))
    spin(0.03)


n0 = len(doc.shapes)
trascina((40, 40), (80, 70))
trascina((100, 40), (140, 70))
check("B5 disegno due rettangoli di fila: lo strumento resta e la linguetta pure",
      len(doc.shapes) == n0 + 2 and cv.tool_lock == "rect" and coerente() and con_linguetta() == ["rect"],
      (len(doc.shapes) - n0, cv.tool_lock, con_linguetta()))


def b6():
    pulisci()
    premi("rect", 2)
    tasto(Qt.Key_Escape)
    return cv.tool_lock is None and con_linguetta() == [] and strumento() == "select", (cv.tool_lock, con_linguetta(), strumento())


ok, info = b6()
check("B6 Esc: fine della serie, la linguetta sparisce, si torna a Selezione", ok, info)
check("B7 …e il pulsante è tornato com'era (niente verde in alto)", not simile(colore_in_alto(pulsanti("rect")[0]), tool_lock_tab.GREEN),
      colore_in_alto(pulsanti("rect")[0]).name())

pulisci()
premi("ellipse", 2)
ok1 = con_linguetta() == ["ellipse"]
lento()
premi("rect")
check("B8 Ellisse in serie, poi un clic su Rettangolo: la linguetta sparisce (Rettangolo è scelto, non in serie)",
      ok1 and cv.tool_lock is None and con_linguetta() == [] and strumento() == "rect", (ok1, cv.tool_lock, con_linguetta()))

pulisci()
premi("rect", 2)
lento()
premi("star", 2)
check("B9 da Rettangolo in serie a Stella in serie: la linguetta passa sulla Stella, una sola",
      cv.tool_lock == "star" and con_linguetta() == ["star"], (cv.tool_lock, con_linguetta()))

male = []
for nome in cv.LOCKABLE:
    pulisci()
    premi(nome, 2)
    if not (cv.tool_lock == nome and con_linguetta() == [nome] and coerente()):
        male.append((nome, cv.tool_lock, con_linguetta()))
check("B10 ogni strumento di disegno (linee, mano libera, rettangolo, ellisse, poligono, stella, forme): due clic → "
      "linguetta solo su quello", not male, male)

male = []
for nome in ("select", "nodes", "trim", "text", "measure"):
    pulisci()
    premi(nome, 2)
    if cv.tool_lock is not None or con_linguetta():
        male.append((nome, cv.tool_lock, con_linguetta()))
check("B11 gli strumenti che non vanno in serie (Selezione, nodi, forbici, testo, misura): due clic → nessuna linguetta",
      not male, male)

pulisci()
premi("rect", 2)
lento()
premi("rect")
lento()
check("B12 un altro clic sullo stesso strumento non toglie la serie né la linguetta", cv.tool_lock == "rect" and con_linguetta() == ["rect"],
      (cv.tool_lock, con_linguetta()))


def b13():
    pulisci()
    b = premi("polygon", 2)
    t = tool_lock_tab.tab_of(b)
    n = len(w.crumbs)
    lento()
    QTest.mouseClick(b, Qt.LeftButton, Qt.NoModifier, t.geometry().center())  # proprio sulla linguetta
    app.processEvents()
    presi = [c for c in list(w.crumbs)[n:] if c.endswith("strumento polygon")] if len(w.crumbs) < w.crumbs.maxlen else \
        [c for c in list(w.crumbs)[-1:] if c.endswith("strumento polygon")]
    return len(presi) == 1 and b.childAt(t.geometry().center()) is None, (presi, b.childAt(t.geometry().center()))


ok, info = b13()
check("B13 la linguetta non prende il mouse: un clic proprio lì arriva al pulsante", ok, info)


def b14():
    pulisci()
    b = premi("star", 2)
    t = tool_lock_tab.tab_of(b)
    vecchia = b.size()
    lim = (b.minimumSize(), b.maximumSize())
    b.setFixedSize(64, 52)
    spin(0.05)
    g = t.geometry()
    ok_ = g.y() == 0 and g.width() == round(64 * 0.56) and abs(g.center().x() - 32) <= 1 and t.isVisible()
    b.setMinimumSize(lim[0])
    b.setMaximumSize(lim[1])
    b.resize(vecchia)
    spin(0.05)
    g2 = t.geometry()
    return ok_ and abs(g2.center().x() - b.rect().center().x()) <= 1 and g2.right() < b.width(), (g, g2, b.size())


ok, info = b14()
check("B14 se il pulsante cambia misura la linguetta lo segue (resta in alto al centro)", ok, info)

pulisci()
b = premi("rect", 2)
vero = theme.ACCENT
theme.ACCENT = "verde"
tool_lock_tab.tab_of(b).update()
spin(0.03)
c = colore_in_alto(b)
theme.ACCENT = vero
tool_lock_tab.tab_of(b).update()
spin(0.03)
check("B15 con il colore principale verde (pulsante scelto già verde) la linguetta è color ambra",
      simile(c, tool_lock_tab.AMBER) and simile(colore_in_alto(b), tool_lock_tab.GREEN), (c.name(), colore_in_alto(b).name()))

passi = []
pulisci()
premi("line", 2)
passi.append(("in serie", coerente(), con_linguetta()))
cv.set_tool("nodes")  # lo strumento cambiato dal programma (per esempio dopo un comando)
spin(0.03)
passi.append(("set_tool", coerente() and con_linguetta() == [], con_linguetta()))
premi("freehand", 2)
passi.append(("mano libera", coerente() and con_linguetta() == ["freehand"], con_linguetta()))
cv.unlock_tool()
spin(0.03)
passi.append(("unlock_tool", coerente() and con_linguetta() == [] and strumento() == "freehand", con_linguetta()))
cv.lock_tool("ellipse")  # bloccato dal programma, senza clic
spin(0.03)
passi.append(("lock_tool", coerente() and con_linguetta() == ["ellipse"], con_linguetta()))
n0 = len(doc.shapes)
trascina((40, 40), (80, 70))
ed.undo()
spin(0.03)
passi.append(("annulla", coerente() and con_linguetta() == ["ellipse"], con_linguetta()))
tasto(Qt.Key_Escape)
passi.append(("esc", coerente() and con_linguetta() == [], con_linguetta()))
check("B16 la linguetta segue sempre lo stato vero: strumento cambiato o bloccato dal programma, sblocco, Annulla, Esc",
      all(p[1] for p in passi), passi)

a_ = w.tool_actions["rect"]
check("B17 lo stato resta uno solo: la linguetta non ha cambiato né il pulsante scelto né i suggerimenti",
      w.tool_actions["select"].isChecked() and "(R)" in a_.toolTip() and cv.tool_lock is None, (a_.toolTip(), cv.tool_lock))


# ================================================================== X. guasti messi apposta
def guasto(nome, metti, togli, prova):
    metti()
    try:
        ok_, info_ = prova()
    finally:
        togli()
    check(f"{nome} → la prova se ne accorge", not ok_, info_)
    ok2, info2 = prova()
    check(f"{nome}: tolto il guasto la prova torna verde", ok2, info2)


_sync = tool_lock_tab.sync
guasto("X1 guasto: la linguetta non viene mai messa", lambda: setattr(tool_lock_tab, "sync", lambda *a: None),
       lambda: (setattr(tool_lock_tab, "sync", _sync), cv.unlock_tool()), b3)

_hide = tool_lock_tab.LockTab.hide
guasto("X2 guasto: la linguetta non viene mai tolta", lambda: setattr(tool_lock_tab.LockTab, "hide", lambda self: None),
       lambda: (setattr(tool_lock_tab.LockTab, "hide", _hide), cv.lock_tool("rect"), cv.unlock_tool(), _sync(w, "")), b6)


def _sync_sbagliato(win, locked):
    _sync(win, "ellipse" if locked else locked)


guasto("X3 guasto: la linguetta finisce sullo strumento sbagliato", lambda: setattr(tool_lock_tab, "sync", _sync_sbagliato),
       lambda: (setattr(tool_lock_tab, "sync", _sync), cv.unlock_tool(), _sync(w, "")), b3)

_init = tool_lock_tab.LockTab.__init__


def _init_che_prende_il_mouse(self, button):
    _init(self, button)
    self.setAttribute(Qt.WA_TransparentForMouseEvents, False)


def _via_le_linguette():
    cv.unlock_tool()
    for n_ in w.tool_actions:
        for b_ in tool_lock_tab.buttons(w.tool_actions[n_]):
            t_ = tool_lock_tab.tab_of(b_)
            if t_ is not None:
                t_.setParent(None)
                t_.deleteLater()
    spin(0.03)


_via_le_linguette()
guasto("X4 guasto: la linguetta prende il mouse", lambda: setattr(tool_lock_tab.LockTab, "__init__", _init_che_prende_il_mouse),
       lambda: (setattr(tool_lock_tab.LockTab, "__init__", _init), _via_le_linguette()), b13)

guasto("X5 guasto: il doppio clic sulla foto non è collegato a niente", lambda: cv.edit_photo.disconnect(w._photo_double_click),
       lambda: cv.edit_photo.connect(w._photo_double_click), a1)

_vero = main_window.MainWindow._photo_double_click


def _senza_blocco(self, shape):
    era = shape.locked
    shape.locked = False
    try:
        _vero(self, shape)
        spin(0.05)
    finally:
        shape.locked = era


cv.edit_photo.disconnect(w._photo_double_click)
_legato = lambda s: _senza_blocco(w, s)  # noqa: E731
guasto("X6 guasto: la foto bloccata si apre lo stesso", lambda: cv.edit_photo.connect(_legato),
       lambda: (cv.edit_photo.disconnect(_legato), cv.edit_photo.connect(w._photo_double_click)), a12)

from freelasercut.ui import tools as _tools  # noqa: E402

_dc = _tools.SelectTool.double_click


def _dc_che_sposta(self, e, p):
    s = self.cv.hit_shape(p)
    if isinstance(s, ImageShape):
        s.set_transform(s.tf * QTransform().translate(0.5, 0))
    _dc(self, e, p)


guasto("X7 guasto: il doppio clic sposta la foto di mezzo millimetro", lambda: setattr(_tools.SelectTool, "double_click", _dc_che_sposta),
       lambda: setattr(_tools.SelectTool, "double_click", _dc), a1)

pulisci()
im = foto()
p_ = QPainterPath()
p_.addEllipse(70.0, 55.0, 50.0, 40.0)
sag = PathShape(p_, layer=1)
doc.add(sag)
ed.select([im, sag])
w.acts["photo_clip"].trigger()
spin(0.1)
gr = [s for s in doc.shapes if isinstance(s, GroupShape)]
_cpa = type(cv).clipped_photo_at
guasto("X8 guasto: in mezzo alla foto ritagliata il doppio clic non trova la foto", lambda: setattr(type(cv), "clipped_photo_at", lambda self, p: None),
       lambda: setattr(type(cv), "clipped_photo_at", _cpa), a6)

print(f"{sum(results)}/{len(results)} superati", flush=True)
from _uscita import esci  # noqa: E402

esci(0 if all(results) else 1)
