# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""0.23.18 (rapporto di Roberto C., FLC-20261216-0033-7DE2): il pulsante «metti qui dove si trova ora la testa» delle
finestre di prova (Test materiale, Correzione della scansione, Rilievo, Cucina).

Prima la finestra riceveva la posizione della testa una volta sola, all'apertura: aperta prima di collegare il laser il
pulsante restava grigio per sempre; aperta dopo, usava la posizione di quando era stata aperta anche se nel frattempo
la testa si era mossa. Ora la posizione si chiede alla finestra principale ogni volta: il pulsante si accende e si
spegne con la macchina e al clic prende la posizione di quel momento.

Il dato: punto del piano (mm, come sul righello), oppure None se il programma non sa dov'è la testa. Non manda niente
alla macchina: riempie due caselle.
"""
import math

from PySide6.QtCore import QObject, QTimer

from ..i18n import tr

EVERY_MS = 400


class HeadHere(QObject):
    """Tiene aggiornati `dialog.head_bed` e `dialog.b_head`. `source()` -> (x, y) sul piano oppure None.
    Se la finestra ha `_head_allowed()` (es. Cucina: non con «dalla selezione») il pulsante lo rispetta."""

    def __init__(self, dialog, source, tip_on=None):
        super().__init__(dialog)
        self.dialog = dialog
        self.source = source
        self.tip_on = tip_on if tip_on is not None else dialog.b_head.toolTip()
        dialog._head_here = self
        self._timer = QTimer(self, interval=EVERY_MS, timeout=self.refresh)
        self._timer.start()
        self.refresh()

    def position(self):
        try:
            p = self.source()
        except Exception:
            return None
        if p is None:
            return None
        try:
            x, y = float(p[0]), float(p[1])
        except (TypeError, ValueError, IndexError):
            return None
        return (x, y) if (math.isfinite(x) and math.isfinite(y)) else None

    def refresh(self):
        d = self.dialog
        d.head_bed = self.position()
        allowed = getattr(d, "_head_allowed", None)
        ok = d.head_bed is not None and (bool(allowed()) if callable(allowed) else True)
        b = d.b_head
        if b.isEnabled() != ok:
            b.setEnabled(ok)
        tip = self.tip_on if d.head_bed is not None else tr("Collega il laser: per usare questo pulsante il programma "
                                                             "deve sapere dov'è la testa")
        if b.toolTip() != tip:
            b.setToolTip(tip)
        return d.head_bed


def refresh(dialog):
    """Da chiamare all'inizio di `_at_head`: la posizione è quella del clic, non quella di poco prima."""
    h = getattr(dialog, "_head_here", None)
    return h.refresh() if h is not None else getattr(dialog, "head_bed", None)
