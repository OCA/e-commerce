# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.exceptions import UserError


class WebsitePageVersionCreateWizardProduct(models.TransientModel):
    """Create a version for a website page or a product."""

    _inherit = "website.page.version.create.wizard"

    target_type = fields.Selection(
        selection=[
            ("page", "Website page"),
            ("product", "Product"),
        ],
        string="Target",
        required=True,
        default="page",
    )
    page_id = fields.Many2one(
        comodel_name="website.page",
        required=False,
    )
    product_id = fields.Many2one(
        comodel_name="product.template",
        domain=[("is_published", "=", True)],
        help="Choose the product whose editable page content will be versioned.",
    )
    source_version_id = fields.Many2one(
        comodel_name="website.page.version",
        string="Copy from",
        domain="['|', '&', ('target_type', '=', 'page'), "
        "('page_id', '=', page_id), '&', ('target_type', '=', 'product'), "
        "('product_id', '=', product_id)]",
        help="Leave empty to capture the current content.",
    )
    product_url = fields.Char(
        string="Original URL",
        readonly=True,
        help="Public /shop URL of the product (never changes with versions).",
    )
    original_short = fields.Html(
        string="Original short description",
        readonly=True,
    )
    original_long = fields.Html(
        string="Original long description",
        readonly=True,
    )

    @api.onchange("target_type")
    def _onchange_target_type(self):
        self.page_id = False
        self.product_id = False
        self.source_version_id = False
        self.product_url = False
        self.original_short = False
        self.original_long = False

    @api.onchange("product_id")
    def _onchange_product_id(self):
        if not self.product_id:
            self.product_url = False
            self.original_short = False
            self.original_long = False
            return
        self.product_url = self.product_id._get_product_url()
        lang = self.env.context.get("lang") or self.env.lang
        self.original_short = (
            self.product_id.with_context(lang=lang).description_ecommerce or ""
        )
        self.original_long = (
            self.product_id.with_context(lang=lang).website_description or ""
        )

    def action_create(self):
        self.ensure_one()
        if self.target_type == "page":
            if not self.page_id:
                raise UserError(self.env._("Choose a website page first."))
            return super().action_create()
        version_model = self.env["website.page.version"]
        if not self.product_id:
            raise UserError(self.env._("Choose a product first."))
        if self.source_version_id:
            new_version = self.source_version_id.copy()
            new_version.write(
                {
                    "name": self.name,
                    "target_type": "product",
                    "product_id": self.product_id.id,
                    "page_id": False,
                    "arch_db_snapshot": False,
                    "structure_snapshot_ids": [],
                    "view_id": False,
                }
            )
            new_version._load_product_lines_from_snapshot()
        else:
            new_version = version_model.capture_product_snapshot(
                self.product_id, name=self.name
            )
        return {
            "type": "ir.actions.act_window",
            "res_model": "website.page.version",
            "res_id": new_version.id,
            "view_mode": "form",
            "target": "current",
            "views": [(False, "form")],
        }
