- This module is incompatible with the website_sale_stock_force_block module because it
  makes changes to the same attributes in the website_sale.products_add_to_cart template.
- The prices are only hidden in the templates: JSON routes such as
  ``/sale/get_combination_info_website`` still send them to the browser.
