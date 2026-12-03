# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import http
from odoo.exceptions import ValidationError
from odoo.http import request

from odoo.addons.website_sale.controllers.main import (
    SHOP_PATH,
    WebsiteSale,
    handle_product_params_error,
)


class WebsiteSaleDesign(WebsiteSale):
    """Serve the custom product design on the /shop URL when active."""

    def _render_design(self, product, category=None, pricelist=None, **kwargs):
        product = product.with_context(**request.env.context)
        design = product._get_active_design()
        if design:
            values = self._prepare_product_values(product, category, **kwargs)
            values["is_add_to_cart_possible"] = product._is_add_to_cart_possible()
            values["main_object"] = product
            values["draft_content"] = {}
            return request.render(
                "website_sale_product_versioning.product_design", values
            )
        return super().product(
            product, category=category, pricelist=pricelist, **kwargs
        )


class WebsiteSaleDesignProductVersioning(WebsiteSaleDesign):
    """Preview a product draft version on the /shop URL (designers only)."""

    @http.route(
        [
            f'{SHOP_PATH}/<model("product.template"):product>',
            f'{SHOP_PATH}/<model("product.public.category"):category>/<model("product.template"):product>',
        ],
        type="http",
        auth="public",
        website=True,
        sitemap=WebsiteSale.sitemap_products,
        handle_params_access_error=handle_product_params_error,
    )
    def product(self, product, category=None, pricelist=None, **kwargs):
        if not request.website.has_ecommerce_access():
            return request.redirect(f"/web/login?redirect={request.httprequest.path}")

        if pricelist is not None:
            try:
                pricelist_id = int(pricelist)
            except ValueError:
                raise ValidationError(
                    request.env._(
                        "Wrong format: got `pricelist=%s`, expected an integer",
                        pricelist,
                    )
                ) from None
            if not self._apply_selectable_pricelist(pricelist_id):
                return request.redirect(self._get_shop_path(category))

        is_category_in_query = category and isinstance(category, str)
        category = self._validate_and_get_category(category)
        query = self._get_filtered_query_string(
            request.httprequest.query_string.decode(), keys_to_remove=["category"]
        )
        if category and not product.filtered_domain(
            [("public_categ_ids", "child_of", category.id)]
        ):
            return request.redirect(f"{product._get_product_url()}?{query}", code=301)
        if is_category_in_query:
            return request.redirect(
                f"{product._get_product_url(category)}?{query}", code=301
            )

        version_id = request.httprequest.args.get("wpv_version_id", type=int)
        if version_id:
            version = request.env["website.page.version"].sudo().browse(version_id)
            if (
                version.exists()
                and version.target_type == "product"
                and version.product_id == product
                and (not product.website_id or product.website_id == request.website)
                and (
                    not product.company_id
                    or product.company_id in request.env.user.company_ids
                )
                and request.env.user.has_group("website.group_website_designer")
            ):
                product = product.with_context(**request.env.context)
                values = self._prepare_product_values(product, category, **kwargs)
                values["is_add_to_cart_possible"] = product._is_add_to_cart_possible()
                values["main_object"] = product
                version._prepare_product_content_view()
                draft = version._get_preview_content(request.lang.code)
                draft["is_draft_preview"] = True
                draft["content_view_key"] = version._product_content_view_key()
                values["draft_content"] = draft
                if draft.get("list_price") is not None and values.get(
                    "combination_info"
                ):
                    values["combination_info"]["price"] = draft["list_price"]
                return request.render(
                    "website_sale_product_versioning.product_design", values
                )
        return self._render_design(
            product, category=category, pricelist=pricelist, **kwargs
        )
