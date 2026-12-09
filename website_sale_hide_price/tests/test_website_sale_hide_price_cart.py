# Copyright 2026 Alberto Carollo
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import json

from odoo.exceptions import UserError
from odoo.tests import HttpCase, TransactionCase, tagged

from odoo.addons.website.tools import MockRequest


class WebsiteSaleHidePriceCartCommon:
    @classmethod
    def _setup_data(cls):
        cls.website = cls.env.ref("website.default_website")
        cls.website.website_hide_price = False
        cls.product = cls.env["product.product"].create(
            {
                "name": "Hidden price product",
                "list_price": 10.0,
                "sale_ok": True,
                "is_published": True,
                "website_id": cls.website.id,
            }
        )
        cls.other_product = cls.env["product.product"].create(
            {
                "name": "Visible price product",
                "list_price": 20.0,
                "sale_ok": True,
                "is_published": True,
                "website_id": cls.website.id,
            }
        )

    def _hide_price(self, website=False, product=False):
        if website:
            self.website.website_hide_price = True
        if product:
            self.product.website_hide_price = True
        # website_show_price is computed without dependencies
        self.env.invalidate_all()


@tagged("post_install", "-at_install")
class TestWebsiteSaleHidePriceCart(WebsiteSaleHidePriceCartCommon, TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._setup_data()
        cls.order = cls.env["sale.order"].create(
            {
                "partner_id": cls.env.ref("base.partner_admin").id,
                "website_id": cls.website.id,
            }
        )

    def test_add_to_cart_allowed(self):
        with MockRequest(self.env, website=self.website):
            self.assertTrue(self.product._is_add_to_cart_allowed())
            self._hide_price(product=True)
            self.assertFalse(self.product._is_add_to_cart_allowed())
            self.assertTrue(self.other_product._is_add_to_cart_allowed())
            self._hide_price(website=True)
            self.assertFalse(self.other_product._is_add_to_cart_allowed())
        # Outside a website request the prices are not hidden
        self.assertTrue(self.product._is_add_to_cart_allowed())

    def test_cart_update_hidden_price_refused(self):
        self._hide_price(product=True)
        with MockRequest(self.env, website=self.website):
            with self.assertRaises(UserError):
                self.order._cart_update(product_id=self.product.id, add_qty=1)
            # website_sale checks _is_add_to_cart_allowed only with add_qty
            with self.assertRaises(UserError):
                self.order._cart_update(product_id=self.product.id, set_qty=3)
            self.order._cart_update(product_id=self.other_product.id, add_qty=1)
        self.assertEqual(self.order.order_line.product_id, self.other_product)

    def test_cart_update_lower_and_remove_allowed(self):
        with MockRequest(self.env, website=self.website):
            self.order._cart_update(product_id=self.product.id, add_qty=3)
            line = self.order.order_line
            self._hide_price(website=True)
            self.order._cart_update(
                product_id=self.product.id, line_id=line.id, set_qty=1
            )
            self.assertEqual(line.product_uom_qty, 1)
            with self.assertRaises(UserError):
                self.order._cart_update(
                    product_id=self.product.id, line_id=line.id, set_qty=2
                )
            # The cart page removes a line with set_qty=0 (and no add_qty)
            self.order._cart_update(
                product_id=self.product.id, line_id=line.id, add_qty=None, set_qty=0
            )
        self.assertFalse(self.order.order_line)

    def test_cart_update_outside_website_request(self):
        self._hide_price(website=True)
        self.order._cart_update(product_id=self.product.id, add_qty=1)
        self.assertEqual(self.order.order_line.product_id, self.product)


@tagged("post_install", "-at_install")
class TestWebsiteSaleHidePriceCartHttp(WebsiteSaleHidePriceCartCommon, HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._setup_data()
        cls.website.website_hide_price = True

    def _json(self, route, **params):
        return self.url_open(
            route,
            data=json.dumps(
                {"jsonrpc": "2.0", "method": "call", "id": 1, "params": params}
            ),
            headers={"Content-Type": "application/json"},
        ).json()

    def test_public_is_add_to_cart_allowed(self):
        res = self._json(
            "/shop/product/is_add_to_cart_allowed", product_id=self.product.id
        )
        self.assertIs(res.get("result"), False, res)

    def test_public_cart_update_json_refused(self):
        for params in (
            {"product_id": self.product.id, "add_qty": 1},
            {"product_id": self.product.id, "set_qty": 1},
        ):
            res = self._json("/shop/cart/update_json", **params)
            self.assertIn("error", res, params)
        self.assertFalse(
            self.env["sale.order.line"]
            .sudo()
            .search([("product_id", "=", self.product.id)])
        )
