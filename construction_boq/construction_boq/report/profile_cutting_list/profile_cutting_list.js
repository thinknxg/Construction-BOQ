frappe.query_reports["Profile Cutting List"] = {
	filters: [
		{ fieldname: "product_design", label: __("Product Design (one unit)"), fieldtype: "Link", options: "Product Design" },
		{ fieldname: "estimate", label: __("Estimate (all linked works x quantity)"), fieldtype: "Link", options: "Estimate" },
	],
};
