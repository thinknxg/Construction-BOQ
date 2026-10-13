frappe.query_reports["BOQ vs Actual"] = {
	filters: [
		{fieldname: "boq", label: "BOQ", fieldtype: "Link", options: "BOQ"},
		{fieldname: "project", label: "Project", fieldtype: "Link", options: "Project"},
	],
};
