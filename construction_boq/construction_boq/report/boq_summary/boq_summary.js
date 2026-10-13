frappe.query_reports["BOQ Summary"] = {
	filters: [
		{fieldname: "project", label: "Project", fieldtype: "Link", options: "Project"},
		{fieldname: "company", label: "Company", fieldtype: "Link", options: "Company"},
		{fieldname: "status", label: "Status", fieldtype: "Select",
		 options: "\nDraft\nSubmitted\nEstimated\nApproved\nReleased\nIn Progress\nCompleted\nClosed\nCancelled"},
	],
};
