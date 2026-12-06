"""User-defined machine export formats (pure).

No vendor format is built in or guessed. Whoever has a machine's format specification (Elumatec, Schirmer, Emmegi, Pertici,
Graf, Stuerz ...) describes it once as a set of line templates; this module renders a cutting plan with them. A template line
may use {placeholders} and, for numbers, a format spec: {length_mm:.1f}, {bar_no:03d}. {{ and }} are literal braces.

Sections (each optional, each may be several lines):
	header         once at the top            plan, profile_count, bar_count, piece_count, today
	profile_start  per profile                profile, bar_count, piece_count
	bar_start      per bar                    profile, bar_no, seq (bar position in the file), bar_source, bar_length_mm, bar_piece_count, offcut_mm
	piece          per piece                  profile, bar_no, seq (piece position in the bar), piece, length_mm, angle_1, angle_2, joint, refs, bar_length_mm
	bar_end        per bar                    as bar_start
	profile_end    per profile                as profile_start
	footer         once at the bottom         as header
A format has one kind: a Profile Cutting Plan (the sections above) or a Glass Cutting Plan:
	header         once at the top            plan, sheet_count, piece_count, today
	sheet_start    per sheet                  glass_type, sheet_no, seq (sheet position in the file), source (Stock / Remnant), sheet_width_mm, sheet_height_mm, sheet_piece_count, utilisation_percent
	glass_piece    per pane on the sheet      glass_type, sheet_no, seq, x_mm, y_mm (pane's top-left corner from the sheet's top-left), width_mm, height_mm, rotated (0 / 1), label
	sheet_end      per sheet                  as sheet_start
	footer         once at the bottom         as header
A format also sets the line ending (LF or CRLF), the decimal separator (. or ,) and the file extension.
"""
import re
from decimal import ROUND_HALF_UP, Decimal

SECTIONS = ("header", "profile_start", "bar_start", "piece", "bar_end", "profile_end", "footer")
FILE_VARS = ("plan", "profile_count", "bar_count", "piece_count", "today")
PROFILE_VARS = ("profile", "bar_count", "piece_count")
BAR_VARS = ("profile", "bar_no", "seq", "bar_source", "bar_length_mm", "bar_piece_count", "offcut_mm")
PIECE_VARS = ("profile", "bar_no", "seq", "piece", "length_mm", "angle_1", "angle_2", "joint", "refs", "bar_length_mm")
VARS = {"header": FILE_VARS, "footer": FILE_VARS, "profile_start": PROFILE_VARS, "profile_end": PROFILE_VARS,
	"bar_start": BAR_VARS, "bar_end": BAR_VARS, "piece": PIECE_VARS}
GLASS_SECTIONS = ("header", "sheet_start", "glass_piece", "sheet_end", "footer")
GLASS_FILE_VARS = ("plan", "sheet_count", "piece_count", "today")
SHEET_VARS = ("glass_type", "sheet_no", "seq", "source", "sheet_width_mm", "sheet_height_mm", "sheet_piece_count", "utilisation_percent")
GLASS_PIECE_VARS = ("glass_type", "sheet_no", "seq", "x_mm", "y_mm", "width_mm", "height_mm", "rotated", "label")
GLASS_VARS = {"header": GLASS_FILE_VARS, "footer": GLASS_FILE_VARS, "sheet_start": SHEET_VARS, "sheet_end": SHEET_VARS, "glass_piece": GLASS_PIECE_VARS}
GLASS_KIND = "Glass Cutting Plan"
TEXT_VARS = {"plan", "profile", "bar_source", "piece", "joint", "refs", "today", "glass_type", "source", "label"}

_TOKEN = re.compile(r"\{\{|\}\}|\{([A-Za-z_][A-Za-z0-9_]*)(?::([^{}]*))?\}|[{}]")
_SPEC = re.compile(r"^[<>^]?[+ ]?0?\d*(\.\d+)?[dfg]?$")


class FormatError(ValueError):
	pass


def _tokens(template):
	pos = 0
	for m in _TOKEN.finditer(template or ""):
		if m.start() > pos:
			yield "text", template[pos:m.start()], None
		g = m.group(0)
		if g == "{{":
			yield "text", "{", None
		elif g == "}}":
			yield "text", "}", None
		elif m.group(1):
			yield "var", m.group(1), m.group(2)
		else:
			raise FormatError("A single '{0}' in a template: write {0}{0} for a literal brace".format(g))
		pos = m.end()
	if pos < len(template or ""):
		yield "text", template[pos:], None


def _tables(fmt):
	return (GLASS_SECTIONS, GLASS_VARS) if fmt.get("applies_to") == GLASS_KIND else (SECTIONS, VARS)


def validate(fmt):
	"""Problems with a format definition (empty list = usable). fmt["applies_to"] = "Glass Cutting Plan" selects the glass sections."""
	problems = []
	sections, table = _tables(fmt)
	if not any((fmt.get(s) or "").strip() for s in sections):
		problems.append("Fill in at least one template")
	if (fmt.get("line_ending") or "LF") not in ("LF", "CRLF"):
		problems.append("Line ending must be LF or CRLF")
	if (fmt.get("decimal_separator") or ".") not in (".", ","):
		problems.append("Decimal separator must be . or ,")
	for s in sections:
		try:
			for kind, name, spec in _tokens(fmt.get(s)):
				if kind != "var":
					continue
				if name not in table[s]:
					problems.append("{0}: unknown field {{{1}}} (available: {2})".format(s, name, ", ".join(table[s])))
				elif spec is not None:
					if name in TEXT_VARS:
						if not re.fullmatch(r"[<>^]?\d*", spec):
							problems.append("{0}: {{{1}:{2}}} text fields only accept a width such as :<12".format(s, name, spec))
					elif not _SPEC.match(spec):
						problems.append("{0}: {{{1}:{2}}} is not a number format such as .1f or 03d".format(s, name, spec))
		except FormatError as e:
			problems.append("{0}: {1}".format(s, e))
	return problems


def _fmt_value(name, value, spec, decimal):
	if name in TEXT_VARS:
		return format("" if value is None else str(value), spec or "")
	v = 0 if value in (None, "") else value
	if spec:
		if spec.endswith("d"):
			text = format(int(round(float(v))), spec)
		elif spec.endswith("f") and "." in spec:        # round half up like the rest of the app, not binary float rounding
			places = int(spec[spec.index(".") + 1:-1] or 0)
			text = format(Decimal(repr(float(v))).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP), spec)
		else:
			text = format(float(v), spec)
	else:
		text = "{:g}".format(float(v)) if isinstance(v, float) or not float(v).is_integer() else str(int(v))
	return text.replace(".", ",") if decimal == "," else text


def _line(template, values, decimal):
	out = []
	for kind, name, spec in _tokens(template):
		out.append(name if kind == "text" else _fmt_value(name, values.get(name), spec, decimal))
	return "".join(out)


def render(fmt, plans, today=""):
	"""plans: cnc_export plan list. Returns the file text. Raises FormatError for an unusable format."""
	problems = validate(fmt)
	if problems:
		raise FormatError("; ".join(problems))
	nl = "\r\n" if (fmt.get("line_ending") or "LF") == "CRLF" else "\n"
	dec = fmt.get("decimal_separator") or "."
	lines = []

	def emit(section, values):
		t = fmt.get(section)
		if t and t.strip():
			for ln in str(t).replace("\r\n", "\n").split("\n"):
				lines.append(_line(ln, values, dec))

	bars_all = sum(len(p["bars"]) for p in plans)
	pieces_all = sum(len(b["pieces"]) for p in plans for b in p["bars"])
	top = {"plan": plans[0].get("plan", "") if plans else "", "profile_count": len(plans), "bar_count": bars_all, "piece_count": pieces_all, "today": today}
	emit("header", top)
	seq_bar = 0
	for pl in plans:
		pv = {"profile": pl["profile"], "bar_count": len(pl["bars"]), "piece_count": sum(len(b["pieces"]) for b in pl["bars"])}
		emit("profile_start", pv)
		for b in pl["bars"]:
			seq_bar += 1
			bv = {"profile": pl["profile"], "bar_no": b["bar_no"], "seq": seq_bar, "bar_source": b["source"], "bar_length_mm": b["length_mm"],
				"bar_piece_count": len(b["pieces"]), "offcut_mm": b["offcut_mm"]}
			emit("bar_start", bv)
			for i, p in enumerate(b["pieces"], 1):
				emit("piece", {"profile": pl["profile"], "bar_no": b["bar_no"], "seq": i, "piece": p.get("piece"), "length_mm": p["length_mm"],
					"angle_1": p.get("angle_1") or 0, "angle_2": p.get("angle_2") or 0, "joint": p.get("joint_type"), "refs": p.get("refs"),
					"bar_length_mm": b["length_mm"]})
			emit("bar_end", bv)
		emit("profile_end", pv)
	emit("footer", top)
	return nl.join(lines) + (nl if lines else "")


def render_glass(fmt, plan, sheets, today=""):
	"""plan: Glass Cutting Plan name; sheets: [{"glass_type","sheet_no","source","width_mm","height_mm","utilisation_percent",
	"placements": [{"x","y","w","h","rotated","label"}]}]. Returns the file text."""
	fmt = dict(fmt, applies_to=GLASS_KIND)
	problems = validate(fmt)
	if problems:
		raise FormatError("; ".join(problems))
	nl = "\r\n" if (fmt.get("line_ending") or "LF") == "CRLF" else "\n"
	dec = fmt.get("decimal_separator") or "."
	lines = []

	def emit(section, values):
		t = fmt.get(section)
		if t and t.strip():
			for ln in str(t).replace("\r\n", "\n").split("\n"):
				lines.append(_line(ln, values, dec))

	top = {"plan": plan, "sheet_count": len(sheets), "piece_count": sum(len(s["placements"]) for s in sheets), "today": today}
	emit("header", top)
	for i, sh in enumerate(sheets, 1):
		sv = {"glass_type": sh["glass_type"], "sheet_no": sh["sheet_no"], "seq": i, "source": sh.get("source") or "Stock", "sheet_width_mm": sh["width_mm"],
			"sheet_height_mm": sh["height_mm"], "sheet_piece_count": len(sh["placements"]), "utilisation_percent": sh.get("utilisation_percent")}
		emit("sheet_start", sv)
		for j, p in enumerate(sh["placements"], 1):
			emit("glass_piece", {"glass_type": sh["glass_type"], "sheet_no": sh["sheet_no"], "seq": j, "x_mm": p["x"], "y_mm": p["y"], "width_mm": p["w"],
				"height_mm": p["h"], "rotated": 1 if p.get("rotated") else 0, "label": p.get("label")})
		emit("sheet_end", sv)
	emit("footer", top)
	return nl.join(lines) + (nl if lines else "")
