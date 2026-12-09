# Copyright 2026 Heliconia Solutions Pvt. Ltd. (https://www.heliconia.io)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    def _is_combination_possible(self, combination, ignore_no_variant=False):
        res = super()._is_combination_possible(
            combination, ignore_no_variant=ignore_no_variant
        )
        if not res or not self.env.context.get("website_id"):
            return res
        variant = self._get_variant_for_combination(combination)
        return not (variant and not variant.website_visible)

    def _get_previewed_attribute_values(self, product_query_params=None):
        res = super()._get_previewed_attribute_values(
            product_query_params=product_query_params
        )
        if not self.env.context.get("website_id"):
            return res
        website_model = self.env["website"]
        for template_id in list(res):
            data = res[template_id]
            filtered_ptavs_data = []
            for item in data["ptavs_data"]:
                ptav = item["ptav"]
                published_variants = ptav.ptav_product_variant_ids.filtered(
                    "website_visible"
                )
                if not published_variants:
                    continue
                matching_variant = min(published_variants, key=lambda p: p.id)
                filtered_ptavs_data.append(
                    {
                        **item,
                        "variant_image_url": website_model.image_url(
                            matching_variant, "image_512"
                        ),
                    }
                )
            if len(filtered_ptavs_data) <= 1:
                del res[template_id]
            else:
                removed = len(data["ptavs_data"]) - len(filtered_ptavs_data)
                data["ptavs_data"] = filtered_ptavs_data
                data["hidden_ptavs_count"] = max(
                    0, data["hidden_ptavs_count"] - removed
                )
        return res

    def _get_mapped_attribute_names(self):
        if not self.env.context.get("website_id"):
            return super()._get_mapped_attribute_names()
        self.ensure_one()
        ptal_ids = self.valid_product_template_attribute_line_ids
        ptavs = ptal_ids.product_template_value_ids._only_active()
        return {ptav.id: ptav.display_name for ptav in ptavs}

    def _get_attribute_exclusions(self, combination_ids=None):
        res = super()._get_attribute_exclusions(combination_ids=combination_ids)
        if not self.env.context.get("website_id"):
            return res
        active_ptav_ids = set(
            self.valid_product_template_attribute_line_ids.product_template_value_ids._only_active().ids
        )
        allowed_ptav_ids = active_ptav_ids | set(combination_ids or ())
        res["exclusions"] = {
            ptav_id: [
                excl_id for excl_id in excluded_ids if excl_id in allowed_ptav_ids
            ]
            for ptav_id, excluded_ids in res.get("exclusions", {}).items()
            if ptav_id in allowed_ptav_ids
        }
        unpublished_variants = self.product_variant_ids.filtered(
            lambda v: not v.website_visible
        )
        extra_combinations = {
            tuple(variant.product_template_attribute_value_ids.ids)
            for variant in unpublished_variants
            if variant.product_template_attribute_value_ids
            and all(
                ptav.id in allowed_ptav_ids
                for ptav in variant.product_template_attribute_value_ids
            )
        }
        existing = {
            tuple(comb)
            for comb in res.get("archived_combinations", [])
            if all(ptav_id in allowed_ptav_ids for ptav_id in comb)
        }
        res["archived_combinations"] = list(existing | extra_combinations)
        return res

    def _prepare_jsonld_vals(self):
        vals = super()._prepare_jsonld_vals()
        if self.env.context.get("website_id") and "hasVariant" in vals:
            unpublished_suffixes = tuple(
                f"/#product-{v.id}"
                for v in self.product_variant_ids.filtered(
                    lambda v: not v.website_visible
                )
            )
            if unpublished_suffixes:
                vals["hasVariant"] = [
                    item
                    for item in vals["hasVariant"]
                    if not item.get("@id", "").endswith(unpublished_suffixes)
                ]
        return vals
