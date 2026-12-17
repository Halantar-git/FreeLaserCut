# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""0.23.18 (Ale, 16/12/2026): barretta dei comandi dei nodi.

Passando con il mouse sul pulsante «Modifica nodi» compare accanto (a destra nella Classica, sopra nel Banco) una
barretta con tutti i comandi dei nodi, per nome e con la lettera della scorciatoia. Con la puntina resta aperta mentre
lo strumento Nodi è attivo (si ricorda). Un comando scelto qui fa passare allo strumento Nodi se serve e agisce sui
nodi selezionati; i comandi dei tratti valgono per ogni tratto con tutti e due i nodi selezionati. I comandi che in quel
momento non si possono usare sono grigi e dicono che cosa selezionare.

Non tocca il disegno da sola: chiama `NodeTool.run(nome)`, la stessa strada del tasto destro.
"""
from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt, QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from .. import fontscale
from ..i18n import tr
from ..theme import C
from . import style

PIN_KEY = "nodi_barra/fissa"
SHOW_MS = 220  # ritardo prima di comparire: passando sopra di corsa non si apre
HIDE_MS = 450  # tempo per arrivare dal pulsante alla barretta
REFRESH_MS = 250


def commands():
    """Gruppi della barretta: (titolo, [(comando, testo, tasto)]). Un solo posto con i nomi."""
    return [
        (tr("Nodo"), [
            ("delete", tr("Elimina nodo"), "D"),
            ("break", tr("Spezza qui"), "B"),
            ("corner", tr("Nodo ad angolo"), "C"),
            ("smooth", tr("Nodo morbido"), "S"),
            ("symmetric", tr("Maniglie simmetriche"), ""),
            ("nohandles", tr("Togli le maniglie"), ""),
            ("fillet", tr("Raccorda l'angolo…"), "A"),
        ]),
        (tr("Tratto fra due nodi selezionati"), [
            ("mid", tr("Nodo a metà del tratto"), "M"),
            ("straight", tr("Raddrizza il tratto"), "L"),
            ("curve", tr("Rendi curvo il tratto"), ""),
            ("cut_seg", tr("Togli il tratto"), ""),
        ]),
        (tr("Due estremi"), [
            ("join", tr("Unisci nodi"), "J"),
            ("connect", tr("Collega nodi"), tr("Maiusc+J")),
        ]),
        ("", [
            ("select_all", tr("Seleziona tutti i nodi"), "Ctrl+A"),
        ]),
    ]


def _settings():
    from ..settings_store import app_settings

    return app_settings()


def pin_saved():
    return str(_settings().value(PIN_KEY, "false")).lower() in ("true", "1")


class _Hover(QObject):
    """Filtro sul pulsante e sulla barretta: entrare apre, uscire chiude dopo un attimo."""

    def __init__(self, bar):
        super().__init__(bar)
        self.bar = bar

    def eventFilter(self, obj, e):
        t = e.type()
        if t == QEvent.Enter:
            self.bar.hover_in(obj)
        elif t == QEvent.Leave:
            self.bar.hover_out(obj)
        return False


class NodeBar(QFrame):
    def __init__(self, win, button, side="right"):
        super().__init__(win)
        self.setObjectName("nodeBar")
        self.win = win
        self.button = button
        self.side = side
        self.buttons = {}
        self._show_t = QTimer(self, singleShot=True, interval=SHOW_MS, timeout=self.open)
        self._hide_t = QTimer(self, singleShot=True, interval=HIDE_MS, timeout=self._maybe_hide)
        self._refresh_t = QTimer(self, interval=REFRESH_MS, timeout=self.refresh)
        self._build()
        self.hide()
        self._hover = _Hover(self)
        button.installEventFilter(self._hover)
        self.installEventFilter(self._hover)
        win.canvas.tool_changed.connect(self._tool_changed)

    # ---- costruzione
    def _build(self):
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(1)
        head = QHBoxLayout()
        head.setSpacing(4)
        title = QLabel(tr("Comandi dei nodi"))
        title.setObjectName("nodeBarTitle")
        head.addWidget(title, 1)
        self.pin = QToolButton()
        self.pin.setObjectName("nodeBarPin")
        self.pin.setCheckable(True)
        self.pin.setIcon(style.icon("pin", size=16))
        self.pin.setIconSize(QSize(16, 16))
        self.pin.setCursor(Qt.PointingHandCursor)
        self.pin.setToolTip(tr("Tieni aperta questa barretta mentre usi lo strumento Nodi"))
        self.pin.setChecked(pin_saved())
        self.pin.toggled.connect(self._pin_toggled)
        head.addWidget(self.pin)
        v.addLayout(head)
        for title, items in commands():
            if title:
                lab = QLabel(title)
                lab.setObjectName("nodeBarGroup")
                v.addWidget(lab)
            else:
                sep = QFrame()
                sep.setObjectName("nodeBarSep")
                sep.setFixedHeight(1)
                v.addWidget(sep)
            for cmd, text, key in items:
                b = QToolButton()
                b.setObjectName("nodeBarCmd")
                b.setCursor(Qt.PointingHandCursor)
                b.setAutoRaise(True)
                b.setToolButtonStyle(Qt.ToolButtonTextOnly)
                w = QWidget(b)
                w.setAttribute(Qt.WA_TransparentForMouseEvents)
                h = QHBoxLayout(w)
                h.setContentsMargins(8, 3, 8, 3)
                h.setSpacing(16)
                t = QLabel(text)
                t.setObjectName("nodeBarText")
                k = QLabel(key)
                k.setObjectName("nodeBarKey")
                h.addWidget(t, 1)
                h.addWidget(k)
                b.label, b.key = t, k
                b.setAccessibleName(text)
                b.inner = w
                b.clicked.connect(lambda _=False, c=cmd: self.do(c))
                v.addWidget(b)
                self.buttons[cmd] = b
        self.hint = QLabel(tr("Seleziona i nodi sul disegno, poi scegli il comando"))
        self.hint.setObjectName("nodeBarHint")
        self.hint.setWordWrap(True)
        v.addWidget(self.hint)
        self._style()
        self._size_buttons()

    def _size_buttons(self):
        wmax = 0
        for b in self.buttons.values():
            wmax = max(wmax, b.inner.sizeHint().width())
        for b in self.buttons.values():
            hh = b.inner.sizeHint().height()
            b.setFixedSize(wmax, hh)
            b.inner.setGeometry(0, 0, wmax, hh)
        self.hint.setFixedWidth(wmax)
        self.adjustSize()

    def _style(self):
        self.setStyleSheet(fontscale.css(f"""
QFrame#nodeBar {{ background: {C['panel']}; border: 1px solid {C['border']}; border-radius: 10px; }}
QLabel#nodeBarTitle {{ color: {C['text']}; font-weight: 600; padding: 2px 4px; }}
QLabel#nodeBarGroup {{ color: {C['muted']}; font-size: 8pt; padding: 6px 4px 1px 4px; }}
QFrame#nodeBarSep {{ background: {C['border']}; margin: 4px 2px; }}
QToolButton#nodeBarCmd {{ border: none; border-radius: 6px; background: transparent; }}
QToolButton#nodeBarCmd:hover {{ background: {C['border']}; }}
QToolButton#nodeBarCmd:pressed {{ background: {C['accent_lo']}; }}
QLabel#nodeBarText {{ color: {C['text']}; background: transparent; }}
QLabel#nodeBarKey {{ color: {C['muted']}; background: transparent; }}
QLabel#nodeBarText:disabled, QLabel#nodeBarKey:disabled {{ color: {C['grid_major']}; }}
QToolButton#nodeBarPin {{ border: none; border-radius: 6px; padding: 1px 4px; background: transparent; }}
QToolButton#nodeBarPin:checked {{ background: {C['accent']}; }}
QLabel#nodeBarHint {{ color: {C['muted']}; font-size: 8pt; padding: 6px 4px 2px 4px; }}
"""))

    # ---- comparsa
    def _place(self):
        win = self.win
        self.adjustSize()
        g = self.button.mapTo(win, QPoint(0, 0))
        bw, bh = self.button.width(), self.button.height()
        if self.side == "top":
            x = g.x() + bw // 2 - self.width() // 2
            y = g.y() - self.height() - 6
        else:
            x = g.x() + bw + 6
            y = g.y() - 8
        x = max(4, min(x, win.width() - self.width() - 4))
        y = max(4, min(y, win.height() - self.height() - 4))
        self.move(x, y)

    def open(self):
        if self.pin.isChecked() != pin_saved():  # la puntina messa nell'altra interfaccia (Classica / Banco)
            self.pin.blockSignals(True)
            self.pin.setChecked(pin_saved())
            self.pin.blockSignals(False)
        self.refresh()
        self._place()
        self.show()
        self.raise_()
        self._refresh_t.start()

    def close_bar(self):
        self._show_t.stop()
        self._hide_t.stop()
        self._refresh_t.stop()
        self.hide()

    def pinned(self):
        return self.pin.isChecked()

    def _node_tool_on(self):
        cv = self.win.canvas
        return getattr(cv.tool, "name", "") == "nodes"

    def hover_in(self, obj):
        self._hide_t.stop()
        if obj is self.button and not self.isVisible() and self.button.isEnabled():
            self._show_t.start()

    def hover_out(self, obj):
        self._show_t.stop()
        if self.isVisible():
            self._hide_t.start()

    def _maybe_hide(self):
        if self.underMouse() or self.button.underMouse():
            return
        if self.pinned() and self._node_tool_on():
            return
        self.close_bar()

    def _pin_toggled(self, on):
        _settings().setValue(PIN_KEY, bool(on))
        if not on and not (self.underMouse() or self.button.underMouse()):
            self._hide_t.start()

    def _tool_changed(self, name):
        if name == "nodes" and self.pinned():
            if not self.isVisible() and self.button.isVisible():  # Classica e Banco hanno ognuno la sua barretta
                self.open()
        elif name != "nodes" and self.isVisible() and not (self.underMouse() or self.button.underMouse()):
            self.close_bar()

    # ---- stato e comandi
    def tool(self):
        return self.win.canvas.tools.get("nodes")

    def locked(self):
        """Nel Banco, durante l'incisione, il piano in lavoro non si tocca: nemmeno da qui."""
        banco = getattr(self.win, "banco", None)
        return bool(banco is not None and banco.locked())

    def refresh(self):
        nt = self.tool()
        on = self._node_tool_on()
        lock = self.locked()
        st = nt.panel_state() if (nt is not None and on and not lock) else {}
        for cmd, b in self.buttons.items():
            if lock:
                ok, why = False, tr("Durante l'incisione il piano in lavoro non si modifica")
            elif not on:
                ok, why = (cmd == "select_all" and bool(self.win.editor.selection)), \
                    tr("Seleziona prima le forme da modificare")
            else:
                ok, why = st.get(cmd, (False, ""))
            b.setEnabled(bool(ok))
            b.setToolTip("" if ok else why)
        if not on:
            self.hint.setText(tr("Seleziona una forma: lo strumento Nodi si attiva da qui con «Seleziona tutti i nodi»")
                              if self.win.editor.selection else tr("Seleziona prima le forme da modificare"))
        else:
            n = len([r for r in nt.sel if nt._valid(r)])
            self.hint.setText(tr("Nodi selezionati: {0}", n) if n else
                              tr("Seleziona i nodi sul disegno, poi scegli il comando"))
        if self.isVisible():
            self._place()

    def do(self, cmd):
        cv = self.win.canvas
        if self.locked():
            return False
        if not self._node_tool_on():
            cv.set_tool("nodes")
        nt = self.tool()
        if nt is None:
            return False
        done = nt.run(cmd)
        cv.viewport().update()
        self.refresh()
        return done
