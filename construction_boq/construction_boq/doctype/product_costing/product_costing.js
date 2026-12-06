frappe.ui.form.on("Product Costing", {
	refresh(frm) {
		if (!frm.is_new()) frm.add_custom_button(__("Calculate"), () => frm.call("calculate").then(() => frm.reload_doc()));
	},
	pricing_rule(frm) {
		if (!frm.doc.pricing_rule) return;
		frappe.db.get_doc("Window Pricing Rule", frm.doc.pricing_rule).then((r) => {
			["price_tier", "price_list", "wastage_percent", "overhead_percent", "margin_percent", "discount_percent", "tax_percent",
				"installation_rate_per_sqm", "installation_fixed"].forEach((f) => frm.set_value(f, r[f]));
		});
	},
});
