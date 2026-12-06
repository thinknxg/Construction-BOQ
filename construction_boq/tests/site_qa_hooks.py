"""Manual site QA, run on a test site: bench --site <site> execute construction_boq.tests.<module>.<function>. Not collected by the unit test run."""
import frappe, os, glob, json, subprocess, importlib
def hooks():
    import construction_boq.hooks as h
    bad=[]
    def chk(path,where):
        try: frappe.get_attr(path)
        except Exception as e: bad.append((where,path,repr(e)[:90]))
    for ev,v in (h.doc_events or {}).items():
        for k,m in v.items():
            for x in (m if isinstance(m,list) else [m]): chk(x,f"doc_events {ev}.{k}")
    for k in ("after_migrate","after_install","before_install","boot_session","before_tests"):
        for x in (getattr(h,k,None) or []) if isinstance(getattr(h,k,None),list) else ([getattr(h,k)] if getattr(h,k,None) else []): chk(x,k)
    for k,v in (getattr(h,"scheduler_events",{}) or {}).items():
        for x in (v if isinstance(v,list) else sum(v.values(),[])): chk(x,"scheduler")
    for k,v in (getattr(h,"override_doctype_class",{}) or {}).items(): chk(v,"override "+k)
    for k,v in (getattr(h,"override_whitelisted_methods",{}) or {}).items(): chk(v,"override "+k)
    for k,v in (getattr(h,"permission_query_conditions",{}) or {}).items(): chk(v,"pqc "+k)
    for k,v in (getattr(h,"has_permission",{}) or {}).items(): chk(v,"hasperm "+k)
    for m in (getattr(h,"jinja",{}) or {}).get("methods",[]): chk(m,"jinja")
    # js files
    app=frappe.get_app_path("construction_boq")
    for dtkey in ("doctype_js","doctype_list_js","page_js"):
        for k,v in (getattr(h,dtkey,{}) or {}).items():
            for f in ([v] if isinstance(v,str) else v):
                if not os.path.exists(f"{app}/{f}"): bad.append((dtkey,k,f))
    for f in (getattr(h,"app_include_js",[]) or [])+(getattr(h,"app_include_css",[]) or []):
        f=f.replace("/assets/construction_boq/","public/")
        if not os.path.exists(f"{app}/{f}"): bad.append(("include",f))
    print("HOOK PROBLEMS",bad)
    # whitelisted
    out=[]
    for f in glob.glob(app+"/**/*.js",recursive=True):
        if "node_modules" in f: continue
        r=subprocess.run(["node","--check",f],capture_output=True,text=True)
        if r.returncode: out.append((f,r.stderr[:200]))
    print("JS SYNTAX",out)
    # form scripts refer to methods
    import re
    miss=[]
    for f in glob.glob(app+"/**/*.js",recursive=True):
        for m in re.findall(r"['\"](construction_boq\.[\w\.]+)['\"]",open(f).read()):
            try: frappe.get_attr(m)
            except Exception as e: miss.append((os.path.relpath(f,app),m))
    print("JS METHOD REFS BROKEN",miss)
    # server whitelisted
    wl=[]
    for m in ("estimate_quotation.make_quotation","estimate_quotation.make_quotation_from_costing","window_portal.sign_off"):
        fn=frappe.get_attr("construction_boq.utils."+m); wl.append((m,fn in frappe.whitelisted))
    print("WHITELISTED",wl)
def printfmt():
    for p in frappe.get_all("Print Format",filters={"module":"Construction BOQ"},fields=["name","doc_type","print_format_for","print_format_type"]): print("PF",p.name,p.doc_type,p.print_format_type,p.get("print_format_for"))
def workspace():
    ws=frappe.get_doc("Workspace","Construction BOQ") if frappe.db.exists("Workspace","Construction BOQ") else None
    if not ws: print("NO WORKSPACE", frappe.get_all("Workspace",pluck="name")[:50]);return
    bad=[]
    for l in ws.links:
        if l.type=="Link":
            if l.link_type=="DocType" and not frappe.db.exists("DocType",l.link_to): bad.append(("DocType",l.link_to))
            if l.link_type=="Report" and not frappe.db.exists("Report",l.link_to): bad.append(("Report",l.link_to))
            if l.link_type=="Page" and not frappe.db.exists("Page",l.link_to): bad.append(("Page",l.link_to))
    print("WORKSPACE links",len(ws.links),"BAD",bad)
    for s in ws.shortcuts: 
        if s.type=="DocType" and not frappe.db.exists("DocType",s.link_to): print("BAD shortcut",s.link_to)
    print("content json ok", bool(json.loads(ws.content or "[]")))
