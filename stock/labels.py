"""Sheets of labels as PDF, because browsers add margins of their own when they print a page."""

import unicodedata
from dataclasses import dataclass
from functools import cache
from io import BytesIO

from django.utils.translation import gettext_lazy as _
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

PADDING = 4 * mm


@dataclass(frozen=True)
class Sheet:
    """Sizes in points. The grid sits in the middle of the page."""

    label: str
    page: tuple
    columns: int
    rows: int
    width: float
    height: float
    gap: float = 0  # between the columns

    @property
    def count(self):
        return self.columns * self.rows

    def corner(self, position):
        """Bottom left corner of a label. They are counted row by row from the top."""
        row, column = divmod(position, self.columns)
        used = self.columns * self.width + (self.columns - 1) * self.gap
        left = (self.page[0] - used) / 2 + column * (self.width + self.gap)
        top = self.page[1] - (self.page[1] - self.rows * self.height) / 2
        return left, top - (row + 1) * self.height


SHEETS = {
    "a4-24": Sheet(_("A4, 24 labels, 70 × 37 mm"), A4, 3, 8, 70 * mm, 37 * mm),
    "a4-14": Sheet(_("A4, 14 labels, 105 × 42.3 mm"), A4, 2, 7, 105 * mm, 42.3 * mm),
    "a4-40": Sheet(_("A4, 40 labels, 52.5 × 29.7 mm"), A4, 4, 10, 52.5 * mm, 29.7 * mm),
    "letter-30": Sheet(_("Letter, 30 labels, 2⅝ × 1 in"), LETTER, 3, 10, 189, 72, 9),
}


@cache
def fonts():
    pdfmetrics.registerFont(TTFont("Label", "Vera.ttf"))
    pdfmetrics.registerFont(TTFont("LabelBold", "VeraBd.ttf"))
    return pdfmetrics.getFont("LabelBold").face.charToGlyph


def printable(text):
    """The font lacks some letters, for example ą. Then the plain one has to do."""
    known = fonts()
    return "".join(
        char if ord(char) in known else unicodedata.normalize("NFD", char)[0]
        for char in unicodedata.normalize("NFC", text)
    )


def width_of(text, size):
    return pdfmetrics.stringWidth(text, "LabelBold", size)


def wrap(text, size, width):
    """Break between words, and inside a word only when it is wider than the label."""
    lines = [""]
    for word in text.split():
        candidate = f"{lines[-1]} {word}".strip()
        if width_of(candidate, size) <= width:
            lines[-1] = candidate
            continue
        if lines[-1]:
            lines.append("")
        for char in word:
            if width_of(lines[-1] + char, size) > width:
                lines.append("")
            lines[-1] += char
    return lines


def fit(text, width, height, largest):
    """The largest size at which the whole text fits, without breaking words if possible."""
    size, words = largest, text.split()
    while size > 6:
        lines = wrap(text, size, width)
        whole = all(width_of(word, size) <= width for word in words)
        if whole and len(lines) * size * 1.15 <= height:
            return size, lines
        size -= 0.5
    return size, wrap(text, size, width)[: max(1, int(height / size / 1.15))]


def draw_code(canvas, code, left, bottom, size):
    # The white border around the code belongs to it, four modules are the rule.
    widget = QrCodeWidget(code, barLevel="M", barWidth=size, barHeight=size, barBorder=2)
    renderPDF.draw(Drawing(size, size, widget), canvas, left, bottom)


def draw_label(canvas, sheet, position, code, title, place):
    """With a title for a compartment, otherwise with two lines to write on."""
    left, bottom = sheet.corner(position)
    size = min(sheet.height - 2 * PADDING, sheet.width * 0.42)
    draw_code(canvas, code, left + PADDING, bottom + (sheet.height - size) / 2, size)
    text_left = left + PADDING + size + 2 * mm
    width = left + sheet.width - PADDING - text_left
    if title:
        small, below = 7, 20
        font_size, lines = fit(printable(title), width, size - below, 20)
        total = len(lines) * font_size * 1.15 + below
        y = bottom + (sheet.height + total) / 2
        canvas.setFont("LabelBold", font_size)
        for line in lines:
            y -= font_size * 1.15
            canvas.drawString(text_left, y + font_size * 0.25, line)
        canvas.setFont("Label", small)
        place = printable(place)
        while pdfmetrics.stringWidth(place, "Label", small) > width:
            place = place[:-1]
        canvas.drawString(text_left, y - 9, place)
        canvas.drawString(text_left, y - 18, code)
        return
    top = bottom + (sheet.height + size) / 2
    font_size, _lines = fit(code, width, 14, 13)
    canvas.setFont("LabelBold", font_size)
    canvas.drawString(text_left, top - font_size, code)
    canvas.setLineWidth(0.5)
    canvas.setStrokeGray(0.5)
    for part in (0.42, 0.04):
        canvas.line(text_left, top - size * (1 - part), text_left + width, top - size * (1 - part))


def pdf(sheet, labels, first=1):
    """`labels` are (code, title, place). `first` is the first label left on the sheet."""
    fonts()
    file = BytesIO()
    canvas = Canvas(file, pagesize=sheet.page)
    canvas.setTitle("StockMyFood")
    # Asks the print window not to shrink the page.
    canvas.setViewerPreference("PrintScaling", "None")
    for number, label in enumerate(labels, first - 1):
        if number and number % sheet.count == 0:
            canvas.showPage()
        draw_label(canvas, sheet, number % sheet.count, *label)
    canvas.save()
    return file.getvalue()
