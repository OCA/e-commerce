# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import models


class ProductProduct(models.Model):
    _inherit = "product.product"

    def _prepare_jsonld_vals(self, **kwargs):
        vals = super()._prepare_jsonld_vals(**kwargs)
        return self.product_tmpl_id._add_brand_jsonld_vals(vals)
