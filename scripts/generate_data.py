"""Step 1: make the SAMPLE DATA: invoice and work-order PDFs with known answers.

Every company, person, address and number is invented by this script. Four page layouts, different label
wording and date formats, and distractors a real document has (service date vs issue date, previous
balance, payments, phone and license numbers) keep it from being a find-the-label exercise. One of the four
layouts is held out of training and tuning and appears only in the test set.

Output: data/pdfs/*.pdf, data/all.jsonl and data/train|val|test.jsonl (PDF text + the right answers).
"""
import argparse
import datetime as dt
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fpdf import FPDF  # noqa: E402
from pypdf import PdfReader  # noqa: E402

from extractor import config  # noqa: E402

ISSUERS = [("Copperline Plumbing", "Licensed plumbing contractor"),
           ("Bluegill Heating & Air", "HVAC service and installation"),
           ("Kestrel Drain & Sewer", "Drain cleaning, camera inspection, sewer repair"),
           ("Northfork Mechanical", "Commercial plumbing and HVAC")]
PEOPLE = ["Dana Alder", "Marcus Brooks", "Priya Castillo", "Tom Dunn", "Keisha Ellery", "Luis Fenn",
          "Ellen Garza", "Sam Holt", "Grace Ibarra", "Omar Jessup", "Beth Kerr", "Wes Lowe", "Hannah Marsh",
          "Jorge Nolan", "Nina Ortiz", "Carl Pruitt"]
COMPANIES = ["Harlow Springs Dental", "Cedar Bend Apartments LLC", "Oakmont Falls Diner", "Ridgeview Property Group",
             "Sunbeam Laundromat", "Pine Hollow Elementary PTA", "Riverstone Auto Body", "Maple & Main Bakery"]
STREETS = ["Maple Ridge Dr", "Old Mill Rd", "Cedar Hollow Ln", "Lakeview Ct", "Pine Bluff Ave", "Hickory St",
           "Quarry Rd", "Willow Bend Way", "Foundry St", "Ashgrove Pkwy"]
CITIES = [("Harlow Springs", "TN"), ("Cedar Bend", "TN"), ("Oakmont Falls", "KY"), ("Millbrook", "NC"),
          ("Ridgeview", "GA"), ("Stonebridge", "TN")]
CATALOG = [("Service call / diagnostic", 89, 149), ("Labor (per hour)", 85, 145), ("Water heater, 50 gal gas", 980, 1450),
           ("Tankless water heater install kit", 210, 380), ("PEX-A pipe, 1/2 in (per 100 ft)", 70, 120),
           ("Shut-off valve, 3/4 in", 18, 42), ("Wax ring and closet bolts", 9, 16), ("Drain cleaning, main line", 180, 320),
           ("Camera inspection", 150, 275), ("Backflow test and certificate", 95, 165), ("Condensate pump", 85, 140),
           ("Furnace filter, 16x25x1", 8, 15), ("Refrigerant R-454B (per lb)", 45, 80), ("Garbage disposal, 3/4 HP", 180, 290),
           ("Emergency after-hours fee", 125, 225), ("Trip charge", 35, 65)]
TAX_RATES = [0.0, 0.06, 0.0725, 0.0925, 0.0975]
DATE_STYLES = ["%m/%d/%Y", "%B %d, %Y", "%Y-%m-%d", "%b %d, %Y", "%m/%d/%y"]


HELD_OUT_LAYOUT = 3


def money(x):
    return f"{x:,.2f}"


def make_doc(rng, i):
    issuer, tagline = rng.choice(ISSUERS)
    doc_type = rng.choice(["invoice", "invoice", "work_order"])
    business = rng.random() < 0.45
    customer = rng.choice(COMPANIES) if business else rng.choice(PEOPLE)
    city, state = rng.choice(CITIES)
    address = f"{rng.randint(100, 9899)} {rng.choice(STREETS)}, {city}, {state} {rng.randint(37000, 39999)}"
    issued = dt.date(2026, 1, 1) + dt.timedelta(days=rng.randint(0, 330))
    service = issued - dt.timedelta(days=rng.randint(1, 9))
    due = issued + dt.timedelta(days=rng.choice([15, 30]))
    prefix = {"invoice": rng.choice(["INV-", "", "IN"]), "work_order": rng.choice(["WO-", "WO", "JOB-"])}[doc_type]
    number = f"{prefix}{rng.randint(10000, 99999)}"
    po = f"PO-{rng.randint(1000, 9999)}" if business and rng.random() < 0.7 else ""
    items = []
    for name, lo, hi in rng.sample(CATALOG, rng.randint(1, 6)):
        qty = rng.choice([1, 1, 1, 2, 3]) if "per" not in name else rng.choice([1, 1.5, 2, 2.5, 3, 4])
        price = round(rng.uniform(lo, hi), 2)
        items.append((name, qty, price, round(qty * price, 2)))
    subtotal = round(sum(x[3] for x in items), 2)
    rate = 0.0 if (business and rng.random() < 0.3) else rng.choice(TAX_RATES)
    tax = round(subtotal * rate, 2)
    total = round(subtotal + tax, 2)
    prev = round(rng.uniform(40, 600), 2) if rng.random() < 0.25 else 0.0
    paid = round(total * rng.choice([0.25, 0.5, 1.0]), 2) if rng.random() < 0.3 else 0.0
    return {
        "id": f"doc{i:03d}", "layout": rng.randint(0, 3), "date_style": rng.choice(DATE_STYLES),
        "issuer": issuer, "tagline": tagline, "phone": f"(555) 555-01{rng.randint(10, 99)}",
        "license": f"Lic. #{rng.randint(10000, 99999)}", "service_date": service, "due_date": due,
        "items": items, "rate": rate, "previous_balance": prev, "paid": paid, "tech": rng.choice(PEOPLE).split()[0],
        "gold": {"doc_type": doc_type, "document_number": number, "date": issued.isoformat(),
                 "customer_name": customer, "service_address": address, "po_number": po,
                 "subtotal": f"{subtotal:.2f}", "tax": f"{tax:.2f}", "total": f"{total:.2f}"},
    }


class Page(FPDF):
    def cell_line(self, txt, size=10, style="", h=5.5, align="L", w=0):
        self.set_font("Helvetica", style, size)
        self.cell(w, h, txt, new_x="LMARGIN", new_y="NEXT", align=align)


def render(doc, path, rng):
    g, d = doc["gold"], doc
    fmt = lambda day: dt.date.fromisoformat(day).strftime(d["date_style"]) if isinstance(day, str) \
        else day.strftime(d["date_style"])  # noqa: E731
    title = "INVOICE" if g["doc_type"] == "invoice" else rng.choice(["WORK ORDER", "SERVICE WORK ORDER"])
    num_label = rng.choice(["Invoice #", "Invoice No.", "Inv #"]) if g["doc_type"] == "invoice" \
        else rng.choice(["Work Order #", "W.O. No.", "Job #"])
    date_label = rng.choice(["Date", "Invoice Date", "Issued"]) if g["doc_type"] == "invoice" \
        else rng.choice(["Date", "Order Date", "Written"])
    bill_label = rng.choice(["Bill To", "Customer", "Sold To"])
    site_label = rng.choice(["Service Address", "Job Site", "Work Location"])
    total_label = rng.choice(["Total", "Invoice Total", "TOTAL"])
    pdf = Page(format="Letter")
    pdf.set_auto_page_break(True, 15)
    pdf.add_page()
    pdf.set_margins(18, 15)
    layout = d["layout"]

    def header():
        pdf.cell_line(d["issuer"], 16, "B", 8)
        pdf.cell_line(d["tagline"], 9)
        pdf.cell_line(f"Phone {d['phone']}   {d['license']}", 9)

    def meta_block():
        pdf.cell_line(f"{num_label}: {g['document_number']}", 10, "B")
        pdf.cell_line(f"{date_label}: {fmt(g['date'])}")
        pdf.cell_line(f"Service Date: {fmt(d['service_date'])}")
        if g["doc_type"] == "invoice":
            pdf.cell_line(f"Due Date: {fmt(d['due_date'])}")
        if g["po_number"]:
            pdf.cell_line(f"Customer PO: {g['po_number']}")

    def parties():
        street, rest = g["service_address"].split(", ", 1)
        pdf.cell_line(bill_label + ":", 10, "B")
        pdf.cell_line(g["customer_name"])
        if layout != 2:
            pdf.cell_line(site_label + ":", 10, "B")
            pdf.cell_line(street)
            pdf.cell_line(rest)
        else:
            pdf.cell_line(f"{site_label}: {g['service_address']}")

    def items():
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 9.5)
        for w, t in [(95, "Description"), (20, "Qty"), (28, "Rate"), (30, "Amount")]:
            pdf.cell(w, 6, t, border="B")
        pdf.ln()
        pdf.set_font("Helvetica", "", 9.5)
        for name, qty, price, amt in d["items"]:
            for w, t in [(95, name), (20, f"{qty:g}"), (28, money(price)), (30, money(amt))]:
                pdf.cell(w, 6, t)
            pdf.ln()
        pdf.ln(2)

    def totals():
        rows = [("Subtotal", g["subtotal"]),
                (f"Sales Tax ({d['rate'] * 100:g}%)" if d["rate"] else "Tax (exempt)", g["tax"]),
                (total_label, g["total"])]
        if d["previous_balance"]:
            rows.append(("Previous Balance", f"{d['previous_balance']:.2f}"))
        if d["paid"]:
            rows.append(("Payment Received", f"-{d['paid']:.2f}"))
        if d["previous_balance"] or d["paid"]:
            due = float(g["total"]) + d["previous_balance"] - d["paid"]
            rows.append(("Balance Due", f"{due:.2f}"))
        for label, val in rows:
            pdf.set_font("Helvetica", "B" if label in (total_label, "Balance Due") else "", 10)
            pdf.cell(143, 6, label, align="R")
            v = float(val)
            pdf.cell(30, 6, ("-$" if v < 0 else "$") + money(abs(v)), align="R")
            pdf.ln()

    def notes():
        pdf.ln(4)
        if g["doc_type"] == "work_order":
            pdf.cell_line(f"Technician: {d['tech']}", 9)
            pdf.multi_cell(0, 5, "Work performed: " + "; ".join(x[0].lower() for x in d["items"][:3]) + ".")
        pdf.cell_line(rng.choice(["Thank you for your business!", "Questions? Call the office.",
                                  "Payment terms: net 30. 1.5% monthly late fee."]), 8.5, "I")

    if layout == 0:
        header(); pdf.ln(3); pdf.cell_line(title, 14, "B", 8); meta_block(); pdf.ln(2); parties(); items(); totals(); notes()  # noqa: E702
    elif layout == 1:
        pdf.cell_line(title, 18, "B", 10, align="R"); header(); pdf.ln(2); parties(); pdf.ln(2); meta_block(); items(); totals(); notes()  # noqa: E702
    elif layout == 2:
        header(); pdf.cell_line(title, 13, "B", 8); parties(); meta_block(); items(); notes(); totals()  # noqa: E702
    else:
        pdf.cell_line(f"{title}  {g['document_number']}", 15, "B", 9); header(); pdf.ln(2); items(); totals(); pdf.ln(2); parties(); meta_block(); notes()  # noqa: E702
    pdf.output(str(path))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=240)
    a = ap.parse_args()
    rng = random.Random(config.SEED)
    config.PDFS.mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(a.n):
        doc = make_doc(rng, i)
        path = config.PDFS / f"{doc['id']}.pdf"
        render(doc, path, rng)
        text = "\n".join(p.extract_text() or "" for p in PdfReader(str(path)).pages).strip()
        rows.append({"id": doc["id"], "layout": doc["layout"], "tricky": bool(doc["previous_balance"] or doc["paid"]),
                     "text": text, **doc["gold"]})
    # Layout 3 is held out: those documents appear only in the test set, never in tuning or training,
    # to measure whether a system copes with a page design it has never seen.
    split = {"train": [], "val": [], "test": []}
    for r in rows:
        r["unseen_layout"] = r["layout"] == HELD_OUT_LAYOUT
    split["test"] += [r for r in rows if r["unseen_layout"]]
    seen = [r for r in rows if not r["unseen_layout"]]
    need = 80 - len(split["test"]) if len(rows) >= 240 else round(len(seen) / 6)
    split["test"] += seen[:need]
    rest = seen[need:]
    split["val"] += rest[:len(rest) // 5]
    split["train"] += rest[len(rest) // 5:]
    note = {"_note": "SAMPLE DATA: every company, person, address and number here was invented by a script."}
    for name, items in [("all", rows)] + list(split.items()):
        with open(config.DATA / f"{name}.jsonl", "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(note) + "\n")
            for r in sorted(items, key=lambda r: r["id"]):
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(name, len(items))


if __name__ == "__main__":
    main()
