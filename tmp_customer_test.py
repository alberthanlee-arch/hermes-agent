import unittest

from app.assemblers.customer import (
    CustomerNotFoundError,
    InvalidCustomerIdError,
    assemble_customer_detail,
    build_customer_detail_contract,
)


class CustomerAssemblerTests(unittest.TestCase):
    def test_build_customer_detail_contract_filters_sparse_rows_and_resolves_tier(self):
        data = {
            "CustomerId": 40615,
            "Code": "ALBERT",
            "CompanyName": "Albert Lee",
            "Dba": "DNA",
            "License": "LIC-1",
            "Status": 1,
            "SalesType": "Wholesale",
            "CustomerTierLevel": 3,
            "CreatedOn": "2026-01-01",
            "Addresses": [
                {"AddressId": 1, "Address1": "123 Main", "City": "LA", "State": "CA", "Zipcode": "90001", "Country": "USA", "IsBilling": True},
                {"AddressId": 2, "LocationName": "Warehouse", "Address1": "500 Depot", "City": "Commerce", "State": "CA", "Zipcode": "90040", "Country": "USA", "IsBilling": False},
                {"AddressId": 3, "Address1": "", "City": "", "IsBilling": False},
            ],
            "Contacts": [
                {"ContactId": 10, "Name": "Albert", "Email": "a@example.com", "Phone": "111", "Title": "Owner"},
                {"ContactId": 11, "Name": "", "Email": "", "Phone": "", "Title": "Ghost"},
            ],
        }

        result = build_customer_detail_contract(data, customer_id=40615, tier_name_resolver=lambda tid: {3: "Tier 3"}.get(tid))

        self.assertEqual(result["customer_id"], 40615)
        self.assertEqual(result["status"], "Active")
        self.assertEqual(result["tier_level_name"], "Tier 3")
        self.assertEqual(result["billing_address"]["address_id"], 1)
        self.assertEqual(len(result["shipping_addresses"]), 1)
        self.assertEqual(result["shipping_addresses"][0]["address_id"], 2)
        self.assertEqual(len(result["contacts"]), 1)
        self.assertEqual(result["contacts"][0]["contact_id"], 10)
        self.assertEqual(result["gsa_url"], "http://gsa.dnacouturela.com/Customer/Detail/40615")

    def test_assemble_customer_detail_raises_for_invalid_or_missing_customer(self):
        with self.assertRaises(InvalidCustomerIdError):
            assemble_customer_detail("abc", customer_fetcher=lambda _: {"success": True, "data": {}})

        with self.assertRaises(CustomerNotFoundError):
            assemble_customer_detail("40615", customer_fetcher=lambda _: {"success": False})

    def test_assemble_customer_detail_uses_fetchers(self):
        calls = []

        def fake_customer_fetcher(customer_id):
            calls.append(("customer", customer_id))
            return {
                "success": True,
                "data": {
                    "CustomerId": customer_id,
                    "CompanyName": "Albert Lee",
                    "CustomerTierLevel": 5,
                    "Status": 0,
                    "Addresses": [],
                    "Contacts": [],
                },
            }

        def fake_tier_map():
            calls.append(("tiers", None))
            return {5: "Tier 5"}

        result = assemble_customer_detail("40615", customer_fetcher=fake_customer_fetcher, tier_map_fetcher=fake_tier_map)

        self.assertEqual(result["tier_level_name"], "Tier 5")
        self.assertEqual(result["status"], "Inactive")
        self.assertEqual(calls, [("customer", 40615), ("tiers", None)])


if __name__ == "__main__":
    unittest.main()
