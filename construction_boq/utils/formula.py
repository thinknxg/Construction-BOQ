"""Safe arithmetic formula evaluator for engineering rules (cutting lengths, quantities, glass sizes, hardware qty).

Only numbers, known variable names, + - * / // % **, unary +/-, parentheses and a few functions
(min, max, abs, round, ceil, floor) are allowed. Anything else (attribute access, calls to other names,
strings, subscripts, comprehensions...) is rejected, so rules can be edited by administrators without
giving them code execution.
"""
import ast
import math
import operator as op

FUNCS = {"min": min, "max": max, "abs": abs, "round": round, "ceil": math.ceil, "floor": math.floor}
BIN = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.FloorDiv: op.floordiv, ast.Mod: op.mod, ast.Pow: op.pow}
UN = {ast.UAdd: op.pos, ast.USub: op.neg}
MAX_LEN = 300


class FormulaError(ValueError):
	pass


def _parse(expr):
	if not isinstance(expr, str) or not expr.strip():
		raise FormulaError("Formula is empty")
	if len(expr) > MAX_LEN:
		raise FormulaError("Formula is too long")
	try:
		return ast.parse(expr.strip(), mode="eval").body
	except SyntaxError:
		raise FormulaError("Syntax error in formula: {0}".format(expr))


def names_used(expr):
	return {n.id for n in ast.walk(_parse(expr)) if isinstance(n, ast.Name) and n.id not in FUNCS}


def _eval(node, env):
	if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
		return node.value
	if isinstance(node, ast.Name):
		if node.id not in env:
			raise FormulaError("Unknown variable {0}".format(node.id))
		return env[node.id]
	if isinstance(node, ast.BinOp) and type(node.op) in BIN:
		a, b = _eval(node.left, env), _eval(node.right, env)
		if isinstance(node.op, ast.Pow) and (abs(b) > 6 or abs(a) > 1e6):
			raise FormulaError("Exponent too large")
		try:
			return BIN[type(node.op)](a, b)
		except ZeroDivisionError:
			raise FormulaError("Division by zero")
	if isinstance(node, ast.UnaryOp) and type(node.op) in UN:
		return UN[type(node.op)](_eval(node.operand, env))
	if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCS and not node.keywords:
		return FUNCS[node.func.id](*[_eval(a, env) for a in node.args])
	raise FormulaError("Not allowed in a formula: {0}".format(type(node).__name__))


def evaluate(expr, env):
	return float(_eval(_parse(expr), env))


def validate(expr, allowed):
	"""Raise FormulaError when the formula is malformed, uses a disallowed construct or an unknown variable."""
	node = _parse(expr)
	unknown = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and n.id not in FUNCS} - set(allowed)
	if unknown:
		raise FormulaError("Unknown variable(s): {0}".format(", ".join(sorted(unknown))))
	# structural check with dummy values
	_eval(node, {k: 1.0 for k in allowed})
