"""SVG elevation drawing for a Product Design (pure Python; input is the dict from product_geometry.build_layout).

Opening symbols follow the common elevation convention (seen from outside): the apex of the symbol is on the hinge side.
"""
from xml.sax.saxutils import escape

SYMBOLS = ("Fixed", "Hinged Side", "Hung Top", "Hung Bottom", "Tilt Turn", "Slide", "Pivot", "Fold", "Lift Slide")


def _dash(x1, y1, x2, y2):
	return '<line x1="{:.1f}" y1="{:.1f}" x2="{:.1f}" y2="{:.1f}" stroke="#222" stroke-width="1" stroke-dasharray="6 4"/>'.format(x1, y1, x2, y2)


def _solid(x1, y1, x2, y2, w=1.4):
	return '<line x1="{:.1f}" y1="{:.1f}" x2="{:.1f}" y2="{:.1f}" stroke="#222" stroke-width="{}"/>'.format(x1, y1, x2, y2, w)


def _arrow(x1, y, x2):
	d = 1 if x2 >= x1 else -1
	return (_solid(x1, y, x2, y, 1.6) + _solid(x2, y, x2 - d * 9, y - 5, 1.6) + _solid(x2, y, x2 - d * 9, y + 5, 1.6))


def opening_symbol(symbol, direction, x, y, w, h):
	"""Return SVG for one panel's opening symbol; x, y, w, h in drawing units."""
	d = (direction or "").lower()
	right = d.startswith("r")
	up = d.startswith("u") or d.startswith("t")
	cx, cy = x + w / 2, y + h / 2
	if symbol == "Hinged Side":
		hx = x + w if right else x
		ox = x if right else x + w
		return _dash(ox, y, hx, cy) + _dash(ox, y + h, hx, cy)
	if symbol == "Hung Top":
		return _dash(x, y + h, cx, y) + _dash(x + w, y + h, cx, y)
	if symbol == "Hung Bottom":
		return _dash(x, y, cx, y + h) + _dash(x + w, y, cx, y + h)
	if symbol == "Tilt Turn":
		return opening_symbol("Hinged Side", direction, x, y, w, h) + opening_symbol("Hung Bottom", direction, x, y, w, h)
	if symbol == "Slide":
		a, b = (x + w * 0.2, x + w * 0.8)
		return _arrow(a, cy, b) if right else _arrow(b, cy, a)
	if symbol == "Lift Slide":
		a, b = (x + w * 0.2, x + w * 0.8)
		return (_arrow(a, cy, b) if right else _arrow(b, cy, a)) + _solid(cx, cy + 12, cx, cy + 28) + _solid(cx - 6, cy + 20, cx, cy + 12) + _solid(cx + 6, cy + 20, cx, cy + 12)
	if symbol == "Pivot":
		return _dash(cx, y, cx, y + h) + '<circle cx="{:.1f}" cy="{:.1f}" r="3" fill="#222"/>'.format(cx, cy)
	if symbol == "Fold":
		n = 4
		pts = " ".join("{:.1f},{:.1f}".format(x + w * i / n, y + (h * 0.35 if i % 2 else h * 0.65)) for i in range(n + 1))
		return '<polyline points="{}" fill="none" stroke="#222" stroke-width="1.4"/>'.format(pts)
	return ""  # Fixed: no symbol


def render_svg(layout, symbols=None, title="", code="", revision=1, max_px=520):
	"""layout: product_geometry.build_layout() result. symbols: {opening_type_name: symbol} from the Opening Type master."""
	symbols = symbols or {}
	W, H = layout["width"], layout["height"]
	margin_l, margin_t, margin_b, margin_r = 60, 44, 78, 60
	k = max_px / max(W, H)
	pw, ph = W * k, H * k
	tw, th = pw + margin_l + margin_r, ph + margin_t + margin_b + 40
	ox, oy = margin_l, margin_t
	X = lambda v: ox + v * k
	Y = lambda v: oy + v * k

	s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {:.0f} {:.0f}" width="{:.0f}" height="{:.0f}" font-family="Arial, sans-serif" font-size="11">'.format(tw, th, tw, th)]
	s.append('<rect x="0" y="0" width="{:.0f}" height="{:.0f}" fill="#fff"/>'.format(tw, th))
	s.append('<rect class="frame" x="{:.1f}" y="{:.1f}" width="{:.1f}" height="{:.1f}" fill="#c9ced6" stroke="#222" stroke-width="1.6"/>'.format(ox, oy, pw, ph))
	for m in layout["mullions"]:
		s.append('<rect class="mullion" x="{:.1f}" y="{:.1f}" width="{:.1f}" height="{:.1f}" fill="#b3b9c3" stroke="#222"/>'.format(X(m["x"]), Y(m["y"]), m["w"] * k, m["h"] * k))
	for t in layout["transoms"]:
		s.append('<rect class="transom" x="{:.1f}" y="{:.1f}" width="{:.1f}" height="{:.1f}" fill="#b3b9c3" stroke="#222"/>'.format(X(t["x"]), Y(t["y"]), t["w"] * k, t["h"] * k))
	for p in layout["panels"]:
		x, y, w, h = X(p["x"]), Y(p["y"]), p["width"] * k, p["height"] * k
		s.append('<rect class="panel" data-col="{}" data-row="{}" x="{:.1f}" y="{:.1f}" width="{:.1f}" height="{:.1f}" fill="#dff1fb" stroke="#222"/>'.format(p["column_no"], p["row_no"], x, y, w, h))
		sym = symbols.get(p.get("opening_type"), p.get("symbol") or ("Fixed" if not p.get("opening_type") else ""))
		s.append(opening_symbol(sym, p.get("direction"), x, y, w, h))
		label = "{:g} x {:g}".format(p["width"], p["height"])
		s.append('<text x="{:.1f}" y="{:.1f}" text-anchor="middle" fill="#345">{}</text>'.format(x + w / 2, y + h - 6, escape(label)))
	# dimensions
	dy = oy + ph + 18
	for c in layout["columns"]:
		x1, x2 = X(c["x"]), X(c["x"] + c["width"])
		s.append(_solid(x1, dy, x2, dy, 1) + _solid(x1, dy - 4, x1, dy + 4, 1) + _solid(x2, dy - 4, x2, dy + 4, 1))
		s.append('<text x="{:.1f}" y="{:.1f}" text-anchor="middle">{:g}</text>'.format((x1 + x2) / 2, dy - 4, c["width"]))
	dy2 = dy + 22
	s.append(_solid(ox, dy2, ox + pw, dy2, 1) + _solid(ox, dy2 - 4, ox, dy2 + 4, 1) + _solid(ox + pw, dy2 - 4, ox + pw, dy2 + 4, 1))
	s.append('<text x="{:.1f}" y="{:.1f}" text-anchor="middle" font-weight="bold">{:g}</text>'.format(ox + pw / 2, dy2 - 4, W))
	dx = ox + pw + 22
	s.append(_solid(dx, oy, dx, oy + ph, 1) + _solid(dx - 4, oy, dx + 4, oy, 1) + _solid(dx - 4, oy + ph, dx + 4, oy + ph, 1))
	s.append('<text x="{:.1f}" y="{:.1f}" text-anchor="middle" font-weight="bold" transform="rotate(90 {:.1f} {:.1f})">{:g}</text>'.format(dx + 14, oy + ph / 2, dx + 14, oy + ph / 2, H))
	s.append('<text x="{:.1f}" y="20" font-size="14" font-weight="bold">{}</text>'.format(ox, escape(title or "")))
	s.append('<text x="{:.1f}" y="{:.1f}" fill="#555">{}</text>'.format(ox, th - 8, escape("{}  Rev {}  |  dimensions in cm".format(code or "", revision))))
	s.append("</svg>")
	return "".join(s)
