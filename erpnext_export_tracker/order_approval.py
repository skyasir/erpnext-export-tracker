"""Approval of a Sales Order (2.5): every export order, and a domestic order
that belongs to a Project.

Export Tracker Settings names the approvers. The sales desk sends a draft order
for approval, all of them are notified, and whichever of them submits it has
approved it. Other domestic orders, and a site that names no approvers, submit
as they always did.

Not a Workflow: a doctype has one, and it would replace the Submit button on
every other domestic order too.
"""

import frappe
from frappe import _
from frappe.utils import escape_html, now_datetime

from erpnext_export_tracker.notifications import notify


def needs_approval(doc):
	"""A project can be named on the order or on its rows, as ERPNext reads it."""
	return bool(
		doc.get("custom_is_export") or doc.get("project") or any(row.get("project") for row in doc.items)
	)


def approvers():
	return frappe.get_all(
		"User Group Member",
		filters={"parenttype": "Export Tracker Settings", "parentfield": "order_approvers"},
		pluck="user",
		order_by="idx",
	)


def is_approver(users):
	return frappe.session.user == "Administrator" or frappe.session.user in users


def onload(doc, method=None):
	"""The form offers Send for Approval or Submit depending on who is looking."""
	if doc.docstatus == 0:
		users = approvers()
		doc.set_onload(
			"order_approval",
			{"required": bool(users) and needs_approval(doc), "can_approve": is_approver(users)},
		)


def before_insert(doc, method=None):
	"""Amend copies even no_copy fields; a new draft has not been approved."""
	for field in ("custom_approval_status", "custom_approval_requested_by",
	              "custom_approved_by", "custom_approved_on"):
		doc.set(field, None)


def before_submit(doc, method=None):
	users = approvers() if needs_approval(doc) else []
	if not users:
		# sent for approval, then taken off its project: nobody approved it
		doc.custom_approval_status = doc.custom_approval_requested_by = None
		return
	if not is_approver(users):
		frappe.throw(
			_("This order is submitted by one of its approvers: {0}. Use Send for Approval.").format(
				", ".join(frappe.utils.get_fullname(u) for u in users)
			),
			title=_("Approval Required"),
		)
	doc.custom_approval_status = "Approved"
	doc.custom_approved_by = frappe.session.user
	doc.custom_approved_on = now_datetime()


def notify_approved(doc):
	"""Tell whoever asked, and the other approvers so they need not look at it."""
	if doc.get("custom_approval_status") != "Approved":
		return
	notify(
		{*approvers(), doc.custom_approval_requested_by or doc.owner} - {frappe.session.user, "Administrator"},
		"Sales Order",
		doc.name,
		_("Sales Order {0} ({1}) approved by {2}").format(
			doc.name, doc.customer_name, frappe.utils.get_fullname()
		),
	)


def get_draft_order(sales_order, ptype):
	doc = frappe.get_doc("Sales Order", sales_order)
	doc.check_permission(ptype)
	if doc.docstatus != 0 or not needs_approval(doc):
		frappe.throw(_("Only a draft export or project order goes through approval."))
	return doc


@frappe.whitelist(methods=["POST"])
def request_approval(sales_order):
	doc = get_draft_order(sales_order, "write")
	users = approvers()
	if not users:
		frappe.throw(_("Name the Sales Order Approvers in Export Tracker Settings first."))
	doc.db_set({"custom_approval_status": "Pending Approval", "custom_approval_requested_by": frappe.session.user})
	notify(
		users,
		"Sales Order",
		doc.name,
		_("Sales Order {0} ({1}) is waiting for your approval").format(doc.name, doc.customer_name),
		_("Any one approver can submit it."),
	)


@frappe.whitelist(methods=["POST"])
def send_back(sales_order, reason):
	doc = get_draft_order(sales_order, "submit")
	if not is_approver(approvers()):
		frappe.throw(_("Only an approver can send the order back."), frappe.PermissionError)
	if doc.custom_approval_status != "Pending Approval":
		frappe.throw(_("This order is not waiting for approval."))
	reason = escape_html(reason)
	doc.db_set("custom_approval_status", "Sent Back")
	doc.add_comment("Comment", _("Sent back: {0}").format(reason))
	notify(
		[doc.custom_approval_requested_by],
		"Sales Order",
		doc.name,
		_("Sales Order {0} ({1}) sent back by {2}").format(
			doc.name, doc.customer_name, frappe.utils.get_fullname()
		),
		reason,
	)
