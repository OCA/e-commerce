# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestWebsiteSaleHidePrice(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        product_vals = {
            "type": "consu",
            "is_published": True,
            "list_price": 10.0,
        }
        cls.product_shown = cls.env["product.template"].create(
            dict(product_vals, name="Product Price Shown")
        )
        cls.product_hidden = cls.env["product.template"].create(
            dict(
                product_vals,
                name="Product Price Hidden",
                website_hide_price=True,
            )
        )

    def test_buy_now_button(self):
        """The "Buy Now" button is hidden for products with hidden price."""
        # Enable the "Buy Now Button" option of the product page
        self.env.ref("website_sale.product_buy_now").active = True
        self.authenticate(None, None)
        response = self.url_open(self.product_shown.website_url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("o_we_buy_now", response.text)
        response = self.url_open(self.product_hidden.website_url)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("o_we_buy_now", response.text)
