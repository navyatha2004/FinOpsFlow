import unittest
from datetime import date
from decimal import Decimal

from scripts.serve_dashboard_api import json_value, quote_identifier


class DashboardApiHelpersTests(unittest.TestCase):
    def test_json_value_serializes_dates_and_decimals(self):
        self.assertEqual(json_value(date(2026, 12, 29)), "2026-12-29")
        self.assertEqual(json_value(Decimal("12.50")), 12.5)

    def test_quote_identifier_escapes_embedded_quotes(self):
        self.assertEqual(quote_identifier('cost"summary'), '"cost""summary"')


if __name__ == "__main__":
    unittest.main()
