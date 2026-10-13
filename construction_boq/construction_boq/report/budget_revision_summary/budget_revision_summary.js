frappe.query_reports["Budget Revision Summary"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
		{ fieldname: "project", label: __("Project"), fieldtype: "Link", options: "Project" },
		{ fieldname: "reason_category", label: __("Reason"), fieldtype: "Select",
			options: "\nClient Variation\nDesign Change\nScope Addition\nScope Omission\nPrice Escalation\nReallocation\nContingency Release\nOther" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nDraft\nPending Approval\nRejected\nApproved" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date" },
	],
};
