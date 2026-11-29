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
    terms_accepted_company_id = fields.Many2one(
        "res.company",
        copy=False,
        help="Company whose terms and conditions the contact accepted.",
    )
    terms_accepted_update_date = fields.Datetime(
        string="Accepted Terms Updated On",
        copy=False,
        help="When the company last saved the terms the contact accepted. It "
        "tells which version of the terms was accepted.",
    )
    terms_accepted = fields.Boolean(
        compute="_compute_terms_accepted",
        help="The contact accepted the current terms and conditions of the "
        "company they accepted them from. Saving new terms asks every contact "
        "to accept them again.",
    )

    @api.depends(
        "terms_accepted_date",
        "terms_accepted_company_id.terms_update_date",
        "terms_accepted_update_date",
    )
    def _compute_terms_accepted(self):
        for partner in self:
            # Backend users may not have access to the company of the terms.
            company = partner.terms_accepted_company_id.sudo()
            partner.terms_accepted = bool(company) and partner._is_terms_accepted(
                company
            )

    def _is_terms_accepted(self, company):
        """Tell whether the contact accepted the version of the terms that
        ``company`` publishes now."""
        self.ensure_one()
        return bool(
            self.terms_accepted_date
            and self.terms_accepted_company_id == company
            and self.terms_accepted_update_date == company.terms_update_date
        )

    def _accept_terms(self, company):
        """Record that the contact accepts the terms ``company`` publishes now."""
        self.write(
            {
                "terms_accepted_date": fields.Datetime.now(),
                "terms_accepted_company_id": company.id,
                "terms_accepted_update_date": company.terms_update_date,
            }
        )
