frappe.ui.form.on("Measurement Sheet", {
	boq(frm) {
		if (frm.doc.boq && frm.is_new()) {
			frm.call("get_boq_items").then(() => frm.refresh_field("measurement_sheet_items"));
		}
	},
	refresh(frm) {
		if (frm.doc.boq && frm.doc.docstatus === 0) {
			frm.add_custom_button(__("Fetch / Refresh BOQ Items"), () => {
				frappe.confirm(__("This reloads all rows from the BOQ and clears the quantities you entered. Continue?"), () => {
					frm.call("get_boq_items").then(() => {
						frm.refresh_field("measurement_sheet_items");
						frm.dirty();
					});
				});
			});
		}
	},
});

frappe.ui.form.on("Measurement Sheet Item", {
	current_qty(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		const cumulative = flt(row.previous_qty) + flt(row.current_qty);
		frappe.model.set_value(cdt, cdn, "cumulative_qty", cumulative);
		if (row.contract_qty) {
			frappe.model.set_value(cdt, cdn, "balance_qty", flt(row.contract_qty) - cumulative);
			frappe.model.set_value(cdt, cdn, "progress_percent", (cumulative / flt(row.contract_qty)) * 100);
		}
	},
});
