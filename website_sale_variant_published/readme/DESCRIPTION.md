This module allows you to control website visibility per product variant while
keeping all variants active and sellable in the backend.

By default, Odoo only provides a `website_published` flag at the product
template level. With this module, each product variant gets a **Published on
Website** (`website_published_variant`) toggle so you can completely hide
specific variants from the website storefront without archiving them or
disabling backend sales.

When a variant is unpublished on the website:

- Attribute values with no published variants are hidden from the product page
  variant selector, `/shop` preview swatches, product specifications table,
  attribute exclusion metadata, and JSON-LD structured data.
- For multi-attribute products where only specific combinations are unpublished,
  those combinations are marked unavailable and cannot be added to the cart.
- All variants remain active and sellable in backend Sales, Quotations,
  Inventory, and POS.
