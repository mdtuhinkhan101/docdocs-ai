"""Builds paraphrase_set.json: invoices and queries for the semantic-search evaluation.

The queries are PARAPHRASES: written so that they share no content word with the relevant invoices (checked by common.py, which
refuses to load a set that violates this). A few "exact" control queries reuse the invoices' own words; they are reported separately
because keyword search is expected to win there. Everything here is hand-written, synthetic, and small (36 invoices, 36 queries):
it measures whether the model connects meaning, not how the system performs on real invoices.
"""
import json
from pathlib import Path

CATS = {
    "fasteners": [
        ("Hartley Hardware Ltd", ["Galvanised roofing nails 75mm", "Hex bolts M10 box of 100"]),
        ("Coastal Builders Supply", ["Countersunk wood screws 50mm", "Wall plugs assorted pack"]),
        ("Ironmonger & Sons", ["Steel rivets 4mm", "Threaded rod 1m zinc plated", "Washers and nuts mixed bag"]),
    ],
    "stationery": [
        ("Paperline Office Products", ["A4 copier paper 80gsm 5 reams", "Ballpoint pens blue box of 50"]),
        ("Quill & Co Stationers", ["Ring binders A4", "Sticky notes yellow", "Heavy duty stapler"]),
        ("Desk Essentials Ltd", ["Highlighter pens set", "Manila folders 100 pack", "Whiteboard markers assorted"]),
    ],
    "computers": [
        ("Bytewise Systems", ["Laptop 14 inch Core i5 16GB", "Wireless optical mouse"]),
        ("Northgate IT Supplies", ["USB-C docking station", "External SSD 1TB", "HDMI cable 2m"]),
        ("Pixel Point Technologies", ["Notebook computer 15 inch", "Laptop carry sleeve", "Webcam full HD"]),
    ],
    "cleaning": [
        ("BrightSpark Cleaning Supplies", ["Floor disinfectant concentrate 5L", "Microfibre mop heads pack of 10"]),
        ("CleanWave Traders", ["Heavy duty rubbish bags 90L roll", "Toilet bleach gel 750ml"]),
        ("Hygiene First Ltd", ["Antibacterial hand soap refill 5L", "Glass cleaner spray", "Scouring pads bulk"]),
    ],
    "food": [
        ("Golden Harvest Foods", ["Basmati rice 25kg sack", "Sunflower cooking oil 20L"]),
        ("Riverside Wholesale Grocers", ["Fresh chicken breast fillets 10kg", "Red lentils 10kg", "Iodised salt 50kg"]),
        ("Spice Route Trading", ["Wheat flour 50kg bag", "Granulated sugar 25kg", "Frozen mixed vegetables 5kg"]),
    ],
    "medical": [
        ("MediCare Distributors", ["Disposable nitrile gloves medium box of 100", "Surgical face masks 3-ply box"]),
        ("HealthLine Pharma", ["Paracetamol 500mg tablets 1000", "Adhesive bandages assorted", "Digital thermometer"]),
        ("ClinicPro Supplies", ["Sterile syringes 5ml", "Antiseptic solution 500ml", "Examination couch paper roll"]),
    ],
    "freight": [
        ("SwiftHaul Logistics", ["Pallet freight Dhaka to Chattogram", "Fuel surcharge"]),
        ("Delta Cargo Movers", ["Container demurrage 3 days", "Loading and unloading labour"]),
        ("RoadRunner Transport", ["Truck hire full day with driver", "Highway toll charges", "Warehouse handling fee"]),
    ],
    "electrical": [
        ("BrightWire Electricals", ["LED tube light 18W pack of 10", "Copper cable 2.5mm 100m"]),
        ("Voltage Masters", ["Circuit breaker 32A", "Distribution board 12 way", "Extension socket strip"]),
        ("Lumen & Power Co", ["Floodlight 100W outdoor", "Conduit pipe 20mm", "Light switch plate white"]),
    ],
    "furniture": [
        ("Comfort Office Interiors", ["Ergonomic office chair mesh back", "Adjustable standing desk"]),
        ("WoodCraft Furniture", ["Four drawer filing cabinet steel", "Bookshelf five tier oak"]),
        ("Workspace Outfitters", ["Conference table eight seater", "Visitor armchair fabric", "Reception sofa two seater"]),
    ],
    "software": [
        ("CloudNine Solutions", ["Annual software licence renewal 25 users", "Cloud hosting monthly plan"]),
        ("CodeBridge Services", ["Technical support retainer 20 hours", "Domain name registration two years"]),
        ("DataVault Systems", ["Backup subscription 5TB per year", "Security audit and penetration test"]),
    ],
    "printing": [
        ("Inkwell Print House", ["Brochure design and printing 1000 copies", "Roll-up banner 85x200cm"]),
        ("Pressline Graphics", ["Business cards 500 matt laminated", "A5 flyers double sided 2000"]),
        ("SignWorks Studio", ["Shopfront signboard illuminated", "Vinyl stickers custom die cut"]),
    ],
    "vehicle": [
        ("AutoCare Garage", ["Engine oil and filter change", "Brake pad replacement front axle"]),
        ("Mechanix Workshop", ["Tyre rotation and wheel balancing", "Air conditioning gas refill"]),
        ("FleetFix Services", ["Battery replacement 12V", "Wheel alignment", "Windscreen wiper blades"]),
    ],
}

# paraphrase queries: no content word in common with the relevant invoices
PARAPHRASES = {
    "fasteners": ["things used to join pieces of timber together", "metal pins and small fixings used by carpenters"],
    "stationery": ["supplies for writing and organising paperwork", "everyday items for jotting memos and tidying documents"],
    "computers": ["portable machines for staff to work on", "peripherals and accessories for a workstation"],
    "cleaning": ["sanitising products and refuse sacks for the premises", "detergents for keeping rooms hygienic"],
    "food": ["staple grains and ingredients for preparing meals in a canteen", "bulk kitchen provisions"],
    "medical": ["protective coverings for hands and mouths in a clinic", "healthcare consumables and remedies"],
    "freight": ["moving goods between cities by road", "costs of carrying merchandise between depots by lorry"],
    "electrical": ["wiring and illumination equipment", "equipment that supplies current and illuminates a building"],
    "furniture": ["places to sit and keep records in a workplace", "furnishing a boardroom for meetings"],
    "software": ["recurring payments for applications and online data storage", "specialists helping staff fix computer problems"],
    "printing": ["promotional leaflets and signage", "marketing materials made on paper"],
    "vehicle": ["keeping a delivery van roadworthy", "repairs and upkeep for a car"],
}
# control: exact terms the invoices contain (keyword search should be strong here)
EXACT = {
    "fasteners": "hex bolts", "stationery": "ring binders", "computers": "docking station", "cleaning": "microfibre mop",
    "food": "basmati rice", "medical": "nitrile gloves", "freight": "demurrage", "electrical": "circuit breaker",
    "furniture": "filing cabinet", "software": "penetration test", "printing": "roll-up banner", "vehicle": "wheel alignment",
}

docs, queries = [], []
n = 0
for cat, invs in CATS.items():
    for supplier, items in invs:
        n += 1
        docs.append({"id": f"d{n:02d}", "category": cat, "number": f"INV-2026-{1000 + n}", "supplier": supplier, "customer": "Meridian Trading Company",
                     "date": "2026-03-%02d" % (1 + n % 27), "currency": "USD", "total": str(100 + 37 * n), "items": items})
q = 0
for cat in CATS:
    rel = [d["id"] for d in docs if d["category"] == cat]
    for text in PARAPHRASES[cat]:
        q += 1
        queries.append({"id": f"q{q:02d}", "type": "paraphrase", "text": text, "relevant": rel, "category": cat})
for cat, text in EXACT.items():
    q += 1
    queries.append({"id": f"q{q:02d}", "type": "exact", "text": text, "relevant": [d["id"] for d in docs if d["category"] == cat and any(text.split()[0].lower() in i.lower() for i in d["items"])] or [d["id"] for d in docs if d["category"] == cat], "category": cat})
Path(__file__).with_name("paraphrase_set.json").write_text(json.dumps({"docs": docs, "queries": queries}, indent=1, ensure_ascii=False), encoding="utf-8")
print(len(docs), "invoices,", len(queries), "queries")
