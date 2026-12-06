"""Manual site QA, run on a test site: bench --site <site> execute construction_boq.tests.<module>.<function>. Not collected by the unit test run."""
import frappe, os, json, glob
import frappe.desk.query_report
def run():
    out=[]
    app=frappe.get_app_path("construction_boq")
    dts=[os.path.basename(p) for p in glob.glob(app+"/construction_boq/doctype/*") if os.path.isdir(p) and not p.endswith("__pycache__")]
    names=[]
    for d in dts:
        j=json.load(open(f"{app}/construction_boq/doctype/{d}/{d}.json")); names.append(j["name"])
    for n in names:
        try:
            m=frappe.get_meta(n)
            if not frappe.db.exists("DocType",n): out.append(("MISSING DocType",n)); continue
            for f in m.fields:
                if f.fieldtype in("Link","Table","Table MultiSelect","Dynamic Link") and f.options and f.fieldtype!="Dynamic Link":
                    if not frappe.db.exists("DocType",f.options): out.append(("BAD LINK",n,f.fieldname,f.options))
                if f.depends_on and f.depends_on.startswith("eval:") is False and f.depends_on and not f.depends_on.startswith("eval") and "." not in f.depends_on and f.depends_on not in [x.fieldname for x in m.fields]: out.append(("BAD depends_on",n,f.fieldname,f.depends_on))
            try:
                frappe.get_doc({"doctype":n}) if not m.istable else None
            except Exception as e: out.append(("INSTANTIATE",n,str(e)[:100]))
            try: frappe.get_attr  # controller import
            except: pass
            from frappe.modules.utils import get_doc_module
            frappe.get_module(f"construction_boq.construction_boq.doctype.{frappe.scrub(n)}.{frappe.scrub(n)}")
        except Exception as e: out.append(("ERR",n,repr(e)[:150]))
    print("DOCTYPES",len(names))
    for o in out: print(o)
    # reports
    for r in frappe.get_all("Report",filters={"module":"Construction BOQ"},fields=["name","report_type","ref_doctype"]):
        try:
            if r.report_type in("Script Report",):
                res=frappe.desk.query_report.run(r.name,filters={})
                print("REPORT OK",r.name,len(res.get("result") or []))
            else:
                print("REPORT type",r.name,r.report_type)
        except Exception as e: print("REPORT FAIL",r.name,repr(e)[:200])
