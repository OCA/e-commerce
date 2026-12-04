# Copyright 2026 Heliconia Solutions Pvt. Ltd. (https://www.heliconia.io)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import Command
from odoo.tests import HttpCase, tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestWebsiteSaleVariantPublished(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env.ref("base.default_website")
        cls.attribute = cls.env["product.attribute"].create(
            {
                "name": "Size",
                "create_variant": "always",
                "preview_variants": "visible",
            }
        )
        cls.val_s, cls.val_m, cls.val_l = cls.env["product.attribute.value"].create(
            [
                {"name": "S", "attribute_id": cls.attribute.id},
                {"name": "M", "attribute_id": cls.attribute.id},
                {"name": "L", "attribute_id": cls.attribute.id},
            ]
        )
        cls.template = cls.env["product.template"].create(
            {
                "name": "T-Shirt",
                "website_published": True,
                "attribute_line_ids": [
                    Command.create(
                        {
                            "attribute_id": cls.attribute.id,
                            "value_ids": [
                                Command.set([cls.val_s.id, cls.val_m.id, cls.val_l.id])
                            ],
                        }
                    )
                ],
            }
        )
        cls.var_s, cls.var_m, cls.var_l = cls.template.product_variant_ids.sorted("id")
        cls.var_l.website_published_variant = False

    def test_backend_keeps_all_variants_possible(self):
        for variant in (self.var_s, self.var_m, self.var_l):
            self.assertTrue(
                self.template._is_combination_possible(
                    variant.product_template_attribute_value_ids
                )
            )

    def test_website_hides_unpublished_variant(self):
        template_ws = self.template.with_context(website_id=self.website.id)
        self.assertTrue(
            template_ws._is_combination_possible(
                self.var_s.product_template_attribute_value_ids
            )
        )
        self.assertTrue(
            template_ws._is_combination_possible(
                self.var_m.product_template_attribute_value_ids
            )
        )
        self.assertFalse(
            template_ws._is_combination_possible(
                self.var_l.product_template_attribute_value_ids
            )
        )
        self.assertEqual(
            len(list(template_ws._get_possible_combinations())),
            2,
        )
        self.assertTrue(
            self.var_s.with_context(website_id=self.website.id)._is_published()
        )
        self.assertFalse(
            self.var_l.with_context(website_id=self.website.id)._is_published()
        )

    def test_website_hides_unpublished_attribute_value(self):
        ptal = self.template.attribute_line_ids
        backend_ptavs = ptal.product_template_value_ids._only_active()
        self.assertEqual(len(backend_ptavs), 3)

        website_ptavs = ptal.product_template_value_ids.with_context(
            website_id=self.website.id
        )._only_active()
        self.assertEqual(
            website_ptavs,
            self.var_s.product_template_attribute_value_ids
            | self.var_m.product_template_attribute_value_ids,
        )

        preview_data = self.template.with_context(
            website_id=self.website.id
        )._get_previewed_attribute_values()
        previewed_ptavs = [
            item["ptav"] for item in preview_data[self.template.id]["ptavs_data"]
        ]
        self.assertEqual(len(previewed_ptavs), 2)
        self.assertNotIn(
            self.var_l.product_template_attribute_value_ids,
            previewed_ptavs,
        )


@tagged("post_install", "-at_install")
class TestWebsiteSaleVariantPublishedHttp(HttpCase):
    def test_http_product_page_hides_unpublished_variant(self):
        attribute = self.env["product.attribute"].create(
            {"name": "ColorTest", "create_variant": "always"}
        )
        val_red, val_green, val_blue = self.env["product.attribute.value"].create(
            [
                {"name": "RedVar", "attribute_id": attribute.id},
                {"name": "GreenVar", "attribute_id": attribute.id},
                {"name": "BlueVar", "attribute_id": attribute.id},
            ]
        )
        template = self.env["product.template"].create(
            {
                "name": "JacketTest",
                "website_published": True,
                "attribute_line_ids": [
                    Command.create(
                        {
                            "attribute_id": attribute.id,
                            "value_ids": [
                                Command.set([val_red.id, val_green.id, val_blue.id])
                            ],
                        }
                    )
                ],
            }
        )
        _var_red, _var_green, var_blue = template.product_variant_ids.sorted("id")
        var_blue.website_published_variant = False

        res = self.url_open(template.website_url)
        self.assertEqual(res.status_code, 200)
        body = res.content.decode("utf-8")
        self.assertIn("RedVar", body)
        self.assertIn("GreenVar", body)
        self.assertNotIn("BlueVar", body)
