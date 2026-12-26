# Copyright (c) 2026, HeyKoala and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class Experience(Document):
	# //// Neoffice — an extra that names no rate takes the one of a service in the hotel's country (upstream: 18 % in the doctype)
	def before_insert(self):
		from kamra.neoffice_default_tax import fill_blank
		fill_blank(self)

	def validate(self):
		# a credit is the hotel's to give (an allowance), never the guest's to pick
		if self.posts_as == "Credit":
			self.show_on_booking_page = 0
