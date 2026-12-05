"""Machine export adapters (pure). An adapter turns a cutting plan into text for a saw / CNC / spreadsheet.

Adapters are registered by name, so a machine-specific format is one function. Only formats that need no vendor
specification are shipped: Generic CSV, Saw List (text) and JSON. Vendor formats (Elumatec, Schirmer, Emmegi ...) are
deliberately not guessed; add them with @adapter("Name") once the machine's format specification is available.

plan = {"name", "profile": {...}, "bars": [{"bar_no","source","length_mm","pieces":[{"length_mm","piece","angle_1","angle_2","joint_type","refs"}],"offcut_mm"}]}
"""
import csv
import io
import json

ADAPTERS = {}


def adapter(name):
	def deco(fn):
		ADAPTERS[name] = fn
		return fn
	return deco


def _g(p, k, d=""):
	v = p.get(k)
	return d if v is None else v


@adapter("Generic CSV")
def generic_csv(plans):
	out = io.StringIO()
	w = csv.writer(out, lineterminator="\n")
	w.writerow(["profile", "bar_no", "bar_source", "bar_length_mm", "seq", "piece", "length_mm", "angle_1", "angle_2", "joint", "panels", "offcut_mm"])
	for pl in plans:
		for b in pl["bars"]:
			for i, p in enumerate(b["pieces"], 1):
				w.writerow([pl["profile"], b["bar_no"], b["source"], b["length_mm"], i, _g(p, "piece"), p["length_mm"], _g(p, "angle_1", 0), _g(p, "angle_2", 0),
					_g(p, "joint_type"), _g(p, "refs"), b["offcut_mm"] if i == len(b["pieces"]) else ""])
	return out.getvalue()


@adapter("Saw List (text)")
def saw_list(plans):
	lines = []
	for pl in plans:
		lines.append("PROFILE {0}".format(pl["profile"]))
		for b in pl["bars"]:
			lines.append("  Bar {0} [{1} {2:g} mm]".format(b["bar_no"], b["source"], b["length_mm"]))
			for p in b["pieces"]:
				ang = "{:g}/{:g}".format(_g(p, "angle_1", 0) or 0, _g(p, "angle_2", 0) or 0)
				lines.append("    {0:>9g} mm  {1}  {2}".format(p["length_mm"], ang, _g(p, "piece")))
			lines.append("    offcut {0:g} mm".format(b["offcut_mm"]))
	return "\n".join(lines) + "\n"


@adapter("JSON")
def json_export(plans):
	return json.dumps(plans, indent=1, sort_keys=True)


def export(name, plans):
	if name not in ADAPTERS:
		raise ValueError("Unknown export format '{0}'. Available: {1}".format(name, ", ".join(sorted(ADAPTERS))))
	return ADAPTERS[name](plans)
