# Copyright 2026 Alberto Carollo
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import _, models
from odoo.exceptions import UserError


def _to_number(value, default):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return default


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _website_hide_price_increases_qty(
        self, product_id, line_id, add_qty, set_qty, **kwargs
    ):
        """Read add_qty / set_qty as website_sale does: set_qty wins and an
        add_qty that cannot be parsed counts as 1."""
        set_qty = _to_number(set_qty, 0.0)
        if set_qty > 0:
            current = 0.0
            if line_id is not False:
                line = self._cart_find_product_line(product_id, line_id, **kwargs)[:1]
                current = line.product_uom_qty
            return set_qty > current
        return _to_number(add_qty, 1.0) > 0

    def _cart_update(self, product_id, line_id=None, add_qty=0, set_qty=0, **kwargs):
        """Refuse any quantity increase of a product whose price is hidden.

        website_sale checks _is_add_to_cart_allowed only when add_qty is
        given: a request to /shop/cart/update_json with set_qty alone would
        still add the product. Lowering or removing quantities stays allowed.
        """
        self.ensure_one()
        try:
            product = self.env["product.product"].browse(int(product_id)).exists()
        except (TypeError, ValueError):
            product = self.env["product.product"]
        if (
            self.website_id
            and product
            and product.product_tmpl_id._website_hide_price_blocks_cart()
            and self._website_hide_price_increases_qty(
                product_id, line_id, add_qty, set_qty, **kwargs
            )
        ):
            raise UserError(_("This product cannot be added to the cart."))
        return super()._cart_update(
            product_id, line_id=line_id, add_qty=add_qty, set_qty=set_qty, **kwargs
        )
