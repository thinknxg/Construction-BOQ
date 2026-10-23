function bom_wrap_rm_cost() {
	if (!window.erpnext || !erpnext.bom || erpnext.bom.__weight_wrapped) return;
	const orig = erpnext.bom.calculate_rm_cost;
	erpnext.bom.calculate_rm_cost = function (doc) {
		orig(doc);
		let total = 0, base_total = 0;
		(doc.items || []).forEach((row) => {
			const has_w = flt(row.length) && flt(row.weightkgm);
			const tw = has_w ? flt(row.length) * flt(row.weightkgm) * flt(row.qty) : 0;
			const amount = has_w ? tw * flt(row.rate) : flt(row.rate) * flt(row.qty);
			const base = amount * flt(doc.conversion_rate);
			frappe.model.set_value("BOM Item", row.name, "total_weight", tw);
			frappe.model.set_value("BOM Item", row.name, "amount", amount);
			frappe.model.set_value("BOM Item", row.name, "base_amount", base);
			total += amount;
			base_total += base;
		});
		cur_frm.set_value("raw_material_cost", total);
		cur_frm.set_value("base_raw_material_cost", base_total);
	};
	erpnext.bom.__weight_wrapped = true;
}

function bom_item_recalc(frm) {
	bom_wrap_rm_cost();
	if (window.erpnext && erpnext.bom) {
		erpnext.bom.calculate_rm_cost(frm.doc);
		erpnext.bom.calculate_total(frm.doc);
	}
}

frappe.ui.form.on("BOM", {
	setup() { bom_wrap_rm_cost(); },
	refresh() { bom_wrap_rm_cost(); },
});

frappe.ui.form.on("BOM Item", {
	length: bom_item_recalc,
	weightkgm: bom_item_recalc,
});
