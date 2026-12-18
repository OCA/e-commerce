# Copyright 2020 Tecnativa - Carlos Roca
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import http


class WebsiteSaleVariantController(http.Controller):
    @http.route(
        ["/sale/get_info_assortment_preview"],
        type="jsonrpc",
        auth="public",
        methods=["POST"],
        website=True,
    )
    def get_info_assortment_preview(self, product_template_ids, **kw):
        """Return the product templates of the shop page that can not be purchased
        because of an assortment, with the message to display.
        """
        res = []
        templates = self.env["product.template"].sudo().browse(product_template_ids)
        not_allowed_product_dict = templates.get_product_assortment_restriction_info(
            templates.mapped("product_variant_ids.id")
        )
        for template in templates:
            variant_ids = set(template.product_variant_ids.ids)
            if (
                variant_ids
                and variant_ids & set(not_allowed_product_dict.keys()) == variant_ids
            ):
                res.append(
                    {
                        "id": template.id,
                        "message_unavailable": not_allowed_product_dict[
                            variant_ids.pop()
                        ][0].message_unavailable
                        or self.env._("Not available"),
                    }
                )
        return res
