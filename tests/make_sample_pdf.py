"""
Builds a small fake cause list in the Supreme Court's layout, so you can test the app
without internet. Run:  python tests/make_sample_pdf.py
It writes tests/sample_sc_causelist.pdf. All names below are invented.
"""
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = Path(__file__).parent / "sample_sc_causelist.pdf"

PAGES = [
    [
        "SUPREME COURT OF INDIA",
        "DAILY CAUSE LIST FOR DATED : 19-10-2026",
        "CHIEF JUSTICE'S COURT",
        "HON'BLE THE CHIEF JUSTICE",
        "HON'BLE MR. JUSTICE A. KUMAR",
        "(TIME : 10:30 AM)",
        "REGULAR HEARING",
        "SNo. Case No. Petitioner / Respondent Petitioner/Respondent",
        "101 C.A. No. 329-330/2004 RAMESH TRADERS PVT LTD S. MEHTA[P-1]",
        "Versus",
        "UNION OF INDIA AND ORS. R. IYER[R-1]",
        "102 SLP(C) No. 5678/2025 ANITA SHARMA V. GUPTA[P-1]",
        "Versus",
        "STATE OF NCT OF DELHI AND ANR. K. RAO[R-1]",
    ],
    [
        "DAILY CAUSE LIST FOR DATED : 19-10-2026",
        "COURT NO. : 5",
        "HON'BLE MR. JUSTICE P. SINGH",
        "HON'BLE MS. JUSTICE R. MENON",
        "(TIME : 10:30 AM)",
        "MISCELLANEOUS HEARING",
        "1 W.P.(Crl.) No. 45/2026 MOHD. ARIF N. KHAN[P-1]",
        "Versus",
        "UNION OF INDIA AND ORS. R. IYER[R-1]",
        "2 T.P.(C) No. 1201/2026 PRIYA VERMA A. JOSHI[P-1]",
        "Versus",
        "RAHUL VERMA",
        "SUPPLEMENTARY LIST",
        "3 Crl.A. No. 777/2019 STATE OF NCT OF DELHI S. MEHTA[P-1]",
        "Versus",
        "SURESH YADAV",
    ],
]

c = canvas.Canvas(str(OUT), pagesize=A4)
for lines in PAGES:
    y = 800
    for line in lines:
        c.drawString(40, y, line)
        y -= 18
    c.showPage()
c.save()
print("wrote", OUT)
