/* Import menus for the lists that take component, hardware set, cutting rule and supplier price files.
 * Wraps any existing onload instead of replacing it (Item and Item Price already have list settings in thinkNXG ERP). */
(function () {
	const M = "construction_boq.utils.component_importer.";
	const add = (doctype, fn) => {
		const s = (frappe.listview_settings[doctype] = frappe.listview_settings[doctype] || {});
		const prev = s.onload;
		s.onload = function (list) { if (prev) prev.apply(this, arguments); fn(list); };
	};
	const comp = (kind, label) => (list) => construction_boq.catalogue.attach(list, kind, {
		method: M + "import_components", template_method: M + "template", menu_label: label });

	add("Item", comp("Component Item", __("Import Hardware / Gaskets / Accessories (CSV / Excel)")));
	add("Hardware Set", comp("Hardware Set", __("Import Hardware Sets (CSV / Excel)")));
	add("Cutting Rule Template", comp("Cutting Rules", __("Import Cutting Rules (CSV / Excel)")));
	add("Item Price", (list) => {
		const opts = {
			method: M + "import_prices", template_method: M + "price_template", menu_label: __("Import Supplier Prices (CSV / Excel)"),
			ask_fields: [{ fieldname: "price_list", fieldtype: "Link", options: "Price List", label: __("Price List"), reqd: 1,
				default: list.get_filter_value && list.get_filter_value("price_list") || "" }],
			collect: (v) => { opts.extra_args = { price_list: v.price_list }; },
		};
		construction_boq.catalogue.attach(list, "Item Price", opts);
	});
})();
