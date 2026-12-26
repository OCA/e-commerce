# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from odoo.tests import HttpCase, tagged

from odoo.addons.website_page_versioning.controllers.website_page_versioning import (
    WebsitePageVersioningController,
)
from odoo.addons.website_page_versioning.tests.common import (
    AuthenticatedHttpCaseMixin,
)
from odoo.addons.website_sale.tests.common import MockRequest


@tagged("post_install", "-at_install")
class TestCompareProductController(AuthenticatedHttpCaseMixin, HttpCase):
    """The /wpv/compare route with product targets."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.website = cls.env.ref("website.default_website")
        cls.product = cls.env["product.template"].create(
            {
                "name": "Compare Versioned Product",
                "is_published": True,
                "sale_ok": True,
                "website_id": cls.website.id,
                "website_description": "<p>Compare published</p>",
            }
        )

    def _compare_edit_path(self, version, lang=None):
        with MockRequest(self.env, website=self.website) as request:
            request.lang = Mock(code=lang or self.website.default_lang_id.code)
            request.render = Mock(return_value="<MockResponse>")
            WebsitePageVersioningController().compare(version.id)
            values = request.render.call_args.args[1]
        query = parse_qs(urlsplit(values["edit_url"]).query)
        return values, urlsplit(query["path"][0])

    def test_compare_edit_uses_product_url(self):
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="compare product"
        )
        _, edit = self._compare_edit_path(version)
        self.assertEqual(edit.path, self.product._get_product_url())
        self.assertEqual(parse_qs(edit.query)["wpv_version_id"], [str(version.id)])

    def test_compare_product_ok(self):
        """Product versions compare against their /shop URL."""
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="compare product"
        )
        response = self.authenticated_open(
            f"/wpv/compare/{version.id}", expected="wpv_compare=1"
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("wpv_compare=1", response.text)


class TestProductDesignRoute(AuthenticatedHttpCaseMixin, HttpCase):
    """The /shop product route with the custom design overlay."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.website = cls.env.ref("website.default_website")
        cls.product = cls.env["product.template"].create(
            {
                "name": "Route Versioned Product",
                "is_published": True,
                "sale_ok": True,
                "website_id": cls.website.id,
                "website_description": "<p>Route published</p>",
                "description_ecommerce": "<p>PUBLISHED-ROUTE</p>",
            }
        )

    def _activate_design(self):
        design = self.env["product.design"].create({"product_tmpl_id": self.product.id})
        design.action_activate()
        return design

    def test_shop_route_renders_design_when_active(self):
        """An active design replaces the standard PDP rendering."""
        self._activate_design()
        url = self.product._get_product_url()
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("o_wsv_pdp", response.text)
        self.assertIn('class="oe_website_sale o_wsale_product_page"', response.text)
        self.assertIn("js_product js_main_product", response.text)
        self.assertIn('id="product_detail"', response.text)
        self.assertIn('id="product_detail_main"', response.text)
        self.assertIn("<p>Route published</p>", response.text)
        self.assertNotIn("&lt;p&gt;Route published&lt;/p&gt;", response.text)

    def test_shop_route_standard_without_design(self):
        """Without an active design the standard page is served."""
        url = self.product._get_product_url()
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("o_wsv_pdp", response.text)

    def test_shop_route_draft_preview_for_designer(self):
        """?wpv_version_id serves the draft content to designers only."""
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="route draft"
        )

        data = json.loads(version.product_snapshot)
        lang = self.website.default_lang_id.code
        data["html"]["description_ecommerce"][lang] = "<p>DRAFT-ROUTE-CONTENT</p>"
        version.write({"product_snapshot": json.dumps(data)})
        url = self.product._get_product_url()
        response = self.authenticated_open(
            f"{url}?wpv_version_id={version.id}",
            expected="DRAFT-ROUTE-CONTENT",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("DRAFT-ROUTE-CONTENT", response.text)

    def test_shop_route_draft_param_ignored_anonymous(self):
        """Anonymous visitors never see draft content."""
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="route anon"
        )

        data = json.loads(version.product_snapshot)
        lang = self.website.default_lang_id.code
        data["html"]["description_ecommerce"][lang] = "<p>DRAFT-ROUTE-ANON</p>"
        version.write({"product_snapshot": json.dumps(data)})
        url = self.product._get_product_url()
        response = self.url_open(f"{url}?wpv_version_id={version.id}")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("DRAFT-ROUTE-ANON", response.text)
