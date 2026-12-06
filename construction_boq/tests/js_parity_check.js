// Loads public/js/estimate_enhance.js with stubbed Frappe globals and evaluates {works, rules} from stdin
// so Python can compare the browser formulas with utils/estimate_calc.py.
const fs = require("fs"), vm = require("vm"), path = require("path");
const sandbox = {
	window: {}, document: { getElementById: () => null }, console,
	flt: (v) => Number(v) || 0,
	frappe: { provide: () => { sandbox.construction_boq = { estimate: {} }; }, ui: { form: { on: () => {} } }, utils: { escape_html: (s) => s } },
	$: () => ({ on() {}, off() {} }), __: (s) => s, format_currency: (v) => String(v),
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../public/js/estimate_enhance.js"), "utf8"), sandbox);
const E = sandbox.construction_boq.estimate;
const { works, rules } = JSON.parse(fs.readFileSync(0, "utf8"));
const dims = E.work_dimensions(works), qty = {};
Object.keys(dims).forEach((t) => { qty[t] = {}; Object.keys(rules).forEach((g) => { qty[t][g] = E.auto_qty({ work_title: t, item_group: g }, dims, { rules }); }); });
console.log(JSON.stringify({ dims, qty, row: works.map((w) => [E.total_lm(w.width, w.height, w.qty), E.perimeter(w.width, w.height)]), unit: works.map((w) => E.unit_rate(w.net, w.qty)),
	cost: works.map((w) => [E.costing_net(w.net, w.qty, w.cprice, w.use), E.costing_variance(w.net, w.qty, w.cprice), E.exceeds(E.costing_variance(w.net, w.qty, w.cprice), w.limit)]) }));
