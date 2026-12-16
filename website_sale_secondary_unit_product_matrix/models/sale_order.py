# Copyright 2026 Tecnativa - Carlos Lopez
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _cart_add(self, product_id, quantity=1.0, **kwargs):
        # The quantities of the matrix are already given in the product unit,
        # unlike the optional products, which are added in their own unit.
        if self.env.context.get(
            "website_sale_secondary_unit_product_matrix_qty_in_uom"
        ) and not kwargs.get("linked_line_id"):
            kwargs["qty_in_secondary_uom"] = False
        return super()._cart_add(product_id, quantity=quantity, **kwargs)
