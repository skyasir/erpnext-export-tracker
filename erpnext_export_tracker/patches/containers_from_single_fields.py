"""Move container details typed on the shipment into the Containers table.

The shipment's container number, line seal, weights and package count are now
hidden copies of the Containers table. A shipment that only ever had them typed
on the shipment would show nothing, so each one gets rows built from what it
holds: one row per container number, with the seal, weights and packages on
the first row so the totals stay the same.
"""

import frappe
from frappe.utils import cint, flt

SHIPMENT = "Export Shipment"


def execute():
	if not frappe.db.table_exists("Export Container"):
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
