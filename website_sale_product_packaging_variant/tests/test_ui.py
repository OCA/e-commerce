# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.tests import HttpCase, tagged

from .common import PackagingVariantCommon


@tagged("post_install", "-at_install")
class TestUi(HttpCase, PackagingVariantCommon):
    """Tests for the variant packagings on the shop pages and dialogs."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # A strikethrough price, which website_sale computes from the unit
        cls.env.user.group_ids += cls.env.ref(
            "website_sale.group_product_price_comparison"
        )
        cls.template.write({"list_price": 10.0, "compare_list_price": 20.0})

    def _configurator_params(self, variant, uom):
        return super()._configurator_params(variant, product_uom_id=uom.id)

    def test_product_page(self):
        """The product page follows the packagings of the selected variant.

        Scenario:
            1. On the sofa's page, with the red sofa, select the dozen.
            2. Select the blue sofa, then the green one.
            3. Add the green sofa to the cart in packs of 6.
        Expected:
            - The blue sofa offers no unit choice.
            - The green sofa only offers its pack of 6, and units are selected
              again.
            - The cart line is in packs of 6.
        """
        self.start_tour(
            self.template.website_url, "website_sale_product_packaging_variant"
        )
        line = self.env["sale.order.line"].search([("product_id", "=", self.green.id)])
        self.assertEqual(line.product_uom_id, self.uom_pack_6)

    def test_product_page_variant_not_created_yet(self):
        """A combination without a variant yet offers the shared packagings.

        Scenario:
            1. A table has a dynamic size and shares a pack of 6: B also has a
               dozen, C is not created yet.
            2. On the table's page, select B, then C.
        Expected:
            - A offers units and packs of 6, B also dozens.
            - C offers units and packs of 6, the packagings it gets when it is
              created.
        """
        size = self.env["product.attribute"].create(
            {
                "name": "Size",
                "create_variant": "dynamic",
                "value_ids": [Command.create({"name": name}) for name in "ABC"],
            }
        )
        table = self.env["product.template"].create(
            {
                "name": "Table",
                "is_published": True,
                "attribute_line_ids": [
                    Command.create(
                        {
                            "attribute_id": size.id,
                            "value_ids": [Command.set(size.value_ids.ids)],
                        }
                    )
                ],
            }
        )
        ptavs = table.attribute_line_ids.product_template_value_ids
        table._create_product_variant(ptavs[0])
        table_b = table._create_product_variant(ptavs[1])
        table.uom_ids = self.uom_pack_6
        table_b.extra_uom_ids |= self.uom_dozen
        self.start_tour(
            table.website_url, "website_sale_product_packaging_variant_dynamic"
        )

    def test_website_configurator(self):
        """The shop's configurator offers the packagings of the selected variant.

        Scenario:
            1. As the public user, with the dozen selected, select the blue
               sofa in the shop's configurator, then the red one.
        Expected:
            - The blue sofa only offers its unit, and is priced and struck
              through per unit.
            - The red sofa offers the unit and its dozen.
        """
        route = "/website_sale/product_configurator/update_combination"
        blue = self.make_jsonrpc_request(
            route, self._configurator_params(self.blue, self.uom_dozen)
        )
        blue_in_units = self.make_jsonrpc_request(
            route, self._configurator_params(self.blue, self.uom_unit)
        )
        red = self.make_jsonrpc_request(
            route, self._configurator_params(self.red, self.uom_dozen)
        )
        red_uom_ids = [uom["id"] for uom in red["variant_uoms"]]
        blue_uom_ids = [uom["id"] for uom in blue["variant_uoms"]]
        self.assertEqual(blue_uom_ids, self.uom_unit.ids)
        self.assertEqual(blue["price"], blue_in_units["price"])
        self.assertEqual(
            blue["strikethrough_price"], blue_in_units["strikethrough_price"]
        )
        self.assertEqual(red_uom_ids, (self.uom_unit | self.uom_dozen).ids)

    def test_website_configurator_tour(self):
        """The shop's configurator dialog follows the variant packagings.

        Scenario:
            1. On the shop, add the sofa to the cart: the configurator opens on
               the red sofa.
            2. Select the dozen, then the blue sofa, then the green one.
        Expected:
            - The red sofa offers units and dozens, priced 120 (from 240) per
              dozen.
            - The blue sofa, which has no packaging, offers no unit choice, and
              is priced per unit: 10 (from 20).
            - The green sofa offers units and packs of 6, units selected.
        """
        # Only our sofa is found, not the demo data ones
        self.env["product.template"].search(
            [("name", "ilike", "Sofa"), ("id", "!=", self.template.id)]
        ).is_published = False
        self.start_tour(
            "/shop?search=Sofa", "website_sale_product_packaging_variant_configurator"
        )

    def test_backend_configurator(self):
        """The backend configurator offers the variant packagings.

        With website_sale installed, the sale configurator routes are served
        by website_sale's controller.
        """
        self.authenticate("admin", "admin")
        values = self.make_jsonrpc_request(
            "/sale/product_configurator/update_combination",
            self._configurator_params(self.blue, self.uom_dozen),
        )
        uom_ids = [uom["id"] for uom in values["variant_uoms"]]
        self.assertEqual(uom_ids, self.uom_unit.ids)
