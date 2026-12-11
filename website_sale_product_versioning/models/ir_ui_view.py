# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models

PRODUCT_CONTENT_PREFIX = "website_sale_product_versioning.product_content_"
LEGACY_PRODUCT_CONTENT_PREFIX = "website_page_versioning.product_content_"
PRODUCT_CONTENT_PREFIXES = (
    PRODUCT_CONTENT_PREFIX,
    LEGACY_PRODUCT_CONTENT_PREFIX,
)


class IrUiView(models.Model):
    """Keep product version content views in sync with builder saves."""

    _inherit = "ir.ui.view"

    def _wpv_product_content_version(self):
        """Return the product version owning this content view, if any."""
        self.ensure_one()
        key = self.key or ""
        for prefix in PRODUCT_CONTENT_PREFIXES:
            if not key.startswith(prefix):
                continue
            token = key[len(prefix) :].split("_", 1)[0]
            if not token.isdigit():
                return self.env["website.page.version"]
            return self.env["website.page.version"].sudo().browse(int(token)).exists()
        return self.env["website.page.version"]

    def _wpv_is_ephemeral_view(self):
        return super()._wpv_is_ephemeral_view() or bool(
            self._wpv_product_content_version()
        )

    def _wpv_is_brandable_element(self, element, view):
        return super()._wpv_is_brandable_element(element, view) or bool(
            view._wpv_product_content_version()
        )

    def save(self, value, xpath=None):
        """Recapture a product content view saved by the website builder."""
        product_views = self.filtered(lambda view: view._wpv_product_content_version())
        versions = self.env["website.page.version"]
        for view in product_views:
            versions |= view._wpv_product_content_version()
        versions._check_not_archived()
        for version in versions:
            version._check_product_content_editable()
        res = super().save(value, xpath=xpath)
        if not product_views:
            return res
        self.env["ir.ui.view"].flush_model(["arch_db"])
        current_website = self.env["website"].get_current_website()
        for view in product_views:
            saved_view = view._wpv_saved_view(current_website)
            version = saved_view._wpv_product_content_version()
            if version:
                version._update_product_content_from_view(saved_view)
        return res
