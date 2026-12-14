# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""0.23.17 (Stefano Modena, Falcon A1 Pro, rapporto 9317): prima di ogni calibrazione che muove la testa da sola.

Se l'area di lavoro del profilo è più grande di quella dichiarata per il modello (più di 5 mm su un asse), la
calibrazione non parte finché la persona non sceglie: «Usa X × Y» (il profilo prende l'area di targa) oppure «Tengo
la mia area» (macchina modificata: la scelta si ricorda per queste stesse misure). Annulla = non parte niente.

Un solo cancello per tutte le procedure (camera del piano, camera della testa, «Controlla», parcheggi delle prove di
materiale), così nessuna resta senza controllo.
"""
import os

from PySide6.QtWidgets import QMessageBox

from ..i18n import tr

# Solo per le prove automatiche (senza finestre): "use", "keep" o "cancel". None = senza finestre non si parte.
ANSWER = None


def _fix(win, p, nx, ny):
    """Il profilo prende l'area di targa: salvato (mai con il simulatore), pannello Macchina, piano e lavoro
    aggiornati come quando si cambia l'area a mano."""
    p.area_board_ignored = board_says(win, p)  # finché la scheda ripete questi valori, l'area resta quella scelta
    p.set_travel(nx, ny)
    p.area_kept = []
    _save(win, p)
    f = getattr(win, "on_profile", None)
    if callable(f):
        f(p)
    m = getattr(win, "machine", None)
    if m is not None and hasattr(m, "refresh_profile"):
        m.refresh_profile()
    f = getattr(win, "plane_changed", None)
    if callable(f):
        f()


def board_says(win, p):
    """Le corse ($130, $131) che la scheda dice adesso: quelle lette in questo collegamento, altrimenti le ultime
    scritte nel profilo. 0 per un asse che non si conosce (scheda che non risponde a «$$», simulatore, valore non
    credibile): varrà il primo valore che la scheda dirà (vedi MachineProfile.follows_board)."""
    from ..grbl import SIM_PORT
    from ..grbl_codes import travel_ok

    vals = (None, None)
    ctl = getattr(win, "ctl", None)
    if ctl is not None and getattr(ctl, "connected", False) and getattr(ctl, "port", None) != SIM_PORT:
        bs = getattr(ctl, "board_settings", None) or {}
        vals = (bs.get(130, bs.get("130")), bs.get(131, bs.get("131")))
    raw = getattr(p, "raw_settings", None) or {}
    out = []
    for v, k in zip(vals, ("130", "131")):
        if v is None:
            v = raw.get(k)
        try:
            v = float(v)
        except (TypeError, ValueError):
            v = 0.0
        out.append(v if travel_ok(v) else 0.0)
    return out


def _save(win, p):
    from ..grbl import SIM_PORT

    if getattr(getattr(win, "ctl", None), "port", None) == SIM_PORT:
        return
    try:
        p.save()
    except OSError:
        pass


def check(parent, win, what=""):
    """-> True se la procedura può muovere la testa. win: la finestra principale (profilo, macchina, piano)."""
    p = getattr(win, "profile", None)
    ex = p.area_excess() if p is not None and hasattr(p, "area_excess") else None
    if ex is None:
        return True
    (tx, ty), (nx, ny) = ex
    note = getattr(getattr(win, "ctl", None), "note", None)
    if note is not None:
        try:
            note.emit(f"area del profilo {tx:g} × {ty:g} mm, più grande della targa {nx:g} × {ny:g}: {what or 'calibrazione'} ferma in attesa di una scelta")
        except RuntimeError:
            pass
    choice = ANSWER
    if choice is None and not os.environ.get("FLC_NO_DIALOGS"):
        box = QMessageBox(parent or win)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle(tr("Area di lavoro più grande della macchina"))
        box.setText(tr("<b>Il profilo dice {0:g} × {1:g} mm, ma il {2} ha un'area di {3:g} × {4:g} mm.</b><br><br>"
                       "La calibrazione porta la testa vicino ai bordi dell'area del profilo: oltre la corsa vera la "
                       "testa va a sbattere contro il finecorsa (allarme 1) e la calibrazione esce sbagliata.",
                       tx, ty, p.model, nx, ny))
        box.setInformativeText(tr("Se la tua macchina è stata modificata e l'area più grande è vera, scegli «Tengo la "
                                  "mia area». Puoi cambiarla quando vuoi nella scheda Macchina."))
        use = box.addButton(tr("Usa {0:g} × {1:g}", nx, ny), QMessageBox.AcceptRole)
        keep = box.addButton(tr("Tengo la mia area"), QMessageBox.DestructiveRole)
        box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(use)
        box.exec()
        b = box.clickedButton()
        choice = "use" if b is use else "keep" if b is keep else "cancel"
    if choice == "use":
        _fix(win, p, nx, ny)
        _say(win, tr("Area di lavoro corretta: {0:g} × {1:g} mm", nx, ny))
        return True
    if choice == "keep":
        p.area_kept = [tx, ty]
        _save(win, p)
        return True
    _say(win, tr("Calibrazione non avviata: controlla l'area di lavoro nella scheda Macchina"))
    return False


def _say(win, text):
    try:
        win.statusBar().showMessage(text, 9000)
    except Exception:  # noqa: BLE001
        pass
