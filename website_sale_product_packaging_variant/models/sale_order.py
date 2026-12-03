# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models
from odoo.exceptions import ValidationError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _cart_add(self, product_id, quantity=1.0, *, uom_id=None, **kwargs):
        # OVERRIDE: check the unit against the packagings of the variant,
        # instead of all the packagings of the product.
        product = self.env["product.product"].browse(product_id)
        if uom_id and not product._has_multiple_uoms():
            uom_id = product.uom_id.id
        elif uom_id and uom_id not in product._get_available_uoms().ids:
            raise ValidationError(
                self.env._(
                    "%(product)s is no longer sold in %(uom)s. "
                    "Reload the page and choose another unit.",
                    product=product.display_name,
                    uom=self.env["uom.uom"].browse(uom_id).name,
                )
            )
        return super()._cart_add(product_id, quantity, uom_id=uom_id, **kwargs)
