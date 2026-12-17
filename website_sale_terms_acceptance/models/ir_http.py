# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import _, models
from odoo.exceptions import UserError
from odoo.http import request


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    @classmethod
    def _dispatch(cls, endpoint):
        if cls._is_blocked_by_terms_acceptance(endpoint):
            if endpoint.routing["type"] == "json":
                raise UserError(
                    _("Accept the terms and conditions to continue shopping.")
                )
            return request.redirect("/shop")
        return super()._dispatch(endpoint)

    @classmethod
    def _is_blocked_by_terms_acceptance(cls, endpoint):
        """Tell whether the shop route of ``endpoint`` stays closed until the
        current user accepts the terms. Only the product listing, the endpoint
        that serves ``/shop``, remains open so the terms can be shown there."""
        routes = endpoint.routing.get("routes") or []
        if "/shop" in routes or not any(route.startswith("/shop/") for route in routes):
            return False
        website = getattr(request, "website", None)
        return bool(website) and website._is_terms_acceptance_pending()
