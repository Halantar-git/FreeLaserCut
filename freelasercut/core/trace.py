# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Vettorizzazione delle immagini.

Due modi:
- contorno: i bordi delle zone scure diventano tracciati chiusi (per riempimenti e tagli);
- linea centrale: i tratti diventano una linea sola nel mezzo (scritte a mano, disegni a
  tratto, firme) — si incide in una passata invece di contornare due volte il tratto.

Le curve escono lisce (Bézier) ma gli spigoli veri restano spigoli: ogni vertice con
una svolta forte è un angolo, gli altri sono nodi morbidi.

0.23.17 (Ale, 12/12/2026: lettere storte e tratti fini impastati). Il modo «contorno» è rifatto:
1. il bordo si legge dall'immagine in grigio, dentro il pixel, nel punto dove il grigio attraversa la soglia
   (`contours_subpixel`), invece che sui pixel di una maschera bianco/nero;
2. le macchie si tolgono per area, non più con apri/chiudi (che cancellava anche i tratti sottili);
3. sul contorno fitto si cercano prima gli spigoli veri (`_corners`), che si rimettono a punta (`_sharp_corner`);
4. fra uno spigolo e l'altro si adattano poche curve di Bézier ai punti, entro la tolleranza (`_fit`): minimi
   quadrati con le tangenti agli estremi fisse, nuova stima dei parametri, divisione dove l'errore è più grande.
   Il metodo è quello pubblicato da P. J. Schneider, «An algorithm for automatically fitting digitized curves»,
   Graphics Gems, 1990; il codice è scritto da capo per FreeLaserCut.
La «linea centrale» resta com'era.
"""
import heapq
import math

import cv2
import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QPainterPath

try:
    from numba import njit
    _NUMBA = True
except ImportError:  # pragma: no cover
    _NUMBA = False

    def njit(*a, **k):
        return (lambda f: f) if not a or not callable(a[0]) else a[0]


# ------------------------------------------------------------------ maschera
def otsu(dark):
    v = np.clip(dark * 255, 0, 255).astype(np.uint8)
    if int(v.max()) - int(v.min()) < 8:
        return 0.5
    t, _ = cv2.threshold(v, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    t = float(t) / 255.0
    # Otsu con due soli livelli (disegno già in bianco e nero) mette la soglia su uno dei due: va nel mezzo
    lo, hi = float(v.min()) / 255.0, float(v.max()) / 255.0
    return min(max(t, lo + 0.1 * (hi - lo)), hi - 0.1 * (hi - lo)) if t <= lo + 1e-6 or t >= hi - 1e-6 else t


def prepare(dark, px_per_mm, target_px_mm=10.0, max_side=3000):
    """Ingrandisce le immagini piccole (bordi più lisci, sotto-pixel). Ritorna (img, fattore)."""
    h, w = dark.shape
    k = max(1.0, min(4.0, target_px_mm / max(px_per_mm, 1e-6)))
    k = min(k, max_side / max(h, w))
    k = max(k, min(1.0, max_side / max(h, w)))
    if abs(k - 1.0) < 0.05:
        return dark.astype(np.float32), 1.0
    out = cv2.resize(dark.astype(np.float32), (max(1, round(w * k)), max(1, round(h * k))),
                     interpolation=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA)
    return np.clip(out, 0, 1), k


def mask_of(dark, threshold=0.5, invert=False, despeckle_px=0):
    m = (dark > threshold) if not invert else (dark <= threshold)
    m = m.astype(np.uint8)
    if despeckle_px > 0:
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * despeckle_px + 1, 2 * despeckle_px + 1))
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k)
    return m


# ------------------------------------------------------------------ contorni
def _smooth_closed(pts, sigma):
    if sigma <= 0 or len(pts) < 8:
        return pts
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    ext = np.concatenate([pts[-r:], pts, pts[:r]])
    x = np.convolve(ext[:, 0], k, "valid")
    y = np.convolve(ext[:, 1], k, "valid")
    return np.stack([x, y], 1)


def outlines(mask, tol_px=1.0, min_area_px=4.0, smooth_px=1.0):
    """Contorni chiusi (lista di array Nx2 in pixel). I fori sono contorni a sé (riempimento pari/dispari).
    Fino alla 0.23.16 era il modo «contorno»; dalla 0.23.17 trace() usa contours_subpixel + fit_outline."""
    cs, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    out = []
    for c in cs:
        if abs(cv2.contourArea(c)) < min_area_px:
            continue
        p = c.reshape(-1, 2).astype(np.float64)
        p = _smooth_closed(p, smooth_px)
        a = cv2.approxPolyDP(p.astype(np.float32).reshape(-1, 1, 2), tol_px, True).reshape(-1, 2).astype(np.float64)
        if len(a) >= 3:
            out.append(a)
    return out


# ------------------------------------------------------------------ contorni al sotto-pixel (0.23.17)
@njit(cache=True)
def _walk(nb1, nb2, order, starts):
    """Mette in fila i punti di ogni contorno: ogni punto ha due vicini (nb1, nb2). Riempie `order` con gli indici
    in ordine di percorrenza e `starts` con l'inizio di ogni contorno. -> numero di contorni."""
    n = len(nb1)
    seen = np.zeros(n, np.uint8)
    k = 0
    loops = 0
    for s in range(n):
        if seen[s]:
            continue
        starts[loops] = k
        loops += 1
        prev = -1
        cur = s
        while True:
            seen[cur] = 1
            order[k] = cur
            k += 1
            nxt = nb1[cur]
            if nxt == prev or seen[nxt]:
                alt = nb2[cur]
                if alt != prev and not seen[alt]:
                    nxt = alt
                elif seen[nxt]:
                    break
            prev = cur
            cur = nxt
    starts[loops] = k
    return loops


def contours_subpixel(img, t):
    """Contorni chiusi delle zone con img > t, al sotto-pixel: lista di array Nx2 (x, y) in pixel, con il centro del
    pixel (riga i, colonna j) in (j, i). Ogni punto sta su un lato fra due pixel vicini, uno sopra e uno sotto la
    soglia, nel punto dove il valore (interpolato in linea retta) vale t. Nei quadretti «a sella» (due diagonali
    opposte) decide il valore medio dei quattro pixel. Il bordo dell'immagine conta come chiaro: i contorni sono
    sempre chiusi. I fori sono contorni a sé (riempimento pari/dispari)."""
    # fuori dall'immagine è bianco (0): un pezzo nero che tocca il bordo finisce al bordo del pixel
    v = np.pad(np.asarray(img, np.float64), 1, constant_values=0.0 if t > 1e-6 else float(t) - 1.0)
    b = v > t
    H, W = v.shape
    hx = b[:, :-1] != b[:, 1:]  # passaggio sul lato orizzontale fra (i, j) e (i, j+1)
    vx = b[:-1, :] != b[1:, :]  # passaggio sul lato verticale fra (i, j) e (i+1, j)
    nh, nv = int(hx.sum()), int(vx.sum())
    if nh + nv == 0:
        return []
    hid = np.full(hx.shape, -1, np.int64)
    hid[hx] = np.arange(nh)
    vid = np.full(vx.shape, -1, np.int64)
    vid[vx] = nh + np.arange(nv)
    pts = np.empty((nh + nv, 2))
    i, j = np.nonzero(hx)
    a, c = v[i, j], v[i, j + 1]
    pts[:nh, 0] = j + (t - a) / (c - a)
    pts[:nh, 1] = i
    i, j = np.nonzero(vx)
    a, c = v[i, j], v[i + 1, j]
    pts[nh:, 0] = j
    pts[nh:, 1] = i + (t - a) / (c - a)
    # i quattro lati di ogni quadretto (i, j)–(i+1, j+1): sopra, sotto, sinistra, destra
    top, bot, lef, rig = hid[:-1, :], hid[1:, :], vid[:, :-1], vid[:, 1:]
    n = (top >= 0).astype(np.int8) + (bot >= 0) + (lef >= 0) + (rig >= 0)
    pa, pb = [], []
    two = n == 2
    if two.any():
        e = np.stack([top[two], bot[two], lef[two], rig[two]], 1)
        e.sort(axis=1)  # i due lati attraversati sono gli ultimi due (gli altri valgono -1)
        pa.append(e[:, 2])
        pb.append(e[:, 3])
    four = n == 4
    if four.any():
        tl = b[:-1, :-1][four]
        mid = (v[:-1, :-1][four] + v[:-1, 1:][four] + v[1:, :-1][four] + v[1:, 1:][four]) / 4.0 > t
        same = tl == mid  # l'angolo in alto a sinistra è unito al centro: si tagliano gli altri due angoli
        T_, B_, L_, R_ = top[four], bot[four], lef[four], rig[four]
        pa += [np.where(same, T_, T_), np.where(same, B_, B_)]
        pb += [np.where(same, R_, L_), np.where(same, L_, R_)]
    pa, pb = np.concatenate(pa), np.concatenate(pb)
    # ogni punto compare in due quadretti: i suoi due vicini
    src = np.concatenate([pa, pb])
    dst = np.concatenate([pb, pa])
    o = np.argsort(src, kind="stable")
    dst = dst[o]
    nb1, nb2 = dst[0::2].copy(), dst[1::2].copy()
    N = nh + nv
    order = np.empty(N, np.int64)
    starts = np.empty(N + 1, np.int64)
    loops = _walk(nb1, nb2, order, starts)
    P = pts[order] - 1.0  # via il bordo aggiunto
    return [P[starts[k]:starts[k + 1]] for k in range(loops) if starts[k + 1] - starts[k] >= 3]


def _area(p):
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def _resample(p, h):
    """Contorno chiuso -> punti a passo costante (circa h) lungo il contorno. -> (punti, passo vero)."""
    q = np.vstack([p, p[:1]])
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    L = float(s[-1])
    n = max(8, int(round(L / h)))
    u = np.arange(n) * (L / n)
    return np.stack([np.interp(u, s, q[:, 0]), np.interp(u, s, q[:, 1])], 1), L / n


CORNER_SHARE = 0.85  # in uno spigolo vero la svolta misurata da vicino è almeno questa parte di quella da lontano


def _corners(q, k, corner_deg, g=0):
    """Indici degli spigoli di un contorno chiuso a passo costante: dove la direzione, misurata su k punti prima e
    k dopo, svolta più di corner_deg; di ogni gruppo vicino resta il punto dove la svolta è più forte.
    g: punti saltati accanto al punto in esame, da una parte e dall'altra: la punta di uno spigolo letto da
    un'immagine è arrotondata (sfumatura dei pixel) e misurata lì la svolta sembra più piccola di quella vera.
    Una curva stretta (un occhiello, un puntino) non è uno spigolo: lì la svolta è distribuita, e misurata su un
    tratto più corto cala in proporzione; in uno spigolo vero è tutta nella punta e resta la stessa."""
    n = len(q)
    if k < 2 or n < 6 * k + 4 * g:
        return np.zeros(0, np.int64)

    def turn(span):
        v1 = np.roll(q, g, 0) - np.roll(q, g + span, 0)
        v2 = np.roll(q, -g - span, 0) - np.roll(q, -g, 0)
        n1, n2 = np.hypot(v1[:, 0], v1[:, 1]), np.hypot(v2[:, 0], v2[:, 1])
        cos = (v1 * v2).sum(1) / np.maximum(n1 * n2, 1e-12)
        return np.degrees(np.arccos(np.clip(cos, -1.0, 1.0)))

    ang = turn(k)
    top = ang.copy()
    for d in range(1, k + 1):
        top = np.maximum(top, np.maximum(np.roll(ang, d), np.roll(ang, -d)))
    cand = (ang > corner_deg) & (ang >= top)
    short = max(2, int(round(0.4 * k)))
    if g > 0 and short < k:
        cand &= turn(short) >= CORNER_SHARE * ang
    idx = np.nonzero(cand)[0]
    if len(idx) < 2:
        return idx
    keep = [int(idx[0])]  # di un tratto piatto di massimi uguali resta il primo
    for i in idx[1:]:
        if i - keep[-1] > k:
            keep.append(int(i))
    if len(keep) > 1 and keep[0] + n - keep[-1] <= k:
        keep.pop()
    return np.array(keep, np.int64)


def _line_of(pts):
    """Retta ai minimi quadrati per dei punti -> (punto, direzione, scarto quadratico medio)."""
    n = len(pts)
    cx, cy = float(pts[:, 0].sum()) / n, float(pts[:, 1].sum()) / n
    dx, dy = pts[:, 0] - cx, pts[:, 1] - cy
    sxx, syy, sxy = float(np.dot(dx, dx)), float(np.dot(dy, dy)), float(np.dot(dx, dy))
    th = 0.5 * math.atan2(2.0 * sxy, sxx - syy)  # direzione dell'asse lungo della nuvola di punti
    ux, uy = math.cos(th), math.sin(th)
    across = max(0.0, sxx * uy * uy - 2.0 * sxy * ux * uy + syy * ux * ux)
    return np.array([cx, cy]), np.array([ux, uy]), math.sqrt(across / n)


def _sharp_corner(q, c, k, left, right, reach, straight=0.25):
    """Lo spigolo vero: il bordo letto dall'immagine è arrotondato in punta (sfumatura dei pixel), i due lati poco
    più in là no. Si prolungano i due lati (rette sui punti da poco oltre l'arrotondamento fino a 3k dallo spigolo,
    fermandosi prima dell'arrotondamento degli spigoli vicini) fino a incontrarsi. Vale solo se i lati sono dritti e
    l'incontro è vicino alla punta (entro `reach`): altrimenti resta il punto del contorno. -> (punto, spostato?)"""
    n = len(q)
    r = max(1, int(round(0.45 * k)))  # fin qui il bordo è arrotondato
    a0, a1 = r, min(3 * k, left - r)
    b0, b1 = r, min(3 * k, right - r)
    if a1 - a0 < 2 or b1 - b0 < 2:
        return q[c], False
    A = q[(c - np.arange(a0, a1 + 1)) % n]
    B = q[(c + np.arange(b0, b1 + 1)) % n]
    pa, da, ra = _line_of(A)
    pb, db, rb = _line_of(B)
    if ra > straight or rb > straight:
        return q[c], False
    den = da[0] * db[1] - da[1] * db[0]
    if abs(den) < 0.2:  # lati quasi paralleli (meno di ~12°)
        return q[c], False
    w = pb - pa
    x = pa + da * ((w[0] * db[1] - w[1] * db[0]) / den)
    return (x, True) if float(np.hypot(*(x - q[c]))) <= reach else (q[c], False)


def _smooth_open(p, sigma):
    """Media gaussiana lungo un tratto aperto; gli estremi restano dove sono."""
    r = int(3 * sigma)
    if sigma <= 0 or r < 1 or len(p) < 5:
        return p
    r = min(r, len(p) - 1)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    ext = np.concatenate([2 * p[0] - p[r:0:-1], p, 2 * p[-1] - p[-2:-r - 2:-1]])  # specchiato nel punto: niente tiro
    q = np.stack([np.convolve(ext[:, 0], k, "valid"), np.convolve(ext[:, 1], k, "valid")], 1)
    q[0], q[-1] = p[0], p[-1]
    return q


def _unit(v):
    n = float(np.hypot(v[0], v[1]))
    return v / n if n > 1e-12 else np.array([1.0, 0.0])


def _bez(c, u):
    a = 1.0 - u
    return ((a * a * a)[:, None] * c[0] + (3 * a * a * u)[:, None] * c[1] + (3 * a * u * u)[:, None] * c[2]
            + (u * u * u)[:, None] * c[3])


def _fit_one(P, u, t0, t1):
    """La cubica che parte da P[0] in direzione t0 e arriva a P[-1] venendo da -t1, con le due lunghezze delle
    maniglie scelte ai minimi quadrati sui punti P presi ai parametri u."""
    a = 1.0 - u
    b0, b1, b2, b3 = a * a * a, 3 * a * a * u, 3 * a * u * u, u * u * u
    A1, A2 = b1[:, None] * t0, b2[:, None] * t1
    c00, c01, c11 = float((A1 * A1).sum()), float((A1 * A2).sum()), float((A2 * A2).sum())
    R = P - ((b0 + b1)[:, None] * P[0] + (b2 + b3)[:, None] * P[-1])
    x0, x1 = float((A1 * R).sum()), float((A2 * R).sum())
    det = c00 * c11 - c01 * c01
    seg = float(np.hypot(*(P[-1] - P[0])))
    if abs(det) > 1e-12:
        l1, l2 = (x0 * c11 - x1 * c01) / det, (c00 * x1 - c01 * x0) / det
    else:
        l1 = l2 = 0.0
    arc = float(np.hypot(*np.diff(P, axis=0).T).sum())
    if l1 < 1e-6 * seg or l2 < 1e-6 * seg or l1 > 2.0 * arc or l2 > 2.0 * arc:
        l1 = l2 = max(seg, 0.5 * arc) / 3.0  # maniglie impossibili (negative o enormi): un terzo della corda
    return np.array([P[0], P[0] + l1 * t0, P[-1] + l2 * t1, P[-1]])


def _fit_err(c, P, u):
    d = _bez(c, u) - P
    e = (d * d).sum(1)
    i = int(np.argmax(e))
    return float(e[i]), i


def _reparam(c, P, u):
    """Un passo di Newton per ogni punto: il parametro dove la curva gli passa più vicino."""
    a = 1.0 - u
    d1 = ((3 * a * a)[:, None] * (c[1] - c[0]) + (6 * a * u)[:, None] * (c[2] - c[1])
          + (3 * u * u)[:, None] * (c[3] - c[2]))
    d2 = (6 * a)[:, None] * (c[2] - 2 * c[1] + c[0]) + (6 * u)[:, None] * (c[3] - 2 * c[2] + c[1])
    diff = _bez(c, u) - P
    num = (diff * d1).sum(1)
    den = (d1 * d1).sum(1) + (diff * d2).sum(1)
    v = np.clip(u - np.where(np.abs(den) > 1e-12, num / np.where(den == 0, 1.0, den), 0.0), 0.0, 1.0)
    v[0], v[-1] = 0.0, 1.0
    return v


@njit(cache=True)
def _fit_nb(P, t0x, t0y, t1x, t1y, tol2, w, res):
    """Come _fit_py, con i cicli scritti a mano per numba (stessi conti, stesso ordine). Riempie res (righe:
    c1x, c1y, c2x, c2y, arrivo x, arrivo y; c1x = NaN per un tratto dritto). -> numero di righe."""
    n_all = len(P)
    sa = np.empty(n_all + 8, np.int64)
    sb = np.empty(n_all + 8, np.int64)
    st = np.empty((n_all + 8, 4))
    u = np.empty(n_all)
    sa[0] = 0
    sb[0] = n_all - 1
    st[0, 0] = t0x
    st[0, 1] = t0y
    st[0, 2] = t1x
    st[0, 3] = t1y
    top = 1
    cnt = 0
    while top > 0:
        top -= 1
        a = sa[top]
        b = sb[top]
        ax_, ay_, bx_, by_ = st[top, 0], st[top, 1], st[top, 2], st[top, 3]
        n = b - a + 1
        if n < 2:
            continue
        p0x, p0y, p3x, p3y = P[a, 0], P[a, 1], P[b, 0], P[b, 1]
        chx, chy = p3x - p0x, p3y - p0y
        L = math.sqrt(chx * chx + chy * chy)
        if n == 2:
            res[cnt, 0] = np.nan
            res[cnt, 4] = p3x
            res[cnt, 5] = p3y
            cnt += 1
            continue
        split = -1
        if L < 1e-9:
            split = a + n // 2
        else:
            dmax = 0.0
            for i in range(a, b + 1):
                d = abs((P[i, 0] - p0x) * chy - (P[i, 1] - p0y) * chx) / L
                if d > dmax:
                    dmax = d
            if dmax * dmax <= tol2 * 0.25:
                res[cnt, 0] = np.nan
                res[cnt, 4] = p3x
                res[cnt, 5] = p3y
                cnt += 1
                continue
            arc = 0.0
            u[a] = 0.0
            for i in range(a + 1, b + 1):
                ex, ey = P[i, 0] - P[i - 1, 0], P[i, 1] - P[i - 1, 1]
                arc += math.sqrt(ex * ex + ey * ey)
                u[i] = arc
            for i in range(a, b + 1):
                u[i] /= arc
            c1x = c1y = c2x = c2y = 0.0
            err = 0.0
            imax = a
            for it in range(5):
                if it > 0:  # nuova stima dei parametri (un passo di Newton per punto)
                    for i in range(a + 1, b):
                        t = u[i]
                        m = 1.0 - t
                        bx = m * m * m * p0x + 3 * m * m * t * c1x + 3 * m * t * t * c2x + t * t * t * p3x
                        by = m * m * m * p0y + 3 * m * m * t * c1y + 3 * m * t * t * c2y + t * t * t * p3y
                        d1x = 3 * m * m * (c1x - p0x) + 6 * m * t * (c2x - c1x) + 3 * t * t * (p3x - c2x)
                        d1y = 3 * m * m * (c1y - p0y) + 6 * m * t * (c2y - c1y) + 3 * t * t * (p3y - c2y)
                        d2x = 6 * m * (c2x - 2 * c1x + p0x) + 6 * t * (p3x - 2 * c2x + c1x)
                        d2y = 6 * m * (c2y - 2 * c1y + p0y) + 6 * t * (p3y - 2 * c2y + c1y)
                        fx, fy = bx - P[i, 0], by - P[i, 1]
                        den = d1x * d1x + d1y * d1y + fx * d2x + fy * d2y
                        if abs(den) > 1e-12:
                            t = t - (fx * d1x + fy * d1y) / den
                        if t < 0.0:
                            t = 0.0
                        elif t > 1.0:
                            t = 1.0
                        u[i] = t
                c00 = c01 = c11 = x0 = x1 = 0.0
                for i in range(a, b + 1):
                    t = u[i]
                    m = 1.0 - t
                    b0, b1, b2, b3 = m * m * m, 3 * m * m * t, 3 * m * t * t, t * t * t
                    a1x, a1y, a2x, a2y = b1 * ax_, b1 * ay_, b2 * bx_, b2 * by_
                    c00 += a1x * a1x + a1y * a1y
                    c01 += a1x * a2x + a1y * a2y
                    c11 += a2x * a2x + a2y * a2y
                    rx = P[i, 0] - ((b0 + b1) * p0x + (b2 + b3) * p3x)
                    ry = P[i, 1] - ((b0 + b1) * p0y + (b2 + b3) * p3y)
                    x0 += a1x * rx + a1y * ry
                    x1 += a2x * rx + a2y * ry
                det = c00 * c11 - c01 * c01
                l1 = l2 = 0.0
                if abs(det) > 1e-12:
                    l1 = (x0 * c11 - x1 * c01) / det
                    l2 = (c00 * x1 - c01 * x0) / det
                if l1 < 1e-6 * L or l2 < 1e-6 * L or l1 > 2.0 * arc or l2 > 2.0 * arc:
                    l1 = l2 = max(L, 0.5 * arc) / 3.0
                c1x, c1y = p0x + l1 * ax_, p0y + l1 * ay_
                c2x, c2y = p3x + l2 * bx_, p3y + l2 * by_
                err = -1.0
                for i in range(a, b + 1):
                    t = u[i]
                    m = 1.0 - t
                    fx = m * m * m * p0x + 3 * m * m * t * c1x + 3 * m * t * t * c2x + t * t * t * p3x - P[i, 0]
                    fy = m * m * m * p0y + 3 * m * m * t * c1y + 3 * m * t * t * c2y + t * t * t * p3y - P[i, 1]
                    e = fx * fx + fy * fy
                    if e > err:
                        err = e
                        imax = i
                if err <= tol2 or err > 16.0 * tol2:
                    break
            if err <= tol2:
                res[cnt, 0] = c1x
                res[cnt, 1] = c1y
                res[cnt, 2] = c2x
                res[cnt, 3] = c2y
                res[cnt, 4] = p3x
                res[cnt, 5] = p3y
                cnt += 1
                continue
            split = min(max(imax, a + 1), b - 1)
        i0 = max(split - w, a)
        i1 = min(split + w, b)
        tx, ty = P[i0, 0] - P[i1, 0], P[i0, 1] - P[i1, 1]
        tn = math.sqrt(tx * tx + ty * ty)
        if tn > 1e-12:
            tx /= tn
            ty /= tn
        else:
            tx, ty = 1.0, 0.0
        sa[top] = split  # in pila: prima esce la metà di sinistra
        sb[top] = b
        st[top, 0] = -tx
        st[top, 1] = -ty
        st[top, 2] = bx_
        st[top, 3] = by_
        top += 1
        sa[top] = a
        sb[top] = split
        st[top, 0] = ax_
        st[top, 1] = ay_
        st[top, 2] = tx
        st[top, 3] = ty
        top += 1
    return cnt


def _fit(P, t0, t1, tol2, out, w=2):
    """Adatta ai punti P una o più cubiche con scarto massimo sqrt(tol2); t0 = direzione di partenza, t1 = direzione
    da cui si arriva, vista dall'arrivo (punta verso i punti precedenti). Aggiunge a out terne (c1, c2, arrivo), o
    (None, None, arrivo) per un tratto dritto. Con numba fa i conti _fit_nb, senza _fit_py: stesso risultato."""
    if not _NUMBA or len(P) < 2:
        return _fit_py(P, t0, t1, tol2, out, w)
    P = np.ascontiguousarray(P, np.float64)
    res = np.empty((len(P) + 2, 6))
    n = _fit_nb(P, float(t0[0]), float(t0[1]), float(t1[0]), float(t1[1]), float(tol2), int(w), res)
    for r in res[:n]:
        if r[0] != r[0]:
            out.append((None, None, r[4:6]))
        else:
            out.append((r[0:2], r[2:4], r[4:6]))


def _fit_py(P, t0, t1, tol2, out, w=2):
    """_fit senza numba (numpy)."""
    stack = [(P, t0, t1)]
    while stack:
        P, t0, t1 = stack.pop()
        n = len(P)
        if n < 2:
            continue
        chord = P[-1] - P[0]
        L = float(np.hypot(chord[0], chord[1]))
        if n == 2:
            out.append((None, None, P[-1]))
            continue
        if L < 1e-9:  # il tratto torna da dove è partito (anello con uno spigolo solo): si divide a metà
            i = n // 2
            tc = _unit(P[max(i - w, 0)] - P[min(i + w, n - 1)])
            stack.append((P[i:], -tc, t1))
            stack.append((P[:i + 1], t0, tc))
            continue
        # dritto? (tutti i punti a meno di metà tolleranza dalla corda)
        dist = np.abs((P[:, 0] - P[0, 0]) * chord[1] - (P[:, 1] - P[0, 1]) * chord[0]) / L
        if float(dist.max()) ** 2 <= tol2 * 0.25:
            out.append((None, None, P[-1]))
            continue
        s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
        u = s / s[-1]
        c = _fit_one(P, u, t0, t1)
        err, i = _fit_err(c, P, u)
        if err > tol2 and err <= 16.0 * tol2:
            for _ in range(4):
                u = _reparam(c, P, u)
                c = _fit_one(P, u, t0, t1)
                err, i = _fit_err(c, P, u)
                if err <= tol2 or err > 16.0 * tol2:
                    break
        if err <= tol2:
            out.append((c[1], c[2], c[3]))
            continue
        i = min(max(i, 1), n - 2)
        tc = _unit(P[max(i - w, 0)] - P[min(i + w, n - 1)])
        stack.append((P[i:], -tc, t1))  # in pila: prima esce la metà di sinistra, così out resta in ordine
        stack.append((P[:i + 1], t0, tc))


def _end_dirs(P, m):
    m = max(1, min(m, len(P) - 1))
    return _unit(P[m] - P[0]), _unit(P[-1 - m] - P[-1])


def fit_outline(p, tol_px, corner_deg=55.0, smooth_px=0.5, unit=1.0, step=0.5):
    """Un contorno chiuso fitto (Nx2, pixel) -> (partenza, [(c1, c2, arrivo) | (None, None, arrivo), …]) chiuso.
    smooth_px: quanto lisciare i punti fra uno spigolo e l'altro; unit: quanti pixel di questo contorno fa un pixel
    dell'immagine di partenza (più di 1 se l'immagine è stata ingrandita): le misure legate alla sfumatura del
    bordo (distanza su cui si misura una svolta, arrotondamento delle punte) si contano in quei pixel."""
    q, h = _resample(p, step)
    n = len(q)
    corner_px = 2.5 * unit
    k = int(round(corner_px / h))
    k = min(k, n // 8)
    m_tan = max(1, int(round(1.5 / h)))
    out = []
    g = int(round(0.4 * k))
    cs = (_corners(_smooth_closed(q, 0.5 * unit / h) if n >= 8 else q, k, corner_deg, g) if k >= 2
          else np.zeros(0, np.int64))
    if len(cs) == 0:  # nessuno spigolo: anello liscio, diviso in due metà con la stessa tangente nei due punti
        P = _smooth_closed(q, smooth_px / h)
        h2 = n // 2
        ta = _unit(P[1] - P[-1])
        tb = _unit(P[h2 + 1] - P[h2 - 1])
        _fit(P[:h2 + 1], ta, -tb, tol_px * tol_px, out)
        _fit(np.vstack([P[h2:], P[:1]]), tb, -ta, tol_px * tol_px, out)
        return P[0], out
    m = len(cs)
    gaps = [int((cs[(j + 1) % m] - cs[j]) % n) or n for j in range(m)]  # punti fino allo spigolo dopo
    trim = max(1, int(round(0.45 * k)))  # i punti accanto alla punta stanno sull'arrotondamento
    V = [_sharp_corner(q, int(cs[j]), k, gaps[j - 1], gaps[j], 0.6 * corner_px, 0.25 * unit) for j in range(m)]
    for j in range(m):
        c0, g = int(cs[j]), gaps[j]
        (v0, moved0), (v1, moved1) = V[j], V[(j + 1) % m]
        a = trim if moved0 else 1
        b = g - (trim if moved1 else 1)
        mid = q[(c0 + np.arange(a, b + 1)) % n] if b >= a else np.zeros((0, 2))
        P = np.vstack([v0[None, :], mid, v1[None, :]])
        if len(P) > 4:
            P = _smooth_open(P, smooth_px / h)
        t0, t1 = _end_dirs(P, m_tan)
        _fit(P, t0, t1, tol_px * tol_px, out)
    return V[0][0], out


# ------------------------------------------------------------------ linea centrale
@njit(cache=True)
def _thin(img):
    """Assottigliamento Zhang–Suen: img uint8 0/1, modificata sul posto."""
    h, w = img.shape
    changed = True
    marks = np.zeros_like(img)
    while changed:
        changed = False
        for step in range(2):
            n = 0
            for y in range(1, h - 1):
                for x in range(1, w - 1):
                    if img[y, x] == 0:
                        continue
                    p2 = img[y - 1, x]
                    p3 = img[y - 1, x + 1]
                    p4 = img[y, x + 1]
                    p5 = img[y + 1, x + 1]
                    p6 = img[y + 1, x]
                    p7 = img[y + 1, x - 1]
                    p8 = img[y, x - 1]
                    p9 = img[y - 1, x - 1]
                    b = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9
                    if b < 2 or b > 6:
                        continue
                    # int(): senza numba (Mac Intel) i confronti danno booleani di numpy, che sommati fanno «o» e non
                    # contano: lo scheletro spariva quasi tutto e la linea centrale restava vuota (0.22.5)
                    a = (int(p2 == 0 and p3 == 1) + int(p3 == 0 and p4 == 1) + int(p4 == 0 and p5 == 1)
                         + int(p5 == 0 and p6 == 1) + int(p6 == 0 and p7 == 1) + int(p7 == 0 and p8 == 1)
                         + int(p8 == 0 and p9 == 1) + int(p9 == 0 and p2 == 1))
                    if a != 1:
                        continue
                    if step == 0:
                        if p2 * p4 * p6 != 0 or p4 * p6 * p8 != 0:
                            continue
                    else:
                        if p2 * p4 * p8 != 0 or p2 * p6 * p8 != 0:
                            continue
                    marks[y, x] = 1
                    n += 1
            if n:
                changed = True
                for y in range(1, h - 1):
                    for x in range(1, w - 1):
                        if marks[y, x]:
                            img[y, x] = 0
                            marks[y, x] = 0
    return img


_NB = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def skeleton(mask):
    m = np.pad(mask.astype(np.uint8), 1)
    _thin(m)
    return m[1:-1, 1:-1]


_RING = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]  # N, NE, E, SE, S, SW, W, NW


def _chains(sk):
    """Scheletro -> catene di pixel [(x, y)…], con il tipo degli estremi (1 = punta, 3 = incrocio, 0 = anello).

    I nodi si riconoscono dal numero di passaggi vuoto→pieno attorno al pixel (1 = punta,
    3 o più = incrocio): così gli "scalini" diagonali dello scheletro non diventano falsi incroci."""
    ys, xs = np.nonzero(sk)
    on = set(zip(xs.tolist(), ys.tolist()))
    if not on:
        return []

    def nbrs(p):
        x, y = p
        return [(x + dx, y + dy) for dx, dy in _RING if (x + dx, y + dy) in on]

    def kind(p):
        x, y = p
        ring = [(x + dx, y + dy) in on for dx, dy in _RING]
        t = sum(1 for i in range(8) if not ring[i] and ring[(i + 1) % 8])
        return t

    kinds = {p: kind(p) for p in on}
    nodes = {p for p, t in kinds.items() if t != 2}
    visited = set()
    out = []

    def step_order(cur, cands):
        return sorted(cands, key=lambda r: abs(r[0] - cur[0]) + abs(r[1] - cur[1]))

    def walk(start, first):
        ch = [start, first]
        visited.add(first)
        prev, cur = start, first
        while True:
            near_nodes = [r for r in nbrs(cur) if r in nodes and r != prev and (r != start or len(ch) > 3)]
            if near_nodes and cur not in nodes:
                ch.append(step_order(cur, near_nodes)[0])
                break
            cand = [r for r in nbrs(cur) if r not in visited and r not in nodes and r != prev]
            if not cand:
                break
            r = step_order(cur, cand)[0]
            visited.add(r)
            ch.append(r)
            prev, cur = cur, r
        return ch

    for n in sorted(nodes):
        visited.add(n)
        for q in nbrs(n):
            if q in visited or q in nodes:
                continue
            ch = walk(n, q)
            out.append((ch, kinds[ch[0]], kinds.get(ch[-1], 1) if ch[-1] in nodes else 1))
    # anelli senza nodi (una "o" chiusa)
    for p in sorted(on):
        if p in visited:
            continue
        visited.add(p)
        nb = [q for q in nbrs(p) if q not in visited]
        if not nb:
            continue
        ch = walk(p, nb[0])
        if max(abs(ch[-1][0] - p[0]), abs(ch[-1][1] - p[1])) <= 1 and len(ch) > 3:
            ch.append(p)
        out.append((ch, 0, 0))
    return out


def centerlines(mask, tol_px=1.0, min_len_px=4.0, smooth_px=1.0):
    """Linee centrali (lista di (array Nx2 in pixel, chiusa?))."""
    chains = _chains(skeleton(mask))
    out = []
    for ch, k0, k1 in chains:
        p = np.array(ch, np.float64)
        if len(p) < 2:
            continue
        length = float(np.sum(np.hypot(*np.diff(p, axis=0).T)))
        # le catene corte con una punta libera sono "baffi" dello scheletro (o puntini): via.
        # Quelle corte tra due incroci invece restano, altrimenti il disegno si spezza.
        if length < min_len_px and (k0 == 1 or k1 == 1 or (k0 == 0 and k1 == 0)):
            continue
        closed = len(ch) > 3 and ch[0] == ch[-1]
        if smooth_px > 0 and len(p) > 6:
            r = int(3 * smooth_px)
            k = np.exp(-0.5 * (np.arange(-r, r + 1) / smooth_px) ** 2)
            k /= k.sum()
            if closed:
                p = _smooth_closed(p[:-1], smooth_px)
            else:
                ext = np.concatenate([np.repeat(p[:1], r, 0), p, np.repeat(p[-1:], r, 0)])
                q = np.stack([np.convolve(ext[:, 0], k, "valid"), np.convolve(ext[:, 1], k, "valid")], 1)
                q[0], q[-1] = p[0], p[-1]  # gli estremi restano dove sono (si attaccano agli incroci)
                p = q
        a = cv2.approxPolyDP(p.astype(np.float32).reshape(-1, 1, 2), tol_px, closed).reshape(-1, 2).astype(np.float64)
        if len(a) >= 2:
            out.append((a, closed))
    return _join_chains(out, 1.5)


def _join_chains(items, gap):
    """Unisce le catene aperte che si toccano agli estremi (passano dritte attraverso gli incroci).

    A ogni passo si unisce la prima coppia valida nell'ordine (catena i, catena j > i, verso): le scelte sono le
    stesse di un confronto «tutte contro tutte», ma si cercano solo le catene con un estremo vicino (griglia
    degli estremi), così una foto con migliaia di catene non blocca più il programma (0.23.12, Stefano)."""
    opened = [list(map(tuple, a)) for a, c in items if not c]
    closed = [(a, True) for a, c in items if c]
    n = len(opened)
    if n < 2:
        return closed + [(np.array(o), False) for o in opened]
    cell = max(gap, 1e-6)
    grid = {}
    alive = [True] * n
    ver = [0] * n

    def key(p):
        return (math.floor(p[0] / cell), math.floor(p[1] / cell))

    def put(i):
        for p in (opened[i][0], opened[i][-1]):
            grid.setdefault(key(p), set()).add(i)

    def take(i):
        for p in (opened[i][0], opened[i][-1]):
            s = grid.get(key(p))
            if s is not None:
                s.discard(i)

    def near(i):
        out = set()
        for p in (opened[i][0], opened[i][-1]):
            kx, ky = key(p)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    out |= grid.get((kx + dx, ky + dy), set())
        out.discard(i)
        return out

    def first(i, j):
        """Primo verso valido per la coppia (i < j), nell'ordine di prova; None se non si uniscono."""
        a, b = opened[i], opened[j]
        o = 0
        for ra in (False, True):
            for rb in (False, True):
                aa = a[::-1] if ra else a
                bb = b[::-1] if rb else b
                if math.dist(aa[-1], bb[0]) <= gap and _straight(aa, bb):
                    return o
                o += 1
        return None

    heap = []

    def pairs(i):
        for j in near(i):
            lo, hi = (i, j) if i < j else (j, i)
            o = first(lo, hi)
            if o is not None:
                heapq.heappush(heap, (lo, hi, o, ver[lo], ver[hi]))

    for i in range(n):
        put(i)
    for i in range(n):
        for j in near(i):
            if j > i:
                o = first(i, j)
                if o is not None:
                    heapq.heappush(heap, (i, j, o, ver[i], ver[j]))
    while heap:
        i, j, o, vi, vj = heapq.heappop(heap)
        if not (alive[i] and alive[j]) or ver[i] != vi or ver[j] != vj:
            continue
        a, b = opened[i], opened[j]
        aa = a[::-1] if o >= 2 else a
        bb = b[::-1] if o % 2 else b
        take(i)
        take(j)
        alive[j] = False
        opened[i] = aa + bb[1:]
        ver[i] += 1
        put(i)
        pairs(i)
    return closed + [(np.array(o), False) for k, o in enumerate(opened) if alive[k]]


def _straight(a, b):
    """Vero se passando da a a b la direzione cambia poco (< 35°)."""
    if len(a) < 2 or len(b) < 2:
        return True
    d1 = np.subtract(a[-1], a[-2])
    d2 = np.subtract(b[1], b[0])
    n1, n2 = np.hypot(*d1), np.hypot(*d2)
    if n1 < 1e-9 or n2 < 1e-9:
        return True
    return float(np.dot(d1, d2) / (n1 * n2)) > math.cos(math.radians(35))


# ------------------------------------------------------------------ curve
def _bezier_path(path, pts, closed, corner_deg):
    """Catmull-Rom -> Bézier, con gli angoli vivi dove la svolta supera corner_deg."""
    n = len(pts)
    if n < 2:
        return
    P = [QPointF(float(x), float(y)) for x, y in pts]
    cos_c = math.cos(math.radians(corner_deg))

    def corner(i):
        if not closed and (i == 0 or i == n - 1):
            return True
        a, b, c = pts[(i - 1) % n], pts[i], pts[(i + 1) % n]
        d1 = np.subtract(b, a)
        d2 = np.subtract(c, b)
        n1, n2 = np.hypot(*d1), np.hypot(*d2)
        if n1 < 1e-9 or n2 < 1e-9:
            return True
        return float(np.dot(d1, d2) / (n1 * n2)) < cos_c

    sharp = [corner(i) for i in range(n)]
    path.moveTo(P[0])
    segs = n if closed else n - 1
    for i in range(segs):
        i0, i1, i2, i3 = (i - 1) % n, i, (i + 1) % n, (i + 2) % n
        if not closed:
            i0, i3 = max(i - 1, 0), min(i + 2, n - 1)
        p0, p1, p2, p3 = P[i0], P[i1], P[i2], P[i3]
        if sharp[i1] and sharp[i2]:
            path.lineTo(p2)
            continue
        c1 = p1 if sharp[i1] else p1 + (p2 - p0) / 6.0
        c2 = p2 if sharp[i2] else p2 - (p3 - p1) / 6.0
        path.cubicTo(c1, c2, p2)
    if closed:
        path.closeSubpath()


def crop_area(dark, w_mm, h_mm, area):
    """0.23.16: la parte dell'immagine dentro `area` = (x0, y0, x1, y1) in mm locali (Y su), allineata ai pixel.
    -> (ritaglio, x0, y0, larghezza, altezza) in mm, oppure None se la zona è vuota o fuori dall'immagine."""
    H0, W0 = dark.shape
    pxx, pxy = W0 / max(w_mm, 1e-6), H0 / max(h_mm, 1e-6)
    x0, x1 = sorted((float(area[0]), float(area[2])))
    y0, y1 = sorted((float(area[1]), float(area[3])))
    c0, c1 = max(0, int(np.floor(x0 * pxx))), min(W0, int(np.ceil(x1 * pxx)))
    r0, r1 = max(0, int(np.floor((h_mm - y1) * pxy))), min(H0, int(np.ceil((h_mm - y0) * pxy)))
    if c1 - c0 < 2 or r1 - r0 < 2:
        return None
    return dark[r0:r1, c0:c1], c0 / pxx, h_mm - r1 / pxy, (c1 - c0) / pxx, (r1 - r0) / pxy


def trace(dark, w_mm, h_mm, mode="outline", threshold=None, invert=False, detail=0.5, smooth=0.5,
          min_size_mm=0.3, corner_deg=55.0, area=None):
    """Immagine (scuro 0..1) -> QPainterPath in coordinate locali dell'immagine (mm, Y su).

    detail 0..1: quanto seguire i dettagli. Contorno (0.23.17): scarto massimo delle curve dal bordo letto
    nell'immagine, da 0,3 mm a 0,015 mm (0,06 mm a 0,6); linea centrale: tolleranza da 0,4 a 0,02 mm;
    smooth 0..1: quanto lisciare le piccole irregolarità del bordo (fra uno spigolo e l'altro: gli spigoli restano);
    min_size_mm: contorno: le macchie e i forellini con area sotto min_size_mm² si ignorano (i tratti sottili
    restano); linea centrale: macchie e tratti più piccoli vengono ignorati.
    area (0.23.16): (x0, y0, x1, y1) in mm locali: si vettorizza solo quella zona (soglia automatica calcolata lì,
    e senza rimpicciolire tutta la foto: più dettaglio), con i tracciati al loro posto nell'immagine.
    Ritorna (path, info) con info = dict(threshold, curves, nodes)."""
    if area is not None:
        cut = crop_area(dark, w_mm, h_mm, area)
        if cut is None:
            return QPainterPath(), {"threshold": 0.5 if threshold is None else threshold, "curves": 0, "nodes": 0,
                                    "scale": 1.0}
        sub, ox, oy, cw, ch = cut
        path, info = trace(sub, cw, ch, mode, threshold, invert, detail, smooth, min_size_mm, corner_deg)
        return path.translated(ox, oy), info
    H0, W0 = dark.shape
    px_mm = W0 / max(w_mm, 1e-6)
    img, k = prepare(dark, px_mm)
    H, W = img.shape
    pxmm = W / w_mm
    t = otsu(img) if threshold is None else threshold
    tol_mm = 0.4 * (1 - detail) + 0.02 * detail
    tol_px = max(0.25, tol_mm * pxmm)
    smooth_px = smooth * 0.08 * pxmm
    sx, sy = w_mm / W, h_mm / H
    path = QPainterPath()
    nodes = 0
    if mode != "centerline":
        # 0.23.17: bordo al sotto-pixel, macchie tolte per area, spigoli veri, curve adattate (vedi in testa al file)
        tol_px = max(0.12, (0.30 * (1 - detail) ** 2 + 0.015) * pxmm)
        loops = contours_subpixel((1.0 - img) if invert else img, (1.0 - t) if invert else t)
        min_area = (min_size_mm * pxmm) ** 2
        curves = 0

        def at(p_):
            return QPointF((float(p_[0]) + 0.5) * sx, h_mm - (float(p_[1]) + 0.5) * sy)

        for lp in loops:
            if abs(_area(lp)) < max(min_area, 0.5):
                continue
            start, segs = fit_outline(lp, tol_px, corner_deg, smooth * 1.2 * max(k, 1.0), max(k, 1.0))
            if len(segs) < 2:
                continue
            path.moveTo(at(start))
            for c1, c2, end in segs:
                if c1 is None:
                    path.lineTo(at(end))
                else:
                    path.cubicTo(at(c1), at(c2), at(end))
            path.closeSubpath()
            curves += 1
            nodes += len(segs)
        return path, {"threshold": t, "curves": curves, "nodes": nodes, "scale": k}
    mask = mask_of(img, t, invert, despeckle_px=int(round(min_size_mm * 0.25 * pxmm)) if min_size_mm > 0 else 0)
    items = centerlines(mask, tol_px, min_len_px=max(2.0, min_size_mm * 2 * pxmm), smooth_px=smooth_px)
    for pts, closed in items:
        mm = np.empty_like(pts)
        mm[:, 0] = (pts[:, 0] + 0.5) * sx
        mm[:, 1] = h_mm - (pts[:, 1] + 0.5) * sy
        if closed and len(mm) > 2 and np.hypot(*(mm[0] - mm[-1])) < 1e-6:
            mm = mm[:-1]
        _bezier_path(path, mm, closed, corner_deg)
        nodes += len(mm)
    return path, {"threshold": t, "curves": len(items), "nodes": nodes, "scale": k}
