# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json

from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, TransactionCase, tagged

from odoo.addons.website_page_versioning.tests.common import (
    AuthenticatedHttpCaseMixin,
)


@tagged("post_install", "-at_install")
class TestProductVersioning(AuthenticatedHttpCaseMixin, HttpCase):
    """Product versioning: capture, activate, rollback, preview and compare."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.website = cls.env.ref("website.default_website")
        cls.product = cls.env["product.template"].create(
            {
                "name": "Versioned Product",
                "is_published": True,
                "sale_ok": True,
                "website_id": cls.website.id,
                "website_description": "<p>Original description</p>",
            }
        )

    def _set_description(self, text, lang=None):
        if lang:
            return self.product.with_context(lang=lang).write(
                {"website_description": text}
            )
        return self.product.write({"website_description": text})

    def test_capture_product_snapshot(self):
        """A product version captures website_description per language."""
        self._set_description("<p>Captured EN</p>", "en_US")
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="snap"
        )
        self.assertEqual(version.target_type, "product")
        self.assertEqual(version.product_id, self.product)
        data = json.loads(version.product_snapshot)
        self.assertIn("name", data["html"])
        self.assertEqual(data["html"]["name"]["en_US"], "Versioned Product")
        self.assertIn("website_description", data["html"])
        self.assertIn("en_US", data["html"]["website_description"])
        self.assertIn("Captured EN", data["html"]["website_description"]["en_US"])

    def test_version_html_keeps_builder_attributes(self):
        """The version fields keep the builder data-* attributes."""
        html = (
            '<section class="s_text_block" data-snippet="s_text_block" '
            'data-name="Description">'
            '<div class="media_iframe_video" '
            'data-oe-expression="//www.youtube.com/embed/xyz"></div>'
            "</section>"
        )
        self._set_description(html, "en_US")
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="attributes"
        )
        version.product_lang = "en_US"
        self.assertIn("data-snippet", version.website_description)
        self.assertIn("data-name", version.website_description)
        self.assertIn("data-oe-expression", version.website_description)
        version.write({"website_description": version.website_description})
        stored = json.loads(version.product_snapshot)["html"]["website_description"][
            "en_US"
        ]
        self.assertIn("data-snippet", stored)
        self.assertIn("data-oe-expression", stored)

    def test_product_version_is_scoped_to_product_website(self):
        """A product version belongs to the website of its product."""
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="website scope"
        )
        self.assertEqual(version.website_id, self.website)

    def test_product_snapshot_hash_changes_with_content(self):
        """The product snapshot contributes to the duplicate fingerprint."""
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="hash"
        )
        first = version.snapshot_hash
        data = json.loads(version.product_snapshot)
        data["html"]["name"]["en_US"] = "Changed name"
        version.product_snapshot = json.dumps(data)
        version.invalidate_recordset(["snapshot_hash"])
        self.assertNotEqual(version.snapshot_hash, first)

    def test_activate_product_writes_and_rollback(self):
        """Activating a product version substitutes the published content and
        creates an automatic rollback snapshot."""
        self._set_description("<p>V1</p>")
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="v1"
        )
        self.product.write({"website_description": "<p>Live edited</p>"})
        before = len(
            self.env["website.page.version"].search(
                [("product_id", "=", self.product.id)]
            )
        )
        version.action_activate()
        self.assertEqual(version.state, "published")
        self.assertIn("V1", self.product.with_context(lang="en_US").website_description)
        self.assertIn("Live edited", version.design_id.backup_product_snapshot)
        after = len(
            self.env["website.page.version"].search(
                [("product_id", "=", self.product.id)]
            )
        )
        self.assertEqual(after, before + 1)  # new published + auto backup
        backups = self.env["website.page.version"].search(
            [
                ("product_id", "=", self.product.id),
                ("name", "ilike", "backup"),
            ]
        )
        self.assertTrue(backups)

    def test_preview_content_is_read_only(self):
        """The draft preview content is computed without writing the product."""
        self._set_description("<p>Published</p>")
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="draft"
        )
        data = json.loads(version.product_snapshot)
        data["html"]["website_description"]["en_US"] = "<p>DRAFT</p>"
        version.write({"product_snapshot": json.dumps(data)})
        before = self.product.with_context(lang="en_US").website_description
        content = version._get_preview_content("en_US")
        self.assertIn("DRAFT", content["website_description"])
        self.assertEqual(
            self.product.with_context(lang="en_US").website_description, before
        )
        self.assertEqual(self.product.name, "Versioned Product")
        self.assertFalse(
            hasattr(self.env["website.page.version"], "_apply_product_snapshot")
        )
        self.assertFalse(hasattr(self.env["website.page.version"], "_restore_product"))

    def test_preview_content_sanitizes_snapshot_html(self):
        """Preview HTML cannot inject executable attributes from a snapshot."""
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="sanitized draft"
        )
        data = json.loads(version.product_snapshot)
        data["html"]["website_description"]["en_US"] = (
            '<img src="x" onerror="alert(1)"><p>Safe</p>'
        )
        version.write({"product_snapshot": json.dumps(data)})
        preview = version._get_preview_content("en_US")
        self.assertNotIn("onerror", str(preview["website_description"]))
        self.assertIn("Safe", str(preview["website_description"]))

    def test_preview_images_are_bytes_for_data_uri(self):
        """Preview binaries are bytes so the QWeb data URI helper works."""
        from odoo.tools.image import image_data_uri

        image = (
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
            "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
        )
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="image draft"
        )
        data = json.loads(version.product_snapshot)
        data["image_1920"] = image
        data["gallery"] = [
            {"image_1920": image, "name": "Gallery", "sequence": 1, "video_url": ""}
        ]
        version.write({"product_snapshot": json.dumps(data)})
        preview = version._get_preview_content("en_US")
        self.assertIsInstance(preview["image_1920"], bytes)
        self.assertIsInstance(preview["gallery"][0]["image_1920"], bytes)
        self.assertIn("data:image/png;base64,", image_data_uri(preview["image_1920"]))

    def test_activate_product_rejects_invalid_snapshot(self):
        """Activation cannot publish an unparsable product snapshot."""
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="invalid draft"
        )
        version.product_snapshot = "{invalid"
        with self.assertRaises(UserError):
            version._activate_product_version()

    def test_activate_upserts_gallery_and_attributes(self):
        """Activation keeps ids stable for unchanged gallery/attribute lines."""
        attr_color = self.env["product.attribute"].create(
            {
                "name": "Color",
                "value_ids": [(0, 0, {"name": "Red"}), (0, 0, {"name": "Blue"})],
            }
        )
        attr_size = self.env["product.attribute"].create(
            {"name": "Size", "value_ids": [(0, 0, {"name": "M"})]}
        )
        red, blue = attr_color.value_ids[0], attr_color.value_ids[1]
        line_color = self.env["product.template.attribute.line"].create(
            {
                "product_tmpl_id": self.product.id,
                "attribute_id": attr_color.id,
                "value_ids": [(6, 0, [red.id])],
            }
        )
        self.env["product.template.attribute.line"].create(
            {
                "product_tmpl_id": self.product.id,
                "attribute_id": attr_size.id,
                "value_ids": [(6, 0, attr_size.value_ids.ids)],
            }
        )
        img1 = self.env["product.image"].create(
            {
                "product_tmpl_id": self.product.id,
                "name": "img1",
                "sequence": 1,
                "image_1920": None,
            }
        )
        img2 = self.env["product.image"].create(
            {
                "product_tmpl_id": self.product.id,
                "name": "img2",
                "sequence": 2,
                "image_1920": None,
            }
        )
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="upsert"
        )
        data = json.loads(version.product_snapshot)
        # Snapshot: color line with both values, no size line, 2 kept images + 1 new.
        data["attribute_line_ids"] = [
            {
                "attribute_id": attr_color.id,
                "value_ids": [red.id, blue.id],
                "sequence": 0,
            },
        ]
        data["gallery"] = [
            {"image_1920": None, "name": "img1-new", "sequence": 1},
            {"image_1920": None, "name": "img2-new", "sequence": 2},
            {"image_1920": None, "name": "img3", "sequence": 3},
        ]
        version.write({"product_snapshot": json.dumps(data)})
        version.action_activate()
        # Attribute line upsert: same line id, values updated, size line removed.
        self.assertEqual(self.product.attribute_line_ids, line_color)
        self.assertEqual(set(line_color.value_ids.ids), {red.id, blue.id})
        # Gallery upsert: first two images keep their ids, one new, none extra.
        names = self.product.product_template_image_ids.sorted("sequence").mapped(
            "name"
        )
        self.assertEqual(names, ["img1-new", "img2-new", "img3"])
        self.assertIn(img1.id, self.product.product_template_image_ids.ids)
        self.assertIn(img2.id, self.product.product_template_image_ids.ids)

    def test_compare_archs_product(self):
        """get_compare_archs returns published vs draft for the product."""
        self._set_description("<p>Published</p>")
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="draft"
        )
        data = json.loads(version.product_snapshot)
        data["html"]["website_description"]["en_US"] = "<p>DRAFT</p>"
        version.write({"product_snapshot": json.dumps(data)})
        archs = version.with_context(lang="en_US").get_compare_archs("en_US")
        self.assertIn("Published", archs["published"])
        self.assertIn("DRAFT", archs["draft"])

    def test_compare_archs_product_does_not_create_version(self):
        """Comparing a product must be read-only (no temporary version row)."""
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="draft"
        )
        before = self.env["website.page.version"].search_count(
            [("product_id", "=", self.product.id)]
        )
        version.get_compare_archs("en_US")
        after = self.env["website.page.version"].search_count(
            [("product_id", "=", self.product.id)]
        )
        self.assertEqual(before, after)

    def test_activate_preserves_other_language_html(self):
        """Restoring one language must not overwrite the other one."""
        es_lang = (
            self.env["res.lang"]
            .with_context(active_test=False)
            .search([("code", "=", "es_ES")], limit=1)
        )
        if not es_lang:
            self.skipTest("Spanish language is not available")
        es_lang.write({"active": True})
        self.website.write({"language_ids": [(4, es_lang.id)]})
        self.env.cr.execute(
            "UPDATE product_template SET website_description = %s::jsonb WHERE id = %s",
            (
                json.dumps({"en_US": "<p>English</p>", "es_ES": "<p>Español</p>"}),
                self.product.id,
            ),
        )
        self.product.invalidate_recordset()
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="translations"
        )
        data = json.loads(version.product_snapshot)
        data["html"]["website_description"]["es_ES"] = "<p>Español nuevo</p>"
        version.write({"product_snapshot": json.dumps(data)})
        version.action_activate()
        self.env.cr.execute(
            "SELECT website_description FROM product_template WHERE id = %s",
            (self.product.id,),
        )
        translations = self.env.cr.fetchone()[0]
        self.assertEqual(translations["en_US"], "<p>English</p>")
        self.assertEqual(translations["es_ES"], "<p>Español nuevo</p>")

    def test_activation_keeps_product_url(self):
        """Renaming a product in a version must not change its public URL."""
        url_before = self.product._get_product_url()
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="url stable"
        )
        data = json.loads(version.product_snapshot)
        lang = self.website.default_lang_id.code
        data["html"]["name"][lang] = "Renamed Product"
        version.write({"product_snapshot": json.dumps(data)})
        version.action_activate()
        self.env.invalidate_all()
        self.assertEqual(self.product._get_product_url(), url_before)

    def test_product_version_preview_shows_draft_attributes(self):
        """Draft attribute changes are visible in the preview summary."""
        attribute = self.env["product.attribute"].create(
            {
                "name": "Preview Color",
                "value_ids": [
                    (0, 0, {"name": "Red"}),
                    (0, 0, {"name": "Blue"}),
                ],
            }
        )
        red, blue = attribute.value_ids
        self.env["product.template.attribute.line"].create(
            {
                "product_tmpl_id": self.product.id,
                "attribute_id": attribute.id,
                "value_ids": [(6, 0, [red.id])],
            }
        )
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="draft attributes"
        )
        data = json.loads(version.product_snapshot)
        data["attribute_line_ids"] = [
            {
                "attribute_id": attribute.id,
                "value_ids": [blue.id],
                "sequence": 0,
            }
        ]
        version.write({"product_snapshot": json.dumps(data)})
        response = self.authenticated_open(
            f"{self.product._get_product_url()}?wpv_version_id={version.id}",
            expected="Blue",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("Blue", response.text)
        self.assertIn("o_wsv_pdp-draft-attributes", response.text)

    def test_product_version_preview_route(self):
        """The PDP with ?wpv_version_id renders the draft content read-only."""
        self._set_description("<p>PUBLISHED-CONTENT</p>")
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="draft-preview"
        )
        data = json.loads(version.product_snapshot)
        lang = self.website.default_lang_id.code
        data["html"]["description_ecommerce"][lang] = "<p>DRAFT-CONTENT-PREVIEW</p>"
        version.write({"product_snapshot": json.dumps(data)})
        # The product URL (shop slug).
        url = self.product._get_product_url()
        # Draft preview.
        response = self.authenticated_open(
            f"{url}?wpv_version_id={version.id}",
            expected="DRAFT-CONTENT-PREVIEW",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("DRAFT-CONTENT-PREVIEW", response.text)
        self.assertIn('data-oe-model="ir.ui.view"', response.text)
        self.assertIn('data-oe-field="arch"', response.text)
        self.assertIn("oe_structure", response.text)
        self.assertIn('data-name="Product content"', response.text)
        content_view = version._prepare_product_content_view()
        self.assertIn(f'data-oe-id="{content_view.id}"', response.text)
        # The published product content is untouched by the preview request.
        self.product.invalidate_recordset(["website_description"])
        published = self.product.with_context(lang=lang).website_description
        self.assertIn("PUBLISHED-CONTENT", published)


@tagged("post_install", "-at_install")
class TestProductVersionCompanyScope(TransactionCase):
    """Company scoping of product version lines."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.website = cls.env.ref("website.default_website")

    def test_product_version_lines_scoped_by_company(self):
        company_a = self.website.company_id
        company_b = self.env["res.company"].create({"name": "Version Company B"})
        website_b = self.env["website"].create(
            {"name": "Version Website B", "company_id": company_b.id}
        )
        products = self.env["product.template"].create(
            [
                {
                    "name": "Company A product",
                    "company_id": company_a.id,
                    "website_id": self.website.id,
                },
                {
                    "name": "Company B product",
                    "company_id": company_b.id,
                    "website_id": website_b.id,
                },
                {"name": "Shared product", "company_id": False, "website_id": False},
                {
                    "name": "Company A without website",
                    "company_id": company_a.id,
                    "website_id": False,
                },
                {
                    "name": "Company B without website",
                    "company_id": company_b.id,
                    "website_id": False,
                },
            ]
        )
        versions = self.env["website.page.version"].create(
            [
                {
                    "name": product.name,
                    "target_type": "product",
                    "product_id": product.id,
                }
                for product in products
            ]
        )
        media = self.env["website.page.version.product.image"].create(
            [{"version_id": version.id, "name": version.name} for version in versions]
        )
        attribute = self.env["product.attribute"].create({"name": "Version attribute"})
        lines = self.env["website.page.version.product.attribute"].create(
            [
                {"version_id": version.id, "attribute_id": attribute.id}
                for version in versions
            ]
        )
        user_group = self.env.ref("base.group_user")
        designer_group = self.env.ref("website.group_website_designer")
        users = self.env["res.users"].create(
            [
                {
                    "name": name,
                    "login": login,
                    "group_ids": [(6, 0, groups)],
                    "company_id": company_a.id,
                    "company_ids": [(6, 0, [company_a.id])],
                }
                for name, login, groups in (
                    ("Version User A", "wpv_lines_user_a", [user_group.id]),
                    (
                        "Version Designer A",
                        "wpv_lines_designer_a",
                        [user_group.id, designer_group.id],
                    ),
                )
            ]
        )
        for user in users:
            with self.subTest(user=user.login):
                self.assertEqual(
                    set(media.with_user(user).search([("id", "in", media.ids)]).ids),
                    {media[0].id, media[2].id, media[3].id},
                )
                self.assertEqual(
                    set(lines.with_user(user).search([("id", "in", lines.ids)]).ids),
                    {lines[0].id, lines[2].id, lines[3].id},
                )
        with self.assertRaises(AccessError):
            media[1].with_user(users[1]).write({"name": "Forbidden"})
        with self.assertRaises(AccessError):
            lines[1].with_user(users[1]).write({"sequence": 99})
