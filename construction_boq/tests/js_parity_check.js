// Loads public/js/estimate_enhance.js with stubbed Frappe globals and prints the calc results for
// the cases on stdin (JSON list of [width, height, qty]) so Python can compare with estimate_calc.py.
const fs = require("fs"), vm = require("vm"), path = require("path");
const ns = {};
const sandbox = {
	window: {}, document: { getElementById: () => null }, console,
	flt: (v) => Number(v) || 0,
	frappe: { provide: (n) => { ns.provided = n; sandbox.construction_boq = sandbox.construction_boq || {}; sandbox.construction_boq.estimate = {}; },
		ui: { form: { on: () => {} } }, utils: { escape_html: (s) => s } },
	$: () => ({ on() {}, off() {} }), __: (s) => s, format_currency: (v) => String(v),
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../public/js/estimate_enhance.js"), "utf8"), sandbox);
const E = sandbox.construction_boq.estimate;
const cases = JSON.parse(fs.readFileSync(0, "utf8"));
console.log(JSON.stringify(cases.map(([w, h, q]) => {
	const per = E.perimeter(w, h);
	return [E.total_lm(w, h, q), per, E.perimeter_qty(per, 4), E.lm_qty(E.total_lm(w, h, q))];
})));
