# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class ProductDesign(models.Model):
    """Custom design overlay rendered for a product on its /shop page."""

    _name = "product.design"
    _description = "Product Design"
    _order = "id desc"

    product_tmpl_id = fields.Many2one(
        comodel_name="product.template",
        string="Product",
        required=True,
        ondelete="cascade",
        index=True,
        check_company=True,
    )
    company_id = fields.Many2one(
        related="product_tmpl_id.company_id",
        store=True,
        index=True,
    )
    name = fields.Char(
        compute="_compute_name",
        store=True,
    )
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("active", "Active"),
            ("archived", "Archived"),
        ],
        default="draft",
        required=True,
        index=True,
    )
    version_id = fields.Many2one(
        comodel_name="website.page.version",
        string="Design version",
        ondelete="set null",
        help="Optional reference to the frozen design version used for "
        "comparison. The live substitution renders the shared dynamic "
        "template.",
    )
    is_design_active = fields.Boolean(
        string="Design active",
        compute="_compute_is_active",
        store=True,
        help="True while this record is active (drives the rendering overlay).",
    )
    backup_arch = fields.Text(
        string="Original content snapshot",
        readonly=True,
        help="Snapshot of the original website content taken before activation.",
    )
    backup_url = fields.Char(
        string="Original public URL",
        help="The /shop URL of the product before the design was activated.",
    )
    activated_by = fields.Many2one("res.users", string="Activated by", readonly=True)
    activated_at = fields.Datetime(string="Activated at", readonly=True)
    deactivated_at = fields.Datetime(string="Deactivated at", readonly=True)
    note = fields.Text()
    backup_lang = fields.Char(
        string="Backup language",
        readonly=True,
        help="Language in which backup_arch was captured; used to restore "
        "the original content into the correct translation.",
    )
    backup_product_snapshot = fields.Text(
        string="Original product snapshot",
        readonly=True,
        help="Complete product content snapshot taken before activation.",
    )

    # Odoo 19 ignores _sql_constraints; a partial unique index enforces it.
    _product_unique_active = models.UniqueIndex(
        "(product_tmpl_id) WHERE is_design_active",
        "A product can only have one active design.",
    )

    @api.depends("product_tmpl_id", "product_tmpl_id.name", "state")
    def _compute_name(self):
        for red in self:
            product_name = (
                red.product_tmpl_id.name
                if red.product_tmpl_id
                else self.env._("Product")
            )
            red.name = self.env._("%s — custom design", product_name)

    @api.depends("state")
    def _compute_is_active(self):
        for red in self:
            red.is_design_active = red.state == "active"

    @api.constrains("backup_product_snapshot")
    def _check_backup_product_snapshot(self):
        """Validate the backup snapshot before it can be restored."""
        for design in self.filtered("backup_product_snapshot"):
            try:
                data = json.loads(design.backup_product_snapshot)
            except (TypeError, ValueError) as exc:
                raise ValidationError(
                    self.env._(
                        "The product backup snapshot must be valid JSON: %s", exc
                    )
                ) from exc
            if not isinstance(data, dict) or not {"html", "scalar"}.issubset(data):
                raise ValidationError(
                    self.env._("The product backup snapshot is incomplete.")
                )

    def _backup_lang(self):
        """Language used to snapshot and restore the original description."""
        product = self.product_tmpl_id.sudo()
        if product.website_id and product.website_id.default_lang_id:
            return product.website_id.default_lang_id.code
        return self.env.lang or "en_US"

    def _get_original_description(self):
        """Return the product's current website_description (original)."""
        return (
            self.product_tmpl_id.sudo()
            .with_context(lang=self._backup_lang())
            .website_description
            or ""
        )

    def action_activate(self):
        """Substitute the product with the custom design.

        Stores a visible backup of the original public content, then marks the
        record active so the rendering overlay kicks in on the /shop URL.
        """
        self.ensure_one()
        if self.state == "active":
            return True
        if not self.product_tmpl_id:
            raise UserError(self.env._("A design must be linked to a product."))
        self.env.cr.execute(
            "SELECT id FROM product_template WHERE id = %s FOR UPDATE",
            (self.product_tmpl_id.id,),
        )
        product = self.product_tmpl_id.sudo()
        self.write(
            {
                "backup_arch": self._get_original_description(),
                "backup_lang": self._backup_lang(),
                "backup_url": product._get_product_url(),
                "backup_product_snapshot": json.dumps(
                    self.env["website.page.version"]._product_snapshot_data(product)
                ),
            }
        )
        # Only one active design per product.
        others = self.search(
            [
                ("product_tmpl_id", "=", self.product_tmpl_id.id),
                ("state", "=", "active"),
                ("id", "!=", self.id),
            ]
        )
        if others:
            others.write({"state": "archived", "deactivated_at": fields.Datetime.now()})
        self.write(
            {
                "state": "active",
                "activated_by": self.env.user.id,
                "activated_at": fields.Datetime.now(),
                "deactivated_at": False,
            }
        )
        product.invalidate_recordset(
            ["name", "website_description", "description_ecommerce", "list_price"]
        )
        return True

    def action_deactivate(self):
        """Restore the pre-activation product content and archive the design."""
        self.ensure_one()
        if self.state != "active":
            raise UserError(self.env._("Only the active design can be deactivated."))
        self._restore_product_snapshot()
        self.write(
            {
                "state": "archived",
                "deactivated_at": fields.Datetime.now(),
            }
        )
        return True

    def action_restore_backup(self):
        """Restore the original website content from the backup snapshot."""
        self.ensure_one()
        if self.state != "active":
            raise UserError(
                self.env._("Only the active design can restore its backup.")
            )
        if not self.backup_product_snapshot and not self.backup_arch:
            raise UserError(self.env._("No backup snapshot was recorded."))
        if self._restore_product_snapshot():
            return True
        lang = self.backup_lang or self._backup_lang()
        self.env["website.page.version"]._write_product_translations(
            self.product_tmpl_id.sudo(),
            "website_description",
            {lang: self.backup_arch or ""},
        )
        return True

    def _restore_product_snapshot(self):
        self.ensure_one()
        if not self.backup_product_snapshot:
            return False
        snapshot = self.env["website.page.version"].new(
            {
                "target_type": "product",
                "product_id": self.product_tmpl_id.id,
                "product_snapshot": self.backup_product_snapshot,
            }
        )
        snapshot._restore_snapshot_into_product(self.product_tmpl_id.sudo())
        return True
