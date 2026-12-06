"""One-dimensional cutting-stock optimiser (pure; no database).

Each piece occupies  length + allowance + kerf  of a bar (the same footprint used by the indicative consumption
in engineering_core), and a bar offers  length - end_trim  of usable space. Remnants (reusable offcuts) are tried
first, shortest sufficient one first. Several heuristics run and the best plan (fewest new bars, then least waste) wins.
Heuristics: first-fit-decreasing, best-fit-decreasing, and best-fit-decreasing that fills each new bar greedily.

Optimality: every plan reports a **lower bound** on the number of new stock bars (total footprint less the remnants, divided by the
usable bar length, rounded up). When the heuristic plan meets it the bar count is proven optimal. With exact=True and a plan small
enough (max_exact_pieces), a branch-and-bound search then tries to beat the heuristic; if it finishes within node_limit the result is
proven optimal in bar COUNT, otherwise the heuristic plan stands and is reported as "not proven" with its gap to the bound.
Optimal means fewest new bars; among plans with that many bars the offcuts are not optimised.
"""
import math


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


def lower_bound(pieces, stock_mm, kerf=0.0, allowance=0.0, end_trim=0.0, remnants=()):
	"""Fewest new stock bars any plan can need: total footprint minus all remnant space, over the usable stock length."""
	cap = stock_mm - end_trim
	if cap <= 0 or not pieces:
		return 0
	total = sum(p["length_mm"] + allowance + kerf for p in pieces)
	free = sum(max(r - end_trim, 0) for r in remnants)
	return max(0, int(math.ceil((total - free) / cap - 1e-9)))


def _exact(pieces, stock_mm, remnants, kerf, allowance, end_trim, target, node_limit):
	"""Branch and bound for a plan with fewer than `target` new stock bars. Returns (bars or None, finished, nodes).
	finished=True means the search space was exhausted: no such plan exists (when bars is None) or it was found."""
	foot = lambda p: p["length_mm"] + allowance + kerf
	items = sorted(pieces, key=lambda p: -p["length_mm"])
	cap_stock = stock_mm - end_trim
	suffix = [0.0] * (len(items) + 1)
	for i in range(len(items) - 1, -1, -1):
		suffix[i] = suffix[i + 1] + foot(items[i])
	bins = [{"source": "Remnant", "length_mm": r, "cap": r - end_trim, "used": 0.0, "pieces": []} for r in sorted(remnants)]
	state = {"nodes": 0, "best": None, "target": target, "stop": False}

	def free_space():
		return sum(b["cap"] - b["used"] for b in bins)

	def stock_count():
		return sum(1 for b in bins if b["source"] == "Stock")

	def rec(i):
		if state["stop"]:
			return
		state["nodes"] += 1
		if state["nodes"] > node_limit:
			state["stop"] = True
			return
		if i == len(items):
			state["best"] = [dict(b, pieces=list(b["pieces"])) for b in bins if b["pieces"]]
			state["target"] = stock_count()                   # only strictly better plans from now on
			return
		used_stock = stock_count()
		need = suffix[i] - free_space()
		if used_stock + max(0, int(math.ceil(need / cap_stock - 1e-9))) >= state["target"]:
			return
		p = items[i]
		f = foot(p)
		tried = set()
		for b in bins:
			room = b["cap"] - b["used"]
			if room < f - 1e-9:
				continue
			key = (b["source"], round(room, 6))
			if key in tried:                                  # a bin in the same state gives the same sub-problem
				continue
			tried.add(key)
			b["used"] += f
			b["pieces"].append(p)
			rec(i + 1)
			b["pieces"].pop()
			b["used"] -= f
			if state["stop"]:
				return
		if used_stock + 1 < state["target"] and f <= cap_stock + 1e-9:
			nb = {"source": "Stock", "length_mm": stock_mm, "cap": cap_stock, "used": f, "pieces": [p]}
			bins.append(nb)
			rec(i + 1)
			bins.pop()

	rec(0)
	return state["best"], not state["stop"], state["nodes"]


def optimise(pieces, stock_mm, kerf=0.0, allowance=0.0, end_trim=0.0, remnants=(), min_remnant_mm=500.0, exact=False, node_limit=200000, max_exact_pieces=60):
	"""pieces: flat list from expand(); remnants: lengths (mm) of reusable offcuts.
	Returns {"bars": [...], "summary": {...}}. Each bar: source, length_mm, pieces, used_mm, offcut_mm, reusable.
	The summary also holds lower_bound_bars, proven_optimal (fewest new bars proven), exact_ran and search_nodes."""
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
	plan = best[1]
	lb = lower_bound(pieces, stock_mm, kerf, allowance, end_trim, remnants)
	have = sum(b["source"] == "Stock" for b in plan)
	proven, ran, nodes = have <= lb, False, 0
	if exact and not proven and len(pieces) <= max_exact_pieces:
		found, finished, nodes = _exact(pieces, stock_mm, list(remnants), kerf, allowance, end_trim, have, node_limit)
		ran = True
		if found:
			plan = found
			have = sum(b["source"] == "Stock" for b in plan)
		proven = finished or have <= lb                       # finished and nothing better found: the heuristic count is optimal
	bars = []
	for i, b in enumerate(plan, 1):
		offcut = b["length_mm"] - b["used"]
		bars.append({"bar_no": i, "source": b["source"], "length_mm": b["length_mm"], "pieces": sorted(b["pieces"], key=lambda p: -p["length_mm"]),
			"used_mm": round(b["used"], 2), "offcut_mm": round(offcut, 2), "reusable": offcut >= min_remnant_mm - 1e-9 and b["source"] == "Stock" or
			(b["source"] == "Remnant" and offcut >= min_remnant_mm - 1e-9)})
	piece_mm = sum(p["length_mm"] for p in pieces)
	summary = _summary(bars, piece_mm)
	summary.update({"lower_bound_bars": lb, "proven_optimal": bool(proven), "exact_ran": ran, "search_nodes": nodes})
	return {"bars": bars, "summary": summary}


def _summary(bars, piece_mm):
	stock = [b for b in bars if b["source"] == "Stock"]
	total = sum(b["length_mm"] for b in bars)
	waste = sum(b["offcut_mm"] for b in bars if not b["reusable"])
	return {"lower_bound_bars": 0, "proven_optimal": True, "exact_ran": False, "search_nodes": 0,
		"stock_bars": len(stock), "remnant_bars": len(bars) - len(stock), "pieces": sum(len(b["pieces"]) for b in bars),
		"piece_mm": round(piece_mm, 2), "bar_mm": round(total, 2), "reusable_mm": round(sum(b["offcut_mm"] for b in bars if b["reusable"]), 2),
		"scrap_mm": round(waste, 2), "utilisation_percent": round(piece_mm / total * 100, 2) if total else 0}


def group_pieces(bar):
	"""[(length, count)] longest first, for compact display."""
	acc = {}
	for p in bar["pieces"]:
		acc[p["length_mm"]] = acc.get(p["length_mm"], 0) + 1
	return sorted(acc.items(), key=lambda kv: -kv[0])
