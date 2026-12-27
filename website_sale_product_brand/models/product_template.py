# Copyright 2022 Tecnativa - Carlos Roca
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import api, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    @api.model
    def _search_get_detail(self, website, order, options):
        res = super()._search_get_detail(website, order, options)
        domain = res["base_domain"]
        brand_ids = options.get("brand_ids")
        if brand_ids:
            domain.append([("product_brand_id", "in", brand_ids)])
        res["base_domain"] = domain
        return res

    def _prepare_jsonld_vals(self):
        vals = super()._prepare_jsonld_vals()
        # The vals of a product with one variant come from the variant
        if vals.get("@type") == "ProductGroup":
            vals = self._add_brand_jsonld_vals(vals)
        return vals

    def _add_brand_jsonld_vals(self, vals):
        """Add the brand to the structured data (JSON-LD) of a product page.

        An attribute mapped to the brand, which the variant data already
        holds, has priority.
        """
        self.ensure_one()
        if self.product_brand_id and "brand" not in vals:
            vals["brand"] = {"@type": "Brand", "name": self.product_brand_id.name}
        return vals
