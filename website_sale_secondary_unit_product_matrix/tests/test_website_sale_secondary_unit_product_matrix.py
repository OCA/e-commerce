# Copyright 2026 Tecnativa - Carlos Lopez
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from unittest.mock import patch

from odoo import Command, fields
from odoo.tests.common import HttpCase, tagged

from odoo.addons.base.tests.common import DISABLED_MAIL_CONTEXT


@tagged("post_install", "-at_install")
class TestWebsiteSaleSecondaryUnitProductMatrix(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, **DISABLED_MAIL_CONTEXT))
        cls.admin = cls.env.ref("base.user_admin")
        # Force a valid VAT to avoid errors in the modules that make it required.
        cls.admin.partner_id.vat = "BE0428759497"
        uom_unit = cls.env.ref("uom.product_uom_unit")
        attribute = cls.env["product.attribute"].create(
            {
                "name": "Test color",
                "create_variant": "always",
                "value_ids": [
                    Command.create({"name": "Red"}),
                    Command.create({"name": "Blue"}),
                ],
            }
        )
        cls.product_template = cls.env["product.template"].create(
            {
                "name": "Test matrix product",
                "is_published": True,
                "type": "consu",
                "uom_id": uom_unit.id,
                "list_price": 1.0,
                "product_add_mode": "matrix",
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
        unit_vals = {
            "uom_id": uom_unit.id,
            "product_tmpl_id": cls.product_template.id,
            "website_published": True,
        }
        SecondaryUnit = cls.env["product.secondary.unit"]
        cls.box_5 = SecondaryUnit.create(dict(unit_vals, name="Box", factor=5.0))
        cls.box_10 = SecondaryUnit.create(dict(unit_vals, name="Box", factor=10.0))
        cls.pack_2_5 = SecondaryUnit.create(dict(unit_vals, name="Pack", factor=2.5))
        cls.ptav_red, cls.ptav_blue = (
            cls.product_template.attribute_line_ids.product_template_value_ids
        )
        cls.variant_red = cls.product_template._get_variant_for_combination(
            cls.ptav_red
        )
        cls.variant_blue = cls.product_template._get_variant_for_combination(
            cls.ptav_blue
        )

    def setUp(self):
        super().setUp()
        self.authenticate("admin", "admin")

    def _add_from_configurator(self, quantities, secondary_uom):
        """Confirm the matrix of the product configurator.

        :param dict quantities: The quantity of each variant, by its ptav.
        :param secondary_uom: The unit chosen in the matrix.
        """
        return self.make_jsonrpc_request(
            "/shop/cart/add",
            {
                "product_template_id": self.product_template.id,
                "product_id": self.variant_red.id,
                "quantity": 1,
                "matrix_changes": [
                    {"ptav_ids": ptav.ids, "qty": qty}
                    for ptav, qty in quantities.items()
                ],
                "secondary_uom_id": secondary_uom.id,
            },
        )

    def _get_cart_lines(self):
        self.env.invalidate_all()
        cart = self.env["sale.order"].search(
            [
                ("website_id", "!=", False),
                ("partner_id", "=", self.admin.partner_id.id),
                ("state", "=", "draft"),
            ],
            order="id desc",
            limit=1,
        )
        return cart.order_line.filtered(
            lambda line: line.product_template_id == self.product_template
        )

    def _assert_cart_line(self, product, secondary_uom, secondary_qty, qty):
        line = self._get_cart_lines().filtered(lambda line: line.product_id == product)
        self.assertEqual(len(line), 1)
        self.assertEqual(line.secondary_uom_id, secondary_uom)
        if secondary_uom:
            self.assertEqual(line.secondary_uom_qty, secondary_qty)
        self.assertEqual(line.product_uom_qty, qty)

    def test_add_from_configurator(self):
        """The quantities of the matrix are set in the unit chosen in it."""
        self._add_from_configurator({self.ptav_red: 2, self.ptav_blue: 1}, self.box_5)
        self._assert_cart_line(self.variant_red, self.box_5, 2, 10)
        self._assert_cart_line(self.variant_blue, self.box_5, 1, 5)
        # The unit applies to all the variants, and the quantities are exact
        # even if the factor isn't an integer.
        self._add_from_configurator(
            {self.ptav_red: 3, self.ptav_blue: 0}, self.pack_2_5
        )
        self._assert_cart_line(self.variant_red, self.pack_2_5, 3, 7.5)
        self.assertFalse(
            self._get_cart_lines().filtered(
                lambda line: line.product_id == self.variant_blue
            )
        )
        # Confirming the matrix again, as it's filled in from the cart, keeps
        # the same quantities.
        self._add_from_configurator({self.ptav_red: 3}, self.pack_2_5)
        self._assert_cart_line(self.variant_red, self.pack_2_5, 3, 7.5)

    def test_add_from_configurator_limited_qty(self):
        """The quantity limited by the cart (e.g. the stock) is kept."""

        def verify_updated_quantity(
            order, order_line, product_id, new_qty, uom_id, **kw
        ):
            return min(new_qty, 12.0), "Limited quantity"

        with patch.object(
            type(self.env["sale.order"]),
            "_verify_updated_quantity",
            verify_updated_quantity,
        ):
            self._add_from_configurator({self.ptav_red: 2}, self.box_10)
        self._assert_cart_line(self.variant_red, self.box_10, 1.2, 12)

    def test_configurator_unit_from_cart(self):
        """The configurator preselects the unit of the variants in the cart."""

        def get_default_secondary_uom_id():
            values = self.make_jsonrpc_request(
                "/website_sale/product_configurator/get_values",
                {
                    "product_template_id": self.product_template.id,
                    "quantity": 1,
                    "so_date": str(fields.Datetime.now()),
                },
            )
            return values["products"][0]["default_secondary_uom_id"]

        self.product_template.sale_secondary_uom_id = self.box_5
        self.assertEqual(get_default_secondary_uom_id(), self.box_5.id)
        self._add_from_configurator({self.ptav_red: 2}, self.box_10)
        self.assertEqual(get_default_secondary_uom_id(), self.box_10.id)
        self._add_from_configurator(
            {self.ptav_red: 2}, self.env["product.secondary.unit"]
        )
        self.assertEqual(get_default_secondary_uom_id(), 0)
