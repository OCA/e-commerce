# Copyright 2026 Heliconia Solutions Pvt. Ltd. (https://www.heliconia.io)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

{
    "name": "Website Sale Variant Published",
    "summary": "Control website visibility per product variant while keeping "
    "all variants active in backend",
    "version": "20.0.1.0.0",
    "category": "Website",
    "development_status": "Alpha",
    "license": "AGPL-3",
    "author": "Heliconia Solutions Pvt. Ltd., Odoo Community Association (OCA)",
    "maintainers": ["BhaveshHeliconia"],
    "website": "https://github.com/OCA/e-commerce",
    "depends": ["website_sale"],
    "data": [
        "views/product_product_views.xml",
        "views/website_sale_templates.xml",
    ],
    "installable": True,
}
