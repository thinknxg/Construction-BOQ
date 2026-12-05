from construction_boq.utils.engineering_reports import run


def execute(filters=None):
	return run("consumption", filters)
