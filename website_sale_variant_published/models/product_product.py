# Copyright 2026 Heliconia Solutions Pvt. Ltd. (https://www.heliconia.io)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import fields, models


class ProductProduct(models.Model):
    _inherit = "product.product"

    website_published_variant = fields.Boolean(
        string="Published on Website",
        default=True,
        copy=True,
        help="If unchecked, this variant cannot be selected or purchased on the "
        "website while remaining active and sellable in the backend.",
    )

    def _is_published(self) -> bool:
        return super()._is_published() and self.website_published_variant
