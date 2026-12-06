frappe.query_reports["Glass Order"] = {
	filters: [
		{ fieldname: "estimate", label: __("Estimate"), fieldtype: "Link", options: "Estimate" },
		{ fieldname: "sales_order", label: __("Sales Order"), fieldtype: "Link", options: "Sales Order" },
		{ fieldname: "product_design", label: __("Product Design"), fieldtype: "Link", options: "Product Design" },
		{ fieldname: "units", label: __("Units (Product Design only)"), fieldtype: "Int", default: 1 },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && data.is_total) value = `<b>${value}</b>`;
		return value;
	},
};
