# //// Neoffice — added file (no upstream equivalent)
"""The payment schedule of a banquet follows the money it received (see kamra/neoffice_banquet_terms.py). Upstream settled a milestone only
when somebody picked it on the receipt: a banquet paid in full, closed and invoiced still asked for its three milestones."""

from unittest.mock import patch

import frappe
from frappe.tests.roles import as_role
from frappe.utils import add_days, nowdate

from kamra import banquet as bq
from kamra import banquet_ops as ops
from kamra.tests.audit_fixtures import AuditTestCase, ensure_user, make_property

HOTEL = "UT Banquet Terms Berlin"
OFFICE = "ut-banquet-terms-office@yopmail.com"


class TestTheScheduleFollowsTheMoney(AuditTestCase):
	properties = (HOTEL,)

	def setUp(self):
		super().setUp()
		ensure_user(OFFICE, ["Front Desk"])
		make_property(HOTEL, country="Germany", currency="EUR")
		# 900 at 8.1 %: 972.90, whose quarter, half and quarter make 972.89 once each is rounded
		self.hall = frappe.get_doc({"doctype": "Venue", "property": HOTEL, "venue_name": "UT Terms Hall", "capacity": 80, "base_price": 900,
		                            "gst_rate": 8.1}).insert(ignore_permissions=True)
		self.name = self.banquet()

	def banquet(self, day=2):
		"""A confirmed banquet of 972.90 in two days, with the usual schedule: 243.22 today, 486.45 before it, 243.23 on the day."""
		with as_role(OFFICE):
			name = bq.create_enquiry(property=HOTEL, venue=self.hall.name, event_date=add_days(nowdate(), day), customer_name="UT Terms Customer",
			                         attendees=10, session="Evening")["function"]
			bq.set_status(name, "Confirmed")
			bq.default_payment_terms(name, advance_percent=25, interim_percent=50, interim_days_before=1)
		doc = frappe.get_doc("Venue Booking", name)
		self.assertEqual((doc.grand_total, [t.amount for t in doc.payment_terms]), (972.9, [243.22, 486.45, 243.23]))
		return name

	def receive(self, amount, kind="Payment", term=None, name=None):
		name = name or self.name
		row = frappe.get_doc("Venue Booking", name).payment_terms[term].name if term is not None else None
		with as_role(OFFICE):
			return bq.record_receipt(name, amount, mode="Cash", kind=kind, settle_term=row)

	def sheet(self, name=None):
		with as_role(OFFICE):
			return bq.function_sheet(name or self.name)

	def schedule(self, name=None):
		"""[(status, received)] as the sheet shows it, the same as what is kept in the database."""
		rows = self.sheet(name)["payment_terms"]
		kept = [t.status for t in frappe.get_doc("Venue Booking", name or self.name).payment_terms]
		self.assertEqual([r["status"] for r in rows], kept)
		return [(r["status"], r.get("received_amount") or 0) for r in rows]

	def asked(self, name=None):
		return [a["message"] for a in self.sheet(name)["next_actions"] if a["kind"] == "payment_due"]

	def test_money_settles_the_milestones_in_the_order_of_their_dates_also_in_part(self):
		self.assertEqual(self.schedule(), [("Pending", 0)] * 3)
		self.assertEqual(len(self.asked()), 3)
		self.receive(100, kind="Advance")
		self.assertEqual(self.schedule(), [("Pending", 100), ("Pending", 0), ("Pending", 0)])
		self.receive(200)
		self.assertEqual(self.schedule(), [("Received", 243.22), ("Pending", 56.78), ("Pending", 0)])
		asked = self.asked()
		self.assertEqual(len(asked), 2)
		self.assertIn("429.67", asked[0], "what is left of the second one, not its whole amount")
		self.assertIn("56.78", asked[0])
		self.assertAlmostEqual(self.sheet()["scheduled_total"], 429.67 + 243.23, places=2)

	def test_the_schedule_asks_for_the_whole_price_to_the_cent(self):
		def amounts():
			return [t.amount for t in frappe.get_doc("Venue Booking", self.name).payment_terms]

		self.assertEqual(round(sum(amounts()), 2), 972.9)
		with as_role(OFFICE):
			rows = [{"milestone": m, "percent": p} for m, p in (("One", 33.33), ("Two", 33.33), ("Three", 33.34))]
			bq.set_payment_terms(self.name, rows)
			self.assertEqual((amounts(), round(sum(amounts()), 2)), ([324.27, 324.27, 324.36], 972.9))
			# a part of the price asks for that part, and an amount that was typed stays
			bq.set_payment_terms(self.name, [{"milestone": "Half", "percent": 50}])
			self.assertEqual(amounts(), [486.45])
			bq.set_payment_terms(self.name, [{"milestone": "Agreed", "percent": 50, "amount": 400}, {"milestone": "Rest", "percent": 50}])
			self.assertEqual(amounts(), [400, 486.45])

	def test_the_order_is_the_one_of_the_dates_not_of_the_lines(self):
		with as_role(OFFICE):
			bq.set_payment_terms(self.name, [{"milestone": "Last", "amount": 500}, {"milestone": "Second", "amount": 300, "due_date": add_days(nowdate(), 1)},
			                                 {"milestone": "First", "amount": 172.9, "due_date": nowdate()}])
		self.receive(200)
		self.assertEqual(self.schedule(), [("Pending", 0), ("Pending", 27.1), ("Received", 172.9)], "a milestone without a date comes last")

	def test_a_banquet_paid_in_full_asks_for_nothing(self):
		self.receive(300, kind="Advance")
		self.receive(672.9)
		self.assertEqual([s for s, _r in self.schedule()], ["Received"] * 3)
		self.assertEqual((self.asked(), self.sheet()["scheduled_total"]), ([], 0))
		with as_role(OFFICE):
			paper = bq.banquet_document(self.name, "quote")
		self.assertEqual({t["status"] for t in paper["terms"]}, {"Received"})

	def test_paid_in_full_counts_even_when_the_schedule_says_more_than_the_bill(self):
		"""The price went down after the schedule was agreed: what is paid is the bill, not the schedule."""
		with as_role(OFFICE):
			bq.set_payment_terms(self.name, [{"milestone": "All of it", "amount": 1500, "due_date": nowdate()}])
		self.receive(900)
		self.assertEqual(self.schedule(), [("Pending", 900)])
		self.receive(72.9)
		self.assertEqual(self.schedule()[0][0], "Received")
		self.assertEqual(self.asked(), [])

	def test_money_given_back_opens_the_milestones_again(self):
		self.receive(972.9)
		self.receive(300, kind="Refund")
		self.assertEqual(self.schedule(), [("Received", 243.22), ("Pending", 429.68), ("Pending", 0)])
		self.receive(672.9, kind="Refund")
		self.assertEqual(self.schedule(), [("Pending", 0)] * 3)
		self.assertEqual({t.received_on for t in frappe.get_doc("Venue Booking", self.name).payment_terms}, {None})

	def test_a_receipt_that_is_taken_off_opens_them_too(self):
		self.receive(243.22, term=0)
		self.receive(500)
		doc = frappe.get_doc("Venue Booking", self.name)
		doc.receipts = doc.receipts[:1]
		doc.save(ignore_permissions=True)
		self.assertEqual(self.schedule(), [("Received", 243.22), ("Pending", 0), ("Pending", 0)])

	def test_a_security_deposit_settles_nothing_and_neither_does_the_damage_kept_from_it(self):
		self.receive(500, kind="Security Deposit")
		self.assertEqual(self.schedule(), [("Pending", 0)] * 3)
		self.receive(900)
		with as_role(OFFICE):
			bq.close_out(self.name, damage_amount=80, damage_note="a broken mirror")
		doc = frappe.get_doc("Venue Booking", self.name)
		self.assertEqual((doc.deposit_held, round(doc.balance_due, 2)), (0, 72.9))
		self.assertEqual(self.schedule(), [("Received", 243.22), ("Received", 486.45), ("Pending", 170.33)], "72.89 of the price is still owed")
		self.receive(72.9)
		self.assertEqual([s for s, _r in self.schedule()], ["Received"] * 3)

	def test_a_milestone_that_was_picked_takes_the_money_first(self):
		self.receive(100, term=2)
		self.assertEqual(self.schedule(), [("Pending", 0), ("Pending", 0), ("Pending", 100)])
		self.receive(300)
		self.assertEqual(self.schedule(), [("Received", 243.22), ("Pending", 56.78), ("Pending", 100)])
		self.receive(500, term=1)
		self.assertEqual(self.schedule(), [("Received", 243.22), ("Received", 486.45), ("Pending", 170.33)], "what it does not need goes on")

	def test_a_pick_takes_no_more_than_its_own_money(self):
		self.receive(200)
		self.receive(100, term=2)
		self.assertEqual(self.schedule(), [("Pending", 200), ("Pending", 0), ("Pending", 100)])

	def test_a_payment_link_settles_its_milestone_and_no_other(self):
		self.receive(300)
		row = frappe.get_doc("Venue Booking", self.name).payment_terms[2]
		with as_role("Guest"):  # the call of the gateway
			self.assertTrue(ops.settle_term_link(f"{ops.LINK_PREFIX}{self.name}:{row.name}", "plink_UT", 243.23))
		self.assertEqual(self.schedule(), [("Received", 243.22), ("Pending", 56.78), ("Received", 243.23)])
		self.assertEqual(frappe.db.get_value("Banquet Payment Term", row.name, "reference"), "plink_UT")

	def test_only_the_price_can_pick_a_milestone(self):
		for kind in ("Security Deposit", "Refund"):
			with self.assertRaises(frappe.ValidationError):
				self.receive(100, kind=kind, term=0)

	def test_the_choice_outlives_a_change_of_the_schedule(self):
		self.receive(100, term=2)
		rows = self.sheet()["payment_terms"]
		rows[2]["milestone"] = "On the day"
		with as_role(OFFICE):
			bq.set_payment_terms(self.name, rows)
		self.assertEqual(self.schedule(), [("Pending", 0), ("Pending", 0), ("Pending", 100)])

	def test_the_usual_names_are_read_translated_and_stored_as_they_were(self):
		french = {"Booking advance": "Acompte"}
		with patch("kamra.banquet._", side_effect=lambda text, *a, **k: french.get(text, text)), \
				patch("kamra.neoffice_banquet_terms._", side_effect=lambda text, *a, **k: french.get(text, text)):
			rows = self.sheet()["payment_terms"]
			self.assertEqual(rows[0]["milestone"], "Acompte")
			self.assertTrue(self.asked()[0].startswith("Acompte: "), self.asked()[0])
			rows[1]["milestone"] = "The day before"
			with as_role(OFFICE):
				bq.set_payment_terms(self.name, rows)
		self.assertEqual([t.milestone for t in frappe.get_doc("Venue Booking", self.name).payment_terms],
		                 ["Booking advance", "The day before", "On completion"])

	def test_a_schedule_never_takes_the_line_of_another_banquet(self):
		other = self.banquet(day=5)
		line = frappe.get_doc("Venue Booking", other).payment_terms[0].name
		with as_role(OFFICE):
			bq.set_payment_terms(self.name, [{"name": line, "milestone": "Mine", "amount": 10}])
		self.assertEqual(frappe.db.get_value("Banquet Payment Term", line, "parent"), other)
		self.assertEqual(len(frappe.get_doc("Venue Booking", self.name).payment_terms), 1)

	def test_a_banquet_paid_before_this_reads_right_and_nothing_is_written(self):
		"""What upstream left behind: the money is in, every milestone still says due."""
		self.receive(972.9)
		for t in frappe.get_doc("Venue Booking", self.name).payment_terms:
			frappe.db.set_value("Banquet Payment Term", t.name, {"status": "Overdue", "received_on": None}, update_modified=False)
		before = frappe.db.get_value("Venue Booking", self.name, "modified")
		sheet = self.sheet()
		self.assertEqual([r["status"] for r in sheet["payment_terms"]], ["Received"] * 3)
		self.assertEqual(self.asked(), [])
		with as_role(OFFICE):
			self.assertFalse([f for f in bq.banquet_reminders(HOTEL)["functions"] if f["function"] == self.name and
			                  any(a["kind"] == "payment_due" for a in f["alerts"])])
		self.assertEqual(frappe.db.get_value("Venue Booking", self.name, "modified"), before)
		self.assertEqual(frappe.db.get_value("Banquet Payment Term", {"parent": self.name}, "status"), "Overdue", "only read")

	def test_a_milestone_ticked_by_upstream_keeps_its_money(self):
		"""Before this, the receipt did not say which milestone was picked: the tick alone does."""
		self.receive(486.45, term=1)
		frappe.db.set_value("Banquet Receipt", {"parent": self.name}, "payment_term", None)
		self.assertEqual(self.schedule(), [("Pending", 0), ("Received", 486.45), ("Pending", 0)])

	def test_a_tick_by_hand_holds_while_no_money_was_entered(self):
		with as_role(OFFICE):
			bq.set_payment_terms(self.name, [{"milestone": "Paid elsewhere", "amount": 100, "status": "Received"}, {"milestone": "Rest", "amount": 872.9}])
		self.assertEqual([s for s, _r in self.schedule()], ["Received", "Pending"])
		self.receive(200, kind="Security Deposit")
		self.assertEqual([s for s, _r in self.schedule()], ["Received", "Pending"], "a deposit against damage says nothing of the price")

	def test_a_milestone_let_go_takes_no_money(self):
		with as_role(OFFICE):
			bq.set_payment_terms(self.name, [{"milestone": "Let go", "amount": 100, "status": "Waived", "due_date": nowdate()},
			                                 {"milestone": "Rest", "amount": 500, "due_date": add_days(nowdate(), 1)}])
		self.receive(200)
		self.assertEqual(self.schedule(), [("Waived", 0), ("Pending", 200)])

	def test_a_cancelled_banquet_asks_for_nothing(self):
		self.receive(300)
		with as_role(OFFICE):
			bq.set_status(self.name, "Cancelled", reason="the customer called it off")
		self.receive(300, kind="Refund")
		self.assertEqual(self.schedule(), [("Pending", 0)] * 3)
		self.assertEqual(self.asked(), [])

	def test_the_guest_is_asked_for_what_is_left(self):
		frappe.db.set_value("Venue Booking", self.name, "customer_email", "ut-terms@yopmail.com")
		self.receive(300)
		doc = frappe.get_doc("Venue Booking", self.name)
		frappe.db.set_value("Banquet Payment Term", doc.payment_terms[1].name, "payment_link_url", "https://pay.example.com/the-whole-amount")
		doc.reload()
		with patch("kamra.banquet_ops.create_term_link", return_value={"url": "https://pay.example.com/the-rest"}) as link, \
				patch("frappe.sendmail") as mail:
			sent = ops.remind_guest_balance(doc)
		self.assertEqual(sent, [doc.payment_terms[1].name, doc.payment_terms[2].name], "the first one is paid")
		body = mail.call_args_list[0].kwargs["message"]
		self.assertIn("429.67", body)
		self.assertIn("the-rest", body, "a link made for the whole amount is not sent again")
		self.assertEqual(link.call_count, 2)
