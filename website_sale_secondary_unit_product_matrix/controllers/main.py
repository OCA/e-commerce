# Copyright 2026 Tecnativa - Carlos Lopez
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo.http import request, route
from odoo.tools import float_compare

from odoo.addons.website_sale_product_matrix.controllers.main import (
    WebsiteSaleProductMatrixCart,
    WebsiteSaleProductMatrixConfigurator,
)
from odoo.addons.website_sale_secondary_unit.controllers.main import (
    ProductConfiguratorSecondaryUnit,
)


class WebsiteSaleSecondaryUnitProductMatrixConfigurator(
    ProductConfiguratorSecondaryUnit, WebsiteSaleProductMatrixConfigurator
):
    def _get_product_information(self, product_template, *args, **kwargs):
        # Preselect the unit the variants of the matrix are in the cart. The
        # quantities of the matrix are given in the secondary unit of the lines
        # of the cart, so it must be the one selected in the configurator,
        # instead of the default one of the product.
        values = super()._get_product_information(product_template, *args, **kwargs)
        if not values.get("is_matrix") or not values.get("secondary_uoms"):
            return values
        lines = self._get_matrix_cart_lines(product_template)
        if lines and len(lines.secondary_uom_id) <= 1:
            values["default_secondary_uom_id"] = lines.secondary_uom_id.id or 0
        return values

    def _get_matrix_cart_lines(self, product_template):
        """Return the lines of the cart that belong to the matrix of a product."""
        if not request.cart:
            return request.env["sale.order.line"]
        return request.cart.order_line.filtered(
            lambda line: line.product_id
            and line.product_template_id == product_template
            and not line.combo_item_id
        )


class WebsiteSaleSecondaryUnitProductMatrixCart(WebsiteSaleProductMatrixCart):
    @route()
    def add_to_cart(
        self,
        product_template_id,
        product_id,
        quantity=1.0,
        linked_products=None,
        matrix_changes=None,
        **kwargs,
    ):
        # Set the variants of the matrix in the unit chosen in it.
        # The quantities of the matrix are typed in the chosen unit,
        # whereas the ones of the cart lines it compares them
        # with are in the product UoM.
        # So, as in the product page, the chosen unit is applied to every
        # line of the matrix and its quantities are converted
        # to the product UoM before setting them.
        # The exact quantities in the secondary unit are set at the end
        # as the cart only handles integer quantities.
        if not matrix_changes or "secondary_uom_id" not in kwargs:
            return super().add_to_cart(
                product_template_id,
                product_id,
                quantity=quantity,
                linked_products=linked_products,
                matrix_changes=matrix_changes,
                **kwargs,
            )
        order_sudo = request.cart or request.website._create_cart()
        product_template = request.env["product.template"].browse(
            int(product_template_id)
        )
        secondary_uom = request.env["product.secondary.unit"].browse(
            int(kwargs["secondary_uom_id"] or 0) or []
        )
        matrix_lines = order_sudo.order_line.filtered(
            lambda line: line.product_template_id == product_template
            and not line.combo_item_id
        )
        # Keeping the quantities in the secondary unit,
        # as when the unit is changed in the product page.
        matrix_lines.filtered(
            lambda line: line.secondary_uom_id != secondary_uom
        ).secondary_uom_id = secondary_uom
        factor = secondary_uom.factor or 1.0
        base_matrix_changes = [
            dict(
                change,
                # A quantity is kept, even if it's lower than one product unit
                qty=max(int(float(change["qty"]) * factor), 1)
                if float(change["qty"]) > 0
                else 0,
            )
            for change in matrix_changes
        ]
        request.cart = order_sudo.with_context(
            website_sale_secondary_unit_product_matrix_qty_in_uom=True
        )
        try:
            result = super().add_to_cart(
                product_template_id,
                product_id,
                quantity=quantity,
                linked_products=linked_products,
                matrix_changes=base_matrix_changes,
                **kwargs,
            )
        finally:
            request.cart = order_sudo
        if secondary_uom:
            self._set_matrix_secondary_uom_qty(
                order_sudo, product_template, matrix_changes, base_matrix_changes
            )
            result["cart_quantity"] = order_sudo.cart_quantity
        return result

    def _set_matrix_secondary_uom_qty(
        self, order, product_template, matrix_changes, base_matrix_changes
    ):
        """Set the quantities of the matrix in the secondary unit of the lines.
        Only the lines that got the truncated quantity sent to the cart are
        fixed: a different one means that the cart limited it (e.g. to the
        available stock), so it must be kept.
        """
        Ptav = request.env["product.template.attribute.value"]
        matrix_lines = order.order_line.filtered(
            lambda line: line.product_template_id == product_template
            and not line.combo_item_id
        )
        for change, base_change in zip(
            matrix_changes, base_matrix_changes, strict=True
        ):
            qty = float(change["qty"])
            if qty <= 0:
                continue
            combination = Ptav.browse(change["ptav_ids"])
            line = matrix_lines.filtered(
                lambda line, combination=combination: (
                    line.product_id.product_template_attribute_value_ids
                    | line.product_no_variant_attribute_value_ids
                )
                == combination
            )
            if (
                len(line) != 1
                or line.secondary_uom_qty == qty
                or float_compare(
                    line.product_uom_qty,
                    base_change["qty"],
                    precision_rounding=line.product_uom_id.rounding,
                )
            ):
                continue
            line.secondary_uom_qty = qty
            line._compute_helper_target_field_qty()
