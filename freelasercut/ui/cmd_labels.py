# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Aiuto → Mostra i nomi sotto i comandi: sotto ogni icona delle barre compare un nome corto, piccolo,
nella lingua scelta. Spento di partenza; la scelta si ricorda."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QToolBar, QToolButton
from freelasercut import fontscale  # noqa: E402


FONT_PX = 9  # appena leggibile su un monitor 1920 × 1080


LANGS = ("it", "en", "es", "fr", "pt", "de", "pl", "ru")  # 0.23.18: polacco e russo
# azione: nomi corti nelle lingue di FreeLaserCut (non passano da tr: lo stesso parola qui deve poter essere
# più corta che nei menu, dove c'è posto)
SHORT = {
    "new": ("Nuovo", "New", "Nuevo", "Nouveau", "Novo", "Neu", "Nowy", "Новый"),
    "open": ("Apri", "Open", "Abrir", "Ouvrir", "Abrir", "Öffnen", "Otwórz", "Открыть"),
    "save": ("Salva", "Save", "Guardar", "Enreg.", "Salvar", "Sichern", "Zapisz", "Сохранить"),
    "import": ("Importa", "Import", "Importar", "Importer", "Importar", "Import", "Importuj", "Импорт"),
    "undo": ("Annulla", "Undo", "Deshac.", "Annuler", "Desfazer", "Rückg.", "Cofnij", "Отменить"),
    "redo": ("Rifai", "Redo", "Rehacer", "Rétablir", "Refazer", "Wiederh.", "Ponów", "Повтор"),
    "cut": ("Taglia", "Cut", "Cortar", "Couper", "Recortar", "Ausschn.", "Wytnij", "Вырезать"),
    "copy": ("Copia", "Copy", "Copiar", "Copier", "Copiar", "Kopie", "Kopiuj", "Копировать"),
    "paste": ("Incolla", "Paste", "Pegar", "Coller", "Colar", "Einfügen", "Wklej", "Вставить"),
    "delete": ("Elimina", "Delete", "Borrar", "Suppr.", "Excluir", "Löschen", "Usuń", "Удалить"),
    "duplicate": ("Duplica", "Duplicate", "Duplicar", "Dupliquer", "Duplicar", "Duplikat", "Duplikuj", "Дубль"),
    "group": ("Gruppo", "Group", "Agrupar", "Grouper", "Agrupar", "Gruppe", "Grupuj", "Группа"),
    "ungroup": ("Separa", "Ungroup", "Desagr.", "Dégroup.", "Desagr.", "Auflösen", "Rozgrupuj", "Разгрупп."),
    "weld": ("Fondi", "Weld", "Soldar", "Souder", "Soldar", "Schweiß.", "Połącz", "Объед."),
    "union": ("Unione", "Union", "Unión", "Union", "União", "Vereinen", "Suma", "Объедин."),
    "difference": ("Sottrai", "Subtract", "Restar", "Soustr.", "Subtrair", "Abziehen", "Różnica", "Вычесть"),
    "intersection": ("Interseca", "Intersect", "Intersec.", "Intersec.", "Interseç.", "Schnittm.", "Wspólna", "Пересеч."),
    "xor": ("Esclusione", "Exclude", "Excluir", "Exclure", "Excluir", "Ausschluss", "Wyklucz", "Исключ."),
    "flip_h": ("Rifletti↔", "Flip↔", "Espejo↔", "Miroir↔", "Espelho↔", "Spieg.↔", "Odbij↔", "Отразить↔"),
    "flip_v": ("Rifletti↕", "Flip↕", "Espejo↕", "Miroir↕", "Espelho↕", "Spieg.↕", "Odbij↕", "Отразить↕"),
    "rot_ccw": ("Ruota⟲", "Rotate⟲", "Girar⟲", "Rot.⟲", "Girar⟲", "Dreh.⟲", "Obróć⟲", "Повернуть⟲"),
    "rot_cw": ("Ruota⟳", "Rotate⟳", "Girar⟳", "Rot.⟳", "Girar⟳", "Dreh.⟳", "Obróć⟳", "Повернуть⟳"),
    "align_left": ("Sinistra", "Left", "Izq.", "Gauche", "Esq.", "Links", "Lewo", "Влево"),
    "align_hcenter": ("Centro↔", "Center↔", "Centro↔", "Centre↔", "Centro↔", "Mitte↔", "Środek↔", "Центр↔"),
    "align_right": ("Destra", "Right", "Der.", "Droite", "Dir.", "Rechts", "Prawo", "Вправо"),
    "align_top": ("Alto", "Top", "Arriba", "Haut", "Topo", "Oben", "Góra", "Вверх"),
    "align_vcenter": ("Centro↕", "Center↕", "Centro↕", "Centre↕", "Centro↕", "Mitte↕", "Środek↕", "Центр↕"),
    "align_bottom": ("Basso", "Bottom", "Abajo", "Bas", "Base", "Unten", "Dół", "Вниз"),
    "align_center": ("Centra", "Center", "Centrar", "Centrer", "Centrar", "Zentrieren", "Wyśrodkuj", "Центр"),
    "dist_h": ("Distr.↔", "Distr.↔", "Distr.↔", "Rép.↔", "Distr.↔", "Vert.↔", "Rozm.↔", "Распр.↔"),
    "dist_v": ("Distr.↕", "Distr.↕", "Distr.↕", "Rép.↕", "Distr.↕", "Vert.↕", "Rozm.↕", "Распр.↕"),
    "nest": ("Nesting", "Nesting", "Nesting", "Nesting", "Nesting", "Nesting", "Nesting", "Раскрой"),
    "offset": ("Offset", "Offset", "Offset", "Décal.", "Offset", "Versatz", "Offset", "Смещ."),
    "simplify": ("Semplif.", "Simplify", "Simplif.", "Simplif.", "Simplif.", "Vereinf.", "Uprość", "Упрощ."),
    "grid_array": ("Griglia", "Grid", "Rejilla", "Grille", "Grade", "Raster", "Siatka", "Сетка"),
    "circ_array": ("Cerchio", "Circular", "Circular", "Cercle", "Circular", "Kreis", "Okrąg", "Круг"),
    "along_path": ("Su tracciato", "On path", "En trazo", "Sur tracé", "No traço", "Auf Pfad", "Na ścieżce", "По пути"),
    "to_path": ("Converti", "Convert", "Convertir", "Convertir", "Converter", "Umwandeln", "Konwertuj", "В контур"),
    "zoom_in": ("Zoom+", "Zoom+", "Zoom+", "Zoom+", "Zoom+", "Zoom+", "Zoom+", "Zoom+"),
    "zoom_out": ("Zoom−", "Zoom−", "Zoom−", "Zoom−", "Zoom−", "Zoom−", "Zoom−", "Zoom−"),
    "fit": ("Adatta", "Fit", "Ajustar", "Ajuster", "Ajustar", "Alles", "Dopasuj", "Вписать"),
    "fit_sel": ("Su selez.", "To sel.", "A selec.", "Sur sél.", "Na sel.", "Auf Ausw.", "Do zazn.", "К выдел."),
    "preview": ("Anteprima", "Preview", "Vista", "Aperçu", "Prévia", "Vorschau", "Podgląd", "Просмотр"),
    "trace": ("Vettori", "Trace", "Vector.", "Vector.", "Vetor.", "Vektor.", "Wektory", "Вектор"),
    "photo": ("Foto", "Photo", "Foto", "Photo", "Foto", "Foto", "Zdjęcie", "Фото"),
    "exact_shape": ("Misure", "Exact", "Medidas", "Mesures", "Medidas", "Maße", "Wymiary", "Размеры"),
    "code": ("Codici", "Codes", "Códigos", "Codes", "Códigos", "Codes", "Kody", "Коды"),
    "text_path": ("Testo curvo", "Curved text", "Texto curvo", "Texte courbe", "Texto curvo", "Bogentext", "Tekst krzywy", "По кривой"),
    "puzzle": ("Puzzle", "Puzzle", "Puzle", "Puzzle", "Quebra-cab.", "Puzzle", "Puzzle", "Пазл"),
    "sculpt": ("Scultura", "Sculpture", "Escultura", "Sculpture", "Escultura", "Skulptur", "Rzeźba", "Скульпт."),
    "cook": ("Cucina", "Cook", "Cocina", "Cuisine", "Cozinha", "Kochen", "Kuchnia", "Готовка"),
    "variables": ("Variabili", "Variables", "Variables", "Variables", "Variáveis", "Variablen", "Zmienne", "Переменные"),
    "materials": ("Materiali", "Materials", "Mater.", "Matér.", "Materiais", "Material", "Materiały", "Материалы"),
    "material_test": ("Test", "Test", "Prueba", "Test", "Teste", "Test", "Test", "Тест"),
    "taratura": ("Tara", "Calibrate", "Calibrar", "Étalonner", "Calibrar", "Kalibr.", "Kalibruj", "Калибр."),
    "learned": ("Imparati", "Learned", "Aprendidos", "Appris", "Aprendidos", "Gelernt", "Wyuczone", "Изучено"),
    "identify": ("Riconosci", "Identify", "Detectar", "Identif.", "Detectar", "Erkenn.", "Wykryj", "Опозн."),
    "help_mode": ("Guida", "Help", "Ayuda", "Aide", "Ajuda", "Hilfe", "Pomoc", "Справка"),
    "select": ("Seleziona", "Select", "Selecc.", "Sélection", "Selec.", "Auswahl", "Zaznacz", "Выделить"),
    "nodes": ("Nodi", "Nodes", "Nodos", "Nœuds", "Nós", "Knoten", "Węzły", "Узлы"),
    "trim": ("Forbici", "Trim", "Recortar", "Ajuster", "Aparar", "Zuschn.", "Przytnij", "Обрезка"),
    "line": ("Linea", "Line", "Línea", "Ligne", "Linha", "Linie", "Linia", "Линия"),
    "freehand": ("Mano lib.", "Freehand", "A mano", "À main", "À mão", "Freihand", "Odręcznie", "От руки"),
    "rect": ("Rettangolo", "Rectangle", "Rectáng.", "Rectangle", "Retâng.", "Rechteck", "Prostokąt", "Прямоуг."),
    "ellipse": ("Ellisse", "Ellipse", "Elipse", "Ellipse", "Elipse", "Ellipse", "Elipsa", "Эллипс"),
    "polygon": ("Poligono", "Polygon", "Polígono", "Polygone", "Polígono", "Polygon", "Wielokąt", "Многоуг."),
    "star": ("Stella", "Star", "Estrella", "Étoile", "Estrela", "Stern", "Gwiazda", "Звезда"),
    "special": ("Forme", "Shapes", "Formas", "Formes", "Formas", "Formen", "Kształty", "Формы"),
    "text": ("Testo", "Text", "Texto", "Texte", "Texto", "Text", "Tekst", "Текст"),
    "measure": ("Misura", "Measure", "Medir", "Mesurer", "Medir", "Messen", "Pomiar", "Замер"),
    "position": ("Vai qui", "Go here", "Ir aquí", "Aller ici", "Ir aqui", "Hierhin", "Jedź tutaj", "Сюда"),
    "frame": ("Contorno", "Frame", "Contorno", "Contour", "Contorno", "Rahmen", "Obrys", "Контур"),
    "verify": ("Verifica", "Check", "Verificar", "Vérifier", "Verificar", "Prüfen", "Sprawdź", "Проверить"),
    "start": ("Avvia", "Start", "Iniciar", "Démarrer", "Iniciar", "Start", "Uruchom", "Запуск"),
    "pause": ("Pausa", "Pause", "Pausa", "Pause", "Pausa", "Pause", "Pauza", "Пауза"),
    "stop": ("Stop", "Stop", "Stop", "Stop", "Parar", "Stopp", "Stop", "Стоп"),
    "home": ("Homing", "Homing", "Homing", "Homing", "Homing", "Referenz", "Bazowanie", "Возврат"),
    "connect": ("Connetti", "Connect", "Conectar", "Connecter", "Conectar", "Verbinden", "Połącz", "Подкл."),
    "fire_guard": ("Fiamme", "Flames", "Llamas", "Flammes", "Chamas", "Flammen", "Płomienie", "Пламя"),
    "hours": ("Ore laser", "Laser hours", "Horas láser", "Heures laser", "Horas laser", "Laserstunden", "Godz. lasera", "Часы"),  # 0.23.15
    "phone": ("Telefono", "Phone", "Teléfono", "Téléphone", "Celular", "Telefon", "Telefon", "Телефон"),
    "makerhub_site": ("MakerHub", "MakerHub", "MakerHub", "MakerHub", "MakerHub", "MakerHub", "MakerHub", "MakerHub"),  # 0.19.2: nella barra di sinistra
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
