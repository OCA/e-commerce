# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    terms_accepted_date = fields.Datetime(
        string="Terms Accepted On",
        copy=False,
        help="When this contact accepted the terms and conditions in the shop.",
    )
    terms_accepted = fields.Boolean(
        compute="_compute_terms_accepted",
        help="The contact accepted the current terms and conditions of the "
        "website's company. Saving new terms asks every contact to accept "
        "them again.",
    )

    @api.depends("terms_accepted_date")
    @api.depends_context("website_id")
    def _compute_terms_accepted(self):
        company = self.env["website"].get_current_website().company_id
        for partner in self:
            partner.terms_accepted = partner._is_terms_accepted(company)

    def _is_terms_accepted(self, company):
        """Tell whether the contact accepted the terms currently published by
        ``company``, that is, on or after their last update."""
        self.ensure_one()
        if not self.terms_accepted_date:
            return False
        update_date = company.terms_update_date
        return not update_date or self.terms_accepted_date >= update_date
