This module extends `website_page_versioning` to product pages (PDP):

- Capture frozen snapshots of the editable product content: translated texts, name,
  price, main image, gallery and attribute lines.
- Edit a draft on the same `/shop` URL without changing the published product; the
  visitor keeps seeing the current content until activation.
- Activate or restore a version, keeping the public product URL stable and preserving
  translations added after the snapshot was captured.
- Compare the draft with the published product and preview the draft in the website
  builder.

The module also provides a generic product page design overlay. Themes can customize its
CSS custom properties without modifying the module.
