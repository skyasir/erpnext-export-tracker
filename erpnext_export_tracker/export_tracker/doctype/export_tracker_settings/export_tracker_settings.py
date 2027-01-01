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
				title=_("Sales Order Approvers"),
				indicator="orange",
			)


@frappe.whitelist()
def get_invoice_defaults():
	"""The exporter defaults an export invoice prints. Sent by the server because
	the people raising invoices (Accounts, Sales) may not read these settings."""
	frappe.has_permission("Sales Invoice", "create", throw=True)
	settings = frappe.get_cached_doc("Export Tracker Settings")
	return {
		"custom_pre_carriage_by": settings.default_pre_carriage_by,
		"custom_place_of_receipt": settings.default_place_of_receipt,
		"custom_port_of_loading": settings.default_port_of_loading,
		"custom_country_of_origin": settings.default_country_of_origin,
		"custom_goods_description": settings.goods_description,
	}
