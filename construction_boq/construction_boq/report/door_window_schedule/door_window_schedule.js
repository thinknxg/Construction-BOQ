frappe.query_reports["Door Window Schedule"] = {
	filters: [
		{ fieldname: "project", label: __("Project"), fieldtype: "Link", options: "Project", reqd: 1 },
		{
			fieldname: "sales_order", label: __("Sales Order"), fieldtype: "Link", options: "Sales Order",
			get_query: () => ({ filters: { docstatus: 1, project: frappe.query_report.get_filter_value("project") } }),
		},
		{ fieldname: "status", label: __("Installation Status"), fieldtype: "Select", options: "\nNot Started\nIn Progress\nCompleted" },
		{ fieldname: "show_progress", label: __("Show progress columns"), fieldtype: "Check", default: 0 },
	],
	formatter: function (value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && ["sandwich", "louver", "kick", "full_glass", "half"].includes(column.fieldname) && data[column.fieldname] === "X") {
			value = "<b style='color:#e36c09; display:block; text-align:center'>X</b>";
		}
		if (data && column.fieldname === "remarks" && data.remarks === "COMPLETED") {
			value = "<b style='color:#16794c'>COMPLETED</b>";
		}
		return value;
	},
};
