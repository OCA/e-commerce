# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from lxml import html

from odoo.fields import Command
from odoo.tests import HttpCase, tagged

# A 1x1 white PNG
PNG = (
    b"iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4"
    b"AAAAAElFTkSuQmCC"
)


@tagged("post_install", "-at_install")
class TestAttributeDisplayType(HttpCase):
    """The specifications show values as their attribute is displayed."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        attributes = cls.env["product.attribute"].create(
            [
                {
                    "name": name,
                    "display_type": display_type,
                    "create_variant": "no_variant",
                    "value_ids": [Command.create(value) for value in values],
                }
                for name, display_type, values in (
                    (
                        "Finish",
                        "color",
                        [
                            {"name": "Red", "html_color": "#FF0000"},
                            {"name": "Linen", "image": PNG},
                            {"name": "Plain"},
                        ],
                    ),
                    (
                        "Certification",
                        "image",
                        [{"name": "ISO 9001", "image": PNG}, {"name": "RoHS"}],
                    ),
                    ("Hazard", "image", [{"name": "Danger", "image": PNG}]),
                    # Other display types keep the name, even with a color and
                    # an image
                    (
                        "Grade",
                        "radio",
                        [{"name": "Pure", "html_color": "#00FF00", "image": PNG}],
                    ),
                )
            ]
        )
        cls.template = cls.env["product.template"].create(
            {
                "name": "Solvent",
                "is_published": True,
                "attribute_line_ids": [
                    Command.create(
                        {
                            "attribute_id": attribute.id,
                            "value_ids": [Command.set(attribute.value_ids.ids)],
                        }
                    )
                    for attribute in attributes
                ],
            }
        )

    def _assert_values_displayed(self, section):
        """Check the values of the attributes in this part of a page.

        - Red is a swatch of its color, Linen a swatch of its image.
        - ISO 9001 and Danger (alone on its line) are images.
        - Plain and RoHS, with neither color nor image, keep their name.
        - Pure, of a radio attribute, keeps its name despite its color and image.
        - Every swatch and image shows its value name on hover.
        """
        swatches = {
            swatch.get("title"): swatch.get("style")
            for swatch in section.xpath(".//*[hasclass('css_attribute_color')]")
        }
        self.assertEqual(swatches["Red"], "background: #FF0000")
        self.assertIn("/web/image/", swatches["Linen"])
        images = section.xpath(".//img[hasclass('o_wsale_attribute_value_image')]")
        self.assertEqual(
            {image.get("title") for image in images}, {"ISO 9001", "Danger"}
        )
        for name, shown in (
            ("Plain", True),
            ("RoHS", True),
            ("Pure", True),
            ("Red", False),
            ("ISO 9001", False),
        ):
            elements = section.xpath(".//*[normalize-space(text())=$name]", name=name)
            self.assertEqual(bool(elements), shown, name)

    def _section(self, url, element_id):
        page = html.fromstring(self.url_open(url).text)
        return page.xpath(f"//*[@id='{element_id}']")[0]

    def test_product_page(self):
        """The product page shows the values as their attribute is displayed."""
        self._assert_values_displayed(
            self._section(self.template.website_url, "product_full_spec")
        )

    def test_comparison_page(self):
        """The comparison page shows the values as their attribute is displayed."""
        variant = self.template.product_variant_id
        self._assert_values_displayed(
            self._section(f"/shop/compare?products={variant.id}", "o_comparelist_table")
        )
