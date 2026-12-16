On the eCommerce product page, the "Specifications" added by
`website_sale_comparison`, and the comparison page (`/shop/compare`),
list the attribute values by name only, whatever the display type of
their attribute.

This module shows them the way the shop shows them elsewhere:

- *Color* attributes: a color swatch, filled with the value's image
  when it has one, else with its HTML color.
- *Image* attributes: the value's image, small enough to keep the rows
  of the specifications as high as a line of text.

Swatches and images show the value name on hover. Values with neither a
color nor an image, and the other display types (radio, pills, select,
multi-checkbox), keep showing their name.
