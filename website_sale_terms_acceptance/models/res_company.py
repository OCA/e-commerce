# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    terms_update_date = fields.Datetime(
        string="Terms Updated On",
        copy=False,
        help="Last time the terms and conditions web page was saved. Customers "
        "who accepted the terms before this date are asked to accept them again "
        "in the shop.",
    )

    def write(self, vals):
        if "invoice_terms_html" in vals:
            vals = dict(vals, terms_update_date=fields.Datetime.now())
        return super().write(vals)

    def _update_field_translations(self, fname, translations, digest=None):
        res = super()._update_field_translations(fname, translations, digest)
        if fname == "invoice_terms_html":
            self.terms_update_date = fields.Datetime.now()
        return res
