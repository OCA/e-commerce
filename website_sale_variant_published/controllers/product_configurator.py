# Copyright 2026 Heliconia Solutions Pvt. Ltd. (https://www.heliconia.io)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo.http import request

from odoo.addons.website_sale.controllers.product_configurator import (
    WebsiteSaleProductConfiguratorController,
)


class WebsiteSaleVariantPublishedConfiguratorController(
    WebsiteSaleProductConfiguratorController
):
    def _get_product_information(
        self,
        product_template,
        combination,
        currency,
        pricelist,
        so_date,
        quantity=1,
        product_uom_id=None,
        **kwargs,
    ):
        """Filter configurator attribute values to published variants on website."""
        values = super()._get_product_information(
            product_template,
            combination,
            currency,
            pricelist,
            so_date,
            quantity=quantity,
            product_uom_id=product_uom_id,
            **kwargs,
        )
        if not (request and getattr(request, "is_frontend", False)):
            return values
        website = getattr(request, "website", None)
        if website and not product_template.env.context.get("website_id"):
            product_template = product_template.with_context(website_id=website.id)
        active_ptav_ids = set(
            product_template.attribute_line_ids.product_template_value_ids._only_active().ids
        )
        allowed_ptav_ids = active_ptav_ids | set(combination.ids)
        filtered_lines = []
        for line_vals in values.get("attribute_lines", []):
            filtered_vals = [
                val
                for val in line_vals.get("attribute_values", [])
                if val["id"] in allowed_ptav_ids
            ]
            if filtered_vals:
                filtered_lines.append(
                    {
                        **line_vals,
                        "attribute_values": filtered_vals,
                    }
                )
        values["attribute_lines"] = filtered_lines
        return values
