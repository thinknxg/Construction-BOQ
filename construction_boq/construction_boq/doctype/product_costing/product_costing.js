frappe.ui.form.on("Product Costing", {
	refresh(frm) {
		if (!frm.is_new()) frm.add_custom_button(__("Calculate"), () => frm.call("calculate").then(() => frm.reload_doc()));
	},
});
