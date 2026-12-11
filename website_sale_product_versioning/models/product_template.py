# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class ProductTemplate(models.Model):
    """Product web versioning and its custom design overlay."""

    _inherit = "product.template"

    pdp_body = fields.Html(
        string="Product page content",
        translate=True,
        help="Optional per-product HTML body rendered below the buy area.",
    )
    web_version_ids = fields.One2many(
        comodel_name="website.page.version",
        inverse_name="product_id",
        string="Web Versions",
    )
    web_version_count = fields.Integer(
        compute="_compute_web_version_count",
        compute_sudo=True,
    )

    @api.depends("web_version_ids")
    def _compute_web_version_count(self):
        for product in self:
            product.web_version_count = len(product.web_version_ids)

    def _get_active_design(self):
        """Return the active design of this product, if any.

        Uses sudo: public visitors have no ACL on ``product.design`` but the
        render path must decide whether to overlay the design for everyone.
        """
        self.ensure_one()
        return (
            self.env["product.design"]
            .sudo()
            .search(
                [("product_tmpl_id", "=", self.id), ("state", "=", "active")],
                limit=1,
            )
        )

    def action_view_web_versions(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id(
            "website_page_versioning.action_website_page_version"
        )
        action["domain"] = [("product_id", "=", self.id)]
        action["context"] = {
            "default_product_id": self.id,
            "default_target_type": "product",
        }
        return action

    def action_create_web_version(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "website.page.version.create.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_target_type": "product",
                "default_product_id": self.id,
                "default_page_id": False,
                "default_product_url": self._get_product_url(),
                "default_original_short": self.description_ecommerce or "",
                "default_original_long": self.website_description or "",
            },
        }
