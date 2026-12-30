# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import http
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
    def terms_accept(self, redirect="/shop", terms_version="", **kwargs):
        website = request.website
        # Terms saved after the modal was rendered are not the ones the user
        # read: nothing is recorded and the shop shows the new terms.
        if terms_version == website._get_terms_acceptance_version():
            # Portal users cannot write on their own partner, and only the
            # acceptance of the session user is written here.
            request.env.user.partner_id.sudo()._accept_terms(website.company_id.sudo())
        return request.redirect(redirect or "/shop", local=True)
