# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, http
from odoo.http import request


class TermsAcceptanceController(http.Controller):
    @http.route(
        "/terms/accept",
        type="http",
        auth="user",
        methods=["POST"],
        website=True,
        sitemap=False,
    )
    def terms_accept(self, redirect="/shop", **kwargs):
        # Portal users cannot write on their own partner, and only the
        # acceptance date of the session user is written here.
        request.env.user.partner_id.sudo().write(
            {"terms_accepted_date": fields.Datetime.now()}
        )
        return request.redirect(redirect or "/shop", local=True)
