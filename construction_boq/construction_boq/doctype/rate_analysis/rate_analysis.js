frappe.ui.form.on("Rate Analysis Item", {
	quantity(frm, cdt, cdn) { calc_amount(cdt, cdn); },
	rate(frm, cdt, cdn) { calc_amount(cdt, cdn); },
	component_type(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		row.item_code = null;
		row.labour_rate = null;
		row.equipment_rate = null;
		frm.refresh_field("rate_analysis_items");
	},
	item_code(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.item_code) return;
		frappe.db.get_value("Item Price", {"item_code": row.item_code, "selling": 0}, "price_list_rate")
			.then((r) => {
				if (r.message && r.message.price_list_rate) {
					frappe.model.set_value(cdt, cdn, "rate", r.message.price_list_rate);
					calc_amount(cdt, cdn);
				}
			});
	},
	labour_rate(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.labour_rate) return;
		frappe.db.get_value("Labour Rate", row.labour_rate, "rate").then((r) => {
			if (r.message) {
				frappe.model.set_value(cdt, cdn, "rate", r.message.rate);
				calc_amount(cdt, cdn);
			}
		});
	},
	equipment_rate(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.equipment_rate) return;
		frappe.db.get_value("Equipment Rate", row.equipment_rate, "rate").then((r) => {
			if (r.message) {
				frappe.model.set_value(cdt, cdn, "rate", r.message.rate);
				calc_amount(cdt, cdn);
			}
		});
	},
});

function calc_amount(cdt, cdn) {
	const row = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "amount", flt(row.quantity) * flt(row.rate));
}
