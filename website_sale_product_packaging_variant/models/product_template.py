# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    def _get_combination_info(
        self,
        combination=False,
        product_id=False,
        add_qty=1.0,
        uom_id=False,
        only_template=False,
    ):
        # OVERRIDE: return the packagings of the variant, and price it in its
        # base unit when it does not have the requested one.
        product = self.env["product.product"]
        if not only_template and self._has_multiple_uoms():
            product = self._get_combination_info_variant(combination, product_id)
        if product and uom_id and uom_id not in product._get_available_uoms().ids:
            uom_id = product.uom_id.id
        info = super()._get_combination_info(
            combination=combination,
            product_id=product_id,
            add_qty=add_qty,
            uom_id=uom_id,
            only_template=only_template,
        )
        if product:
            info["available_uom_ids"] = product._get_available_uoms().ids
            info["uom_id"] = uom_id or product.uom_id.id
        return info

    def _get_combination_info_variant(self, combination, product_id):
        """Return the variant ``_get_combination_info`` gives the info of.

        Same resolution as website_sale's, which does not expose it.
        """
        combination = combination or self.env["product.template.attribute.value"]
        product = self.env["product.product"].browse(product_id)
        if product and not combination - product.product_template_attribute_value_ids:
            return product
        return self._get_variant_for_combination(
            combination or self._get_first_possible_combination()
        )
