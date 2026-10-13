frappe.ui.form.on("RA Bill", {
	measurement_sheet(frm) {
		if (frm.doc.measurement_sheet) {
			frm.call("get_from_measurement_sheet").then(() => frm.refresh_field("ra_bill_items"));
		}
	},
	refresh(frm) {
		if (frm.doc.docstatus === 1 && !frm.doc.sales_invoice) {
			frm.add_custom_button(__("Sales Invoice"), () => {
				frappe.call({
					method: "create_sales_invoice",
					doc: frm.doc,
					callback: (r) => {
						if (r.message) frappe.set_route("Form", "Sales Invoice", r.message);
					},
				});
			}, __("Create"));
		}
	},
});
