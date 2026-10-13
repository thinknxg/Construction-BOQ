import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def ensure_fields():
    """Add the Main Project and Sub Projects fields to Project (runs on every bench migrate, safe to repeat)."""
    create_custom_fields({
        "Project": [
            {
                "fieldname": "parent_project",
                "label": "Main Project",
                "fieldtype": "Link",
                "options": "Project",
                "insert_after": "project_name",
                "read_only_depends_on": "eval:doc.parent_project && !doc.__islocal",
                "depends_on": "eval:doc.parent_project",
                "description": "Filled automatically on a sub project created from its main project. Empty on a main project.",
            },
            {
                "fieldname": "sub_projects",
                "label": "Sub Projects (Project Revisions)",
                "fieldtype": "Table",
                "options": "Project Sub Project",
                "insert_after": "parent_project",
                "read_only": 1,
                "no_copy": 1,
                "depends_on": "eval:0",
            },
        ]
    }, update=True)
    try:
        sync_all()
    except Exception:
        frappe.log_error(title="Sub project sync after migrate")


def validate_parent(doc, method=None):
    parent = doc.get("parent_project")
    if not parent:
        return
    if parent == doc.name:
        frappe.throw(_("A project cannot be its own main project"))
    if frappe.db.get_value("Project", parent, "parent_project"):
        frappe.throw(_("{0} is itself a sub project. A sub project cannot be a main project").format(parent))
    if doc.name and frappe.db.exists("Project", {"parent_project": doc.name}):
        frappe.throw(_("{0} already has sub projects, so it cannot become a sub project").format(doc.name))
    # carry the customer and company over from the main project when they are empty
    values = frappe.db.get_value("Project", parent, ["customer", "company"], as_dict=True) or {}
    for field in ("customer", "company"):
        if not doc.get(field) and values.get(field):
            doc.set(field, values.get(field))


def autoname(doc, method=None):
    """Sub projects get their own number series (PRJ-SUB-001, PRJ-SUB-002, ...). Main projects keep the normal numbering."""
    if doc.get("parent_project"):
        from frappe.model.naming import make_autoname

        doc.name = make_autoname("PRJ-SUB-.###", "Project")


def sync_sub_projects(main_project):
    """Rebuild the Sub Projects table of a main project from the projects that point to it."""
    if not main_project or not frappe.db.exists("Project", main_project):
        return
    frappe.db.delete("Project Sub Project", {"parent": main_project, "parenttype": "Project", "parentfield": "sub_projects"})
    subs = frappe.get_all(
        "Project", filters={"parent_project": main_project},
        fields=["name", "project_name", "status"], order_by="creation asc")
    for idx, sub in enumerate(subs, 1):
        row = frappe.get_doc({
            "doctype": "Project Sub Project", "parent": main_project, "parenttype": "Project",
            "parentfield": "sub_projects", "idx": idx, "sub_project": sub.name,
            "project_name": sub.project_name, "status": sub.status,
        })
        row.name = frappe.generate_hash(length=10)
        row.set_user_and_timestamp()
        row.db_insert()


def sync_main_project(doc, method=None):
    """Keep the Sub Projects table of the main project (and of a previous main project) up to date."""
    targets = {doc.get("parent_project")}
    before = doc.get_doc_before_save() if hasattr(doc, "get_doc_before_save") else None
    if before:
        targets.add(before.get("parent_project"))
    if not doc.get("parent_project"):
        targets.add(doc.name)
    for target in targets:
        sync_sub_projects(target)


def sync_all():
    for main in set(frappe.get_all("Project", filters={"parent_project": ["is", "set"]}, pluck="parent_project")):
        sync_sub_projects(main)


def _boq_sub_field():
    rows = frappe.get_meta("BOQ").get("fields", {"label": "Sub Project"})
    if rows and rows[0].options == "Project":
        return rows[0].fieldname
    return None


def validate_boq_projects(doc, method=None):
    """BOQ Project is the main project; the Sub Project, when set, must belong to it."""
    sub_field = _boq_sub_field()
    if not sub_field or not doc.get("project"):
        return
    main = frappe.db.get_value("Project", doc.project, "parent_project")
    if main:
        # a sub project was entered as the Project: keep it as the Sub Project and use its main project as the Project
        if not doc.get(sub_field):
            doc.set(sub_field, doc.project)
        doc.project = main
    sub = doc.get(sub_field)
    if sub and frappe.db.get_value("Project", sub, "parent_project") != doc.project:
        frappe.throw(_("Sub Project {0} does not belong to project {1}").format(sub, doc.project))


def ensure_boq_sub_project_link():
    """BOQ: new Sub Project link to Project; keep the legacy field as 'Sub Project (Old)'."""
    from frappe.custom.doctype.custom_field.custom_field import create_custom_field
    from frappe.custom.doctype.property_setter.property_setter import make_property_setter

    if frappe.get_meta("BOQ").has_field("sub_project"):
        make_property_setter("BOQ", "sub_project", "label", "Sub Project (Old)", "Data")
        make_property_setter("BOQ", "sub_project", "depends_on", "eval:doc.sub_project", "Data")
    if not frappe.db.exists("Custom Field", "BOQ-sub_project_link"):
        create_custom_field("BOQ", {
            "fieldname": "sub_project_link",
            "label": "Sub Project",
            "fieldtype": "Link",
            "options": "Project",
            "insert_after": "project",
        })


def ensure_project_budget_fields():
    """Project Budget: show the main project (read-only) and hide the legacy Sub Project link."""
    from frappe.custom.doctype.custom_field.custom_field import create_custom_field
    from frappe.custom.doctype.property_setter.property_setter import make_property_setter

    olds = frappe.get_all("DocField", filters={"parent": "Project Budget", "fieldtype": "Link", "options": "Sub Project"}, pluck="fieldname")
    olds += frappe.get_all("Custom Field", filters={"dt": "Project Budget", "fieldtype": "Link", "options": "Sub Project"}, pluck="fieldname")
    for fn in olds:
        make_property_setter("Project Budget", fn, "hidden", 1, "Check")
    if not frappe.db.exists("Custom Field", "Project Budget-main_project"):
        create_custom_field("Project Budget", {
            "fieldname": "main_project", "label": "Main Project", "fieldtype": "Link",
            "options": "Project", "read_only": 1, "insert_after": "project",
        })
