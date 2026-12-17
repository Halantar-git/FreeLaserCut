# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""0.23.18 — «I miei siti»: finestra della rubrica, sottomenu in Strumenti e proposta di importare il file scaricato.

I dati e i controlli stanno in freelasercut/miei_siti.py. Qui solo l'interfaccia: la pagina si apre sempre nel browser
del sistema; dopo il clic su un sito, per qualche minuto, un file nuovo e importabile nella cartella dei download fa
comparire una riga «Hai scaricato … · Importa». Niente si importa senza il clic.
"""
import os

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)

from .. import miei_siti as S
from ..i18n import tr


def apri_url(url):
    """Il browser del sistema (sostituibile nelle prove). -> True se il sistema ha accettato."""
    return bool(QDesktopServices.openUrl(QUrl(url)))


class MieiSitiDialog(QDialog):
    def __init__(self, qs, parent=None):
        super().__init__(parent)
        self.qs = qs
        self.setWindowTitle(tr("I miei siti"))
        self.resize(720, 460)
        self.siti = S.leggi(qs)
        v = QVBoxLayout(self)
        intro = QLabel(tr("I siti che usi per preparare i lavori (generatori di scatole, immagini, caratteri…). Si "
                          "aprono nel tuo browser; se poi scarichi un file che FreeLaserCut sa leggere, ti propone di "
                          "importarlo."))
        intro.setWordWrap(True)
        intro.setObjectName("muted")
        v.addWidget(intro)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([tr("Nome"), tr("Gruppo"), tr("Indirizzo")])
        self.tree.setRootIsDecorated(False)
        self.tree.currentItemChanged.connect(lambda *_: self._mostra())
        self.tree.itemDoubleClicked.connect(lambda *_: self.apri_scelto())
        v.addWidget(self.tree, 1)
        f = QFormLayout()
        self.e_nome = QLineEdit()
        self.e_nome.setMaxLength(S.MAX_NOME)
        self.e_url = QLineEdit()
        self.e_url.setPlaceholderText("https://")
        self.e_gruppo = QLineEdit()
        self.e_gruppo.setMaxLength(S.MAX_GRUPPO)
        self.e_gruppo.setPlaceholderText(tr("facoltativo, per esempio Scatole"))
        f.addRow(tr("Nome"), self.e_nome)
        f.addRow(tr("Indirizzo"), self.e_url)
        f.addRow(tr("Gruppo"), self.e_gruppo)
        v.addLayout(f)
        self.nota = QLabel("")
        self.nota.setWordWrap(True)
        v.addWidget(self.nota)
        r1 = QHBoxLayout()
        self.b_add = QPushButton(tr("Aggiungi"))
        self.b_add.clicked.connect(self.aggiungi)
        self.b_edit = QPushButton(tr("Salva la modifica"))
        self.b_edit.clicked.connect(self.modifica)
        self.b_up = QPushButton(tr("Su"))
        self.b_up.clicked.connect(lambda: self.sposta(-1))
        self.b_down = QPushButton(tr("Giù"))
        self.b_down.clicked.connect(lambda: self.sposta(1))
        self.b_del = QPushButton(tr("Togli"))
        self.b_del.clicked.connect(self.togli)
        self.b_open = QPushButton(tr("Apri"))
        self.b_open.clicked.connect(self.apri_scelto)
        for b in (self.b_add, self.b_edit, self.b_up, self.b_down, self.b_del, self.b_open):
            r1.addWidget(b)
        r1.addStretch(1)
        self.b_import = QPushButton(tr("Importa…"))
        self.b_import.clicked.connect(lambda: self.importa_da())
        self.b_export = QPushButton(tr("Esporta…"))
        self.b_export.clicked.connect(lambda: self.esporta_in())
        r1.addWidget(self.b_import)
        r1.addWidget(self.b_export)
        v.addLayout(r1)
        r2 = QHBoxLayout()
        r2.addWidget(QLabel(tr("Cartella dei download")))
        self.e_cartella = QLineEdit(str(qs.value(S.CHIAVE_CARTELLA, "") or ""))
        self.e_cartella.setPlaceholderText(S.cartella_download(None))
        self.e_cartella.setToolTip(tr("Dove il tuo browser salva i file scaricati. Vuota: quella del sistema"))
        b_dir = QPushButton(tr("Scegli…"))
        b_dir.clicked.connect(self._scegli_cartella)
        r2.addWidget(self.e_cartella, 1)
        r2.addWidget(b_dir)
        v.addLayout(r2)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self._riempi()

    # ------------------------------------------------------------------ elenco
    def _riempi(self, scelto=None):
        self.tree.clear()
        for i, s in enumerate(self.siti):
            it = QTreeWidgetItem([s["name"], s["group"], s["url"]])
            it.setData(0, Qt.UserRole, i)
            self.tree.addTopLevelItem(it)
        for c in range(3):
            self.tree.resizeColumnToContents(c)
        if scelto is not None and 0 <= scelto < len(self.siti):
            self.tree.setCurrentItem(self.tree.topLevelItem(scelto))
        self._mostra()

    def _indice(self):
        it = self.tree.currentItem()
        return it.data(0, Qt.UserRole) if it is not None else None

    def _mostra(self):
        i = self._indice()
        on = i is not None
        for b in (self.b_edit, self.b_up, self.b_down, self.b_del, self.b_open):
            b.setEnabled(on)
        self.b_add.setEnabled(len(self.siti) < S.MAX_SITI)
        self.b_export.setEnabled(bool(self.siti))
        if on:
            s = self.siti[i]
            self.e_nome.setText(s["name"])
            self.e_url.setText(s["url"])
            self.e_gruppo.setText(s["group"])

    def _campi(self):
        return S.pulisci({"name": self.e_nome.text(), "url": self.e_url.text(), "group": self.e_gruppo.text()})

    def aggiungi(self):
        voce, why = self._campi()
        if voce is None:
            self.nota.setText(tr("Non aggiunto: {0}.", why))
            return False
        if any(s["url"].casefold() == voce["url"].casefold() for s in self.siti):
            self.nota.setText(tr("Questo indirizzo c'è già."))
            return False
        if len(self.siti) >= S.MAX_SITI:
            self.nota.setText(tr("Al massimo {0} siti.", S.MAX_SITI))
            return False
        self.siti.append(voce)
        self.nota.setText("")
        self._riempi(len(self.siti) - 1)
        return True

    def modifica(self):
        i = self._indice()
        if i is None:
            return False
        voce, why = self._campi()
        if voce is None:
            self.nota.setText(tr("Non modificato: {0}.", why))
            return False
        if any(j != i and s["url"].casefold() == voce["url"].casefold() for j, s in enumerate(self.siti)):
            self.nota.setText(tr("Questo indirizzo c'è già."))
            return False
        self.siti[i] = voce
        self.nota.setText("")
        self._riempi(i)
        return True

    def sposta(self, d):
        i = self._indice()
        if i is None or not 0 <= i + d < len(self.siti):
            return
        self.siti[i], self.siti[i + d] = self.siti[i + d], self.siti[i]
        self._riempi(i + d)

    def togli(self):
        i = self._indice()
        if i is None:
            return
        del self.siti[i]
        self._riempi(min(i, len(self.siti) - 1))

    def apri_scelto(self):
        i = self._indice()
        if i is not None and self.parent() is not None and hasattr(self.parent(), "miei_siti_apri"):
            self.parent().miei_siti_apri(self.siti[i])

    def _scegli_cartella(self):
        d = QFileDialog.getExistingDirectory(self, tr("Cartella dei download"), self.e_cartella.text() or
                                             S.cartella_download(None))
        if d:
            self.e_cartella.setText(d)

    # ------------------------------------------------------------------ file
    def esporta_in(self, path=None):
        if path is None:
            if os.environ.get("FLC_NO_DIALOGS"):
                return None
            path, _ = QFileDialog.getSaveFileName(self, tr("Esporta i miei siti"), tr("siti") + S.FILE_EXT,
                                                  tr("Elenco di siti di FreeLaserCut (*{0})", S.FILE_EXT))
        if not path:
            return None
        if not path.lower().endswith(S.FILE_EXT):
            path += S.FILE_EXT
        try:
            from .. import safe_write

            safe_write.write_text(path, S.esporta_testo(self.siti))
        except OSError as exc:
            self.nota.setText(tr("Non riesco a salvare il file: {0}", exc))
            return None
        self.nota.setText(tr("Esportati {0} siti.", len(self.siti)))
        return path

    def importa_da(self, path=None):
        if path is None:
            if os.environ.get("FLC_NO_DIALOGS"):
                return ""
            path, _ = QFileDialog.getOpenFileName(self, tr("Importa i miei siti"), "", tr(
                "Elenco di siti di FreeLaserCut (*{0});;Tutti i file (*)", S.FILE_EXT))
        if not path:
            return ""
        try:
            size = os.path.getsize(path)
            with open(path, "rb") as fh:
                raw = fh.read(S.MAX_FILE + 1) if size <= S.MAX_FILE else b"x" * (S.MAX_FILE + 1)
        except OSError as exc:
            msg = tr("Non riesco a leggere il file: {0}", exc)
            self.nota.setText(msg)
            return msg
        res = S.importa(raw, self.siti)
        if res["error"]:
            self.nota.setText(res["error"])
            return res["error"]
        self.siti.extend(res["added"])
        self._riempi(len(self.siti) - 1 if res["added"] else None)
        msg = [tr("Importati {0} siti: si salvano premendo OK.", len(res["added"]))]
        if res["doppi"]:
            msg.append(tr("Già presenti: {0}.", res["doppi"]))
        if res["discarded"]:
            msg.append(tr("Scartati: {0}.", "; ".join(f"«{n}» ({w})" for n, w in res["discarded"][:6])))
        if res["over"]:
            msg.append(tr("{0} non entrano: al massimo {1} siti.", res["over"], S.MAX_SITI))
        text = " ".join(msg)
        self.nota.setText(text)
        return text

    def accept(self):
        S.salva(self.qs, self.siti)
        d = self.e_cartella.text().strip()
        if d and not os.path.isdir(d):
            if not os.environ.get("FLC_NO_DIALOGS"):
                QMessageBox.warning(self, tr("I miei siti"), tr("La cartella dei download non esiste: uso quella del "
                                                                "sistema."))
            d = ""
        self.qs.setValue(S.CHIAVE_CARTELLA, d)
        super().accept()
        ms = getattr(self.parent(), "miei_siti", None)
        if ms is not None:
            ms.aggiorna_menu()


class MieiSiti:
    """Il sottomenu in Strumenti e la sorveglianza dei download, per la finestra principale."""

    PASSO_MS = 2000

    def __init__(self, win, menu):
        self.win = win
        self.menu = menu
        self.sorveglia = None
        self.attesa = []  # file pronti mentre c'era un allarme sulla fascia: si propongono dopo
        self.timer = QTimer(win)
        self.timer.setInterval(self.PASSO_MS)
        self.timer.timeout.connect(self.passo)
        self.aggiorna_menu()

    def aggiorna_menu(self):
        m = self.menu
        m.clear()
        siti = S.leggi(self.win.qs)
        for gruppo, voci in S.gruppi(siti):
            if gruppo:
                m.addSection(gruppo)
            for s in voci:
                a = QAction(s["name"], m)
                a.setToolTip(s["url"])
                a.setStatusTip(s["url"])
                a.triggered.connect(lambda _=False, s=s: self.apri(s))
                m.addAction(a)
        if siti:
            m.addSeparator()
        m.addAction(self.win.acts["miei_siti"])
        return siti

    def apri(self, sito):
        """Apre il sito nel browser e comincia a guardare la cartella dei download (ricomincia a ogni clic)."""
        url, why = S.controlla_url(sito.get("url"))
        if not url:  # l'elenco è già controllato: qui solo per sicurezza
            self.win.statusBar().showMessage(tr("Indirizzo non aperto: {0}", why), 8000)
            return False
        if not apri_url(url):
            self.win.statusBar().showMessage(tr("Il sistema non ha aperto il browser."), 8000)
            return False
        self.sorveglia = S.Sorveglia(S.cartella_download(self.win.qs))
        if self.sorveglia.attiva:
            self.timer.start()
            self.win.statusBar().showMessage(tr("Aperto «{0}» nel browser. Se scarichi un file da importare, te lo "
                                                "propongo qui.", sito["name"]), 8000)
        return True

    def passo(self):
        if self.sorveglia is None or not self.sorveglia.attiva:
            self.timer.stop()
            return
        self.attesa += self.sorveglia.passo()
        if not self.sorveglia.attiva:
            self.timer.stop()
        self.proponi()

    def proponi(self):
        """Il primo file in attesa sulla fascia in alto, se non c'è un allarme. Uno alla volta."""
        if not self.attesa:
            return
        w = self.win
        if w.banner.isVisible() and getattr(w, "_banner_kind", "") == "alarm":
            return
        path = self.attesa.pop(0)
        if not os.path.exists(path):
            return self.proponi()
        nome = os.path.basename(path)

        def importa():
            w._dismiss_banner()
            w.import_files([path])
            self.proponi()

        def non_ora():
            w._dismiss_banner()
            self.proponi()

        w.show_banner(tr("Hai scaricato «{0}»", nome), "info", buttons=[(tr("Importa"), importa),
                                                                       (tr("Non ora"), non_ora)])
        self.proposto = path

    def ferma(self):
        self.timer.stop()
        if self.sorveglia is not None:
            self.sorveglia.ferma()
