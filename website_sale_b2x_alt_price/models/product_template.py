# Copyright 2020 Jairo Llopis - Tecnativa
# Copyright 2024 Carlos Lopez - Tecnativa
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    def _get_combination_info(
        self,
        combination=False,
        product_id=False,
        add_qty=1,
        uom_id=False,
        only_template=False,
        pricelist=None,
        fiscal_position=None,
    ):
        """Include alternative (un)taxed amount."""
        combination_info = super()._get_combination_info(
            combination=combination,
            product_id=product_id,
            add_qty=add_qty,
            uom_id=uom_id,
            only_template=only_template,
            pricelist=pricelist,
            fiscal_position=fiscal_position,
        )
        website = self.env.website
        if not website:
            return combination_info
        product = (
            self.env["product.product"].browse(combination_info["product_id"]) or self
        )
        combination_info.update(
            self._get_alt_prices(
                product,
                combination_info["list_price"],
                combination_info["price"],
                combination_info["has_discounted_price"],
                combination_info["currency"],
                combination_info["taxes"],
                website,
            )
        )
        return combination_info

    def _get_sales_prices(self, pricelist_sudo, fiscal_position_sudo, website):
        res = super()._get_sales_prices(pricelist_sudo, fiscal_position_sudo, website)
        currency = website.currency_id
        for template in self:
            price_info = res[template.id]
            list_price = price_info.get("base_price") or price_info["price_reduce"]
            price = price_info["price_reduce"]
            has_discounted_price = currency.compare_amounts(list_price, price) == 1
            product_taxes = template.sudo().taxes_id._filter_taxes_by_company()
            taxes = fiscal_position_sudo.map_tax(product_taxes)
            alt_price_info = self._get_alt_prices(
                template,
                list_price,
                price,
                has_discounted_price,
                currency,
                taxes,
                website,
            )
            price_info.update(alt_price_info, has_discounted_price=has_discounted_price)
        return res

    def _get_alt_prices(
        self, product, list_price, price, has_discounted_price, currency, taxes, website
    ):
        if not website:
            return {}
        partner = self.env.user.partner_id
        # The list_price is always the price of one.
        quantity_1 = 1
        # Obtain the inverse field of the normal b2b/b2c behavior
        alt_field = (
            "total_included"
            if website.tax_display == "tax_excluded"
            else "total_excluded"
        )
        # Obtain alt prices
        # TODO Cache upstream calls to compute_all() and get results from there
        taxes = taxes.with_context(force_price_include=alt_field == "total_excluded")
        alt_list_price = alt_price = taxes.compute_all(
            price,
            currency,
            quantity_1,
            product,
            partner,
        )[alt_field]
        if has_discounted_price:
            alt_list_price = taxes.compute_all(
                list_price,
                currency,
                quantity_1,
                product,
                partner,
            )[alt_field]
        return {
            "alt_price": alt_price,
            "alt_list_price": alt_list_price,
            "alt_field": alt_field,
        }
