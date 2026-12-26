# //// Neoffice — added file (no upstream equivalent)
"""What a hotel sells without naming its tax rate takes the one of its country, on the day it is served. Upstream gave it India's: 18 % on
a hall, a service of a banquet and an extra of a stay, 5 % on a menu and a till (see kamra/neoffice_default_tax.py)."""

from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests.roles import as_role
from frappe.utils import add_days, nowdate

from kamra import banquet as bq
from kamra.localization import germany
from kamra.tests.audit_fixtures import AuditTestCase, ensure_user, make_property

GERMAN = "UT Default Tax Berlin"
INDIAN = "UT Default Tax Pune"
SALES = "ut-default-tax-sales@yopmail.com"
OLD = {"Venue": 18, "Banquet Menu": 5, "Banquet Service Item": 18, "Experience": 18, "POS Outlet": 5}


def new(doctype, prop, **fields):
	return frappe.get_doc({"doctype": doctype, "property": prop, **fields}).insert(ignore_permissions=True)


class TestARateNobodySaidIsTheCountrys(AuditTestCase):
	properties = (GERMAN, INDIAN)

	def setUp(self):
		super().setUp()
		ensure_user(SALES, ["Front Desk"])
		make_property(GERMAN, country="Germany", currency="EUR")
		make_property(INDIAN, country="India", currency="INR", gst_rate_low=5, gst_rate_high=18)
		self.day = add_days(nowdate(), 40)

	def catalogue(self, prop):
		"""A hall, a menu, three services: none names a rate."""
		return SimpleNamespace(
			hall=new("Venue", prop, venue_name="UT Hall", capacity=80, base_price=900),
			menu=new("Banquet Menu", prop, menu_name="UT Menu", meal_period="Dinner", rate_per_pax=50),
			led=new("Banquet Service Item", prop, item_name="UT LED", category="Audio Visual", rate=100, cost_rate=60),
			wine=new("Banquet Service Item", prop, item_name="UT Wine", category="Alcohol", rate=30, is_alcohol=1),
			juice=new("Banquet Service Item", prop, item_name="UT Juice", category="Beverage", rate=10),
		)

	def function(self, prop, things, **kw):
		"""The banquet office sells all of it: (the sheet, its lines by name)."""
		with as_role(SALES):
			name = bq.create_enquiry(property=prop, venue=things.hall.name, event_date=self.day, customer_name="UT Customer",
			                         attendees=10, session="Evening", **kw)["function"]
			bq.add_menu(name, things.menu.name)
			for service in (things.led, things.wine, things.juice):
				bq.add_service(name, service.name)
		doc = frappe.get_doc("Venue Booking", name)
		return doc, {r.item_type: r for r in doc.items}

	def test_every_line_of_a_banquet_takes_the_rate_of_the_country(self):
		doc, lines = self.function(GERMAN, self.catalogue(GERMAN))
		self.assertEqual({k: r.gst_rate for k, r in lines.items()},
		                 {"Venue Rental": 19, "Menu": 19, "Audio Visual": 19, "Alcohol": 19, "Food & Beverage": 19})
		self.assertAlmostEqual(doc.subtotal, 900 + 500 + 100 + 30 + 10, places=2)
		self.assertAlmostEqual(doc.tax_amount, 1540 * 0.19, places=2)
		self.assertAlmostEqual(lines["Audio Visual"].input_tax, 60 * 0.19, places=2)

	def test_india_keeps_its_two_rates(self):
		"""A drink that names no rate is food there too, as upstream says of a line; its catalogue alone started it at 18."""
		_doc, lines = self.function(INDIAN, self.catalogue(INDIAN))
		self.assertEqual({k: r.gst_rate for k, r in lines.items()},
		                 {"Venue Rental": 18, "Menu": 5, "Audio Visual": 18, "Alcohol": 18, "Food & Beverage": 5})
		self.assertAlmostEqual(lines["Audio Visual"].input_tax, 60 * 0.18, places=2)

	def test_the_vat_of_the_purchases_is_a_credit_wherever_the_sale_carries_vat(self):
		doc, _lines = self.function(GERMAN, self.catalogue(GERMAN))
		self.assertEqual((doc.itc_eligible, doc.net_cost), (1, 48.6), "60 of hire, less its 19 %")
		doc, _lines = self.function(INDIAN, self.catalogue(INDIAN))
		self.assertEqual((doc.itc_eligible, doc.net_cost), (0, 60), "food billed at 5 %: India keeps the credit")

	def test_a_damage_is_an_indemnity_and_carries_no_vat_outside_india(self):
		for prop, rate in ((GERMAN, 0), (INDIAN, 18)):
			doc, _lines = self.function(prop, self.catalogue(prop))
			with as_role(SALES):
				bq.set_status(doc.name, "Confirmed")
			before = frappe.get_doc("Venue Booking", doc.name)
			with as_role(SALES):
				bq.close_out(doc.name, damage_amount=50, damage_note="a broken mirror")
			after = frappe.get_doc("Venue Booking", doc.name)
			line = next(r for r in after.items if r.notes == "damage-recovery")
			self.assertEqual((line.gst_rate, line.net_amount, line.total), (rate, 50, 50 * (1 + rate / 100)), prop)
			self.assertAlmostEqual(after.grand_total - before.grand_total, line.total, places=2, msg=prop)
		with as_role(SALES):
			hall = bq.create_enquiry(property=GERMAN, venue=frappe.db.get_value("Venue", {"property": GERMAN}), event_date=add_days(self.day, 1),
			                         customer_name="UT Customer", attendees=10, session="Evening")["function"]
			bq.set_status(hall, "Confirmed")
			bq.close_out(hall, damage_amount=50, damage_note="a broken mirror")
		self.assertEqual(frappe.db.get_value("Venue Booking", hall, "itc_eligible"), 1, "the hall was sold with VAT: a damage takes no credit away")

	def test_a_rate_that_was_said_is_kept(self):
		things = self.catalogue(GERMAN)
		things.hall.db_set("gst_rate", 7)
		things.menu.db_set("gst_rate", 7)
		_doc, lines = self.function(GERMAN, things)
		self.assertEqual((lines["Venue Rental"].gst_rate, lines["Menu"].gst_rate, lines["Alcohol"].gst_rate), (7, 7, 19))

	def test_a_pack_that_dates_its_rates_is_asked_for_the_day_of_the_function(self):
		change = add_days(nowdate(), 30)

		def rate(property):
			return 8.5 if str(frappe.flags.get("tax_day") or nowdate()) >= str(change) else 8.1

		dated = SimpleNamespace(**{k: getattr(germany, k) for k in dir(germany) if not k.startswith("__")})
		dated.services_tax_rate = dated.fnb_tax_rate = dated.alcohol_tax_rate = rate
		things = self.catalogue(GERMAN)
		with patch("kamra.localization.pack_for", return_value=dated):
			_doc, lines = self.function(GERMAN, things)
			self.day = add_days(nowdate(), 20)
			_doc, before = self.function(GERMAN, things)
		self.assertEqual({r.gst_rate for r in lines.values()}, {8.5})
		self.assertEqual({r.gst_rate for r in before.values()}, {8.1})

	def test_the_catalogue_says_the_rates_it_will_use(self):
		things = self.catalogue(GERMAN)
		with as_role(SALES):
			shown = bq.banquet_catalogue(GERMAN)
		self.assertEqual(shown["tax_rates"], {"food": 19, "service": 19, "alcohol": 19})
		self.assertEqual({float(r.gst_rate or 0) for r in shown["menus"] + shown["services"] + shown["venues"]}, {0})
		things.menu.db_set("rates_include_tax", 1)
		self.assertAlmostEqual(bq.menu_cost(things.menu.name)["rate_per_pax"], round(50 / 1.19, 2), places=2)

	def test_an_extra_and_a_till_are_born_at_the_rate_of_the_country(self):
		for prop, service, food in ((GERMAN, 19, 19), (INDIAN, 18, 5)):
			extra = new("Experience", prop, experience_name="UT Massage", price=80)
			till = new("POS Outlet", prop, outlet_name="UT Bar", outlet_type="Bar")
			self.assertEqual((extra.gst_rate, till.gst_rate), (service, food), prop)
			free = new("Experience", prop, experience_name="UT Free Of Tax", price=80, gst_rate=0)
			self.assertEqual(free.gst_rate, 0, "a 0 that was typed stays a 0")

	def test_the_rates_of_india_leave_a_hotel_that_never_chose_them(self):
		from kamra.patches.neoffice import drop_the_indian_default_rates as cleaning

		made = {}
		for prop in (GERMAN, INDIAN):
			things = self.catalogue(prop)
			made[prop] = {
				"Venue": things.hall, "Banquet Menu": things.menu, "Banquet Service Item": things.led,
				"Experience": new("Experience", prop, experience_name="UT Massage", price=80),
				"POS Outlet": new("POS Outlet", prop, outlet_name="UT Bar", outlet_type="Bar"),
			}
			for doctype, doc in made[prop].items():
				doc.db_set("gst_rate", OLD[doctype])
			made[prop]["Banquet Service Item"].db_set("cost_gst_rate", 18)
		chosen = new("Venue", GERMAN, venue_name="UT Small Hall", capacity=10, base_price=90, gst_rate=7)
		cleaning.execute()
		cleaning.execute()  # again: nothing more to do

		def rates(prop):
			return {d: float(frappe.db.get_value(d, doc.name, "gst_rate")) for d, doc in made[prop].items()}

		self.assertEqual(rates(GERMAN), {"Venue": 0, "Banquet Menu": 0, "Banquet Service Item": 0, "Experience": 19, "POS Outlet": 19})
		self.assertEqual(float(frappe.db.get_value("Banquet Service Item", made[GERMAN]["Banquet Service Item"].name, "cost_gst_rate")), 19)
		self.assertEqual(rates(INDIAN), OLD)
		self.assertEqual(float(frappe.db.get_value("Venue", chosen.name, "gst_rate")), 7)
