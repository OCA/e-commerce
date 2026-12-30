# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "Website Sale Product Packaging Variant",
    "summary": "Offer the packagings of the selected variant on the shop",
    "version": "19.0.1.0.0",
    "category": "Website/Website",
    "author": "Camptocamp, Odoo Community Association (OCA)",
    "maintainers": ["ivantodorovich"],
    "website": "https://github.com/OCA/e-commerce",
    "license": "AGPL-3",
    "depends": ["website_sale", "sale_product_packaging_variant"],
    "data": ["views/variant_templates.xml"],
    "assets": {
        "web.assets_frontend": [
            "sale_product_packaging_variant/static/src/js/**/*",
            "website_sale_product_packaging_variant/static/src/interactions/**/*",
        ],
        "web.assets_tests": [
            "website_sale_product_packaging_variant/static/tests/tours/**/*",
        ],
    },
    "auto_install": True,
}
