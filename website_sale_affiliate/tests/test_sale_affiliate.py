# Copyright 2017 LasLabs Inc.
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl)

from odoo.tests import new_test_user

from odoo.addons.website.tools import MockRequest

from .common import SaleCase

MODULE_PATH = "odoo.addons.website_sale_affiliate"
AFFILIATE_REQUEST_PATH = MODULE_PATH + ".models.sale_affiliate_request"


class AffiliateCase(SaleCase):
    def setUp(self):
        super().setUp()
        self.Affiliate = self.env["sale.affiliate"]

    def test_compute_conversion_rate_with_requests(self):
        """Computes conversion rate for affiliate with requests"""
        requests = self.demo_affiliate.request_ids
        conversions = requests.filtered(lambda r: len(r.sale_ids) > 0)
        conversion_rate = float(len(conversions)) / float(len(requests))
        self.assertAlmostEqual(
            conversion_rate,
            self.demo_affiliate.conversion_rate,
            4,
        )

    def test_compute_conversion_rate_no_requests(self):
        """Sets conversion rate to 0 for affiliate with no requests"""
        test_affiliate = self.env["sale.affiliate"].create(
            {
                "name": "test_affiliate",
                "company_id": self.demo_company.id,
                "valid_hours": 24,
                "valid_sales": 1,
            }
        )
        self.assertAlmostEqual(0.0, test_affiliate.conversion_rate, 4)

    def test_compute_sales_per_request_with_requests(self):
        """Computes sales per request for affiliate with requests"""
        requests = self.demo_affiliate.request_ids
        sales_count = sum(len(request.sale_ids) for request in requests)
        sales_per_request = float(sales_count) / float(len(requests))
        self.assertAlmostEqual(
            sales_per_request,
            self.demo_affiliate.sales_per_request,
            4,
        )

    def test_compute_sales_per_request_no_requests(self):
        """Sets sales per request to 0 for affiliate with no requests"""
        test_affiliate = self.env["sale.affiliate"].create(
            {
                "name": "test_affiliate",
                "company_id": self.demo_company.id,
                "valid_hours": 24,
                "valid_sales": 1,
            }
        )
        self.assertAlmostEqual(0.0, test_affiliate.sales_per_request, 4)

    def test_multi_company_access(self):
        """Affiliates are visible in their own company, or everywhere if unset"""
        other_company = self.env["res.company"].create({"name": "Other company"})
        shared, own, other = self.Affiliate.create(
            [
                {"name": "shared"},
                {"name": "own", "company_id": self.demo_company.id},
                {"name": "other", "company_id": other_company.id},
            ]
        )
        affiliates = shared | own | other
        requests = self.env["sale.affiliate.request"].create(
            [
                {
                    "name": affiliate.name,
                    "affiliate_id": affiliate.id,
                    "ip": "0.0.0.0",
                    "user_agent": "user agent",
                    "accept_language": "language",
                }
                for affiliate in affiliates
            ]
        )
        user = new_test_user(
            self.env,
            login="affiliate_manager",
            groups="sales_team.group_sale_manager",
            company_id=self.demo_company.id,
            company_ids=[(6, 0, self.demo_company.ids)],
        )
        self.assertFalse(shared.company_id)
        self.assertEqual(
            self.Affiliate.with_user(user).search([("id", "in", affiliates.ids)]),
            shared | own,
        )
        self.assertEqual(
            requests.with_user(user).search([("id", "in", requests.ids)]).affiliate_id,
            shared | own,
        )

    def test_menu_in_sales_app(self):
        """The affiliate menu is located in the Sales app"""
        menu = self.env.ref("website_sale_affiliate.sale_affiliate_category")
        self.assertEqual(menu.parent_id, self.env.ref("sale.sale_menu_root"))

    def test_default_sequence_id(self):
        """Sets sequence_id to provided sequence record by default"""
        seq_affiliate = self.Affiliate.create(
            {
                "name": "sequence test affiliate",
                "company_id": self.demo_company.id,
                "valid_hours": -1,
                "valid_sales": -1,
            }
        )
        sequence = self.env.ref("website_sale_affiliate.request_sequence")
        self.assertEqual(seq_affiliate.sequence_id, sequence)

    def test_find_from_kwargs_aff_ref_present(self):
        """Returns affiliate record matching aff_ref from kwargs"""
        kwargs = {"aff_ref": self.demo_affiliate}
        affiliate = self.Affiliate.find_from_kwargs(**kwargs)
        self.assertEqual(affiliate, self.demo_affiliate)

    def test_find_from_kwargs_aff_ref_absent(self):
        """Returns None when aff_ref is absent from kwargs"""
        kwargs = {}
        affiliate = self.Affiliate.find_from_kwargs(**kwargs)
        self.assertIsNone(affiliate)

    def test_find_from_kwargs_aff_ref_invalid(self):
        """Returns None when aff_ref is not an integer"""
        kwargs = {"aff_ref": "not_int"}
        affiliate = self.Affiliate.find_from_kwargs(**kwargs)
        self.assertIsNone(affiliate)

    def test_get_request_aff_key_present_and_request_exists(self):
        """Returns existing affiliate request record matching aff_key
        from kwargs when match already exists"""
        kwargs = {"aff_key": self.demo_request.name}
        request = self.demo_affiliate.get_request(**kwargs)
        self.assertEqual(request, self.demo_request)
        self.assertEqual(
            request.affiliate_id,
            self.demo_affiliate,
            "Affiliate request not linked to correct affiliate",
        )

    def test_get_request_aff_key_present_request_missing(self):
        """Creates and returns affiliate request record matching aff_key
        from kwargs when match does not exist"""
        test_name = "test_request_new"
        kwargs = {"aff_key": test_name}
        with MockRequest(self.env):
            request = self.demo_affiliate.get_request(**kwargs)
        self.assertTrue(request.exists(), "Affiliate request not created")
        self.assertEqual(
            request.name,
            test_name,
            "Affiliate request not created with aff_key name",
        )
        self.assertEqual(
            request.affiliate_id,
            self.demo_affiliate,
            "Affiliate request not linked to correct affiliate",
        )

    def test_get_request_aff_key_missing(self):
        """Creates and returns affiliate request record with sequential name
        when match does not exist"""
        kwargs = {}
        sequence = self.demo_affiliate.sequence_id
        expected_name = sequence.get_next_char(sequence.number_next_actual)
        with MockRequest(self.env):
            request = self.demo_affiliate.get_request(**kwargs)
        self.assertTrue(request.exists(), "Affiliate request not created")
        self.assertEqual(
            expected_name,
            request.name,
            "Affiliate request named improperly",
        )
        self.assertEqual(
            request.affiliate_id,
            self.demo_affiliate,
            "Affiliate request not linked to correct affiliate",
        )
