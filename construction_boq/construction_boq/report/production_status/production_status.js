frappe.query_reports["Production Status"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "product_design", label: __("Product Design"), fieldtype: "Link", options: "Product Design" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nDraft\nNot Started\nIn Process\nCompleted\nStopped\nClosed\nCancelled" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "delayed" && data && data.delayed) value = `<span class="text-danger">${value}</span>`;
		return value;
	},
};
