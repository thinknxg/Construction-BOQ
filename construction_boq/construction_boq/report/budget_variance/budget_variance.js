frappe.query_reports["Budget Variance"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
		{ fieldname: "project", label: __("Project"), fieldtype: "Link", options: "Project" },
		{ fieldname: "cost_type", label: __("Cost Type"), fieldtype: "Select",
			options: "\nMaterial\nLabour\nEquipment\nSubcontractor\nOverhead\nOther" },
		{ fieldname: "only_flagged", label: __("Only Warnings / Overruns"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (column.fieldname === "status" || column.fieldname === "utilised") {
			const color = data.status === "Overrun" ? "red" : data.status === "Warning" ? "orange" : "green";
			value = `<span style="color: var(--${color}-600, ${color}); font-weight: 500;">${value}</span>`;
		}
		if (column.fieldname === "remaining" && data.remaining < 0) {
			value = `<span style="color: var(--red-600, red);">${value}</span>`;
		}
		return value;
	},
};
