# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Aiuto → Mostra i nomi sotto i comandi: sotto ogni icona delle barre compare un nome corto, piccolo,
nella lingua scelta. Spento di partenza; la scelta si ricorda."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QToolBar, QToolButton
from freelasercut import fontscale  # noqa: E402


FONT_PX = 9  # appena leggibile su un monitor 1920 × 1080


LANGS = ("it", "en", "es", "fr", "pt", "de", "pl")  # 0.23.18: polacco (traduzione di pawliklk-cmyk)
# azione: nomi corti nelle lingue di FreeLaserCut (non passano da tr: lo stesso parola qui deve poter essere
# più corta che nei menu, dove c'è posto)
SHORT = {
    "new": ("Nuovo", "New", "Nuevo", "Nouveau", "Novo", "Neu", "Nowy"),
    "open": ("Apri", "Open", "Abrir", "Ouvrir", "Abrir", "Öffnen", "Otwórz"),
    "save": ("Salva", "Save", "Guardar", "Enreg.", "Salvar", "Sichern", "Zapisz"),
    "import": ("Importa", "Import", "Importar", "Importer", "Importar", "Import", "Importuj"),
    "undo": ("Annulla", "Undo", "Deshac.", "Annuler", "Desfazer", "Rückg.", "Cofnij"),
    "redo": ("Rifai", "Redo", "Rehacer", "Rétablir", "Refazer", "Wiederh.", "Ponów"),
    "cut": ("Taglia", "Cut", "Cortar", "Couper", "Recortar", "Ausschn.", "Wytnij"),
    "copy": ("Copia", "Copy", "Copiar", "Copier", "Copiar", "Kopie", "Kopiuj"),
    "paste": ("Incolla", "Paste", "Pegar", "Coller", "Colar", "Einfügen", "Wklej"),
    "delete": ("Elimina", "Delete", "Borrar", "Suppr.", "Excluir", "Löschen", "Usuń"),
    "duplicate": ("Duplica", "Duplicate", "Duplicar", "Dupliquer", "Duplicar", "Duplikat", "Duplikuj"),
    "group": ("Gruppo", "Group", "Agrupar", "Grouper", "Agrupar", "Gruppe", "Grupuj"),
    "ungroup": ("Separa", "Ungroup", "Desagr.", "Dégroup.", "Desagr.", "Auflösen", "Rozgrupuj"),
    "weld": ("Fondi", "Weld", "Soldar", "Souder", "Soldar", "Schweiß.", "Połącz"),
    "union": ("Unione", "Union", "Unión", "Union", "União", "Vereinen", "Suma"),
    "difference": ("Sottrai", "Subtract", "Restar", "Soustr.", "Subtrair", "Abziehen", "Różnica"),
    "intersection": ("Interseca", "Intersect", "Intersec.", "Intersec.", "Interseç.", "Schnittm.", "Wspólna"),
    "xor": ("Esclusione", "Exclude", "Excluir", "Exclure", "Excluir", "Ausschluss", "Wyklucz"),
    "flip_h": ("Rifletti↔", "Flip↔", "Espejo↔", "Miroir↔", "Espelho↔", "Spieg.↔", "Odbij↔"),
    "flip_v": ("Rifletti↕", "Flip↕", "Espejo↕", "Miroir↕", "Espelho↕", "Spieg.↕", "Odbij↕"),
    "rot_ccw": ("Ruota⟲", "Rotate⟲", "Girar⟲", "Rot.⟲", "Girar⟲", "Dreh.⟲", "Obróć⟲"),
    "rot_cw": ("Ruota⟳", "Rotate⟳", "Girar⟳", "Rot.⟳", "Girar⟳", "Dreh.⟳", "Obróć⟳"),
    "align_left": ("Sinistra", "Left", "Izq.", "Gauche", "Esq.", "Links", "Lewo"),
    "align_hcenter": ("Centro↔", "Center↔", "Centro↔", "Centre↔", "Centro↔", "Mitte↔", "Środek↔"),
    "align_right": ("Destra", "Right", "Der.", "Droite", "Dir.", "Rechts", "Prawo"),
    "align_top": ("Alto", "Top", "Arriba", "Haut", "Topo", "Oben", "Góra"),
    "align_vcenter": ("Centro↕", "Center↕", "Centro↕", "Centre↕", "Centro↕", "Mitte↕", "Środek↕"),
    "align_bottom": ("Basso", "Bottom", "Abajo", "Bas", "Base", "Unten", "Dół"),
    "align_center": ("Centra", "Center", "Centrar", "Centrer", "Centrar", "Zentrieren", "Wyśrodkuj"),
    "dist_h": ("Distr.↔", "Distr.↔", "Distr.↔", "Rép.↔", "Distr.↔", "Vert.↔", "Rozm.↔"),
    "dist_v": ("Distr.↕", "Distr.↕", "Distr.↕", "Rép.↕", "Distr.↕", "Vert.↕", "Rozm.↕"),
    "nest": ("Nesting", "Nesting", "Nesting", "Nesting", "Nesting", "Nesting", "Nesting"),
    "offset": ("Offset", "Offset", "Offset", "Décal.", "Offset", "Versatz", "Offset"),
    "simplify": ("Semplif.", "Simplify", "Simplif.", "Simplif.", "Simplif.", "Vereinf.", "Uprość"),
    "grid_array": ("Griglia", "Grid", "Rejilla", "Grille", "Grade", "Raster", "Siatka"),
    "circ_array": ("Cerchio", "Circular", "Circular", "Cercle", "Circular", "Kreis", "Okrąg"),
    "along_path": ("Su tracciato", "On path", "En trazo", "Sur tracé", "No traço", "Auf Pfad", "Na ścieżce"),
    "to_path": ("Converti", "Convert", "Convertir", "Convertir", "Converter", "Umwandeln", "Konwertuj"),
    "zoom_in": ("Zoom+", "Zoom+", "Zoom+", "Zoom+", "Zoom+", "Zoom+", "Zoom+"),
    "zoom_out": ("Zoom−", "Zoom−", "Zoom−", "Zoom−", "Zoom−", "Zoom−", "Zoom−"),
    "fit": ("Adatta", "Fit", "Ajustar", "Ajuster", "Ajustar", "Alles", "Dopasuj"),
    "fit_sel": ("Su selez.", "To sel.", "A selec.", "Sur sél.", "Na sel.", "Auf Ausw.", "Do zazn."),
    "preview": ("Anteprima", "Preview", "Vista", "Aperçu", "Prévia", "Vorschau", "Podgląd"),
    "trace": ("Vettori", "Trace", "Vector.", "Vector.", "Vetor.", "Vektor.", "Wektory"),
    "photo": ("Foto", "Photo", "Foto", "Photo", "Foto", "Foto", "Zdjęcie"),
    "exact_shape": ("Misure", "Exact", "Medidas", "Mesures", "Medidas", "Maße", "Wymiary"),
    "code": ("Codici", "Codes", "Códigos", "Codes", "Códigos", "Codes", "Kody"),
    "text_path": ("Testo curvo", "Curved text", "Texto curvo", "Texte courbe", "Texto curvo", "Bogentext", "Tekst krzywy"),
    "puzzle": ("Puzzle", "Puzzle", "Puzle", "Puzzle", "Quebra-cab.", "Puzzle", "Puzzle"),
    "sculpt": ("Scultura", "Sculpture", "Escultura", "Sculpture", "Escultura", "Skulptur", "Rzeźba"),
    "cook": ("Cucina", "Cook", "Cocina", "Cuisine", "Cozinha", "Kochen", "Kuchnia"),
    "variables": ("Variabili", "Variables", "Variables", "Variables", "Variáveis", "Variablen", "Zmienne"),
    "materials": ("Materiali", "Materials", "Mater.", "Matér.", "Materiais", "Material", "Materiały"),
    "material_test": ("Test", "Test", "Prueba", "Test", "Teste", "Test", "Test"),
    "taratura": ("Tara", "Calibrate", "Calibrar", "Étalonner", "Calibrar", "Kalibr.", "Kalibruj"),
    "learned": ("Imparati", "Learned", "Aprendidos", "Appris", "Aprendidos", "Gelernt", "Wyuczone"),
    "identify": ("Riconosci", "Identify", "Detectar", "Identif.", "Detectar", "Erkenn.", "Wykryj"),
    "help_mode": ("Guida", "Help", "Ayuda", "Aide", "Ajuda", "Hilfe", "Pomoc"),
    "select": ("Seleziona", "Select", "Selecc.", "Sélection", "Selec.", "Auswahl", "Zaznacz"),
    "nodes": ("Nodi", "Nodes", "Nodos", "Nœuds", "Nós", "Knoten", "Węzły"),
    "trim": ("Forbici", "Trim", "Recortar", "Ajuster", "Aparar", "Zuschn.", "Przytnij"),
    "line": ("Linea", "Line", "Línea", "Ligne", "Linha", "Linie", "Linia"),
    "freehand": ("Mano lib.", "Freehand", "A mano", "À main", "À mão", "Freihand", "Odręcznie"),
    "rect": ("Rettangolo", "Rectangle", "Rectáng.", "Rectangle", "Retâng.", "Rechteck", "Prostokąt"),
    "ellipse": ("Ellisse", "Ellipse", "Elipse", "Ellipse", "Elipse", "Ellipse", "Elipsa"),
    "polygon": ("Poligono", "Polygon", "Polígono", "Polygone", "Polígono", "Polygon", "Wielokąt"),
    "star": ("Stella", "Star", "Estrella", "Étoile", "Estrela", "Stern", "Gwiazda"),
    "special": ("Forme", "Shapes", "Formas", "Formes", "Formas", "Formen", "Kształty"),
    "text": ("Testo", "Text", "Texto", "Texte", "Texto", "Text", "Tekst"),
    "measure": ("Misura", "Measure", "Medir", "Mesurer", "Medir", "Messen", "Pomiar"),
    "position": ("Vai qui", "Go here", "Ir aquí", "Aller ici", "Ir aqui", "Hierhin", "Jedź tutaj"),
    "frame": ("Contorno", "Frame", "Contorno", "Contour", "Contorno", "Rahmen", "Obrys"),
    "verify": ("Verifica", "Check", "Verificar", "Vérifier", "Verificar", "Prüfen", "Sprawdź"),
    "start": ("Avvia", "Start", "Iniciar", "Démarrer", "Iniciar", "Start", "Uruchom"),
    "pause": ("Pausa", "Pause", "Pausa", "Pause", "Pausa", "Pause", "Pauza"),
    "stop": ("Stop", "Stop", "Stop", "Stop", "Parar", "Stopp", "Stop"),
    "home": ("Homing", "Homing", "Homing", "Homing", "Homing", "Referenz", "Bazowanie"),
    "connect": ("Connetti", "Connect", "Conectar", "Connecter", "Conectar", "Verbinden", "Połącz"),
    "fire_guard": ("Fiamme", "Flames", "Llamas", "Flammes", "Chamas", "Flammen", "Płomienie"),
    "hours": ("Ore laser", "Laser hours", "Horas láser", "Heures laser", "Horas laser", "Laserstunden", "Godz. lasera"),  # 0.23.15
    "phone": ("Telefono", "Phone", "Teléfono", "Téléphone", "Celular", "Telefon", "Telefon"),
    "makerhub_site": ("MakerHub", "MakerHub", "MakerHub", "MakerHub", "MakerHub", "MakerHub", "MakerHub"),  # 0.19.2: nella barra di sinistra
}


def short_names(lang=None):
    """Nomi corti per le icone nella lingua scelta (al massimo una decina di lettere)."""
    from freelasercut import i18n

    lang = lang or i18n.language()
    i = LANGS.index(lang) if lang in LANGS else 1
    return {k: v[i] for k, v in SHORT.items()}


def _keys(win):
    out = {}
    for k, a in getattr(win, "acts", {}).items():
        out[a] = k
    for k, a in getattr(win, "tool_actions", {}).items():
        out[a] = k
    return out


def label_actions(win):
    """Dà a ogni azione con icona il suo nome corto (iconText): lo usano solo i pulsanti con il testo sotto."""
    names = short_names()
    for a, k in _keys(win).items():
        if k in names:
            a.setIconText(names[k])


def _buttons(win):
    """Pulsanti a sola icona delle barre (Classica) e del Banco, con la loro azione."""
    seen = []
    for tb in win.findChildren(QToolBar):
        if tb is getattr(win, "numeric", None) or tb is getattr(win, "palette", None):
            continue
        for a in tb.actions():
            w = tb.widgetForAction(a)
            if isinstance(w, QToolButton) and not a.isSeparator() and not a.icon().isNull():
                seen.append(w)
    for b in win.findChildren(QToolButton):
        if b in seen or b.objectName() not in ("bcTool",):
            continue
        a = b.defaultAction()
        if a is not None and not a.icon().isNull():
            seen.append(b)
    return seen


def apply(win, on):
    label_actions(win)
    sheet = fontscale.css(f"QToolButton {{ font-size: {FONT_PX}px; padding: 1px 0px 0px 0px; margin: 0px; }}")
    for tb in win.findChildren(QToolBar):
        if tb is getattr(win, "numeric", None) or tb is getattr(win, "palette", None) or tb.objectName() == "bcTopBar":
            continue
        if tb.property("flc_lbl_style") is None:
            tb.setProperty("flc_lbl_style", int(tb.toolButtonStyle().value))
            tb.setProperty("flc_lbl_sheet", tb.styleSheet())
        if on:
            tb.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            tb.setStyleSheet((tb.property("flc_lbl_sheet") or "") + sheet + " QToolBar { spacing: 0px; } QToolBar::separator:horizontal { width: 1px; margin: 4px 2px; } QToolBar::separator:vertical { height: 1px; margin: 2px 4px; }")
        else:
            tb.setToolButtonStyle(Qt.ToolButtonStyle(int(tb.property("flc_lbl_style"))))
            tb.setStyleSheet(tb.property("flc_lbl_sheet") or "")
    for b in _buttons(win):
        if isinstance(b.parent(), QToolBar):
            continue
        if b.property("flc_lbl_style") is None:
            b.setProperty("flc_lbl_style", int(b.toolButtonStyle().value))
            b.setProperty("flc_lbl_sheet", b.styleSheet())
        if on:
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            extra = (" QToolButton { min-width: 40px; max-width: 76px; min-height: 44px; max-height: 44px; "
                     "padding: 2px 3px 1px 3px; }") if b.objectName() == "bcTool" else ""
            b.setStyleSheet((b.property("flc_lbl_sheet") or "") + sheet + extra)
        else:
            b.setToolButtonStyle(Qt.ToolButtonStyle(int(b.property("flc_lbl_style"))))
            b.setStyleSheet(b.property("flc_lbl_sheet") or "")
        b.adjustSize()
    banco = getattr(win, "banco", None)
    if banco is not None:
        for name in ("island", "view_box"):
            w = getattr(banco, name, None)
            if w is not None:
                w.adjustSize()
        if hasattr(banco, "relayout"):
            banco.relayout()
