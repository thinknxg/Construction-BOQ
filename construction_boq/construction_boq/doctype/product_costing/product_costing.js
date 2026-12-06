frappe.ui.form.on("Product Costing", {
	refresh(frm) {
		if (!frm.is_new()) frm.add_custom_button(__("Calculate"), () => frm.call("calculate").then(() => frm.reload_doc()));
		if (!frm.is_new() && flt(frm.doc.net_price) > 0) {
			frm.add_custom_button(__("Quotation"), () => frappe.model.open_mapped_doc({
				method: "construction_boq.utils.estimate_quotation.make_quotation_from_costing", frm }), __("Create"));
		}
	},
	pricing_rule(frm) {
		if (!frm.doc.pricing_rule) return;
		frappe.db.get_doc("Window Pricing Rule", frm.doc.pricing_rule).then((r) => {
			["price_tier", "price_list", "wastage_percent", "overhead_percent", "margin_percent", "discount_percent", "tax_percent",
				"installation_rate_per_sqm", "installation_fixed"].forEach((f) => frm.set_value(f, r[f]));
		});
	},
});
