"""Shared catalogue-import helpers (pure): reading CSV / Excel, header mapping, duplicate detection.

Duplicate detection, for any catalogue:
* exact: the code already exists  -> handled by the chosen policy (update / skip / error)
* similar: the code differs from an existing one only by case, spaces, dashes, dots or underscores
  (FR-1 / fr 1 / FR_1) -> always an error, so the same item is not created twice under two spellings
* inside the file: exact or similar repeats -> error on the later line
"""
import csv
import io
import re

POLICIES = ("update", "skip", "error")


def normalise_key(code):
	return re.sub(r"[\s\-_./]+", "", (code or "").strip()).lower()


def header_key(h, aliases):
	k = (h or "").strip().lower().replace(" ", "_").replace("/", "_")
	return aliases.get(k, k)


def parse_text(text, required, optional, aliases):
	"""CSV text -> (rows with canonical keys and _line, errors). Unknown columns are reported, never ignored silently."""
	rdr = csv.reader(io.StringIO(text.lstrip("\ufeff")))
	try:
		header = next(rdr)
	except StopIteration:
		return [], ["The file is empty"]
	keys = [header_key(h, aliases) for h in header]
	errors = ["Unknown column '{0}'".format(h) for h, k in zip(header, keys) if k and k not in required + optional]
	errors += ["Missing required column '{0}'".format(r) for r in required if r not in keys]
	if errors:
		return [], errors
	rows = []
	for n, rec in enumerate(rdr, start=2):
		if not any((c or "").strip() for c in rec):
			continue
		rows.append(dict({k: (v or "").strip() for k, v in zip(keys, rec)}, _line=n))
	return rows, []


def _cell(v):
	if v is None:
		return ""
	if isinstance(v, float) and v.is_integer():
		return str(int(v))
	return str(v)


def to_csv_text(filename, content):
	"""CSV or XLSX file content (bytes or text) -> CSV text. Only the first sheet of a workbook is read."""
	name = (filename or "").lower()
	if name.endswith((".xlsx", ".xlsm")):
		try:
			import openpyxl
		except ImportError:  # pragma: no cover
			raise ValueError("Excel files need the openpyxl package; save the sheet as CSV instead")
		wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
		ws = wb.worksheets[0]
		out = io.StringIO()
		w = csv.writer(out)
		for row in ws.iter_rows(values_only=True):
			w.writerow([_cell(c) for c in row])
		wb.close()
		return out.getvalue()
	if name.endswith(".xls"):
		raise ValueError("Old .xls files are not supported; save the sheet as .xlsx or CSV")
	return content.decode("utf-8-sig") if isinstance(content, bytes) else content


def classify(code, existing, on_duplicate="update"):
	"""existing: iterable of codes already in the system. Returns ("create"|"update"|"skip"|"error", message|None)."""
	if on_duplicate not in POLICIES:
		raise ValueError("Unknown duplicate policy {0}".format(on_duplicate))
	if code in existing:
		if on_duplicate == "error":
			return "error", "{0} already exists".format(code)
		return on_duplicate, None
	n = normalise_key(code)
	for e in existing:
		if normalise_key(e) == n:
			return "error", "{0} looks like the existing {1} (same code apart from spacing or punctuation)".format(code, e)
	return "create", None


class Seen:
	"""Tracks codes already read from the file, exact and similar."""

	def __init__(self):
		self._by_norm = {}

	def check(self, code, line):
		n = normalise_key(code)
		first = self._by_norm.get(n)
		if first is None:
			self._by_norm[n] = (code, line)
			return None
		c, l = first
		if c == code:
			return "{0} appears more than once in the file (first on line {1})".format(code, l)
		return "{0} looks like {1} on line {2} (same code apart from spacing or punctuation)".format(code, c, l)
