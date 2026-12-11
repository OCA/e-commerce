# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class ProductProduct(models.Model):
    _inherit = "product.product"

    def action_view_web_versions(self):
        self.ensure_one()
        return self.product_tmpl_id.action_view_web_versions()

    def action_create_web_version(self):
        self.ensure_one()
        return self.product_tmpl_id.action_create_web_version()
