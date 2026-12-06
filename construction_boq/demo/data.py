"""Static demo content (pure data, no frappe): names, rates and sizes used by seed.py."""
COMPANY = "NXG Demo Fabricators"
ABBR = "NDF"
PREFIX = "DEMO"

CUSTOMERS = ["ABC Infrastructure Pvt Ltd", "Skyline Developers", "Greenfield Constructions"]
SUPPLIERS = ["Aluminium Extrusions Supplier", "Toughened Glass Supplier", "Hardware Supplier", "Gasket and Accessories Supplier", "General Building Materials Supplier"]
COLOURS = [("White", "RAL 9016", 0), ("Black", "RAL 9005", 8), ("Grey", "RAL 7016", 5), ("Bronze", "RAL 8019", 12), ("Natural Anodised", "AA-M12", 15), ("Custom", "CUSTOM", 25)]
TREATMENTS = [("Powder Coating", "PC", "Percent", 6), ("Anodising", "AN", "Percent", 10)]

# (code, name, group, uom, component type, supplier index, buy rate INR, weight per unit, opening stock)
ITEMS = [
	# profile bars (rate per metre)
	("AL-50-FR", "Aluminium 50mm Outer Frame", "Aluminum", "Meter", "Profile", 0, 410, 1.15, 600),
	("AL-75-FR", "Aluminium 75mm Outer Frame", "Aluminum", "Meter", "Profile", 0, 560, 1.60, 400),
	("AL-100-MUL", "Aluminium 100mm Mullion", "Aluminum", "Meter", "Profile", 0, 780, 2.30, 0),
	("AL-SLD-SASH", "Sliding Window Sash Profile", "Aluminum", "Meter", "Profile", 0, 360, 0.95, 500),
	("AL-CSM-SASH", "Casement Window Sash Profile", "Aluminum", "Meter", "Profile", 0, 430, 1.25, 300),
	("AL-CW-TRN", "Curtain Wall Transom Profile", "Aluminum", "Meter", "Profile", 0, 640, 1.85, 0),
	("AL-PART", "Glass Partition Profile", "Aluminum", "Meter", "Profile", 0, 350, 0.90, 350),
	("AL-DOOR", "Door Sash Profile", "Aluminum", "Meter", "Profile", 0, 520, 1.70, 200),
	("AL-BEAD", "Aluminium Glazing Bead", "Aluminum", "Meter", "Profile", 0, 120, 0.25, 800),
	("AL-TRACK", "Sliding Bottom Track", "Aluminum", "Meter", "Profile", 0, 300, 0.80, 300),
	("AL-INTERLOCK", "Interlock Profile", "Aluminum", "Meter", "Profile", 0, 240, 0.60, 200),
	("AL-MUL-50", "Aluminium 50mm Mullion", "Aluminum", "Meter", "Profile", 0, 390, 1.05, 250),
	("AL-TRN-50", "Aluminium 50mm Transom", "Aluminum", "Meter", "Profile", 0, 380, 1.00, 250),
	("AL-ANGLE", "Aluminium Angle 25x25", "Aluminum", "Meter", "Profile", 0, 150, 0.40, 400),
	# glass (rate per m2)
	("GL-6-CLR", "6mm Clear Glass", "Glass", "Square Meter", "Glass", 1, 780, 15, 150),
	("GL-8-TGH", "8mm Toughened Glass", "Glass", "Square Meter", "Glass", 1, 1450, 20, 40),
	("GL-10-TGH", "10mm Toughened Glass", "Glass", "Square Meter", "Glass", 1, 1850, 25, 0),
	("GL-12-TGH", "12mm Toughened Glass", "Glass", "Square Meter", "Glass", 1, 2300, 30, 0),
	("GL-DGU", "Double Glazed Unit 24mm", "Glass", "Square Meter", "Glass", 1, 3200, 32, 0),
	("GL-FROST", "Frosted Glass 6mm", "Glass", "Square Meter", "Glass", 1, 1100, 15, 30),
	# hardware
	("HW-HINGE", "Hinges (pair)", "Hardware", "Nos", "Hardware", 2, 240, 0.3, 300),
	("HW-HANDLE", "Window Handle", "Hardware", "Nos", "Hardware", 2, 310, 0.2, 200),
	("HW-LOCK", "Multi-point Lock", "Hardware", "Nos", "Hardware", 2, 1150, 0.9, 80),
	("HW-ROLLER", "Sliding Roller (set of 2)", "Hardware", "Nos", "Hardware", 2, 420, 0.4, 150),
	("HW-STAY", "Friction Stay", "Hardware", "Nos", "Hardware", 2, 680, 0.5, 60),
	("HW-BRACKET", "Corner Bracket", "Hardware", "Nos", "Hardware", 2, 45, 0.05, 1000),
	("HW-SCREW", "Self-tapping Screw 4.8x19", "Hardware", "Nos", "Hardware", 2, 2, 0.003, 20000),
	("HW-FASTENER", "Anchor Fastener 10x100", "Hardware", "Nos", "Hardware", 2, 22, 0.05, 2000),
	# gaskets and accessories
	("AC-EPDM", "EPDM Gasket", "Fasteners & Gaskets", "Meter", "Gasket", 3, 28, 0.05, 2000),
	("AC-BEADING", "Rubber Beading", "Fasteners & Gaskets", "Meter", "Gasket", 3, 22, 0.04, 1500),
	("AC-WEATHER", "Weather Strip", "Fasteners & Gaskets", "Meter", "Gasket", 3, 18, 0.03, 1500),
	("AC-PACKER", "Glazing Packer", "Fasteners & Gaskets", "Nos", "Accessory", 3, 3, 0.01, 4000),
	("AC-SILICONE", "Silicone Sealant 300ml", "Silicone", "Nos", "Consumable", 4, 380, 0.45, 150),
	("AC-CLEAT", "Corner Cleat", "Fasteners & Gaskets", "Nos", "Accessory", 3, 12, 0.02, 3000),
	("AC-ENDCAP", "End Cap", "Fasteners & Gaskets", "Nos", "Accessory", 3, 6, 0.01, 3000),
	("AC-DRAIN", "Drainage Cap", "Fasteners & Gaskets", "Nos", "Accessory", 3, 9, 0.01, 2000),
	("AC-FOAM", "PU Foam Can", "Silicone", "Nos", "Consumable", 4, 420, 0.5, 60),
]

# finished goods the designs produce (code, name, selling rate INR)
FINISHED = [
	("FG-SLD-WIN", "Sliding Window 1800x1500", 14500), ("FG-CSM-WIN", "Casement Window 1200x1200", 11800),
	("FG-FIX-WIN", "Fixed Window 1500x1200", 7800), ("FG-GLS-PART", "Glass Partition 2400x2700", 31500),
	("FG-CW-SEC", "Curtain Wall Section 1500x3600", 58000), ("FG-ALU-DOOR", "Aluminium Door 900x2100", 21500),
	("FG-GLS-DOOR", "Frameless Glass Door 900x2100", 27800),
]

# profile code -> (title, profile system, category, bar item)
SYSTEMS = [("DEMO Sliding Series 50", "Sliding"), ("DEMO Casement Series 75", "Casement"), ("DEMO Curtain Wall Series 100", "Curtain Wall"),
	("DEMO Partition Series 50", "Partition"), ("DEMO Door Series 75", "Door")]
PROFILES = [
	("DEMO-ALU-50", "Aluminium 50mm", "DEMO Sliding Series 50", "Outer Frame", "AL-50-FR"),
	("DEMO-ALU-75", "Aluminium 75mm", "DEMO Casement Series 75", "Outer Frame", "AL-75-FR"),
	("DEMO-ALU-100", "Aluminium 100mm", "DEMO Curtain Wall Series 100", "Mullion", "AL-100-MUL"),
	("DEMO-SLD-WIN", "Sliding Window Profile", "DEMO Sliding Series 50", "Sash", "AL-SLD-SASH"),
	("DEMO-CSM-WIN", "Casement Window Profile", "DEMO Casement Series 75", "Sash", "AL-CSM-SASH"),
	("DEMO-CW", "Curtain Wall Profile", "DEMO Curtain Wall Series 100", "Transom", "AL-CW-TRN"),
	("DEMO-PART", "Partition Profile", "DEMO Partition Series 50", "Outer Frame", "AL-PART"),
	("DEMO-DOOR", "Door Profile", "DEMO Door Series 75", "Sash", "AL-DOOR"),
]
# extra bar items -> the Profile they belong to
EXTRA_PROFILE_LINKS = {"AL-BEAD": "DEMO-ALU-50", "AL-TRACK": "DEMO-SLD-WIN", "AL-INTERLOCK": "DEMO-SLD-WIN", "AL-MUL-50": "DEMO-ALU-50",
	"AL-TRN-50": "DEMO-ALU-50", "AL-ANGLE": "DEMO-PART"}

GLASS_TYPES = [("DEMO 6mm Clear Glass", "Float", 6, "GL-6-CLR"), ("DEMO 8mm Toughened Glass", "Toughened", 8, "GL-8-TGH"),
	("DEMO 10mm Toughened Glass", "Toughened", 10, "GL-10-TGH"), ("DEMO 12mm Toughened Glass", "Toughened", 12, "GL-12-TGH"),
	("DEMO Double Glazed Unit", "Double Glazed (IGU)", 24, "GL-DGU"), ("DEMO Frosted Glass", "Frosted", 6, "GL-FROST")]

# ------------------------------------------------------------------ engineering masters
PARAM_OV = 20          # mm glass inset / sash overlap used by the demo systems
EDGE_PROCESS = ("DEMO Flat Polish", 35)           # rate per metre
EXTRA_PROFILES = [("DEMO-BEAD-50", "Glazing Bead 50", "DEMO Sliding Series 50", "Beading", "AL-BEAD"),
	("DEMO-BEAD-75", "Glazing Bead 75", "DEMO Casement Series 75", "Beading", "AL-BEAD"),
	("DEMO-BEAD-100", "Glazing Bead 100", "DEMO Curtain Wall Series 100", "Beading", "AL-BEAD"),
	("DEMO-BEAD-PART", "Glazing Bead Partition", "DEMO Partition Series 50", "Beading", "AL-BEAD"),
	("DEMO-BEAD-DOOR", "Glazing Bead Door", "DEMO Door Series 75", "Beading", "AL-BEAD"),
	("DEMO-TRACK", "Sliding Bottom Track", "DEMO Sliding Series 50", "Track", "AL-TRACK")]
BEAD_PROFILE = {"DEMO Sliding Series 50": "DEMO-BEAD-50", "DEMO Casement Series 75": "DEMO-BEAD-75", "DEMO Curtain Wall Series 100": "DEMO-BEAD-100",
	"DEMO Partition Series 50": "DEMO-BEAD-PART", "DEMO Door Series 75": "DEMO-BEAD-DOOR"}
# glass type -> default edge process applies to toughened / IGU types
EDGED = {"DEMO 8mm Toughened Glass", "DEMO 10mm Toughened Glass", "DEMO 12mm Toughened Glass", "DEMO Double Glazed Unit"}

# per system: cutting rules (scope, opening, component, piece, profile, qty, length formula, joint) -- lengths in mm, W/H overall, PW/PH panel
RULES = {
	"DEMO Sliding Series 50": [
		("Product", None, "Outer Frame", "Frame top/bottom", "DEMO-ALU-50", "2", "W", "Mitre"),
		("Product", None, "Outer Frame", "Frame sides", "DEMO-ALU-50", "2", "H", "Mitre"),
		("Product", None, "Track", "Bottom track", "DEMO-TRACK", "1", "W", ""),
		("Panel", "Sliding", "Sash", "Sash top/bottom", "DEMO-SLD-WIN", "2", "PW + OV", "Mitre"),
		("Panel", "Sliding", "Sash", "Sash sides", "DEMO-SLD-WIN", "2", "PH", "Mitre"),
	],
	"DEMO Casement Series 75": [
		("Product", None, "Outer Frame", "Frame top/bottom", "DEMO-ALU-75", "2", "W", "Mitre"),
		("Product", None, "Outer Frame", "Frame sides", "DEMO-ALU-75", "2", "H", "Mitre"),
		("Mullion", None, "Mullion", "Mullion", "DEMO-ALU-75", "1", "ML", "Butt"),
		("Panel", "Casement", "Sash", "Sash top/bottom", "DEMO-CSM-WIN", "2", "PW", "Mitre"),
		("Panel", "Casement", "Sash", "Sash sides", "DEMO-CSM-WIN", "2", "PH", "Mitre"),
	],
	"DEMO Curtain Wall Series 100": [
		("Product", None, "Outer Frame", "Frame top/bottom", "DEMO-ALU-100", "2", "W", "Butt"),
		("Product", None, "Outer Frame", "Frame sides", "DEMO-ALU-100", "2", "H", "Butt"),
		("Mullion", None, "Mullion", "Mullion", "DEMO-ALU-100", "1", "ML", "Butt"),
		("Transom", None, "Transom", "Transom", "DEMO-CW", "1", "CW", "Butt"),
	],
	"DEMO Partition Series 50": [
		("Product", None, "Outer Frame", "Frame top/bottom", "DEMO-PART", "2", "W", "Butt"),
		("Product", None, "Outer Frame", "Frame sides", "DEMO-PART", "2", "H", "Butt"),
		("Mullion", None, "Mullion", "Mullion", "DEMO-PART", "1", "ML", "Butt"),
	],
	"DEMO Door Series 75": [
		("Product", None, "Outer Frame", "Door frame top", "DEMO-DOOR", "1", "W", "Mitre"),
		("Product", None, "Outer Frame", "Door frame sides", "DEMO-DOOR", "2", "H", "Mitre"),
	],
}
# hardware set per (system, opening) -> [(item, qty formula)]
HARDWARE_SETS = {
	("DEMO Sliding Series 50", "Sliding"): [("HW-ROLLER", "2"), ("HW-HANDLE", "1"), ("HW-LOCK", "1"), ("HW-SCREW", "16")],
	("DEMO Casement Series 75", "Casement"): [("HW-HINGE", "2"), ("HW-HANDLE", "1"), ("HW-STAY", "1"), ("HW-SCREW", "12")],
	("DEMO Door Series 75", "Side Hung"): [("HW-HINGE", "3"), ("HW-HANDLE", "1"), ("HW-LOCK", "1")],
}
OPERATIONS = [("Profile Cutting", "Cutting List", "DEMO Cutting Saw"), ("Glass Processing", "Glass List", "DEMO Glass Processing Bay"),
	("Hardware Preparation", "Hardware List", "DEMO Hardware Bench"), ("Frame Assembly", None, "DEMO Assembly Table"),
	("Glass Installation", None, "DEMO Glazing Bay"), ("Final Fabrication", None, "DEMO Finishing Bay")]
QC_CHECKS = [("Profile dimensions", "Measurement", "Overall Width", 2), ("Cutting accuracy", "Measurement", "Overall Height", 2), ("Frame assembly", "Pass/Fail", "", 0),
	("Glass fitting", "Pass/Fail", "", 0), ("Hardware operation", "Pass/Fail", "", 0), ("Surface finish", "Pass/Fail", "", 0), ("Joint quality", "Pass/Fail", "", 0),
	("Overall dimensions", "Measurement", "Diagonal Difference", 3)]

# ------------------------------------------------------------------ estimating
COLOUR_AMOUNT = {"White": 0, "Black": 25, "Grey": 20, "Bronze": 45, "Natural Anodised": 55, "Custom": 80}      # INR per metre of coated profile
WEIGHTED_GROUPS = ("Aluminum", "Glass")      # priced per kg (Estimate rule: weight x qty x rate); every other group per unit
GROUP_RATES = [("Aluminum", 380), ("Glass", 72), ("Hardware", 400), ("Fasteners & Gaskets", 25), ("Silicone", 380), ("Finished Goods", 0)]
LABOUR_RATE, TRANSPORT_RATE = 650, 120           # per unit, template standard
PROJECTS = [  # id, name, customer index, area m2, notes
	("DEMO-PRJ-001", "NXG Commercial Office Complex", 0, "Kochi, Kerala, India. Commercial building, 1,200 m2. Aluminium, glass and hardware: 40 windows, 20 glass partitions, 4 curtain wall sections."),
	("DEMO-PRJ-002", "Skyline Retail Fit-out", 1, "Kochi, Kerala, India. Small retail fit-out used to test independent project rates."),
	("DEMO-PRJ-003", "Greenfield Villa Windows", 2, "Thrissur, Kerala, India. Small villa package used to test independent project rates."),
]
# design key -> (title, finished item, system, category, w cm, h cm, columns, rows, opening, glass type, colour, approve?)
DESIGNS = {
	"SLD": ("DEMO-DSN-001 Sliding Window 180x150", "FG-SLD-WIN", "DEMO Sliding Series 50", "Sliding Window", 180, 150, 2, 1, "Sliding", "DEMO 8mm Toughened Glass", "Bronze", True),
	"CSM": ("DEMO-DSN-002 Casement Window 120x120", "FG-CSM-WIN", "DEMO Casement Series 75", "Casement Window", 120, 120, 2, 1, "Casement", "DEMO 6mm Clear Glass", "White", True),
	"PRT": ("DEMO-DSN-003 Glass Partition 240x270", "FG-GLS-PART", "DEMO Partition Series 50", "Partition", 240, 270, 3, 1, "Fixed", "DEMO 10mm Toughened Glass", "Natural Anodised", True),
	"CW": ("DEMO-DSN-004 Curtain Wall Section 150x360", "FG-CW-SEC", "DEMO Curtain Wall Series 100", "Curtain Wall", 150, 360, 2, 3, "Fixed", "DEMO Double Glazed Unit", "Grey", True),
	"FIX": ("DEMO-DSN-005 Fixed Window 150x120 (pending approval)", "FG-FIX-WIN", "DEMO Sliding Series 50", "Fixed Window", 150, 120, 1, 1, "Fixed", "DEMO 6mm Clear Glass", "White", False),
}
# template -> works (design key or None, finished item, qty) and extra components (item, qty)
TEMPLATES = {
	"DEMO Aluminium Windows": {"works": [("SLD", "FG-SLD-WIN", 24), ("CSM", "FG-CSM-WIN", 16), (None, "FG-ALU-DOOR", 4), (None, "FG-FIX-WIN", 8)],
		"extra": ["AC-SILICONE", "AC-WEATHER", "AC-FOAM", "HW-FASTENER"]},
	"DEMO Glass Partitions": {"works": [("PRT", "FG-GLS-PART", 20), (None, "FG-GLS-DOOR", 6)], "extra": ["AC-SILICONE", "AC-PACKER", "HW-BRACKET"]},
	"DEMO Curtain Wall": {"works": [("CW", "FG-CW-SEC", 4)], "extra": ["AC-SILICONE", "AC-FOAM", "AC-CLEAT", "HW-FASTENER"]},
}
# estimate -> (template, project index, title, status, colour, labour override, transport override)
ESTIMATES = [
	("DEMO-EST-001", "DEMO Aluminium Windows", 0, "Aluminium Windows", "Approved", "Bronze", None, None),
	("DEMO-EST-002", "DEMO Glass Partitions", 0, "Glass Partitions", "Approved", "Natural Anodised", None, None),
	("DEMO-EST-003", "DEMO Curtain Wall", 0, "Curtain Wall", "Draft", "Grey", None, None),
	("DEMO-EST-004", "DEMO Aluminium Windows", 1, "Retail Fit-out Windows", "Draft", "Black", 720, 150),
	("DEMO-EST-005", "DEMO Aluminium Windows", 2, "Villa Windows", "Draft", "White", 610, 95),
]
NODESIGN = {   # per unit: works without a Product Design are priced from these lines (item, qty per unit)
	"FG-ALU-DOOR": [("AL-DOOR", 5.1), ("GL-6-CLR", 1.9), ("HW-HINGE", 3), ("HW-LOCK", 1), ("HW-HANDLE", 1)],
	"FG-FIX-WIN": [("AL-50-FR", 6.2), ("GL-6-CLR", 1.6), ("AC-EPDM", 5.5)],
	"FG-GLS-DOOR": [("GL-12-TGH", 1.9), ("HW-HINGE", 2), ("HW-LOCK", 1), ("HW-HANDLE", 1)],
}
SMALL_FACTOR = 0.25      # quantities of the two small projects relative to the template

# ------------------------------------------------------------------ costing and sales
PRICING_RULE = dict(rule_name="DEMO Contractor Aluminium", price_tier="Contractor", price_list="DEMO Buying INR", material_type="Aluminium",
	wastage_percent=4, overhead_percent=8, margin_percent=15, discount_percent=0, tax_percent=18, installation_rate_per_sqm=450, installation_fixed=0)
FAB_RULES = [("DEMO Cutting and processing", "Per m Perimeter", 85), ("DEMO Assembly and glazing", "Per m2 Area", 650), ("DEMO Hardware fitting", "Per Unit", 180)]
GST = 18
# estimate id -> (quotation id, sales order id, quotation discount %, customer PO, status of the quotation/SO text)
SALES = [("DEMO-EST-001", "DEMO-QT-001", "DEMO-SO-001", 2, "ABC/PO/2026/0412"),
	("DEMO-EST-002", "DEMO-QT-002", "DEMO-SO-002", 0, "ABC/PO/2026/0431"),
	("DEMO-EST-003", "DEMO-QT-003", "DEMO-SO-003", 3, "ABC/PO/2026/0455")]
SPLIT = {"DEMO-SO-001": {"FG-SLD-WIN": ["Floors 1-2", "Floors 3-4"]}, "DEMO-SO-003": {"FG-CW-SEC": ["Phase A", "Phase B"]}}
PAYMENT_TERMS = [("DEMO Advance 30%", 30, 0), ("DEMO On delivery 60%", 60, 30), ("DEMO After installation 10%", 10, 60)]
DELIVERY_TERMS = "Ex-works Kochi. Delivery within 8 weeks of approved drawings and advance. Installation at site by the supplier. Prices in INR, GST extra at 18% where shown."

# ------------------------------------------------------------------ procurement
STOCK_RATIO = {"Profile": 0.64, "Glass": 0.667, "Hardware": 0.625, "Gasket": 0.625}      # opening stock / requirement (the shortage table of the brief: 320/500, 100/150, 50/80, 250/400)
STOCK_RATIO_OTHER = 1.5
MR_PLAN = [("DEMO-SO-001", "Sales Order", "received"), ("DEMO-SO-002", "Sales Order", "received"), ("DEMO-SO-003", "Sales Order", "received"),
	("DEMO-EST-004", "Estimate", "ordered"), ("DEMO-EST-005", "Estimate", "pending")]
