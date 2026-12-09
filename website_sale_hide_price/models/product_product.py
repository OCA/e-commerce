# Copyright 2026 Alberto Carollo
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import models


class ProductProduct(models.Model):
    _inherit = "product.product"

    def _is_add_to_cart_allowed(self):
        return (
            super()._is_add_to_cart_allowed()
            and not self.product_tmpl_id._website_hide_price_blocks_cart()
        )
