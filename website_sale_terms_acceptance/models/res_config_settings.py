# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    terms_update_date = fields.Datetime(related="company_id.terms_update_date")
    terms_acceptance_required = fields.Boolean(
        related="website_id.terms_acceptance_required", readonly=False
    )
