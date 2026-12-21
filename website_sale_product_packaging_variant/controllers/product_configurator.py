# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.addons.website_sale.controllers.product_configurator import (
    WebsiteSaleProductConfiguratorController,
)


class WebsiteSaleProductPackagingVariantController(
    WebsiteSaleProductConfiguratorController
):
    def _get_basic_product_information(
        self, product_or_template, pricelist, combination, **kwargs
    ):
        # OVERRIDE: use the base unit of a variant that does not have the
        # requested packaging, as the configurator does. Without it, what is
        # computed from the unit besides the price (e.g. the strikethrough
        # price, or the quantity in stock of website_sale_stock) would still
        # be in the packaging.
        uom = kwargs.get("uom")
        if (
            product_or_template.is_product_variant
            and uom
            and uom not in product_or_template._get_available_uoms()
        ):
            kwargs["uom"] = product_or_template.uom_id
        return super()._get_basic_product_information(
            product_or_template, pricelist, combination, **kwargs
        )
