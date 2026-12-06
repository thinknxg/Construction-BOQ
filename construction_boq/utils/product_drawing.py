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


def _div_attrs(d, axis):
	"""data-* attributes the browser uses to drag a divider (see public/js/product_design_drag.js); springing transoms are fixed."""
	if not d.get("kind"):
		return 'data-fixed="1"'
	return 'data-kind="{}" data-index="{}" data-col="{}" data-node="{}" data-axis="{}"'.format(d["kind"], d.get("index", 0), d.get("column_no", 0), d.get("node", ""), axis)


def handle_mark(p, x, y, w, h):
	"""A small handle bar on the side away from the hinge (or where handle_position says); lock shown as a dot below it."""
	if not p.get("handle_item") and not p.get("lock_item"):
		return ""
	pos = (p.get("handle_position") or "").lower()
	if not pos:
		pos = "left" if (p.get("direction") or "").lower().startswith("r") else "right"
	hx = x + 6 if pos == "left" else (x + w - 9 if pos == "right" else x + w / 2 - 1.5)
	cy = y + h / 2
	out = ""
	if p.get("handle_item"):
		out += '<rect class="handle" x="{:.1f}" y="{:.1f}" width="3" height="16" rx="1.5" fill="#333"/>'.format(hx, cy - 8)
	if p.get("lock_item"):
		out += '<circle class="lock" cx="{:.1f}" cy="{:.1f}" r="2.6" fill="#b00020"/>'.format(hx + 1.5, cy + 14)
	return out


def _arc_path(x1, y1, x2, y2, radius):
	return "A {:.1f} {:.1f} 0 0 1 {:.1f} {:.1f}".format(radius, radius, x2, y2)


def render_svg(layout, symbols=None, title="", code="", revision=1, max_px=520, frame_fill=None):
	"""layout: product_geometry.build_layout() result. symbols: {opening_type_name: symbol} from the Opening Type master.
	frame_fill: optional CSS colour for the frame (the design's colour)."""
	symbols = symbols or {}
	W, H = layout["width"], layout["height"]
	margin_l, margin_t, margin_b, margin_r = 60, 44, 78, 60
	k = max_px / max(W, H)
	pw, ph = W * k, H * k
	tw, th = pw + margin_l + margin_r, ph + margin_t + margin_b + 40
	ox, oy = margin_l, margin_t
	X = lambda v: ox + v * k
	Y = lambda v: oy + v * k

	s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {:.0f} {:.0f}" width="{:.0f}" height="{:.0f}" font-family="Arial, sans-serif" font-size="11" data-k="{:.5f}" data-ox="{:.1f}" data-oy="{:.1f}">'.format(tw, th, tw, th, k, ox, oy)]
	s.append('<rect x="0" y="0" width="{:.0f}" height="{:.0f}" fill="#fff"/>'.format(tw, th))
	ffill = frame_fill or "#c9ced6"

	def draw_frame(x0, y0, w0, h0, arch0, f0, outline0=None):
		if outline0 and outline0.get("type") == "polygon":
			pts = " ".join("{:.1f},{:.1f}".format(X(x0 + a), Y(y0 + b)) for a, b in outline0["points"])
			return '<polygon class="frame" points="{}" fill="{}" stroke="#222" stroke-width="1.6"/>'.format(pts, ffill)
		if outline0 and outline0.get("type") == "ellipse":
			return '<ellipse class="frame" cx="{:.1f}" cy="{:.1f}" rx="{:.1f}" ry="{:.1f}" fill="{}" stroke="#222" stroke-width="1.6"/>'.format(
				X(x0 + w0 / 2), Y(y0 + h0 / 2), w0 / 2 * k, h0 / 2 * k, ffill)
		if arch0:
			ro = arch0["radius"] + f0                                  # outer edge: concentric with the glazing arch
			rise_o = ro - (ro * ro - (w0 / 2) ** 2) ** 0.5 if ro >= w0 / 2 else w0 / 2
			return '<path class="frame" d="M {:.1f} {:.1f} {} L {:.1f} {:.1f} L {:.1f} {:.1f} Z" fill="{}" stroke="#222" stroke-width="1.6"/>'.format(
				X(x0), Y(y0 + rise_o), _arc_path(0, 0, X(x0 + w0), Y(y0 + rise_o), ro * k), X(x0 + w0), Y(y0 + h0), X(x0), Y(y0 + h0), ffill)
		return '<rect class="frame" x="{:.1f}" y="{:.1f}" width="{:.1f}" height="{:.1f}" fill="{}" stroke="#222" stroke-width="1.6"/>'.format(X(x0), Y(y0), w0 * k, h0 * k, ffill)

	arch = layout.get("arch")
	if layout.get("frames"):
		for fr in layout["frames"]:
			s.append(draw_frame(fr["x"], fr["y"], fr["w"], fr["h"], fr.get("arch"), fr["frame"], fr.get("outline")))
			s.append('<text x="{:.1f}" y="{:.1f}" font-size="10" fill="#777">{}</text>'.format(X(fr["x"]) + 3, Y(fr["y"]) - 3, escape(fr.get("label", ""))))
	else:
		s.append(draw_frame(0, 0, layout["width"], layout["height"], arch, layout["frame"], layout.get("outline")))
	for mi, m in enumerate(layout["mullions"]):
		s.append('<rect class="mullion divider" {} x="{:.1f}" y="{:.1f}" width="{:.1f}" height="{:.1f}" fill="#b3b9c3" stroke="#222"/>'.format(_div_attrs(m, "v"), X(m["x"]), Y(m["y"]), m["w"] * k, m["h"] * k))
	for t in layout["transoms"]:
		s.append('<rect class="transom divider" {} x="{:.1f}" y="{:.1f}" width="{:.1f}" height="{:.1f}" fill="#b3b9c3" stroke="#222"/>'.format(_div_attrs(t, "h"), X(t["x"]), Y(t["y"]), t["w"] * k, t["h"] * k))
	for p in layout["panels"]:
		x, y, w, h = X(p["x"]), Y(p["y"]), p["width"] * k, p["height"] * k
		if p.get("shape") == "Slope" and p.get("polygon"):
			pts = " ".join("{:.1f},{:.1f}".format(X(a), Y(b)) for a, b in p["polygon"])
			s.append('<polygon class="panel" data-ref="{}" points="{}" fill="#dff1fb" stroke="#222"/>'.format(p.get("ref") or "", pts))
		elif p.get("shape") == "Ellipse":
			s.append('<ellipse class="panel" data-ref="{}" cx="{:.1f}" cy="{:.1f}" rx="{:.1f}" ry="{:.1f}" fill="#dff1fb" stroke="#222"/>'.format(p.get("ref") or "", x + w / 2, y + h / 2, w / 2, h / 2))
		elif p.get("shape") == "Arch" and p.get("radius"):
			s.append('<path class="panel" data-ref="{}" d="M {:.1f} {:.1f} {} Z" fill="#dff1fb" stroke="#222"/>'.format(p.get("ref") or "", x, y + h, _arc_path(0, 0, x + w, y + h, p["radius"] * k)))
		else:
			s.append('<rect class="panel" data-ref="{}" data-col="{}" data-row="{}" x="{:.1f}" y="{:.1f}" width="{:.1f}" height="{:.1f}" fill="#dff1fb" stroke="#222"/>'.format(
				p.get("ref") or "", p["column_no"], p["row_no"], x, y, w, h))
		sym = symbols.get(p.get("opening_type"), p.get("symbol") or ("Fixed" if not p.get("opening_type") else ""))
		s.append(opening_symbol(sym, p.get("direction"), x, y, w, h))
		s.append(handle_mark(p, x, y, w, h))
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
