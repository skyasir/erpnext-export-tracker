"""Give shipments that predate the FCL / LCL field a sensible value.

Only the ones that are already past customs-document preparation, where the
gate would otherwise fire on the next save of a shipment nobody can change any
more. Air shipments become Air; everything with a container becomes FCL.
"""

import frappe


def execute():
	if not frappe.db.has_column("Export Shipment", "shipment_type"):
		return
	# container_no and no_of_containers are no longer fields; only an old site
	# that still has the columns can have shipments this patch was written for
	if not (frappe.db.has_column("Export Shipment", "container_no")
	        and frappe.db.has_column("Export Shipment", "no_of_containers")):
		return

	rows = frappe.db.sql(
		"""select name, mode, container_no, no_of_containers from `tabExport Shipment`
		where ifnull(shipment_type, '') = ''""",
		as_dict=True,
	)
	for row in rows:
		if (row.mode or "").lower().startswith("air"):
			guess = "Air"
		elif row.container_no or row.no_of_containers:
			guess = "FCL"
		else:
			continue
		frappe.db.set_value("Export Shipment", row.name, "shipment_type", guess,
			update_modified=False)

	frappe.db.commit()
