# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestWebsiteSaleBrandLandingHttp(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Brand = cls.env["product.brand"]
        cls.Product = cls.env["product.template"]
        cls.other_website = cls.env["website"].create(
            {
                "name": "Other Website",
                "company_id": cls.env.company.id,
            }
        )
        cls.public_category = cls.env["product.public.category"].create(
            {"name": "Brand Landing"}
        )
        cls.brand_visible = cls.Brand.create(
            {
                "name": "Visible Brand",
                "website_published": True,
                "website_description": "<p>Visible brand content</p>",
                "website_footer": "<p>Visible brand footer</p>",
            }
        )
        cls.brand_hidden = cls.Brand.create(
            {
                "name": "Hidden Brand",
                "website_published": False,
            }
        )
        cls.brand_other_website = cls.Brand.create(
            {
                "name": "Other Website Brand",
                "website_published": True,
                "website_id": cls.other_website.id,
            }
        )

        cls.Product.create(
            {
                "name": "Brand Product",
                "type": "consu",
                "list_price": 15.0,
                "website_published": True,
                "sale_ok": True,
                "public_categ_ids": [Command.set([cls.public_category.id])],
                "product_brand_id": cls.brand_visible.id,
            }
        )
        cls.Product.create(
            {
                "name": "Other Product",
                "type": "consu",
                "list_price": 18.0,
                "website_published": True,
                "sale_ok": True,
                "public_categ_ids": [Command.set([cls.public_category.id])],
            }
        )

    def test_brand_route_returns_200_for_visible_brand(self):
        self.authenticate(None, None)
        response = self.url_open(self.brand_visible.website_url)
        self.assertEqual(response.status_code, 200)

    def test_brand_route_filters_products_to_brand(self):
        self.authenticate(None, None)
        response = self.url_open(self.brand_visible.website_url)
        self.assertIn("Brand Product", response.text)
        self.assertNotIn("Other Product", response.text)

    def test_non_visible_brand_returns_404(self):
        self.authenticate(None, None)
        response = self.url_open(self.brand_hidden.website_url)
        self.assertEqual(response.status_code, 404)

    def test_brand_from_other_website_returns_404(self):
        self.authenticate(None, None)
        response = self.url_open(self.brand_other_website.website_url)
        self.assertEqual(response.status_code, 404)

    def test_shop_brands_with_brand_param_uses_landing_page(self):
        self.authenticate(None, None)
        response = self.url_open(f"/shop/brands?brand={self.brand_visible.id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Visible brand content", response.text)
        self.assertIn("Brand Product", response.text)
        self.assertIn("/shop/brand/", response.url)

    def test_shop_brands_unpublished_brand_does_not_redirect(self):
        self.authenticate(None, None)
        response = self.url_open(f"/shop/brands?brand={self.brand_hidden.id}")
        self.assertNotIn("/shop/brand/", response.url)

    def test_shop_brands_redirect_preserves_extra_query_params(self):
        self.authenticate(None, None)
        response = self.url_open(
            f"/shop/brands?brand={self.brand_visible.id}&search=test"
        )
        self.assertIn("/shop/brand/", response.url)
        self.assertIn("search=test", response.url)

    def test_brands_page(self):
        self.authenticate(None, None)
        response = self.url_open("/page/product_brands")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Visible Brand", response.text)
        self.assertNotIn("Hidden Brand", response.text)
        self.assertNotIn("Other Website Brand", response.text)

    def test_brand_in_search_autocomplete(self):
        self.authenticate(None, None)
        result = self.make_jsonrpc_request(
            "/website/snippet/autocomplete",
            {
                "search_type": "products",
                "term": "Visible",
                "options": {"displayImage": True, "displayDescription": False},
            },
        )
        brands = result["results"]["product_brand"]
        self.assertEqual(brands["groupName"], "Brands")
        self.assertEqual(
            [brand["website_url"] for brand in brands["data"]],
            [self.brand_visible.website_url],
        )

    def test_brand_landing_page_filters(self):
        """The filters of a brand landing page reload that page."""
        attribute = self.env["product.attribute"].create(
            {
                "name": "Landing Color",
                "display_type": "radio",
                "create_variant": "no_variant",
                "value_ids": [
                    Command.create({"name": "Landing Red"}),
                    Command.create({"name": "Landing Blue"}),
                ],
            }
        )
        self.Product.create(
            {
                "name": "Brand Product With Colors",
                "website_published": True,
                "sale_ok": True,
                "product_brand_id": self.brand_visible.id,
                "attribute_line_ids": [
                    Command.create(
                        {
                            "attribute_id": attribute.id,
                            "value_ids": [Command.set(attribute.value_ids.ids)],
                        }
                    )
                ],
            }
        )
        self.env["website"].browse(1).with_context(website_id=1).viewref(
            "website_sale.products_attributes"
        ).active = True
        self.start_tour(
            self.brand_visible.website_url, "website_sale_product_brand_landing_filter"
        )
