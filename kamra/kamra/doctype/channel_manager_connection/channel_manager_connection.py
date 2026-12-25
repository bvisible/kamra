import frappe
from frappe.model.document import Document

from kamra.compat_v15 import has_permission as compat_has_permission  # //// Neoffice: Frappe 15 custom rights


class ChannelManagerConnection(Document):
	def validate(self):
		if self.endpoint and (self.is_new() or self.has_value_changed("endpoint")):
			# the stored API key is sent there: configure only, public https only
			if not self.is_new() and not self.flags.ignore_permissions and \
					not compat_has_permission(self.doctype, "configure",  # //// Neoffice: Frappe 15 custom rights
					                          ignore_share_permissions=True):
				frappe.throw("Changing the API endpoint needs the configure permission.",
				             frappe.PermissionError)
			from kamra.webhooks import validate_target_url
			self.endpoint = validate_target_url(self.endpoint)
		# Inbound webhooks are refused until the connection can authenticate
		# them - say so up front instead of letting bookings silently bounce.
		if not self.active:
			return
		if self.provider == "AioSell":
			missing = not (self.api_username and self.api_key)
			what = "API username and API key"
		else:
			missing = not self.webhook_secret
			what = "webhook secret"
		if missing:
			frappe.msgprint(
				f"Set the {what}: inbound bookings from {self.provider} are "
				"rejected until it is configured.",
				indicator="orange", alert=True)
