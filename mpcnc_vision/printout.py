"""Printable A4 PDF with everything needed at the machine: explanation, checklist, chessboard, markers."""
from PySide6.QtCore import QMarginsF, QRectF, Qt
from PySide6.QtGui import QFont, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen

from .i18n import tr
from .vision import CROSS_ARM, CROSS_CENTER, CROSS_LINE_MM, SIZE, marker_tile

SETUP_MARKER = 999
DPI = 600
PAGE_W, PAGE_H = 210.0, 297.0
LEFT = 18.0


class Sheet:
    def __init__(self, path):
        self.writer = QPdfWriter(str(path))
        self.writer.setResolution(DPI)
        self.writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
                                              QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter))
        self.writer.setTitle(tr("MPCNC Vision Control · Druckvorlagen"))
        self.painter = QPainter(self.writer)
        self.y = 0.0

    @staticmethod
    def px(mm):
        return mm * DPI / 25.4

    def rect(self, x, y, w, h):
        return QRectF(self.px(x), self.px(y), self.px(w), self.px(h))

    def new_page(self):
        self.writer.newPage()
        self.y = 0.0

    def text(self, value, size=10.5, bold=False, gap=2.0, width=PAGE_W - 2*LEFT):
        font = QFont("Arial")
        font.setPointSizeF(size)
        font.setBold(bold)
        self.painter.setFont(font)
        bounds = self.painter.boundingRect(self.rect(LEFT, self.y, width, 200),
                                           int(Qt.TextFlag.TextWordWrap), value)
        self.painter.drawText(bounds, int(Qt.TextFlag.TextWordWrap), value)
        self.y += bounds.height() * 25.4 / DPI + gap

    def heading(self, value, page_label):
        self.y = 16.0
        self.text(value, 17, True, 1.5)
        self.text(page_label, 9, False, 5)

    def line(self, x1, y1, x2, y2, width_mm=0.3, dashed=False):
        pen = QPen(Qt.GlobalColor.black)
        pen.setWidthF(self.px(width_mm))
        if dashed:
            pen.setStyle(Qt.PenStyle.DashLine)
        self.painter.setPen(pen)
        self.painter.drawLine(self.rect(x1, y1, 0, 0).topLeft(), self.rect(x2, y2, 0, 0).topLeft())

    def scale_bar(self, x, y, length=100.0):
        """Ruler with mm ticks. Measures exactly `length` mm when printed at 100 %."""
        self.line(x, y, x + length, y, 0.35)
        for mm in range(int(length) + 1):
            tick = 4 if mm % 10 == 0 else (2.5 if mm % 5 == 0 else 1.5)
            self.line(x + mm, y, x + mm, y - tick, 0.15)
        font = QFont("Arial")
        font.setPointSizeF(8)
        self.painter.setFont(font)
        self.painter.drawText(self.rect(x, y + 1, length, 5), int(Qt.AlignmentFlag.AlignCenter),
                              tr("Kontrollmaß {:.0f} mm · muss beim Nachmessen genau {:.0f} mm sein").format(
                                 length, length))

    def marker(self, marker_id, x, y, code_mm, caption, side=None):
        tile = marker_tile(marker_id, True, cross=False)
        h, w = tile.shape
        image = QImage(tile.data, w, h, tile.strides[0], QImage.Format.Format_Grayscale8).copy()
        scale = code_mm / SIZE
        width, height = w * scale, h * scale
        self.painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        self.painter.drawImage(self.rect(x, y, width, height), image)
        # Fine crosshair as a vector line: the camera measures it, the centring tip is set onto it.
        cx, cy = x + (CROSS_CENTER[0] + 20) * scale, y + (CROSS_CENTER[1] + 20) * scale
        arm = CROSS_ARM * scale
        pen = QPen(Qt.GlobalColor.black)
        pen.setWidthF(self.px(CROSS_LINE_MM))
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        self.painter.setPen(pen)
        self.painter.drawLine(self.rect(cx - arm, cy, 0, 0).topLeft(), self.rect(cx + arm, cy, 0, 0).topLeft())
        self.painter.drawLine(self.rect(cx, cy - arm, 0, 0).topLeft(), self.rect(cx, cy + arm, 0, 0).topLeft())
        for x1, y1, x2, y2 in ((x, y, x + width, y), (x + width, y, x + width, y + height),
                               (x + width, y + height, x, y + height), (x, y + height, x, y)):
            self.line(x1, y1, x2, y2, 0.15, dashed=True)
        font = QFont("Arial")
        font.setPointSizeF(10)
        font.setBold(True)
        self.painter.setFont(font)
        if side is None:
            self.painter.drawText(self.rect(x - 5, y + height + 1.5, width + 10, 6),
                                  int(Qt.AlignmentFlag.AlignCenter), caption)
        else:
            left = x + width + 1.5 if side == "right" else x - 11.5
            align = Qt.AlignmentFlag.AlignLeft if side == "right" else Qt.AlignmentFlag.AlignRight
            self.painter.drawText(self.rect(left, y + height - 8, 10, 6), int(align | Qt.AlignmentFlag.AlignVCenter),
                                  caption)
        return width, height

    def chessboard(self, x, y, per_row, per_column, square):
        self.painter.setPen(Qt.PenStyle.NoPen)
        self.painter.setBrush(Qt.GlobalColor.black)
        for r in range(per_column + 1):
            for c in range(per_row + 1):
                if (r + c) % 2 == 0:
                    self.painter.drawRect(self.rect(x + c*square, y + r*square, square, square))
        self.painter.setBrush(Qt.BrushStyle.NoBrush)

    def finish(self):
        self.painter.end()


TILE_PX = (SIZE + 40, 251)          # precision marker tile in marker pixels
RING_PX = (CROSS_CENTER[0] + 20, CROSS_CENTER[1] + 20)
MARGIN = 6.0


def sheet_layout(width, height, code_mm):
    """Marker tile positions on a workpiece label and the cross centres in label coordinates.

    Drawing positions are top-left corners with y down from the label's top edge. Cross centres
    are carrier coordinates in mm: origin at the label's lower-left corner, x right, y up.
    """
    scale = code_mm / SIZE
    tile_w, tile_h = TILE_PX[0] * scale, TILE_PX[1] * scale
    if width < 2*tile_w + 2*MARGIN + 25 or height < 2*tile_h + 2*MARGIN + 8:
        raise ValueError(tr("Etikett zu klein für {:.0f}-mm-Marker. Mindestens {:.0f} × {:.0f} mm oder kleinere "
                            "Marker.").format(code_mm, 2*tile_w + 2*MARGIN + 25, 2*tile_h + 2*MARGIN + 8))
    if width > PAGE_W - 2*LEFT or height > 215:
        raise ValueError(tr("Etikett passt nicht auf A4 (höchstens {:.0f} × 215 mm)").format(PAGE_W - 2*LEFT))
    tiles = [(MARGIN, MARGIN), (width - MARGIN - tile_w, MARGIN), (MARGIN, height - MARGIN - tile_h)]
    rings = [[x + RING_PX[0]*scale, height - (y + RING_PX[1]*scale)] for x, y in tiles]
    return tiles, rings, (tile_w, tile_h)


def write_print_pack(path, workpiece=None, *, setup_id=SETUP_MARKER, per_row=9, per_column=6, square_mm=15.0):
    """Reference sheet (explanation, chessboard, setup marker) plus an optional workpiece label.

    workpiece: dict with number, name, marker_ids, width, height, code_mm.
    """
    if workpiece is not None:
        ids = workpiece["marker_ids"]
        if len(ids) != 3 or len(set(ids) | {setup_id}) != 4:
            raise ValueError(tr("Drei verschiedene Marker und ein eigener Einrichtmarker nötig"))
        tiles, _, (tile_w, tile_h) = sheet_layout(workpiece["width"], workpiece["height"], workpiece["code_mm"])
    if (per_row + 1) * square_mm > PAGE_W - 2*LEFT or (per_column + 1) * square_mm > 170:
        raise ValueError(tr("Schachbrett passt nicht auf A4. Quadrat kleiner wählen."))
    pages = 4 if workpiece else 3
    sheet = Sheet(path)
    try:
        sheet.heading(tr("MPCNC Vision Control · Druckvorlagen"), tr("Seite 1 von {}").format(pages))
        sheet.text(tr("Drucken"), 12, True)
        sheet.text(tr("Mit „100 %“ bzw. „Tatsächliche Größe“ auf mattes Papier drucken, nicht „An Seite anpassen“. "
                      "Danach das Kontrollmaß unten nachmessen."), gap=4)
        sheet.text(tr("Verwenden"), 12, True)
        steps = (tr("Seite 2: Schachbrett ohne Blasen auf eine ebene, feste Platte kleben. Damit wird unter "
                    "„Kalibrieren“ die Linse vermessen.\nSeite 3: Einrichtmarker ausschneiden und auf den "
                    "Maschinentisch kleben. Damit wird die Lage der Kamera neben der Spindel vermessen."))
        if workpiece:
            steps += (tr("\nSeite 4: Etikett für „{}“ ausschneiden und flach auf die Platte kleben. Alle drei "
                         "Marker müssen sichtbar bleiben.").format(workpiece['name']))
        sheet.text(steps, gap=4)
        sheet.scale_bar(LEFT, PAGE_H - 22)

        sheet.new_page()
        sheet.heading(tr("Schachbrett · Linsenkalibrierung"), tr("Seite 2 von {} · {} × {} innere Ecken · Quadrat "
                                                             "{:.1f} mm").format(
                                                             pages, per_row, per_column, square_mm))
        sheet.text(tr("Auf eine ebene Platte kleben, ein Quadrat nachmessen und das Maß in der App eintragen."), gap=6)
        sheet.chessboard((PAGE_W - (per_row + 1) * square_mm) / 2, sheet.y, per_row, per_column, square_mm)
        sheet.scale_bar(LEFT, PAGE_H - 22)

        sheet.new_page()
        sheet.heading(tr("Einrichtmarker · Kamera zur Spindel einmessen"), tr("Seite 3 von {} · ID {}").format(
                pages, setup_id))
        sheet.text(tr("Fest auf den Maschinentisch kleben. Die Fräserspitze kommt später genau auf die Mitte des "
                      "feinen Kreuzes unter dem Quadrat."), gap=8)
        setup_w = TILE_PX[0] / SIZE * 30
        sheet.marker(setup_id, (PAGE_W - setup_w) / 2, sheet.y, 30, tr("Einrichtmarker · ID {}").format(setup_id))
        sheet.scale_bar(LEFT, PAGE_H - 22)

        if workpiece:
            sheet.new_page()
            width, height = workpiece["width"], workpiece["height"]
            sheet.heading(tr("Werkstück-Etikett · {}").format(workpiece['name']),
                          tr("Seite 4 von 4 · {:.0f} × {:.0f} mm · Marker A {}, B {}, C {}").format(
                             width, height, ids[0], ids[1], ids[2]))
            sheet.text(tr("An der Außenlinie ausschneiden und flach auf die Platte kleben."), gap=6)
            x0, y0 = (PAGE_W - width) / 2, sheet.y
            for x1, y1, x2, y2 in ((x0, y0, x0 + width, y0), (x0 + width, y0, x0 + width, y0 + height),
                                   (x0 + width, y0 + height, x0, y0 + height), (x0, y0 + height, x0, y0)):
                sheet.line(x1, y1, x2, y2, 0.3)
            for (tx, ty), label_text, marker_id, side in zip(tiles, "ABC", ids, ("right", "left", "right")):
                sheet.marker(marker_id, x0 + tx, y0 + ty, workpiece["code_mm"], label_text, side)
            font = QFont("Arial")
            free_left = x0 + MARGIN + tile_w + 4
            free_w = width - 2*(MARGIN + tile_w + 4)
            font.setBold(True)
            font.setPointSizeF(26 if len(str(workpiece["number"])) <= 8 else 18)
            sheet.painter.setFont(font)
            sheet.painter.drawText(sheet.rect(free_left, y0 + MARGIN, free_w, tile_h * .7),
                                   int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap),
                                   str(workpiece["number"]))
            font.setBold(False)
            font.setPointSizeF(10)
            sheet.painter.setFont(font)
            sheet.painter.drawText(sheet.rect(free_left, y0 + MARGIN + tile_h * .7, free_w, tile_h * .3),
                                   int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap),
                                   workpiece["name"] if workpiece["name"] != str(workpiece["number"]) else "")
            info_left = x0 + MARGIN + tile_w + 4
            sheet.painter.drawText(sheet.rect(info_left, y0 + height - MARGIN - 14, width - tile_w - 2*MARGIN - 4, 14),
                                   int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom),
                                   tr("MPCNC Vision · A {} · B {} · C {}\nNullpunkt: ↙ untere linke Ecke dieses "
                                      "Etiketts").format(ids[0], ids[1], ids[2]))
            sheet.scale_bar(LEFT, PAGE_H - 22)
    finally:
        sheet.finish()


CHESSBOARDS = ((7, 5, 10.0), (7, 5, 6.0), (7, 5, 4.0))


def write_chessboards(path, boards=CHESSBOARDS):
    """One A4 page with chessboards in several sizes, for cameras with a small field of view."""
    sheet = Sheet(path)
    try:
        sheet.heading(tr("Schachbrett · Linsenkalibrierung"),
                      tr("A4 · Drucken mit 100 % bzw. „Tatsächliche Größe“, NICHT „An Seite anpassen“"))
        sheet.text(tr("Das größte Brett nehmen, das mit etwas Rand ganz ins Kamerabild passt. Ausschneiden und "
                      "ohne Blasen auf eine feste, ebene Platte kleben. Ein Quadrat nachmessen und das Maß in der "
                      "App eintragen."), 10)
        sheet.y += 8
        sheet.scale_bar(LEFT, sheet.y)
        sheet.y += 16
        for per_row, per_column, square in boards:
            width, height = (per_row + 1) * square, (per_column + 1) * square
            x = (PAGE_W - width) / 2
            sheet.chessboard(x, sheet.y, per_row, per_column, square)
            pen = QPen(Qt.GlobalColor.black)
            pen.setWidthF(sheet.px(0.15))
            pen.setStyle(Qt.PenStyle.DashLine)
            sheet.painter.setPen(pen)
            sheet.painter.drawRect(sheet.rect(x - 4, sheet.y - 4, width + 8, height + 8))
            sheet.y += height + 6
            font = QFont("Arial")
            font.setPointSizeF(10)
            font.setBold(True)
            sheet.painter.setFont(font)
            sheet.painter.drawText(sheet.rect(LEFT, sheet.y, PAGE_W - 2 * LEFT, 6), int(Qt.AlignmentFlag.AlignCenter),
                                   tr("{} × {} innere Ecken · Quadrat {:g} mm · Brett {:g} × {:g} mm").format(
                                      per_row, per_column, square, width, height))
            sheet.y += 14
        if sheet.y > PAGE_H - 10:
            raise ValueError(tr("Schachbretter passen nicht auf eine A4-Seite"))
    finally:
        sheet.finish()


CODES = (6, 7)      # columns and rows of the sheet with single codes


def write_code_sheet(path, numbers, code_mm=16.0):
    """One A4 page with single codes, each as large as a plate cross, to cut out: one per plate."""
    sheet = Sheet(path)
    try:
        sheet.heading(tr("QR-Codes für Platten"),
                      tr("A4 · Drucken mit 100 % bzw. „Tatsächliche Größe“, NICHT „An Seite anpassen“"))
        sheet.text(tr("Einen Code mit seinem weißen Rand ausschneiden und flach auf die Platte kleben, am besten bei "
                      "allen Platten an dieselbe Stelle. Jeden Code nur einmal verwenden. Danach in der App beim "
                      "Einlernen oder nach dem Nullen „QR-Code dazunehmen“."), 10, gap=6)
        columns, rows = CODES
        box = (PAGE_W - 2 * LEFT) / columns
        top = sheet.y
        for index, number in enumerate(numbers[:columns * rows]):
            x, y = LEFT + index % columns * box, top + index // columns * (box + 2)
            tile = marker_tile(number, precision=False)
            height, width = tile.shape
            image = QImage(tile.data, width, height, tile.strides[0], QImage.Format.Format_Grayscale8).copy()
            size = code_mm * width / SIZE
            sheet.painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
            sheet.painter.drawImage(sheet.rect(x + (box - size) / 2, y + 1, size, size), image)
            font = QFont("Arial")
            font.setPointSizeF(9)
            sheet.painter.setFont(font)
            sheet.painter.setPen(Qt.GlobalColor.black)
            sheet.painter.drawText(sheet.rect(x, y + size + 0.5, box, 5), int(Qt.AlignmentFlag.AlignCenter),
                                   tr("Nr. {}").format(number))
            for x1, y1, x2, y2 in ((x, y, x + box, y), (x + box, y, x + box, y + box),
                                   (x + box, y + box, x, y + box), (x, y + box, x, y)):
                sheet.line(x1, y1, x2, y2, 0.15, dashed=True)
        if top + rows * (box + 2) > PAGE_H - 8:
            raise ValueError(tr("QR-Codes passen nicht auf eine A4-Seite"))
    finally:
        sheet.finish()


def write_cross_sheet(path, arm_mm=8.0, line_mm=0.5):
    """One A4 page with the four plate crosses A, B, C and the optional D, to cut out and stick on a plate.

    Plain black crosses on white, like the crosses the camera centres on. D goes top right; with D the
    app measures stretch and skew of the plate and builds them into the program."""
    sheet = Sheet(path)
    try:
        sheet.heading(tr("Plattenkreuze A, B, C und D"),
                      tr("A4 · Drucken mit 100 % bzw. „Tatsächliche Größe“, NICHT „An Seite anpassen“"))
        sheet.text(tr("Ausschneiden und flach auf die Platte kleben: A unten links, B oben links, C unten rechts, "
                      "D (optional) oben rechts. Möglichst nahe an die Ecken der Platte. Die Lage muss nicht genau "
                      "sein, die App misst sie."), 10, gap=8)
        size = 40.0
        left = (PAGE_W - 2 * size - 20) / 2
        top = sheet.y + 4
        places = (("B", 0, 0), ("D", 1, 0), ("A", 0, 1), ("C", 1, 1))
        for label, column, row in places:
            x, y = left + column * (size + 20), top + row * (size + 20)
            for x1, y1, x2, y2 in ((x, y, x + size, y), (x + size, y, x + size, y + size),
                                   (x + size, y + size, x, y + size), (x, y + size, x, y)):
                sheet.line(x1, y1, x2, y2, 0.15, dashed=True)
            cx, cy = x + size / 2, y + size / 2
            pen = QPen(Qt.GlobalColor.black)
            pen.setWidthF(sheet.px(line_mm))
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            sheet.painter.setPen(pen)
            sheet.painter.drawLine(sheet.rect(cx - arm_mm, cy, 0, 0).topLeft(), sheet.rect(cx + arm_mm, cy, 0, 0).topLeft())
            sheet.painter.drawLine(sheet.rect(cx, cy - arm_mm, 0, 0).topLeft(), sheet.rect(cx, cy + arm_mm, 0, 0).topLeft())
            font = QFont("Arial")
            font.setPointSizeF(14)
            font.setBold(True)
            sheet.painter.setFont(font)
            sheet.painter.drawText(sheet.rect(x + 2, y + 1.5, 10, 8), int(Qt.AlignmentFlag.AlignLeft), label)
        sheet.scale_bar(LEFT, PAGE_H - 22)
    finally:
        sheet.finish()
