"""
Service de génération du PDF de facture — implémenté avec fpdf2, une
bibliothèque 100% Python (aucune dépendance système comme Pango/Cairo).
Le PDF est dessiné directement (pas de gabarit HTML/CSS) afin de rester
portable sur n'importe quel environnement, y compris Render en runtime
Python natif, sans Dockerfile.
"""

import os
from io import BytesIO

from fpdf import FPDF

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "fonts")

INK = (30, 28, 26)
INK_SOFT = (85, 80, 74)
GRAY = (143, 136, 124)
ACCENT = (110, 36, 48)
BG_ALT = (241, 239, 234)
LINE = (219, 214, 196)

PAGE_MARGIN = 18
PAGE_WIDTH = 210
CONTENT_WIDTH = PAGE_WIDTH - (2 * PAGE_MARGIN)

# Largeurs des colonnes du tableau de lignes (mm), somme = CONTENT_WIDTH (174)
COL_DESC = 68
COL_QTY = 20
COL_UNIT = 22
COL_PRICE = 30
COL_AMOUNT = 34


class InvoicePDF(FPDF):
    def __init__(self):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.set_margins(PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN)
        self.set_auto_page_break(auto=True, margin=20)
        self.add_font("DejaVu", "", os.path.join(FONT_DIR, "DejaVuSans.ttf"))
        self.add_font("DejaVu", "B", os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf"))
        self.add_page()


def _text(pdf, x, y, w, h, text, size=10, bold=False, color=INK, align="L"):
    pdf.set_xy(x, y)
    pdf.set_font("DejaVu", "B" if bold else "", size)
    pdf.set_text_color(*color)
    pdf.cell(w, h, text, align=align)


def _fmt_money(value):
    # Format "1 234,56 €" (espace milliers, virgule décimale)
    formatted = f"{value:,.2f}"
    integer, decimal = formatted.split(".")
    integer = integer.replace(",", " ")
    return f"{integer},{decimal} \u20ac"


def build_invoice_pdf(invoice):
    pdf = InvoicePDF()

    # ---- En-tête -----------------------------------------------------
    _text(pdf, PAGE_MARGIN, 18, 90, 8, "Facture", size=16, bold=True, color=ACCENT)
    _text(pdf, PAGE_MARGIN, 30, CONTENT_WIDTH, 6,
          f"N\u00b0 {invoice['numero_facture']}", size=13, bold=True, align="R")

    y = 44

    # ---- Émetteur / Client --------------------------------------------
    col_w = (CONTENT_WIDTH - 10) / 2
    left_x = PAGE_MARGIN
    right_x = PAGE_MARGIN + col_w + 10

    pdf.set_draw_color(*ACCENT)
    pdf.set_line_width(0.8)
    pdf.line(left_x, y, left_x, y + 22)
    pdf.line(right_x, y, right_x, y + 22)

    _text(pdf, left_x + 4, y, col_w - 4, 5, "\u00c9METTEUR", size=8, color=GRAY)
    _text(pdf, right_x + 4, y, col_w - 4, 5, "CLIENT", size=8, color=GRAY)

    _text(pdf, left_x + 4, y + 6, col_w - 4, 6, invoice["emetteur"]["nom"], size=11, bold=True)
    _text(pdf, right_x + 4, y + 6, col_w - 4, 6, invoice["client"]["nom"], size=11, bold=True)

    if invoice["emetteur"].get("adresse"):
        _text(pdf, left_x + 4, y + 13, col_w - 4, 5, invoice["emetteur"]["adresse"], size=9, color=INK_SOFT)
    if invoice["client"].get("adresse"):
        _text(pdf, right_x + 4, y + 13, col_w - 4, 5, invoice["client"]["adresse"], size=9, color=INK_SOFT)

    if invoice["emetteur"].get("siret"):
        _text(pdf, left_x + 4, y + 18, col_w - 4, 5, f"SIRET : {invoice['emetteur']['siret']}", size=9, color=INK_SOFT)

    y += 34

    # ---- Dates ---------------------------------------------------------
    _text(pdf, PAGE_MARGIN, y, 60, 5, "DATE D'\u00c9MISSION", size=8, color=GRAY)
    if invoice.get("date_prestation"):
        _text(pdf, PAGE_MARGIN + 60, y, 60, 5, "DATE DE LA PRESTATION", size=8, color=GRAY)
    _text(pdf, PAGE_MARGIN, y + 5, 60, 6, invoice.get("date_facture", ""), size=10, bold=True)
    if invoice.get("date_prestation"):
        _text(pdf, PAGE_MARGIN + 60, y + 5, 60, 6, invoice["date_prestation"], size=10, bold=True)

    y += 20

    # ---- Tableau des lignes --------------------------------------------
    headers = [
        ("D\u00c9SIGNATION", COL_DESC, "L"),
        ("QUANT.", COL_QTY, "R"),
        ("UNIT\u00c9", COL_UNIT, "L"),
        ("PRIX U. HT", COL_PRICE, "R"),
        ("MONTANT HT", COL_AMOUNT, "R"),
    ]
    x = PAGE_MARGIN
    for label, w, align in headers:
        _text(pdf, x, y, w, 5, label, size=7.5, color=GRAY, align=align)
        x += w

    y += 6
    pdf.set_draw_color(*INK)
    pdf.set_line_width(0.5)
    pdf.line(PAGE_MARGIN, y, PAGE_MARGIN + CONTENT_WIDTH, y)
    y += 4

    for line in invoice["lignes"]:
        x = PAGE_MARGIN
        row_h = 7
        _text(pdf, x, y, COL_DESC, row_h, line["designation"], size=9.5); x += COL_DESC
        _text(pdf, x, y, COL_QTY, row_h, f"{line['quantite']:g}", size=9.5, align="R"); x += COL_QTY
        _text(pdf, x, y, COL_UNIT, row_h, line.get("unite") or "\u2014", size=9.5); x += COL_UNIT
        _text(pdf, x, y, COL_PRICE, row_h, _fmt_money(line["prix_unitaire"]), size=9.5, align="R"); x += COL_PRICE
        _text(pdf, x, y, COL_AMOUNT, row_h, _fmt_money(line["montant"]), size=9.5, bold=True, align="R")
        y += row_h
        pdf.set_draw_color(*LINE)
        pdf.set_line_width(0.2)
        pdf.line(PAGE_MARGIN, y, PAGE_MARGIN + CONTENT_WIDTH, y)
        y += 3

    y += 4

    # ---- Totaux ---------------------------------------------------------
    totals_w = 80
    totals_x = PAGE_MARGIN + CONTENT_WIDTH - totals_w
    label_w = totals_w - 34

    def totals_row(y, label, value, bold=False, size=10):
        _text(pdf, totals_x, y, label_w, 6, label, size=size, color=INK_SOFT if not bold else INK)
        _text(pdf, totals_x + label_w, y, 34, 6, value, size=size, bold=bold, align="R")
        return y + 6.5

    y = totals_row(y, "Total HT", _fmt_money(invoice["total_ht"]))
    if invoice.get("remise_pourcentage"):
        y = totals_row(y, f"Remise ({invoice['remise_pourcentage']:g} %)", f"\u2212 {_fmt_money(invoice['remise_montant'])}")
        y = totals_row(y, "Total HT apr\u00e8s remise", _fmt_money(invoice["total_ht_apres_remise"]))
    if invoice.get("tva_non_applicable"):
        y = totals_row(y, "TVA", "Non applicable")
    else:
        y = totals_row(y, f"TVA ({invoice['tva_taux']:g} %)", _fmt_money(invoice["total_tva"]))

    pdf.set_draw_color(*INK)
    pdf.set_line_width(0.5)
    pdf.line(totals_x, y + 1, totals_x + totals_w, y + 1)
    y += 5
    y = totals_row(y, "Total TTC", _fmt_money(invoice["total_ttc"]), bold=True, size=13)

    y += 10

    # ---- Conditions de paiement ------------------------------------------
    if invoice.get("conditions_paiement"):
        box_h = 16
        pdf.set_fill_color(*BG_ALT)
        pdf.rect(PAGE_MARGIN, y, CONTENT_WIDTH, box_h, style="F")
        _text(pdf, PAGE_MARGIN + 5, y + 4, CONTENT_WIDTH - 10, 5, "Conditions de paiement", size=9.5, bold=True)
        _text(pdf, PAGE_MARGIN + 5, y + 10, CONTENT_WIDTH - 10, 5, invoice["conditions_paiement"], size=9.5, color=INK_SOFT)
        y += box_h + 10
    else:
        y += 4

    # ---- Mentions légales -------------------------------------------------
    pdf.set_xy(PAGE_MARGIN, y)
    pdf.set_font("DejaVu", "", 7.5)
    pdf.set_text_color(*GRAY)

    if invoice.get("tva_non_applicable"):
        pdf.multi_cell(CONTENT_WIDTH, 4, "TVA non applicable, article 293 B du Code g\u00e9n\u00e9ral des imp\u00f4ts.")
        pdf.ln(1)

    pdf.multi_cell(
        CONTENT_WIDTH, 4,
        "En cas de retard de paiement, une p\u00e9nalit\u00e9 calcul\u00e9e au taux annuel de trois fois le taux "
        "d'int\u00e9r\u00eat l\u00e9gal sera exigible, ainsi qu'une indemnit\u00e9 forfaitaire pour frais de recouvrement "
        "de 40 \u20ac, conform\u00e9ment aux articles L441-10 et D441-5 du Code de commerce."
    )
    pdf.ln(1)
    pdf.multi_cell(CONTENT_WIDTH, 4, "Facture g\u00e9n\u00e9r\u00e9e avec l'assistance d'une intelligence artificielle et v\u00e9rifi\u00e9e avant \u00e9mission.")

    pdf_bytes = pdf.output()
    pdf_io = BytesIO(pdf_bytes)
    pdf_io.seek(0)
    return pdf_io
