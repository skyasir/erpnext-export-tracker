"""One department's readiness for one export order.

Created when the export Sales Order is submitted, one per department the
settings name for that kind of order. The department keeps its tentative
timeline here and moves it to Nearing Ready and Ready as the order comes
together; the export desk reads them all on the shipment.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime, today

from erpnext_export_tracker.notifications import notify, role_users

STATUSES = ("Pending", "In Progress", "Nearing Ready", "Ready")


class ExportReadiness(Document):
	def validate(self):
		if self.status != "Pending" and not self.tentative_ready_date:
			frappe.throw(_("Enter the tentative ready date before moving to {0}.").format(_(self.status)))
		if self.status == "Ready" and not self.final_ready_date:
			self.final_ready_date = today()
		if self.status != "Ready":
			self.final_ready_date = None
		self.last_updated_on = now_datetime()
		self.last_updated_by = frappe.session.user

	def on_update(self):
		# the export desk hears when a department is getting ready or is ready
		if self.flags.in_insert or not self.has_value_changed("status"):
			return
		if self.status not in ("Nearing Ready", "Ready"):
			return
		role = (
			frappe.db.get_single_value("Export Tracker Settings", "notification_role") or "Sales User"
		)
		notify(
			[u for u in role_users(role) if u != frappe.session.user],
			"Export Shipment",
			self.export_shipment,
			_("{0} is {1} for {2} ({3})").format(
				self.department, _(self.status), self.export_shipment, self.customer_name or ""
			),
			self.remarks or "",
		)


def start_readiness(sales_order, shipment):
	"""Open a readiness record for each department this order concerns and
	tell its people. Departments already opened for the shipment are skipped,
	so an amended or resubmitted order does not notify twice."""
	rules = frappe.get_all(
		"Export Department Rule",
		filters={"parenttype": "Export Tracker Settings"},
		fields=["department", "role", "item_group"],
		order_by="idx",
	)
	if not rules:
		return []

	groups = {row.item_group for row in sales_order.items if row.item_group}
	opened = set(
		frappe.get_all("Export Readiness", filters={"export_shipment": shipment}, pluck="department")
	)

	created = []
	for rule in rules:
		if rule.department in opened or not applies(rule.item_group, groups):
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Export Readiness",
				"export_shipment": shipment,
				"department": rule.department,
				"role": rule.role,
				"status": "Pending",
			}
		)
		doc.insert(ignore_permissions=True)
		opened.add(rule.department)
		created.append(doc.name)
		notify(
			role_users(rule.role),
			"Export Readiness",
			doc.name,
			_("Export order {0} ({1}) approved: please update {2}'s tentative timeline").format(
				sales_order.name, sales_order.customer_name, rule.department
			),
			_("Update the tentative ready date and readiness, and update it again when nearing "
			  "final readiness."),
		)
	return created


def applies(item_group, order_groups):
	"""A rule without an item group covers every order; one with a group
	covers orders holding an item in that group or anywhere under it."""
	if not item_group:
		return True
	if not order_groups:
		return False
	lft, rgt = frappe.db.get_value("Item Group", item_group, ["lft", "rgt"]) or (None, None)
	if lft is None:
		return item_group in order_groups
	return bool(
		frappe.get_all(
			"Item Group",
			filters={"name": ["in", list(order_groups)], "lft": [">=", lft], "rgt": ["<=", rgt]},
			limit=1,
		)
	)


def readiness_summary(shipment):
	return frappe.get_all(
		"Export Readiness",
		filters={"export_shipment": shipment},
		fields=["name", "department", "status", "tentative_ready_date"],
		order_by="creation",
	)
