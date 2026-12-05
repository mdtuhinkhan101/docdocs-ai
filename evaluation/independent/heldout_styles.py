"""HELD-OUT layouts: written AFTER the extraction code was frozen for this milestone, never used while tuning.

Different column vocabulary ("Units", "Unit Cost", "Net Amount", "Hourly Rate", "Charge", "S/N", "Designation" ...), orders, labels and currencies
from the DEV styles in generator.py. They are still synthetic and drawn by the same program (so they share its way of laying out a table), which is
why this is "held out from tuning", not "independent of the author". The first measurement is the one that is reported; if the extractor is
changed afterwards to fix these, the numbers must be reported as tuned (and new held-out layouts written).

    python evaluation/independent/heldout_styles.py /tmp/heldout
"""
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generator import Style, build_corpus  # noqa: E402

HELDOUT_STYLES = [
    Style("h_trade", [("code", "Item Code"), ("description", "Product Name"), ("quantity", "Units"), ("unit_price", "Unit Cost"), ("amount", "Net Amount")],
          number_label="Document No:", date_label="Issued:", supplier_label="Seller:", customer_label="Buyer:", sub_label="Sub-Total", tax_label="Sales Tax",
          total_label="Amount Payable", date_fmt="long", rules=True, zebra=True, heldout=True),
    Style("h_service", [("description", "Service"), ("quantity", "Hours"), ("unit_price", "Hourly Rate"), ("amount", "Charge")], rules=False, long_desc=True,
          number_label="Ref:", date_label="Dated:", money="plain", currency="GBP", currency_style="code_before", total_label="Balance Due", split_label=True,
          date_fmt="dmy_slash", heldout=True),
    Style("h_bd_bill", [("line_no", "S/N"), ("description", "Item Description"), ("quantity", "Quantity"), ("unit_price", "Unit Price"), ("amount", "Total")],
          currency="BDT", currency_style="symbol_before", number_label="Bill No:", customer_label="Client:", tax_label="VAT @ 5%", tax_rate=Decimal("0.05"),
          total_label="Net Payable", date_fmt="dmy_dot", supplier_label="Supplier:", heldout=True),
    Style("h_eu_discount", [("line_no", "No."), ("description", "Designation"), ("quantity", "Qty."), ("unit_price", "Unit price"), ("disc_pct", "Discount"), ("amount", "Total")],
          money="eu", currency="EUR", currency_style="code_after", date_fmt="dmy_dot", tax_label="VAT 20%", tax_rate=Decimal("0.20"), number_label="Invoice no.:",
          customer_label="Invoice to:", long_desc=True, valign="middle", repeat_header=False, heldout=True),
    Style("h_compact", [("description", "Goods"), ("unit_price", "Price"), ("quantity", "Nos"), ("amount", "Value")], rules=False, header="two_col", font_size=8.5,
          number_label="Voucher No.", sub_label="Gross", tax_label="Duty", total_label="Net Total", date_fmt="mon", currency_style="symbol_before", heldout=True),
]

# ---- second batch: written after the vocabulary was broadened using batch 1 (batch 1 is therefore "tuned on", batch 2 is the fresh held-out set) ----
HELDOUT2_STYLES = [
    Style("h2_wholesale", [("description", "Commodity"), ("quantity", "Pieces"), ("unit_price", "Rate/Unit"), ("amount", "Line Amount")], rules=True, zebra=True,
          number_label="Tax Invoice No:", date_label="Invoice Dt:", supplier_label="Registered Office:", customer_label="Consignee:", sub_label="Total Excl. Tax",
          tax_label="IGST", total_label="Invoice Total", date_fmt="dmy_slash", currency="USD", heldout=True),
    Style("h2_paren_currency", [("description", "Description"), ("quantity", "Qty"), ("unit_price", "Price (USD)"), ("amount", "Total (USD)")], rules=False,
          number_label="Number:", date_label="Invoice Date:", sub_label="Sub total", tax_label="Tax (8%)", tax_rate=Decimal("0.08"), total_label="TOTAL",
          date_fmt="iso", long_desc=True, heldout=True),
    Style("h2_ordered", [("code", "Item #"), ("description", "Description"), ("quantity", "Ordered"), ("unit_price", "Unit Price"), ("amount", "Ext. Price")],
          number_label="Invoice ID:", date_label="Date Issued:", customer_label="Customer:", total_label="Total Due", date_fmt="long", valign="middle",
          long_desc=True, repeat_header=False, heldout=True),
    Style("h2_bd_name", [("line_no", "Sl."), ("description", "Name of Item"), ("quantity", "Qty"), ("unit_price", "Rate (Tk)"), ("amount", "Amount (Tk)")], currency="BDT",
          currency_style="symbol_before", number_label="Challan No:", customer_label="Customer:", tax_label="VAT 15%", tax_rate=Decimal("0.15"), total_label="Grand Total",
          date_fmt="dmy_slash", split_label=True, heldout=True),
]


if __name__ == "__main__":
    target = Path(next((a for a in sys.argv[1:] if not a.startswith("--")), "/tmp/heldout"))
    batch2 = "--batch2" in sys.argv
    specs = build_corpus(target, seed=27182818 if batch2 else 31415926, styles=HELDOUT2_STYLES if batch2 else HELDOUT_STYLES, per_style=3, scans_per_style=1)
    print(f"{len(specs)} held-out documents written to {target}")
