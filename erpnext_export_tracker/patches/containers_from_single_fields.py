"""Move container details typed on the shipment into the Containers table.

The shipment's own container number, line seal, weights and package count
fields are gone; the Containers table is the only record. A shipment that only
had them typed on the shipment would show nothing, so each one gets rows built
from what its old columns hold: one row per container number, with the seal, weights and packages on
the first row so the totals stay the same.
"""

import frappe
from frappe.utils import cint, flt

SHIPMENT = "Export Shipment"
COLUMNS = ("container_no", "shipping_line_seal_no", "net_weight", "gross_weight", "no_of_packages")


def execute():
	if not frappe.db.table_exists("Export Container"):
		return
	# the columns are no longer fields of the shipment; a site that never had
	# them has nothing to move
	if not all(frappe.db.has_column(SHIPMENT, c) for c in COLUMNS):
		return

	rows = frappe.db.sql(
		"""
		select s.name, s.mode, s.shipment_type, s.container_no, s.shipping_line_seal_no,
		       s.net_weight, s.gross_weight, s.no_of_packages
		from `tabExport Shipment` s
		where not exists (select 1 from `tabExport Container` c
		                  where c.parenttype = 'Export Shipment' and c.parent = s.name)
		  and (ifnull(s.container_no, '') != '' or ifnull(s.shipping_line_seal_no, '') != ''
		       or s.net_weight > 0 or s.gross_weight > 0 or s.no_of_packages > 0)
		""",
		as_dict=True,
	)
	for ship in rows:
		numbers = [n.strip() for n in (ship.container_no or "").splitlines() if n.strip()]
		if (ship.mode or "") == "Air" and not numbers:
			size = "Other"
		elif ship.shipment_type == "LCL" and not numbers:
			size = "LCL"
		else:
			size = None
		for idx, number in enumerate(numbers or [None], start=1):
			row = frappe.new_doc("Export Container")
			row.update({
				"parent": ship.name,
				"parenttype": SHIPMENT,
				"parentfield": "containers",
				"idx": idx,
				"container_no": number,
				"container_size": size,
			})
			if idx == 1:
				row.update({
					"line_seal_no": ship.shipping_line_seal_no,
					"net_weight": flt(ship.net_weight),
					"gross_weight": flt(ship.gross_weight),
					"no_of_packages": cint(ship.no_of_packages),
				})
			row.db_insert()

	frappe.db.commit()
