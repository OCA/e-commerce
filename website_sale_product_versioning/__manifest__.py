# Copyright 2025 Domatix
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Website Sale Product Versioning",
    "summary": "Version product page content and serve a custom design on the "
    "same /shop URL",
    "version": "19.0.1.0.0",
    "category": "eCommerce",
    "author": "Domatix, Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/e-commerce",
    "license": "AGPL-3",
    "depends": ["website_page_versioning", "website_sale"],
    "data": [
        "security/website_sale_product_versioning_security.xml",
        "security/ir.model.access.csv",
        "views/website_page_version_product_views.xml",
        "views/website_page_version_wizard_views.xml",
        "views/product_design_views.xml",
        "views/product_template_views.xml",
        "views/product_design_templates.xml",
        "views/product_design_pdp_body_templates.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "website_sale_product_versioning/static/src/scss/website_sale_product_versioning.scss",
        ],
        "website.website_builder_assets": [
            "website_sale_product_versioning/static/src/js/draft_banner_product.esm.js",
        ],
    },
    "development_status": "Beta",
}
