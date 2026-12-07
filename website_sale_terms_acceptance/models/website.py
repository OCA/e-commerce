# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models
from odoo.tools import is_html_empty


class Website(models.Model):
    _inherit = "website"

    terms_acceptance_required = fields.Boolean(
        string="Require Terms Acceptance",
        help="Portal users have to accept the terms and conditions published "
        "in /terms before they can shop.",
    )

    def _get_terms_acceptance_html(self):
        """Return the terms the current user must accept before shopping on
        this website, or False when there is nothing to accept."""
        self.ensure_one()
        if not self._is_terms_acceptance_pending():
            return False
        return self.company_id.sudo().invoice_terms_html

    def _get_terms_acceptance_version(self):
        """Return the version of the terms shown on this website, as the text
        posted by the acceptance form, so an acceptance can be matched with
        the terms the user read."""
        self.ensure_one()
        update_date = self.company_id.sudo().terms_update_date
        return fields.Datetime.to_string(update_date) or ""

    def _is_terms_acceptance_pending(self):
        """Tell whether the current portal user still has to accept the terms
        published in /terms by the company of this website."""
        self.ensure_one()
        user = self.env.user
        if not self.terms_acceptance_required:
            return False
        if not user.share or user._is_public():
            return False
        use_invoice_terms = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("account.use_invoice_terms")
        )
        company = self.company_id.sudo()
        if (
            not use_invoice_terms
            or company.terms_type != "html"
            or is_html_empty(company.invoice_terms_html)
        ):
            return False
        return not user.partner_id._is_terms_accepted(company)
