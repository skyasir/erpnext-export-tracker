import frappe
from frappe import _
from frappe.model.document import Document


class ExportTrackerSettings(Document):
	def validate(self):
		self.warn_approvers_without_access()

	def warn_approvers_without_access(self):
		"""Approving an order submits it, so an approver needs that permission."""
		missing = [
			row.user
			for row in self.order_approvers
			if not frappe.has_permission("Sales Order", "submit", user=row.user)
		]
		if missing:
			frappe.msgprint(
				_("These approvers cannot submit a Sales Order yet; give them a role that can: {0}").format(
					", ".join(missing)
				),
				title=_("Export Order Approvers"),
				indicator="orange",
			)
