"""Tell people in the desk that something needs them.

A Notification Log is the bell in the desk, and it is mailed on by the user's
own notification settings, so a missing email account costs the email but
never the message.
"""

import frappe


def role_users(role):
	"""Enabled desk users holding a role, without the system accounts."""
	if not role:
		return []
	holders = set(
		frappe.get_all("Has Role", filters={"role": role, "parenttype": "User"}, pluck="parent")
	) - {"Administrator", "Guest"}
	if not holders:
		return []
	return sorted(
		frappe.get_all(
			"User",
			filters={"name": ["in", list(holders)], "enabled": 1, "user_type": "System User"},
			pluck="name",
		)
	)


def notify(users, doctype, name, subject, message=""):
	"""One bell notification per user, pointing at the document."""
	if not users:
		return
	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

	enqueue_create_notification(
		list(users),
		{
			"type": "Alert",
			"document_type": doctype,
			"document_name": name,
			"subject": subject,
			"email_content": message,
			"from_user": frappe.session.user,
		},
	)
