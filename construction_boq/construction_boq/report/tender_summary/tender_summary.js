frappe.query_reports["Tender Summary"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
		{ fieldname: "project", label: __("Project"), fieldtype: "Link", options: "Project" },
		{ fieldname: "tender_type", label: __("Tender Type"), fieldtype: "Select",
			options: "\nOpen Tender\nSelective Bidding\nNegotiated Tender\nSingle Source" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select",
			options: "\nDraft\nOpen\nUnder Evaluation\nAwarded\nCancelled" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.get_today(), -12) },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
	],
};
