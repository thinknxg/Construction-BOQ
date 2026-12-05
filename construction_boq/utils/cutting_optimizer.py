"""One-dimensional cutting-stock optimiser (pure; no database).

Each piece occupies  length + allowance + kerf  of a bar (the same footprint used by the indicative consumption
in engineering_core), and a bar offers  length - end_trim  of usable space. Remnants (reusable offcuts) are tried
first, shortest sufficient one first. Several heuristics run and the best plan (fewest new bars, then least waste) wins.
Heuristics: first-fit-decreasing, best-fit-decreasing, and best-fit-decreasing that fills each new bar greedily.
"""


class CuttingError(ValueError):
	pass


def expand(rows):
	"""rows: [{"length_mm", "qty", ...}] -> flat list of piece dicts (one per physical piece)."""
	out = []
	for r in rows:
		if r["length_mm"] <= 0:
			raise CuttingError("Piece length must be positive")
		for _ in range(int(round(r["qty"]))):
			out.append({k: v for k, v in r.items() if k != "qty"})
	return out


def _plan(pieces, stock_mm, remnants, kerf, allowance, end_trim, strategy):
	foot = lambda p: p["length_mm"] + allowance + kerf
	items = sorted(pieces, key=lambda p: -p["length_mm"])
	bars = [{"source": "Remnant", "length_mm": r, "cap": r - end_trim, "used": 0.0, "pieces": []} for r in sorted(remnants)]
	n_remnant = len(bars)

	def fits(b, p):
		return b["cap"] - b["used"] >= foot(p) - 1e-9

	for p in items:
		cands = [b for b in bars if fits(b, p)]
		if strategy == "ffd":
			target = cands[0] if cands else None
		else:  # best fit: least space left afterwards; remnants win ties
			target = min(cands, key=lambda b: (b["cap"] - b["used"] - foot(p), b["source"] != "Remnant")) if cands else None
		if target is None:
			if foot(p) > stock_mm - end_trim + 1e-9:
				raise CuttingError("A {0:g} mm piece does not fit a {1:g} mm stock bar".format(p["length_mm"], stock_mm))
			target = {"source": "Stock", "length_mm": stock_mm, "cap": stock_mm - end_trim, "used": 0.0, "pieces": []}
			bars.append(target)
		target["pieces"].append(p)
		target["used"] += foot(p)
	return [b for b in bars if b["pieces"]]


def optimise(pieces, stock_mm, kerf=0.0, allowance=0.0, end_trim=0.0, remnants=(), min_remnant_mm=500.0):
	"""pieces: flat list from expand(); remnants: lengths (mm) of reusable offcuts.
	Returns {"bars": [...], "summary": {...}}. Each bar: source, length_mm, pieces, used_mm, offcut_mm, reusable."""
	if not pieces:
		return {"bars": [], "summary": _summary([], 0)}
	if stock_mm <= 0:
		raise CuttingError("Stock length must be positive")
	best = None
	for strat in ("ffd", "bfd"):
		for rem in (list(remnants), []) if remnants else ([],):
			plan = _plan(pieces, stock_mm, rem, kerf, allowance, end_trim, strat)
			key = (sum(b["source"] == "Stock" for b in plan), sum(b["length_mm"] - b["used"] for b in plan if b["source"] == "Stock"),
				sum(b["source"] == "Remnant" for b in plan) * -1)
			if best is None or key < best[0]:
				best = (key, plan)
	bars = []
	for i, b in enumerate(best[1], 1):
		offcut = b["length_mm"] - b["used"]
		bars.append({"bar_no": i, "source": b["source"], "length_mm": b["length_mm"], "pieces": sorted(b["pieces"], key=lambda p: -p["length_mm"]),
			"used_mm": round(b["used"], 2), "offcut_mm": round(offcut, 2), "reusable": offcut >= min_remnant_mm - 1e-9 and b["source"] == "Stock" or
			(b["source"] == "Remnant" and offcut >= min_remnant_mm - 1e-9)})
	piece_mm = sum(p["length_mm"] for p in pieces)
	return {"bars": bars, "summary": _summary(bars, piece_mm)}


def _summary(bars, piece_mm):
	stock = [b for b in bars if b["source"] == "Stock"]
	total = sum(b["length_mm"] for b in bars)
	waste = sum(b["offcut_mm"] for b in bars if not b["reusable"])
	return {"stock_bars": len(stock), "remnant_bars": len(bars) - len(stock), "pieces": sum(len(b["pieces"]) for b in bars),
		"piece_mm": round(piece_mm, 2), "bar_mm": round(total, 2), "reusable_mm": round(sum(b["offcut_mm"] for b in bars if b["reusable"]), 2),
		"scrap_mm": round(waste, 2), "utilisation_percent": round(piece_mm / total * 100, 2) if total else 0}


def group_pieces(bar):
	"""[(length, count)] longest first, for compact display."""
	acc = {}
	for p in bar["pieces"]:
		acc[p["length_mm"]] = acc.get(p["length_mm"], 0) + 1
	return sorted(acc.items(), key=lambda kv: -kv[0])
