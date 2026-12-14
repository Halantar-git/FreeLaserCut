# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""0.23.17 (Ale, 12/12/2026): lo strumento di disegno usato «in serie» si riconosce a colpo d'occhio.

Due clic rapidi su uno strumento di disegno lo tengono attivo dopo ogni forma (0.19.0, `Canvas.lock_tool`). Finora il
pulsante restava identico a quello dello strumento scelto con un clic solo: si capiva soltanto dal cartellino accanto
al cursore. Ora sul pulsante compare una linguetta colorata in alto, nella barra della Classica e nell'isola del Banco.

Solo aspetto: lo stato resta uno solo, `Canvas.tool_lock`, e cambia solo in `lock_tool` / `unlock_tool`, che lo
annunciano con `tool_lock_changed`. La linguetta segue quel segnale e non decide niente. I pulsanti si cercano al
momento, fra quelli legati all'azione dello strumento: vale per qualunque barra li mostri, senza toccarla.
"""
from PySide6.QtCore import QEvent, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QToolBar, QToolButton, QWidget

from .. import theme

NAME = "toolLockTab"
HEIGHT = 6  # px
GREEN = "#2ECC71"
AMBER = "#F5B301"  # con il colore principale verde il pulsante scelto è già verde: la linguetta cambia colore


def color():
    return AMBER if theme.ACCENT == "verde" else GREEN


class LockTab(QWidget):
    """La linguetta: una barretta con gli angoli bassi arrotondati, in alto al centro del pulsante. Non prende il
    mouse (il pulsante sotto funziona come prima) e segue il pulsante quando cambia misura."""

    def __init__(self, button):
        super().__init__(button)
        self.setObjectName(NAME)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.NoFocus)
        button.installEventFilter(self)
        self.place()

    def place(self):
        b = self.parentWidget()
        w = max(10, int(round(b.width() * 0.56)))
        self.setGeometry((b.width() - w) // 2, 0, w, HEIGHT)
        self.raise_()

    def eventFilter(self, obj, ev):
        if obj is self.parentWidget() and ev.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self.place()
        return False

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        k = min(3.0, r.height() - 1)
        path = QPainterPath()
        path.moveTo(r.left(), r.top())
        path.lineTo(r.right(), r.top())
        path.lineTo(r.right(), r.bottom() - k)
        path.quadTo(r.right(), r.bottom(), r.right() - k, r.bottom())
        path.lineTo(r.left() + k, r.bottom())
        path.quadTo(r.left(), r.bottom(), r.left(), r.bottom() - k)
        path.closeSubpath()
        p.fillPath(path, QColor(color()))
        p.end()


def buttons(act):
    """I pulsanti che mostrano l'azione: quelli fatti con setDefaultAction e quelli delle barre degli strumenti."""
    out = []
    for o in act.associatedObjects():
        b = o.widgetForAction(act) if isinstance(o, QToolBar) else o
        if isinstance(b, QToolButton) and b not in out:
            out.append(b)
    return out


def tab_of(button):
    return button.findChild(LockTab, NAME, Qt.FindDirectChildrenOnly)


def sync(win, locked):
    """Linguetta sui pulsanti dello strumento `locked` (nome, oppure "" / None = nessuno), tolta da tutti gli altri."""
    for name, act in getattr(win, "tool_actions", {}).items():
        for b in buttons(act):
            t = tab_of(b)
            if name == locked:
                if t is None:
                    t = LockTab(b)
                t.place()
                t.show()
            elif t is not None:
                t.hide()
