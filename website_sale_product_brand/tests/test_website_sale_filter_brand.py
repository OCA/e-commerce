import json
import re
from unittest.mock import patch

from werkzeug.datastructures import OrderedMultiDict
from werkzeug.wrappers import Response

from odoo import Command, http
from odoo.http import request
from odoo.tests import HttpCase, tagged

from odoo.addons.base.tests.common import BaseCommon
from odoo.addons.website_sale.tests.common import MockRequest
from odoo.addons.website_sale_product_brand.controllers.main import (
    WebsiteSale as Website,
)


class MockResponse(http.Response):
    """A rendered page, as the routes return it, with its rendering values."""

    def __init__(self, qcontext=None):
        super().__init__("Mock", template="website_sale.products", qcontext=qcontext)


@tagged("post_install", "-at_install")
class TestWebsiteSaleFilterBrandHttpCase(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # Activate attribute's filter in /shop. By default it's disabled.
        website = cls.env["website"].with_context(website_id=1)
        website.viewref("website_sale.products_attributes").active = True
        # Activate filter category view
        cls.env.ref(
            "website_sale_product_brand.website_sale_filter_brand_products_brands"
        ).active = True
        cls.brand = cls.env["product.brand"].create({"name": "Tour Brand"})
        cls.env["product.template"].create(
            {
                "name": "Tour Product",
                "sale_ok": True,
                "website_published": True,
                "list_price": 10.0,
                "product_brand_id": cls.brand.id,
            }
        )
        login = "portal_brand"
        cls.portal_user = (
            cls.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Portal Brand User",
                    "login": login,
                    "password": login,
                    "email": "portal_brand@example.com",
                    "group_ids": [Command.set([cls.env.ref("base.group_portal").id])],
                }
            )
        )

    def test_ui_website_admin(self):
        """Test frontend tour."""
        self.start_tour("/shop", "website_sale_filter_product_brand", login="admin")

    def test_ui_website_portal(self):
        """Test frontend tour."""
        self.start_tour(
            "/shop", "website_sale_filter_product_brand", login=self.portal_user.login
        )

    def test_shop_filters_by_brand(self):
        other_brand = self.env["product.brand"].create({"name": "Other Tour Brand"})
        self.env["product.template"].create(
            {
                "name": "Other Tour Product",
                "sale_ok": True,
                "website_published": True,
                "product_brand_id": other_brand.id,
            }
        )
        response = self.url_open(f"/shop?brand={self.brand.id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Tour Product", response.text)
        self.assertNotIn("Other Tour Product", response.text)
        # Both brands, in one param or in repeated params of previous versions
        for query in (
            f"brand={self.brand.id},{other_brand.id}",
            f"brand={self.brand.id}&brand={other_brand.id}",
        ):
            with self.subTest(query=query):
                response = self.url_open(f"/shop?{query}")
                self.assertIn("Tour Product", response.text)
                self.assertIn("Other Tour Product", response.text)

    def test_shop_reload_filters_by_brand(self):
        """The shop filters reload the page through `/shop/reload` since 20.0."""
        other_brand = self.env["product.brand"].create({"name": "Other Tour Brand"})
        self.env["product.template"].create(
            {
                "name": "Other Tour Product",
                "sale_ok": True,
                "website_published": True,
                "product_brand_id": other_brand.id,
            }
        )
        result = self.make_jsonrpc_request(
            "/shop/reload", {"brand": str(self.brand.id)}
        )
        self.assertEqual(result["product_count"], 1)
        self.assertIn("Tour Product", result["html"])
        self.assertNotIn("Other Tour Product", result["html"])
        # The brand is kept in the links of the page
        self.assertIn(f"brand={self.brand.id}", result["html"])
        # The sidebar is kept, so that the brand can be unchecked
        self.assertRegex(
            result["html"],
            rf'<input [^>]*name="brand" [^>]*value="{self.brand.id}" checked',
        )

    def test_shop_offcanvas_brand_filter(self):
        """The brands are also in the filters offcanvas, with their own ids."""
        page = self.url_open(f"/shop?brand={self.brand.id}").text
        self.assertRegex(page, rf'<input [^>]*id="brand_{self.brand.id}"[^>]*checked')
        self.assertRegex(
            page,
            rf'<input [^>]*id="o_wsale_offcanvas_brand_{self.brand.id}"[^>]*checked',
        )
        result = self.make_jsonrpc_request(
            "/shop/brand_filter/load_more",
            {"offset": 0, "limit": 5, "id_prefix": "o_wsale_offcanvas_brand_"},
        )
        self.assertIn(f'id="o_wsale_offcanvas_brand_{self.brand.id}"', result["html"])

    def _get_product_jsonld(self, product):
        page = self.url_open(product.website_url).text
        scripts = re.findall(
            r'<script type="application/ld\+json">(.*?)</script>', page, re.DOTALL
        )
        graph = [
            schema for script in scripts for schema in json.loads(script)["@graph"]
        ]
        return next(
            schema for schema in graph if schema["@type"] in ("Product", "ProductGroup")
        )

    def test_product_page_structured_data(self):
        """The brand is in the structured data of the product page."""
        product = self.env["product.template"].search([("name", "=", "Tour Product")])
        vals = self._get_product_jsonld(product)
        self.assertEqual(vals["@type"], "Product")
        self.assertEqual(vals["brand"], {"@type": "Brand", "name": "Tour Brand"})
        attribute = self.env["product.attribute"].create(
            {
                "name": "Tour Size",
                "value_ids": [
                    Command.create({"name": "Tour S"}),
                    Command.create({"name": "Tour M"}),
                ],
            }
        )
        product.attribute_line_ids = [
            Command.create(
                {
                    "attribute_id": attribute.id,
                    "value_ids": [Command.set(attribute.value_ids.ids)],
                }
            )
        ]
        vals = self._get_product_jsonld(product)
        self.assertEqual(vals["@type"], "ProductGroup")
        self.assertEqual(vals["brand"], {"@type": "Brand", "name": "Tour Brand"})
        self.assertEqual(
            [variant["brand"]["name"] for variant in vals["hasVariant"]],
            ["Tour Brand", "Tour Brand"],
        )

    def test_brand_filter_letters_mode_page(self):
        """Each letter only holds its own brands."""
        self.env["website"].browse(1).brand_filter_display_mode = "letters"
        other_brand = self.env["product.brand"].create({"name": "Alpha Tour Brand"})
        self.env["product.template"].create(
            {
                "name": "Alpha Tour Product",
                "sale_ok": True,
                "website_published": True,
                "product_brand_id": other_brand.id,
            }
        )
        page = self.url_open(f"/shop?brand={self.brand.id},{other_brand.id}").text
        letter_a = page.split('id="o_products_brand_letter_A"')[1].split(
            'id="o_products_brand_letter_'
        )[0]
        self.assertIn(f'value="{other_brand.id}"', letter_a)
        self.assertNotIn(f'value="{self.brand.id}"', letter_a)

    def test_brand_landing_page_links(self):
        """The pager of a brand landing page stays on that page."""
        self.brand.website_published = True
        self.env["product.template"].create(
            [
                {
                    "name": f"Tour Product {index}",
                    "sale_ok": True,
                    "website_published": True,
                    "product_brand_id": self.brand.id,
                }
                for index in range(3)
            ]
        )
        self.env["website"].browse(1).shop_ppg = 2
        response = self.url_open(f"{self.brand.website_url}/page/2")
        self.assertEqual(response.status_code, 200)
        self.assertIn(f'href="{self.brand.website_url}"', response.text)
        self.assertNotIn('href="/shop/page/', response.text)


class WebsiteSale(BaseCommon):
    _test_user_groups = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env["website"].browse(1)
        cls.other_website = cls.env["website"].create(
            {
                "name": "Other Website",
                "company_id": cls.env.company.id,
            }
        )
        cls.WebsiteSaleController = Website()
        cls.public_user = cls.env.ref("base.public_user")
        cls.brand = cls.env["product.brand"].create({"name": "Test Brand"})
        cls.global_brand = cls.env["product.brand"].create(
            {"name": "Global Brand", "website_id": False}
        )
        cls.other_brand = cls.env["product.brand"].create(
            {
                "name": "Other Website Brand",
                "website_id": cls.other_website.id,
            }
        )
        cls.selected_brand = cls.env["product.brand"].create({"name": "Selected Brand"})
        cls.numeric_brand = cls.env["product.brand"].create({"name": "1 Brand"})
        cls.product = cls.env["product.template"].create(
            {
                "name": "Test Product",
                "sale_ok": True,
                "website_published": True,
                "product_brand_id": cls.brand.id,
            }
        )
        cls.env["product.template"].create(
            {
                "name": "Global Product",
                "sale_ok": True,
                "website_published": True,
                "product_brand_id": cls.global_brand.id,
            }
        )
        cls.env["product.template"].create(
            {
                "name": "Other Website Product",
                "sale_ok": True,
                "website_published": True,
                "product_brand_id": cls.other_brand.id,
            }
        )
        cls.extra_brands = cls.env["product.brand"].create(
            [{"name": f"A Brand {index}"} for index in range(6)]
        )
        for brand in cls.extra_brands:
            cls.env["product.template"].create(
                {
                    "name": f"Product {brand.name}",
                    "sale_ok": True,
                    "website_published": True,
                    "product_brand_id": brand.id,
                }
            )
        cls.env["product.template"].create(
            {
                "name": "Numeric Product",
                "sale_ok": True,
                "website_published": True,
                "product_brand_id": cls.numeric_brand.id,
            }
        )

    def test_brands_domain(self):
        brand_ids = self.brand
        products = self.env["product.template"].search([("sale_ok", "=", True)])
        brands_list = [str(brand_ids.id)]
        domain = [("product_brand_id", "=", brand_ids.id)]
        required_domain = [("product_brand_id", "in", [brand_ids.id])]
        required_domain2 = [("id", "=", 1), ("product_brand_id", "in", [brand_ids.id])]
        simple_domain = [("id", "=", 1)]
        res1 = []
        res2 = []
        res3 = []
        res4 = []

        with MockRequest(
            brand_ids.with_user(self.public_user).env,
            website=self.website.with_user(self.public_user),
        ):
            res1 = self.WebsiteSaleController._update_domain(brands_list, domain)
            res2 = self.WebsiteSaleController._update_domain(brands_list, simple_domain)
            res3 = self.WebsiteSaleController._build_brands_list(brands_list)
            res4 = self.WebsiteSaleController._remove_extra_brands(
                brand_ids, products, True
            )
        self.assertEqual(res1, required_domain, "Must be the same")
        self.assertEqual(res2, required_domain2, "Must be the same")
        self.assertEqual(res3.ids, brand_ids.ids, "Must be the same")
        self.assertEqual(res4.ids, brand_ids.ids, "Must be the same")

    def test_build_brands_list_filters_other_websites(self):
        with MockRequest(
            self.env,
            website=self.website,
        ):
            brands = self.WebsiteSaleController._build_brands_list(
                [self.brand.id, self.global_brand.id, self.other_brand.id]
            )
        self.assertCountEqual(brands.ids, [self.brand.id, self.global_brand.id])

    def test_shop_controller_lines(self):
        controller = self.WebsiteSaleController
        with (
            MockRequest(self.env, website=self.website),
            patch(
                "odoo.addons.website_sale.controllers.main.WebsiteSale.shop"
            ) as mock_shop,
        ):
            request.httprequest.args = OrderedMultiDict()
            mock_shop.return_value = MockResponse(qcontext={})
            res1 = controller.shop(brand=str(self.brand.id))
            self.assertEqual(request.env.context.get("brand_ids"), [self.brand.id])
            # Handed on to the shop, for the pager and `keep`
            self.assertEqual(mock_shop.call_args.kwargs["brand"], str(self.brand.id))
            self.assertEqual(res1.status_code, 200)

            mock_shop.return_value = MockResponse(
                qcontext={
                    "attrib_values": {},
                    "products": self.product,
                    "category": self.env["product.public.category"],
                }
            )
            with patch.object(controller, "_get_shop_domain_no_brands") as mock_domain:
                mock_domain.return_value = [("id", "in", self.product.ids)]
                res2 = controller.shop(brand=str(self.brand.id))
            self.assertEqual(res2.qcontext["selected_brand_ids"], [self.brand.id])
            self.assertIn(self.brand, res2.qcontext["brands"])
            self.assertEqual(res2.status_code, 200)

    def test_get_brand_ids(self):
        controller = self.WebsiteSaleController
        brand_ids = [self.brand.id, self.global_brand.id]
        with MockRequest(self.env, website=self.website):
            cases = [
                # One comma separated param, the way the shop filters send it
                (OrderedMultiDict(), f"{brand_ids[0]},{brand_ids[1]}"),
                # Repeated params of previous versions
                (
                    OrderedMultiDict([("brand", str(i)) for i in brand_ids]),
                    str(brand_ids[0]),
                ),
                (OrderedMultiDict([("brand_ids", str(i)) for i in brand_ids]), None),
                # Junk is ignored, duplicates are dropped
                (
                    OrderedMultiDict([("brand", f"{brand_ids[1]},foo")]),
                    f"{brand_ids[0]},,{brand_ids[0]}",
                ),
            ]
            for args, brand in cases:
                with self.subTest(args=args, brand=brand):
                    self.assertCountEqual(
                        controller._get_brand_ids(args, brand), brand_ids
                    )
            self.assertEqual(controller._get_brand_ids(OrderedMultiDict()), [])

    def test_keep_and_reset_params(self):
        controller = self.WebsiteSaleController
        with MockRequest(self.env, website=self.website):
            kwargs = controller._shop_get_query_url_kwargs(
                "", 0, 0, brand=str(self.brand.id)
            )
            self.assertEqual(kwargs["brand"], str(self.brand.id))
            _reset_attribute_values, reset_filters = (
                controller._get_shop_filter_reset_params()
            )
            self.assertEqual(reset_filters["brand"], 0)

    def test_product_brands_controller(self):
        self.brand.website_published = True
        with (
            MockRequest(self.env, website=self.website),
            patch(
                "odoo.addons.website_sale_product_brand.controllers.main.request.render"
            ) as mock_render,
        ):
            mock_render.return_value = Response("Mocked Response")
            res = self.WebsiteSaleController.product_brands()
            self.assertEqual(res.status_code, 200)
            args, _kwargs = mock_render.call_args
            self.assertNotIn("search", args[1])

            res = self.WebsiteSaleController.product_brands(search=self.brand.name)
            self.assertEqual(res.status_code, 200)
            args, _kwargs = mock_render.call_args
            self.assertEqual(args[1]["search"], self.brand.name)

    def test_product_brands_controller_filters_other_websites(self):
        with (
            MockRequest(self.env, website=self.website),
            patch(
                "odoo.addons.website_sale_product_brand.controllers.main.request.render"
            ) as mock_render,
        ):
            mock_render.return_value = Response("Mocked Response")
            res = self.WebsiteSaleController.product_brands()
            self.assertEqual(res.status_code, 200)
            args, _kwargs = mock_render.call_args
            brand_rec = args[1]["brand_rec"]
            self.assertIn(self.brand, brand_rec)
            self.assertIn(self.global_brand, brand_rec)
            self.assertNotIn(self.other_brand, brand_rec)

    def test_brand_filter_display_mode_default(self):
        self.assertEqual(self.website.brand_filter_display_mode, "list")

    def test_brand_filter_limited_mode(self):
        self.website.brand_filter_display_mode = "limited"
        domain = [("website_published", "=", True)]
        with MockRequest(self.env, website=self.website):
            values = self.WebsiteSaleController._get_brand_filter_values(domain, [])
        self.assertEqual(values["brand_filter_display_mode"], "limited")
        self.assertLessEqual(len(values["brands"]), 5)
        self.assertTrue(values["brand_has_more"])

    def test_brand_filter_letters_mode(self):
        self.website.brand_filter_display_mode = "letters"
        domain = [("website_published", "=", True)]
        with MockRequest(self.env, website=self.website):
            values = self.WebsiteSaleController._get_brand_filter_values(domain, [])
        self.assertEqual(values["brand_filter_display_mode"], "letters")
        self.assertIn("A", [letter["letter"] for letter in values["brand_letters"]])

    def test_available_brands_keep_selected_brand_without_products(self):
        domain = [("website_published", "=", True)]
        with MockRequest(self.env, website=self.website):
            brands, brand_counts = self.WebsiteSaleController._get_available_brands(
                domain, [self.selected_brand.id]
            )
        self.assertIn(self.selected_brand, brands)
        self.assertNotIn(self.other_brand, brands)
        self.assertEqual(brand_counts.get(self.selected_brand.id, 0), 0)

    def test_brand_filter_letters_group_non_alpha_names(self):
        domain = [("website_published", "=", True)]
        with MockRequest(self.env, website=self.website):
            brands, brand_counts = self.WebsiteSaleController._get_available_brands(
                domain, []
            )
            letters = self.WebsiteSaleController._get_brand_letters(
                brands, brand_counts, []
            )
        self.assertIn("#", [letter["letter"] for letter in letters])

    def test_get_brand_rpc_domain_with_category_and_attribute_values(self):
        category = self.env["product.public.category"].create({"name": "Test Category"})
        with (
            MockRequest(self.env, website=self.website),
            patch.object(
                self.WebsiteSaleController, "_get_shop_domain_no_brands"
            ) as mock_domain,
        ):
            mock_domain.return_value = [("id", "in", self.product.ids)]
            domain = self.WebsiteSaleController._get_brand_rpc_domain(
                search="Test",
                category_id=category.id,
                attribute_values=["1-2,3"],
            )
        self.assertEqual(domain, [("id", "in", self.product.ids)])
        args, _kwargs = mock_domain.call_args
        self.assertEqual(args[0], "Test")
        self.assertEqual(args[1], category)

    def test_get_brand_rpc_domain_with_attribute_value_params(self):
        """Since 20.0 the shop passes the attribute values as slug params."""
        attribute = self.env["product.attribute"].create(
            {
                "name": "Color",
                "value_ids": [Command.create({"name": "Red"})],
            }
        )
        slug = self.env["ir.http"]._slug
        cases = [
            # The query params of the shop page
            {
                slug(attribute): slug(attribute.value_ids),
                "search": "Test",
                "brand": str(self.brand.id),
            },
            # The `attribute_values` params of previous versions
            [f"{attribute.id}-{attribute.value_ids.id}"],
        ]
        for attribute_values in cases:
            with (
                self.subTest(attribute_values=attribute_values),
                MockRequest(self.env, website=self.website),
                patch.object(
                    self.WebsiteSaleController, "_get_shop_domain_no_brands"
                ) as mock_domain,
            ):
                self.WebsiteSaleController._get_brand_rpc_domain(
                    attribute_values=attribute_values
                )
                self.assertEqual(
                    mock_domain.call_args.args[2],
                    {attribute.id: attribute.value_ids.ids},
                )

    def test_brand_filter_load_more(self):
        with (
            MockRequest(self.env, website=self.website),
            patch.object(
                self.WebsiteSaleController,
                "_render_brand_items",
                return_value="<div>brands</div>",
            ),
        ):
            result = self.WebsiteSaleController.brand_filter_load_more(
                offset=0,
                limit=2,
                brand_ids=[str(self.selected_brand.id)],
                exclude_brand_ids=[str(self.brand.id)],
            )
        self.assertEqual(result["html"], "<div>brands</div>")
        self.assertTrue(result["has_more"])
        self.assertEqual(result["next_offset"], 2)

    def test_brand_filter_load_letter(self):
        with (
            MockRequest(self.env, website=self.website),
            patch.object(
                self.WebsiteSaleController,
                "_render_brand_items",
                return_value="<div>a-brands</div>",
            ) as mock_render,
        ):
            result = self.WebsiteSaleController.brand_filter_load_letter(
                letter="A",
                offset=0,
                limit=50,
            )
        self.assertEqual(result["html"], "<div>a-brands</div>")
        brands = mock_render.call_args.args[0]
        self.assertTrue(all(brand.name.startswith("A") for brand in brands))

    def test_brand_filter_load_letter_non_alpha(self):
        with (
            MockRequest(self.env, website=self.website),
            patch.object(
                self.WebsiteSaleController,
                "_render_brand_items",
                return_value="<div>other-brands</div>",
            ) as mock_render,
        ):
            result = self.WebsiteSaleController.brand_filter_load_letter(
                letter="#",
                offset=0,
                limit=50,
            )
        self.assertEqual(result["html"], "<div>other-brands</div>")
        self.assertIn(self.numeric_brand, mock_render.call_args.args[0])
