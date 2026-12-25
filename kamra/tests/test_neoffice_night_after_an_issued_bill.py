# //// Neoffice — added file (no upstream equivalent)
"""The night of a guest whose bill is already invoiced goes on a new bill, and the hotel's audit closes the day.

An invoiced bill is frozen. With no other bill open, the night was written on it, the save was refused, and the night
audit of the whole hotel failed every night on the same stay (neoffice-maintenance#3523).
"""

from __future__ import annotations

import frappe

from kamra import folio as folio_mod
from kamra.tests.audit_fixtures import (
	PROP_A,
	TODAY,
	YESTERDAY,
	AuditTestCase,
	charges,
	d,
	guest_folio,
	make_property,
	make_reservation,
	make_room,
	make_room_type,
)


class TestNightAfterAnIssuedBill(AuditTestCase):
	properties = (PROP_A,)

	def setUp(self):
		super().setUp()
		self.at(TODAY)
		make_property(PROP_A, business_date=YESTERDAY)
		self.room_type = make_room_type(PROP_A, "STD", base_price=1000)
		self.rooms = [make_room(PROP_A, self.room_type, number) for number in ("101", "102")]

	def in_house(self, room, **fields):
		return make_reservation(PROP_A, self.room_type, d(-1), d(2), status="Checked In", room=room, **fields)

	def invoice(self, stay):
		"""The bill of the stay is paid and invoiced while the guest is in house: a sundry, no night yet."""
		bill = frappe.get_doc("Folio", guest_folio(stay.name))
		bill.append(
			"charges",
			{
				"posting_date": YESTERDAY,
				"charge_type": "Misc",
				"description": "Parking",
				"qty": 1,
				"rate": 50,
				"amount": 50,
				"gst_rate": 0,
				"reservation": stay.name,
			},
		)
		folio_mod._recalculate(bill)
		bill.append("payments", {"posting_date": YESTERDAY, "mode": "Cash", "amount": bill.balance})
		folio_mod._recalculate(bill)
		bill.save(ignore_permissions=True)
		folio_mod.close_folio(bill.name)
		return bill.name

	def bills(self, stay):
		return frappe.get_all(
			"Folio",
			{"reservation": stay.name, "folio_type": "Guest"},
			["name", "status", "charges_total"],
			order_by="creation asc",
		)

	def test_the_audit_closes_the_day_and_the_night_goes_on_a_new_bill(self):
		invoiced, neighbour = self.in_house(self.rooms[0]), self.in_house(self.rooms[1])
		frozen = self.invoice(invoiced)
		before = frappe.db.get_value("Folio", frozen, ["charges_total", "invoice_number"])

		out = folio_mod.run_night_audit(PROP_A)

		self.assertEqual(out["room_charges_posted"], 2)
		self.assertEqual(str(frappe.db.get_value("Property", PROP_A, "business_date")), TODAY)
		night = [row for row in charges(invoiced.name, "Room")]
		self.assertEqual([str(row.posting_date) for row in night], [YESTERDAY])
		self.assertNotEqual(night[0].parent, frozen)
		self.assertEqual(
			frappe.db.get_value("Folio", night[0].parent, ["status", "folio_type"]), ("Open", "Guest")
		)
		self.assertEqual(frappe.db.get_value("Folio", frozen, ["charges_total", "invoice_number"]), before)
		self.assertEqual(charges(neighbour.name, "Room")[0].parent, guest_folio(neighbour.name))

	def test_the_next_night_goes_on_that_same_bill(self):
		stay = self.in_house(self.rooms[0])
		self.invoice(stay)
		for day in (YESTERDAY, TODAY):
			self.assertTrue(folio_mod.post_room_night(stay, day))
		self.assertFalse(folio_mod.post_room_night(stay, TODAY))
		self.assertEqual(
			[(bill.status, bill.charges_total) for bill in self.bills(stay)], [("Closed", 50), ("Open", 2000)]
		)

	def test_a_stay_with_a_pet_is_charged_the_pet_once(self):
		frappe.db.set_value(
			"Property", PROP_A, {"pets_allowed": 1, "pet_charge": 200, "pet_charge_basis": "Per stay"}
		)
		frappe.clear_document_cache("Property", PROP_A)
		stay = self.in_house(self.rooms[0], pets=1)
		pets = lambda: frappe.db.count(
			"Folio Charge",
			{  # noqa: E731
				"charge_type": "Pet Charge",
				"parent": ("in", [bill.name for bill in self.bills(stay)]),
			},
		)
		self.assertEqual(pets(), 1)
		bill = frappe.get_doc("Folio", guest_folio(stay.name))
		bill.append("payments", {"posting_date": YESTERDAY, "mode": "Cash", "amount": bill.balance})
		folio_mod._recalculate(bill)
		bill.save(ignore_permissions=True)
		folio_mod.part_settle(bill.name)
		folio_mod.post_room_night(stay, YESTERDAY)
		self.assertEqual(pets(), 1)
