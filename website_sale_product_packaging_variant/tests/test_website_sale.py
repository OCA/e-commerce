# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import ValidationError
from odoo.tests import new_test_user

from odoo.addons.website_sale.tests.common import MockRequest

from .common import PackagingVariantCommon


class TestWebsiteSaleProductPackagingVariant(PackagingVariantCommon):
    """Tests for the variant packagings on the shop."""

    def _get_combination_info(self, variant, uom=None):
        with MockRequest(self.env, website=self.website):
            return self.template._get_combination_info(
                product_id=variant.id, uom_id=uom.id if uom else False
            )

    def _cart_add(self, variant, uom):
        with MockRequest(self.env, website=self.website, sale_order_id=self.cart.id):
            self.cart._cart_add(variant.id, 1, uom_id=uom.id)
        return self.cart.order_line.filtered(lambda line: line.product_id == variant)

    def test_combination_info_offers_variant_packagings(self):
        """The combination info gives the units of the selected variant.

        Scenario:
            1. Get the combination info of the red sofa, then of the blue one.
        Expected:
            - The red sofa offers the unit and its dozen.
            - The blue sofa only offers the unit.
        """
        red_info = self._get_combination_info(self.red)
        blue_info = self._get_combination_info(self.blue)
        self.assertEqual(
            red_info["available_uom_ids"], (self.uom_unit | self.uom_dozen).ids
        )
        self.assertEqual(red_info["uom_id"], self.uom_unit.id)
        self.assertEqual(blue_info["available_uom_ids"], self.uom_unit.ids)

    def test_combination_info_falls_back_to_base_unit(self):
        """A variant without the selected packaging is priced in units.

        Scenario:
            1. With the dozen selected, get the combination info of the blue
               sofa, which has no packaging.
        Expected:
            - The unit is selected instead of the dozen.
            - The price is the price of one unit.
        """
        info = self._get_combination_info(self.blue, self.uom_dozen)
        unit_info = self._get_combination_info(self.blue, self.uom_unit)
        self.assertEqual(info["uom_id"], self.uom_unit.id)
        self.assertEqual(info["price"], unit_info["price"])

    def test_combination_info_keeps_available_packaging(self):
        """A variant with the selected packaging is priced in that packaging."""
        info = self._get_combination_info(self.red, self.uom_dozen)
        unit_info = self._get_combination_info(self.red, self.uom_unit)
        self.assertEqual(info["uom_id"], self.uom_dozen.id)
        self.assertAlmostEqual(info["price"], unit_info["price"] * 12)

    def test_cart_add_variant_packaging(self):
        """A variant is added to the cart in one of its packagings."""
        line = self._cart_add(self.red, self.uom_dozen)
        self.assertEqual(line.product_uom_id, self.uom_dozen)

    def test_cart_add_refuses_other_variant_packaging(self):
        """A variant cannot be added in another variant's packaging.

        Scenario:
            1. Add the red sofa to the cart in packs of 6, which only the
               green sofa has.
        Expected:
            - The cart refuses it.
        """
        with self.assertRaisesRegex(ValidationError, "no longer sold in Pack of 6"):
            self._cart_add(self.red, self.uom_pack_6)

    def test_cart_add_variant_without_packagings(self):
        """A variant without packagings is added in units.

        Scenario:
            1. Add the blue sofa, which has no packaging, to the cart in
               dozens.
        Expected:
            - The line is in units, as for any product with a single unit.
        """
        line = self._cart_add(self.blue, self.uom_dozen)
        self.assertEqual(line.product_uom_id, self.uom_unit)

    def test_portal_and_public_users(self):
        """Portal and public users read and search the variant packagings.

        Scenario:
            1. As a portal user, then as the public user, neither of whom can
               read the packagings, read the sofa variants' units and search
               the variants by them.
        Expected:
            - The red sofa shows its dozen.
            - Searching for the dozen finds the red sofa, and searching for no
              packaging finds the blue one.
        """
        portal_user = new_test_user(
            self.env, login="portal_packaging", groups="base.group_portal"
        )
        sofa = [("product_tmpl_id", "=", self.template.id)]
        for user in (portal_user, self.public_user):
            products = self.env["product.product"].with_user(user)
            red = self.red.with_user(user)
            with_dozen = products.search([*sofa, ("uom_ids", "in", self.uom_dozen.ids)])
            without_any = products.search([*sofa, ("uom_ids", "=", False)])
            with self.subTest(user=user.login):
                self.assertEqual(red.uom_ids, self.uom_dozen)
                self.assertEqual(with_dozen, self.red)
                self.assertEqual(without_any, self.blue)
