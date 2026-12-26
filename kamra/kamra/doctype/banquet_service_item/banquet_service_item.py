# Copyright (c) 2026, HeyKoala and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class BanquetServiceItem(Document):
	# //// Neoffice — what the hotel pays on the cost starts at its country's rate (upstream: 18 % in the doctype); a 0 typed stays a 0
	def before_insert(self):
		from kamra.neoffice_default_tax import fill_blank
		fill_blank(self, "cost_gst_rate")
