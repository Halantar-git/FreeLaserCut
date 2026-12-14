# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.17 (Ale, 14/12/2026): veste natalizia della schermata d'avvio, dal 1/12/2026 al 6/1/2027 compresi.
Dal 7 gennaio torna da sola la schermata di sempre (conta la data del PC), senza un aggiornamento.

Cambia solo l'immagine del logo: stesse misure, icona con il cappello, scritta ufficiale con la neve sulle cime delle
lettere (le lettere sono quelle ufficiali: la neve si aggiunge sopra, sotto le cime ogni pixel è identico). Tutto il resto
della schermata (motto, nomi, raggio, autore, versione, tempi) non si muove di un pixel.

A. le date: prima, primo giorno, dentro, capodanno, ultimo giorno, giorno dopo, un altro anno; data forzata con
   FLC_SPLASH_DATE (giusta, sbagliata, vuota); valori che non sono date.
B. l'immagine: c'è, fondo trasparente, misure uguali a quella di sempre, larga abbastanza per gli schermi fitti, scritta
   ufficiale (identica sotto le cime; sopra solo neve chiara, che aggiunge e non toglie), icona diversa, orlo pulito.
C. la schermata disegnata davvero (scala 1 e 2): fuori stagione identica a quella fatta con il codice di prima; in
   stagione cambia solo dentro il riquadro dell'icona e sulle cime delle lettere.
D. se l'immagine natalizia manca, è vuota o è rovinata: la schermata di sempre, identica.
X. guasti messi apposta (anche: immagine con l'orlo grigio di uno sfondo tolto male).
Uso: python tests/test_v2317_natale.py [classica|banco]   (la schermata d'avvio non dipende dall'interfaccia)
"""
import datetime
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
UI = "banco" if "banco" in sys.argv else "classica"
os.environ["FLC_UI"] = UI
os.environ["FLC_LANG"] = "it"
for _k in ("FLC_NO_DIALOGS", "FLC_NO_FIRST_RUN", "FLC_NO_UPDATE"):
    os.environ[_k] = "1"
_T = tempfile.mkdtemp()
os.environ["APPDATA"] = _T
os.environ["XDG_CONFIG_HOME"] = _T
os.environ["FLC_SETTINGS_INI"] = os.path.join(_T, "prova.ini")
os.environ.pop("FLC_SPLASH_DATE", None)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QImage, QImageReader  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from freelasercut import splash as SP  # noqa: E402

results = []


def check(name, ok, info=""):
    results.append(bool(ok))
    print(("  ok  " if ok else "  NO  ") + name + (f"   [{info}]" if info and not ok else ""), flush=True)


D = datetime.date
NAMES = ["Uno", "Due", "Tre", "Quattro", "Cinque", "Sei"]
ASSETS0 = SP.ASSETS
DENTRO, FUORI = "2026-12-24", "2027-01-07"


def con_data(text):
    if text is None:
        os.environ.pop(SP.SEASON_ENV, None)
    else:
        os.environ[SP.SEASON_ENV] = text


def pixel(dpr=1.0, t=6.0):
    """La schermata disegnata davvero, come matrice (alto, largo, 4)."""
    img = SP.render(t, names=NAMES, msg="prova", dpr=dpr).convertToFormat(QImage.Format_RGBA8888)
    a = np.frombuffer(img.constBits(), dtype=np.uint8).reshape(img.height(), img.bytesPerLine() // 4, 4)
    return a[:, :img.width()].copy()


# ------------------------------------------------------------------ A. le date
print(f"A. le date ({UI})")


def a1():
    casi = [(D(2026, 11, 30), False), (D(2026, 12, 1), True), (D(2026, 12, 14), True), (D(2026, 12, 25), True),
            (D(2026, 12, 31), True), (D(2027, 1, 1), True), (D(2027, 1, 6), True), (D(2027, 1, 7), False),
            (D(2027, 2, 1), False), (D(2027, 12, 25), False), (D(2025, 12, 25), False), (D(2026, 1, 3), False)]
    sbagli = [str(d) for d, want in casi if SP.in_season(d) is not want]
    return not sbagli, "sbagliati: " + ", ".join(sbagli)


check("A1 dal 1/12/2026 al 6/1/2027 compresi sì; il giorno prima, il 7 gennaio e gli altri anni no", *a1())


def a2():
    out = []
    for text, want in ((DENTRO, True), (FUORI, False), ("2027-01-06", True), ("2026-11-30", False)):
        con_data(text)
        if SP.today() != D.fromisoformat(text) or SP.in_season() is not want:
            out.append(text)
    con_data(None)
    return not out, "sbagliati: " + ", ".join(out)


check("A2 FLC_SPLASH_DATE forza la data (per le prove e per vedere la veste di un altro giorno)", *a2())


def a3():
    oggi = D.today()
    out = []
    for text in ("", "   ", "natale", "2026-13-45", "24/12/2026", "2026-12"):
        con_data(text)
        if SP.today() != oggi:
            out.append(repr(text))
    con_data(None)
    return not out and SP.today() == oggi, "non ignorati: " + ", ".join(out)


check("A3 una data scritta male o vuota non conta: vale quella del PC", *a3())
check("A4 valori che non sono date non rompono niente (None = oggi, testo e numeri = no)",
      SP.in_season("2026-12-24") is False and SP.in_season(20261224) is False and SP.in_season(None) in (True, False))


def a5():
    return (SP.logo_files(D(2026, 12, 24)) == [SP.SEASON_LOGO, SP.LOGO_FILE]
            and SP.logo_files(D(2027, 1, 7)) == [SP.LOGO_FILE]), str(SP.logo_files(D(2026, 12, 24)))


check("A5 in stagione si prova prima il logo natalizio e poi quello di sempre; fuori stagione solo quello di sempre", *a5())

# ------------------------------------------------------------------ B. l'immagine
print("B. l'immagine natalizia")
norm = Image.open(os.path.join(ASSETS0, SP.LOGO_FILE))
xmas_path = os.path.join(ASSETS0, SP.SEASON_LOGO)
check("B1 l'immagine natalizia c'è", os.path.isfile(xmas_path))
xmas = Image.open(xmas_path)
na, xa = np.asarray(norm.convert("RGBA")), np.asarray(xmas.convert("RGBA"))
check("B2 stesse misure di quella di sempre (il logo e il motto restano dove sono), larga almeno 972 punti",
      xmas.size == norm.size and xmas.width >= 972 and xmas.mode == "RGBA", f"{xmas.size} {xmas.mode} / {norm.size}")
vuoti = float((xa[..., 3] == 0).mean())
check("B3 fondo trasparente: gli angoli e almeno un terzo dell'immagine sono vuoti",
      all(xa[y, x, 3] == 0 for y, x in ((0, 0), (0, -1), (-1, -1), (5, xa.shape[1] // 2))) and vuoti > 0.33, f"{vuoti:.2f}")
CUT = int(round(SP.LOGO_WORD[0] * norm.width))  # dove comincia la scritta
YNEVE = 250  # la neve sta sulle cime delle lettere (che finiscono a 293): da questa riga in giù la scritta è esatta
dif = (na != xa).any(axis=2)
dif[:, :CUT] = False
sotto = (na[YNEVE:, CUT:, 3] > 0) | (xa[YNEVE:, CUT:, 3] > 0)
check("B4 la scritta è quella ufficiale: dalla metà delle lettere in giù (riga luminosa compresa) identica pixel per pixel",
      not dif[YNEVE:].any() and int(sotto.sum()) > 30000, f"{int(dif[YNEVE:].sum())} diversi su {int(sotto.sum())}")
pieni = na[:, CUT:, 3] > 200
uguali = float((~dif[:, CUT:])[pieni].mean())
bianchi = float((xa[dif][:, :3].min(axis=1) >= 180).mean()) if dif.any() else 0.0
check("B4b sopra c'è solo la neve: chiara, sulle cime, aggiunge senza togliere (le lettere restano uguali per più di 4/5)",
      5000 < int(dif.sum()) < 25000 and bool((xa[:, CUT:, 3] >= na[:, CUT:, 3]).all()) and uguali > 0.80 and bianchi > 0.50
      and int(np.where(dif)[0].min()) >= 150, f"cambiati {int(dif.sum())}, uguali {uguali:.2f}, bianchi {bianchi:.2f}")
diff_ico = float((np.abs(na[:, :CUT].astype(int) - xa[:, :CUT].astype(int)).max(axis=2) > 40).mean())
check("B5 l'icona è un'altra (almeno un decimo dei suoi pixel cambia molto) e riempie il suo riquadro",
      diff_ico > 0.10 and float((xa[:, :CUT - 30, 3] > 200).mean()) > 0.80, f"{diff_ico:.2f}")


def rosso(a):
    return (a[..., 0] > 170) & (a[..., 1] < 70) & (a[..., 2] < 70) & (a[..., 3] > 200)


ALTO = 200  # la parte alta dell'icona: nell'immagine di sempre lì c'è solo metallo, in quella natalizia il cappello
check("B6 c'è il rosso del cappello, in alto nell'icona (nell'immagine di sempre lì non c'è rosso)",
      int(rosso(xa)[:ALTO, :CUT].sum()) > 2000 and int(rosso(na)[:ALTO, :CUT].sum()) < 100,
      f"{int(rosso(xa)[:ALTO, :CUT].sum())} / {int(rosso(na)[:ALTO, :CUT].sum())}")


def orlo(a):
    """Il colore dell'orlo sfumato dell'icona, lato per lato: quanto è «colorato» (canale più alto − più basso, media).
    Uno sfondo tolto male lascia un orlo grigio chiaro (misurato sull'immagine di partenza: da 25 a 77); l'orlo giusto
    ha i colori del bordo dell'icona, azzurro e arancio (da 81 a 158)."""
    a = a.astype(int)
    e = (a[..., 3] > 30) & (a[..., 3] < 220)
    e[:, 445:] = False
    yy, xx = np.where(e)
    ch = a[yy, xx, :3].max(axis=1) - a[yy, xx, :3].min(axis=1)
    return [round(float(ch[m].mean())) if m.sum() > 100 else 0 for m in (yy < 60, yy > 400, xx < 40, xx > 400)]


check("B7 nessun orlo grigio intorno all'icona (sfondo tolto bene): l'orlo ha i colori del bordo su tutti e quattro i lati",
      min(orlo(xa)) >= 70, str(orlo(xa)))
ncorpo, xcorpo = (np.where(a[:, :445, 3] > 128) for a in (na, xa))
mis = [(int(c[1].min()), int(c[1].max()), int(c[0].min()), int(c[0].max())) for c in (ncorpo, xcorpo)]
check("B8 l'icona natalizia è grande come quella di sempre e nello stesso posto (al più 4 punti di differenza)",
      max(abs(a - b) for a, b in zip(*mis)) <= 4, str(mis))
check("B9 fra l'icona e la scritta resta lo stesso spazio vuoto (le colonne vuote di sempre sono vuote)",
      not (xa[:, 438:447, 3] > 8).any() and not (na[:, 438:447, 3] > 8).any(), str(int((xa[:, 438:447, 3] > 8).sum())))

# ------------------------------------------------------------------ C. la schermata disegnata
print("C. la schermata disegnata davvero")


def vecchio_read_logo(dpr=1.0, day=None):
    """Com'era fino alla 0.23.16: un file solo, sempre quello."""
    reader = QImageReader(os.path.join(SP.ASSETS, "logo_scritta.png"))
    size = reader.size()
    if not size.isValid():
        return None
    rect = SP.logo_rect((size.width(), size.height()))
    want_w = min(size.width(), int(round(rect.width() * dpr)))
    reader.setScaledSize(size.scaled(want_w, 10 ** 6, Qt.KeepAspectRatio))
    img = reader.read()
    return None if img.isNull() else (img, rect)


def c1(dpr=1.0):
    con_data(FUORI)
    nuovo = pixel(dpr)
    vero = SP._read_logo
    SP._read_logo = vecchio_read_logo
    try:
        prima = pixel(dpr)
    finally:
        SP._read_logo = vero
        con_data(None)
    return np.array_equal(nuovo, prima), f"pixel diversi: {int((nuovo != prima).any(axis=2).sum())}"


check("C1 fuori stagione la schermata è identica a quella del codice di prima (scala 1)", *c1(1.0))
check("C2 lo stesso sugli schermi fitti (scala 2)", *c1(2.0))


def c3(dpr=1.0):
    con_data(FUORI)
    fuori = pixel(dpr)
    con_data(DENTRO)
    dentro = pixel(dpr)
    con_data(None)
    r = SP.logo_rect(norm.size)
    x0, x1 = int(r.left() * dpr), int((r.left() + SP.LOGO_WORD[0] * r.width()) * dpr) + 1
    y0, y1 = int(r.top() * dpr), int(r.bottom() * dpr) + 1
    cambia = (fuori != dentro).any(axis=2)
    lecito = np.zeros_like(cambia)
    lecito[y0:y1, x0:x1] = True  # l'icona
    xr, yn = int(r.right() * dpr) + 1, int((r.top() + YNEVE / norm.height * r.height()) * dpr) + 1
    lecito[y0:yn, x1:xr] = True  # le cime delle lettere, dove c'è la neve
    dentro_box = cambia[y0:y1, x0:x1].sum()
    neve = cambia[y0:yn, x1:xr].sum()
    fuori_box = (cambia & ~lecito).sum()
    return (fuori_box == 0 and dentro_box > 1500 * dpr * dpr and neve > 150 * dpr * dpr,
            f"cambiano {int(dentro_box)} nell'icona, {int(neve)} sulle cime, {int(fuori_box)} altrove")


check("C3 in stagione cambiano solo l'icona e le cime delle lettere: motto, riga luminosa, nomi, raggio e versione identici "
      "(scala 1)", *c3(1.0))
check("C4 lo stesso sugli schermi fitti (scala 2)", *c3(2.0))


def c5():
    con_data(DENTRO)
    a = pixel(1.0)
    con_data("2027-01-06")
    b = pixel(1.0)
    con_data("2026-12-01")
    c = pixel(1.0)
    con_data(None)
    return np.array_equal(a, b) and np.array_equal(a, c), ""


check("C5 il primo e l'ultimo giorno la schermata è quella natalizia, uguale a quella della vigilia", *c5())


def c6():
    r = SP.logo_rect(norm.size)
    y0, y1 = int(r.top()), int(r.top() + 0.45 * r.height())  # la parte alta dell'icona
    x0, x1 = int(r.left()), int(r.left() + SP.LOGO_WORD[0] * r.width())
    n = []
    for text in (DENTRO, FUORI):
        con_data(text)
        box = pixel(1.0)[y0:y1, x0:x1]
        n.append(int(((box[..., 0] > 170) & (box[..., 1] < 80) & (box[..., 2] < 80)).sum()))
    con_data(None)
    return n[0] > 150 and n[1] < 20, str(n)


check("C6 nella schermata natalizia si vede il cappello rosso sull'icona", *c6())

# ------------------------------------------------------------------ D. immagine che manca o rovinata
print("D. se l'immagine natalizia manca o è rovinata")
con_data(FUORI)
RIF = pixel(1.0)
con_data(None)


def con_cartella(prepara):
    d = tempfile.mkdtemp()
    for n in os.listdir(ASSETS0):
        if n.startswith("logo"):
            shutil.copy(os.path.join(ASSETS0, n), os.path.join(d, n))
    prepara(os.path.join(d, SP.SEASON_LOGO))
    SP.ASSETS = d
    con_data(DENTRO)
    try:
        return pixel(1.0)
    finally:
        SP.ASSETS = ASSETS0
        con_data(None)


def d_caso(prepara):
    def prova():
        a = con_cartella(prepara)
        return np.array_equal(a, RIF), f"pixel diversi: {int((a != RIF).any(axis=2).sum())}"
    return prova


d1 = d_caso(os.remove)
d2 = d_caso(lambda p: open(p, "wb").close())
d3 = d_caso(lambda p: open(p, "wb").write(b"\x89PNG\r\n\x1a\n" + b"rovinato" * 40))
d4 = d_caso(lambda p: open(p, "wb").write(open(p[:-len(SP.SEASON_LOGO)] + SP.LOGO_FILE, "rb").read()[:20000]))
check("D1 manca: la schermata di sempre, identica", *d1())
check("D2 file vuoto: la schermata di sempre, identica", *d2())
check("D3 file che non è un'immagine: la schermata di sempre, identica", *d3())
check("D4 immagine troncata a metà: la schermata di sempre, identica", *d4())


def d5():
    d = tempfile.mkdtemp()
    SP.ASSETS = d
    con_data(DENTRO)
    try:
        return SP._read_logo(1.0) is None and pixel(1.0).shape[0] == SP.H, ""
    finally:
        SP.ASSETS = ASSETS0
        con_data(None)


check("D5 mancano tutte e due le immagini: nessun errore, la schermata si disegna lo stesso (logo di riserva)", *d5())

# ------------------------------------------------------------------ X. guasti messi apposta
print("X. guasti messi apposta")


def guasto(nome, rompi, ripara, prova):
    rompi()
    try:
        ok_, info_ = prova()
    except Exception as e:  # noqa: BLE001 — un guasto può far saltare la prova: vale come «se ne accorge»
        ok_, info_ = False, repr(e)
    finally:
        ripara()
    check(f"{nome} → la prova se ne accorge", not ok_, info_)
    ok2, info2 = prova()
    check(f"{nome}: tolto il guasto la prova torna verde", ok2, info2)


_season = SP.SEASON
guasto("X1 guasto: la veste dura un giorno in più (fino al 7 gennaio)",
       lambda: setattr(SP, "SEASON", ((2026, 12, 1), (2027, 1, 7))), lambda: setattr(SP, "SEASON", _season), a1)
_in = SP.in_season
guasto("X2 guasto: la veste natalizia tutti gli anni, tutto l'anno", lambda: setattr(SP, "in_season", lambda day=None: True),
       lambda: setattr(SP, "in_season", _in), lambda: c1(1.0))
_files = SP.logo_files
guasto("X3 guasto: in stagione si prova solo l'immagine natalizia (niente ripiego)",
       lambda: setattr(SP, "logo_files", lambda day=None: [SP.SEASON_LOGO] if _in(day) else [SP.LOGO_FILE]),
       lambda: setattr(SP, "logo_files", _files), d1)
guasto("X4 guasto: la veste natalizia non compare mai", lambda: setattr(SP, "logo_files", lambda day=None: [SP.LOGO_FILE]),
       lambda: setattr(SP, "logo_files", _files), c6)


def b7():
    v = orlo(np.asarray(Image.open(os.path.join(SP.ASSETS, SP.SEASON_LOGO)).convert("RGBA")))
    return min(v) >= 70, str(v)


def _orlo_grigio():
    """Un'immagine natalizia con l'orlo grigio chiaro, come quella di partenza prima della pulizia."""
    d = tempfile.mkdtemp()
    a = xa.copy()
    e = (a[..., 3] > 30) & (a[..., 3] < 220)
    e[:, 445:] = False
    a[e, :3] = (204, 208, 212)
    Image.fromarray(a, "RGBA").save(os.path.join(d, SP.SEASON_LOGO))
    SP.ASSETS = d


guasto("X7 guasto: immagine natalizia con l'orlo grigio (sfondo tolto male)", _orlo_grigio,
       lambda: setattr(SP, "ASSETS", ASSETS0), b7)


def b4():
    a = np.asarray(Image.open(os.path.join(SP.ASSETS, SP.SEASON_LOGO)).convert("RGBA"))
    d = (na != a).any(axis=2)
    d[:, :CUT] = False
    return not d[YNEVE:].any(), f"{int(d[YNEVE:].sum())} pixel diversi sotto le cime"


def _scritta_rifatta():
    """Un'immagine natalizia con la scritta non più ufficiale (spostata di due punti, come una scritta ridisegnata)."""
    d = tempfile.mkdtemp()
    a = xa.copy()
    a[:, CUT:] = np.roll(a[:, CUT:], 2, axis=0)
    Image.fromarray(a, "RGBA").save(os.path.join(d, SP.SEASON_LOGO))
    SP.ASSETS = d


guasto("X8 guasto: la scritta dell'immagine natalizia non è quella ufficiale", _scritta_rifatta,
       lambda: setattr(SP, "ASSETS", ASSETS0), b4)
_today = SP.today
guasto("X5 guasto: la data forzata non viene letta", lambda: setattr(SP, "today", D.today), lambda: setattr(SP, "today", _today), a2)
_word = SP.LOGO_WORD
guasto("X6 guasto: il motto si sposta quando c'è la veste natalizia",
       lambda: setattr(SP, "logo_files", lambda day=None: (setattr(SP, "MOTTO_Y", 0.84 if _in(day) else 0.80), _files(day))[1]),
       lambda: (setattr(SP, "logo_files", _files), setattr(SP, "MOTTO_Y", 0.80)), lambda: c3(1.0))

print(f"{sum(results)}/{len(results)} superati", flush=True)
from _uscita import esci  # noqa: E402

esci(0 if all(results) else 1)
