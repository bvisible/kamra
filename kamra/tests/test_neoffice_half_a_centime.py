# //// Neoffice — added file (no upstream equivalent)
"""The total of a bill is rounded once. Upstream rounded to four decimals and then to two: 8.95 without VAT at 8.1 % is 9.67495, which
became 9.6750 and then 9.68, a centime more than the invoice of the ERP (9.67)."""

from decimal import ROUND_HALF_UP, Decimal

import frappe

from kamra.folio import _recalculate
from kamra.ledger import booked_total
from kamra.tests.audit_fixtures import AuditTestCase, make_property

PROP = "UT Half A Centime"
CENT = Decimal("0.01")


class TestABillIsRoundedOnce(AuditTestCase):
	properties = (PROP,)

	def setUp(self):
		super().setUp()
		make_property(PROP, currency="CHF")
		self.bill = frappe.new_doc("Folio")
		self.bill.update({"property": PROP, "status": "Open"})
		self.line = self.bill.append("charges", {})

	def total(self, amount, rate) -> Decimal:
		self.line.update({"amount": amount, "gst_rate": rate})
		_recalculate(self.bill)
		return Decimal(str(self.bill.grand_total)).quantize(Decimal("0.000001"))

	def test_a_price_without_vat_gives_the_exact_total_to_the_centime(self):
		wrong = []
		for rate in ("2.6", "3.8", "8.1"):
			for centimes in range(5, 20001, 5):
				price = Decimal(centimes) / 100
				exact = (price * (1 + Decimal(rate) / 100)).quantize(CENT, rounding=ROUND_HALF_UP)
				if self.total(float(price), float(rate)) != exact:
					wrong.append((rate, str(price)))
		self.assertEqual(wrong, [])

	def test_a_price_with_vat_comes_back_whole(self):
		"""The net is kept to six decimals: what is lost there must not move the total."""
		for rate in (2.6, 3.8, 8.1):
			for centimes in range(5, 20001, 85):
				net = round(centimes / 100 / (1 + rate / 100), 6)
				self.assertEqual(self.total(net, rate), Decimal(centimes) / 100, (rate, centimes))

	def test_a_half_lost_in_the_sixth_decimal_still_goes_up(self):
		"""What the first rounding is there for."""
		self.assertEqual(booked_total(PROP, 10.0049996), 10.01)
