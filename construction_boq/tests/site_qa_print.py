"""Manual site QA, run on a test site: bench --site <site> execute construction_boq.tests.<module>.<function>. Not collected by the unit test run."""
import frappe, re, subprocess, tempfile
def run():
    res=[]
    def render(dt,name,pf):
        try:
            h=frappe.get_print(dt,name,pf)
            bad=re.findall(r"(?i)erpnext|frappe",re.sub(r"<[^>]+>"," ",re.sub(r"<style.*?</style>|<script.*?</script>","",h,flags=re.S)))
            res.append((pf,"OK",len(h),"thinkNXG" in h,bad[:3]))
        except Exception as e: res.append((pf,"FAIL",repr(e)[:200]))
    so=frappe.get_all("Sales Order",pluck="name")[0]
    pd_=frappe.get_all("Product Design",pluck="name")[0]
    pcd=frappe.get_doc({"doctype":"Product Costing","product_design":pd_,"price_list":"T-Standard","qty":1}).insert(); pcd.calculate(); pc=pcd.name
    from construction_boq.utils.estimate_quotation import make_quotation_from_costing
    q=make_quotation_from_costing(pc); q.party_name="QA Customer A"; q.insert()
    render("Quotation",q.name,"Window Quotation")
    render("Product Design",pd_,"Product Design Drawing")
    render("Product Costing",pc,"Product Costing Sheet")
    render("Sales Order",so,"Job Order"); render("Sales Order",so,"Door Window Schedule")
    est=frappe.get_all("Estimate",pluck="name")
    if est: render("Estimate",est[0],"Estimate Work Format"); render("Estimate",est[0],"Estimate Quotation Format")
    # cutting plan
    from construction_boq.utils import cutting_plan
    try:
        names=frappe.get_all("Cutting Plan",pluck="name")
        if not names:
            print([f for f in dir(cutting_plan) if not f.startswith("_")][:20])
        else: render("Cutting Plan",names[0],"Cutting Plan Sheet")
    except Exception as e: res.append(("cutting",repr(e)[:150]))
    for r in res: print(r)
    # client scripts syntax
    for cs in frappe.get_all("Client Script",fields=["name","script","dt"]):
        f=tempfile.NamedTemporaryFile("w",suffix=".js",delete=False); f.write(cs.script); f.close()
        r=subprocess.run(["node","--check",f.name],capture_output=True,text=True)
        print("CLIENT SCRIPT",cs.name,cs.dt,"OK" if r.returncode==0 else r.stderr[:200])
    print("SERVER SCRIPTS",frappe.get_all("Server Script",pluck="name"))
    frappe.db.rollback()
