# Copyright 2026 Heliconia Solutions Pvt. Ltd. (https://www.heliconia.io)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import models


class ProductTemplateAttributeValue(models.Model):
    _inherit = "product.template.attribute.value"

    def _only_active(self):
        res = super()._only_active()
        if not self.env.context.get("website_id"):
            return res
        return res.filtered(
            lambda ptav: (
                ptav.attribute_id.create_variant == "no_variant"
                or not ptav.ptav_product_variant_ids
                or any(
                    v.website_published_variant for v in ptav.ptav_product_variant_ids
                )
            )
        )
