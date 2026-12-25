# //// Neoffice — added file (no upstream equivalent)
"""ERPNext's loyalty points on a site that also has the hotel: a sale gives them, its return takes them back, its cancellation
removes them. v2.8.13 brought a record of its own named « Loyalty Point Entry »: at the next migrate it replaced ERPNext's, and
every sale with points, every return and every invoice failed (neoffice-maintenance#4299). The names are read by
test_no_record_of_ours_bears_the_name_of_another_apps; here the sale is played, on the site the migrate leaves."""

import unittest

import frappe
from frappe.tests import IntegrationTestCase
from frappe.tests.roles import as_role
from frappe.utils import add_days, today

COMPANY = "_Test Company"  # laid with the test data of ERPNext


@unittest.skipUnless("erpnext" in frappe.get_installed_apps(), "a sale is ERPNext's")
class TestPointsOfASaleNextToTheHotel(IntegrationTestCase):
	def setUp(self):
		company = frappe.get_doc("Company", COMPANY)
		expense = frappe.db.get_value("Account", {"company": COMPANY, "root_type": "Expense", "is_group": 0})
		tag = frappe.generate_hash(length=8)
		self.program = frappe.get_doc(
			{
				"doctype": "Loyalty Program",
				"loyalty_program_name": f"Points {tag}",
				"loyalty_program_type": "Single Tier Program",
				"from_date": add_days(today(), -1),
				"company": COMPANY,
				"conversion_factor": 1,
				"expiry_duration": 30,
				"expense_account": expense,
				"cost_center": company.cost_center,
				"collection_rules": [{"tier_name": "One", "collection_factor": 10, "min_spent": 0}],
			}
		).insert()
		self.customer = frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": f"Guest {tag}",
				"customer_type": "Individual",
				"loyalty_program": self.program.name,
			}
		).insert()
		self.item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"Stay {tag}",
				"item_group": frappe.db.get_value("Item Group", {"is_group": 0}),
				"stock_uom": "Nos",
				"is_stock_item": 0,
			}
		).insert()
		self.lines = {
			"income_account": company.default_income_account
			or frappe.db.get_value("Account", {"company": COMPANY, "root_type": "Income", "is_group": 0}),
			"cost_center": company.cost_center,
		}

	def points(self) -> int:
		rows = frappe.get_all("Loyalty Point Entry", {"customer": self.customer.name}, pluck="loyalty_points")
		return sum(rows)

	def test_a_sale_gives_points_and_its_return_and_its_cancellation_take_them_back(self):
		from erpnext.accounts.doctype.sales_invoice.sales_invoice import make_sales_return

		with as_role("accountant"):
			sale = frappe.get_doc(
				{
					"doctype": "Sales Invoice",
					"company": COMPANY,
					"customer": self.customer.name,
					"due_date": today(),
					"items": [{"item_code": self.item.name, "qty": 1, "rate": 500, **self.lines}],
				}
			).insert()
			sale.submit()
			earned = self.points()
			self.assertGreater(earned, 0)

			back = make_sales_return(sale.name)
			back.insert()
			back.submit()
			self.assertEqual(self.points(), 0)

		with as_role("head_accountant"):  # who enters an invoice may not cancel it
			back.reload()
			back.cancel()
			self.assertEqual(self.points(), earned)
			sale.reload()
			sale.cancel()
			self.assertEqual(self.points(), 0)
