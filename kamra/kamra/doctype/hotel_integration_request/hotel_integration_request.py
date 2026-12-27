# Copyright (c) 2026, HeyKoala and contributors
# For license information, please see license.txt

from frappe.model.document import Document


# //// Neoffice — upstream calls this record « Integration Request », the name of Frappe's own (the journal of every online payment of the ERP):
# the migrate of an ERP would put the hotel's definition in its place. It has a name of its own here; to drop if upstream renames it.
class HotelIntegrationRequest(Document):
	"""A Marketplace request, vote or enquiry, queued for the Kamra hub.
	See kamra.marketplace (request_integration, sync_requests)."""

	pass
