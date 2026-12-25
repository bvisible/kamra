# //// Neoffice — added file (no upstream equivalent)
"""Kamra runs on an ERP, next to a dozen other apps. A record named as one of theirs replaces it at the next migrate, without a
word: v2.8.13 brought « Loyalty Point Entry », ERPNext's own, and the points of every sale, return and invoice failed
(neoffice-maintenance#4299). Read from the files of the bench, not from the site, whose definition is already the last one written.
"""

import json
import unittest
from pathlib import Path

import frappe


def records_of(app: str) -> set[str]:
	root = Path(frappe.get_app_path(app))
	found = set()
	for path in root.glob("**/doctype/*/*.json"):
		if path.stem != path.parent.name or "node_modules" in path.parts:
			continue
		try:
			read = json.loads(path.read_text())
		except ValueError:
			continue
		if isinstance(read, dict) and read.get("doctype") == "DocType":
			found.add(read["name"])
	return found


class TestNoRecordOfOursBearsTheNameOfAnotherApps(unittest.TestCase):
	def test_no_record_of_ours_bears_the_name_of_another_apps(self):
		ours = records_of("kamra")
		self.assertGreater(len(ours), 100)
		taken = {
			app: sorted(ours & records_of(app)) for app in frappe.get_all_apps(with_internal_apps=True) if app != "kamra"
		}
		self.assertEqual({app: names for app, names in taken.items() if names}, {})
