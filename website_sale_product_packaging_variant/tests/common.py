# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.addons.sale_product_packaging_variant.tests.common import (
    SofaPackagingCommon,
)
from odoo.addons.website_sale.tests.common import WebsiteSaleCommon


class PackagingVariantCommon(WebsiteSaleCommon, SofaPackagingCommon):
    """The sofa of ``SofaPackagingCommon``, published."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.template.is_published = True
