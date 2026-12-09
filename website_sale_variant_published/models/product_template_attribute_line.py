# Copyright 2026 Heliconia Solutions Pvt. Ltd. (https://www.heliconia.io)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from collections import OrderedDict

from odoo import models


class ProductTemplateAttributeLine(models.Model):
    _inherit = "product.template.attribute.line"

    def _prepare_single_value_for_display(self):
        if not self.env.context.get("website_id"):
            return super()._prepare_single_value_for_display()
        single_value_lines = self.filtered(
            lambda ptal: (
                len(ptal.product_template_value_ids._only_active()) == 1
                and not ptal.product_template_value_ids._only_active().is_custom
            )
        )
        single_value_attributes = OrderedDict(
            [
                (pa, self.env["product.template.attribute.line"])
                for pa in single_value_lines.attribute_id
            ]
        )
        for ptal in single_value_lines:
            single_value_attributes[ptal.attribute_id] |= ptal
        return single_value_attributes
