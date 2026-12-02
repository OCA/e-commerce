# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json
from unittest.mock import patch

from lxml import html as lxml_html

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestProductVersionCreateWizard(TransactionCase):
    """The create-version wizard for product targets."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.website = cls.env.ref("website.default_website")
        cls.page = cls.env["website.page"].create(
            {
                "name": "Wizard Test Page",
                "url": "/website_page_versioning_wizard_test",
                "website_id": cls.website.id,
                "view_id": cls.env["ir.ui.view"]
                .create(
                    {
                        "name": "website_page_versioning.test_wizard_page",
                        "type": "qweb",
                        "key": "website_page_versioning.test_wizard_page",
                        "arch_db": '<t name="Test" '
                        't-name="website_page_versioning.test_wizard_page">'
                        '<t t-call="website.layout"><main>Wizard Hello</main></t>'
                        "</t>",
                        "website_id": cls.website.id,
                    }
                )
                .id,
            }
        )
        cls.product = cls.env["product.template"].create(
            {
                "name": "Wizard Versioned Product",
                "is_published": True,
                "sale_ok": True,
                "website_id": cls.website.id,
                "website_description": "<p>Wizard long</p>",
                "description_ecommerce": "<p>Wizard short</p>",
            }
        )

    def test_action_create_product_opens_version_form(self):
        """A blank product wizard captures the snapshot and opens the version."""
        wizard = self.env["website.page.version.create.wizard"].create(
            {
                "target_type": "product",
                "product_id": self.product.id,
                "name": "Wizard product version",
            }
        )
        action = wizard.action_create()
        self.assertEqual(action["res_model"], "website.page.version")
        version = self.env["website.page.version"].browse(action["res_id"])
        self.assertEqual(version.name, "Wizard product version")
        self.assertEqual(version.product_id, self.product)
        self.assertTrue(version.product_content_loaded)

    def test_action_create_product_without_product_raises(self):
        """A product-targeted wizard without product raises UserError."""
        wizard = self.env["website.page.version.create.wizard"].create(
            {"target_type": "product", "name": "No product"}
        )
        with self.assertRaises(UserError):
            wizard.action_create()

    def test_action_create_product_from_source_version(self):
        """Copying a product version keeps the source snapshot."""
        source = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="product source"
        )
        wizard = self.env["website.page.version.create.wizard"].create(
            {
                "target_type": "product",
                "product_id": self.product.id,
                "name": "Product copy",
                "source_version_id": source.id,
            }
        )
        action = wizard.action_create()
        new_version = self.env["website.page.version"].browse(action["res_id"])
        self.assertNotEqual(new_version, source)
        self.assertEqual(new_version.product_snapshot, source.product_snapshot)
        self.assertTrue(new_version.product_content_loaded)
        self.assertEqual(
            len(new_version.gallery_line_ids), len(source.gallery_line_ids)
        )

    def test_product_wizard_loads_snapshot_lines_once(self):
        self.env["product.image"].create(
            {"name": "Wizard media", "product_tmpl_id": self.product.id}
        )
        version_model = self.env["website.page.version"]
        load_lines = type(version_model)._load_product_lines_from_snapshot
        calls = []

        def track_load(version):
            calls.append(version.id)
            return load_lines(version)

        with patch.object(
            type(version_model), "_load_product_lines_from_snapshot", track_load
        ):
            wizard = self.env["website.page.version.create.wizard"].create(
                {
                    "target_type": "product",
                    "product_id": self.product.id,
                    "name": "New product version",
                }
            )
            first = version_model.browse(wizard.action_create()["res_id"])
            wizard = self.env["website.page.version.create.wizard"].create(
                {
                    "target_type": "product",
                    "product_id": self.product.id,
                    "name": "Copied product version",
                    "source_version_id": first.id,
                }
            )
            second = version_model.browse(wizard.action_create()["res_id"])

        self.assertEqual(calls, [first.id, second.id])
        self.assertEqual(first.gallery_line_ids.mapped("name"), ["Wizard media"])
        self.assertEqual(second.gallery_line_ids.mapped("name"), ["Wizard media"])
        self.assertEqual(first.product_snapshot, second.product_snapshot)


@tagged("post_install", "-at_install")
class TestProductVersionContent(TransactionCase):
    """The product content edited directly in the version form."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.website = cls.env.ref("website.default_website")
        cls.image_data = (
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
            "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
        )
        cls.attribute = cls.env["product.attribute"].create(
            {"name": "Content Color", "value_ids": [(0, 0, {"name": "Red"})]}
        )
        cls.product = cls.env["product.template"].create(
            {
                "name": "Content Product",
                "is_published": True,
                "sale_ok": True,
                "website_id": cls.website.id,
                "website_description": "<p>CP long</p>",
                "description_ecommerce": "<p>CP short</p>",
                "list_price": 42.0,
                "image_1920": cls.image_data,
            }
        )
        cls.env["product.template.attribute.line"].create(
            {
                "product_tmpl_id": cls.product.id,
                "attribute_id": cls.attribute.id,
                "value_ids": [(6, 0, cls.attribute.value_ids.ids)],
            }
        )
        cls.env["product.image"].create(
            {
                "product_tmpl_id": cls.product.id,
                "name": "CP gallery",
                "sequence": 1,
                "image_1920": cls.image_data,
            }
        )
        cls.version = cls.env["website.page.version"].capture_product_snapshot(
            cls.product, name="content draft"
        )

    def test_default_language(self):
        """The form starts in the website default language."""
        self.assertEqual(self.version.product_lang, self.website.default_lang_id.code)
        self.assertIn(
            self.version.product_lang,
            [code for code, _name in self.version._selection_product_lang()],
        )

    def test_fields_seed_from_snapshot(self):
        """The form fields show the captured product content."""
        self.assertEqual(self.version.product_name, "Content Product")
        self.assertIn("CP short", self.version.description_ecommerce)
        self.assertIn("CP long", self.version.website_description)
        self.assertEqual(self.version.list_price, 42.0)
        self.assertTrue(self.version.product_image_1920)
        self.assertEqual(len(self.version.gallery_line_ids), 1)
        self.assertEqual(len(self.version.attribute_line_ids), 1)
        self.assertTrue(self.version.product_content_loaded)

    def test_edit_texts_and_price_writes_snapshot(self):
        """Editing the form fields stores them in the version snapshot."""
        self.version.write(
            {
                "product_name": "FORM-NAME",
                "description_ecommerce": "<p>FORM-SHORT</p>",
                "website_description": "<p>FORM-LONG</p>",
                "list_price": 99.0,
            }
        )
        data = json.loads(self.version.product_snapshot)
        lang = self.version.product_lang
        self.assertEqual(data["html"]["name"][lang], "FORM-NAME")
        self.assertIn("FORM-SHORT", data["html"]["description_ecommerce"][lang])
        self.assertIn("FORM-LONG", data["html"]["website_description"][lang])
        self.assertEqual(data["scalar"]["list_price"], 99.0)
        # The published product is untouched.
        self.assertEqual(self.product.name, "Content Product")
        self.assertEqual(self.product.list_price, 42.0)

    def test_language_switch_reads_other_translation(self):
        """Each language keeps its own texts inside the version."""
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="language draft"
        )
        data = json.loads(version.product_snapshot)
        names = (data.get("html") or {}).get("name") or {}
        base_lang = (
            version.product_lang
            if version.product_lang in names
            else next(iter(names), None)
        )
        if not base_lang:
            self.skipTest("The version has no translated product name.")
        original = names[base_lang]
        other_lang = next(
            (
                code
                for code, _name in version._selection_product_lang()
                if code != base_lang
            ),
            None,
        )
        if not other_lang:
            self.skipTest("Only one active language in this database.")
        version.write({"product_lang": other_lang})
        version.write({"product_name": "OTRO IDIOMA"})
        version.write({"product_lang": base_lang})
        self.assertEqual(version.product_name, original)
        version.write({"product_lang": other_lang})
        self.assertEqual(version.product_name, "OTRO IDIOMA")

    def test_media_lines_update_snapshot(self):
        """Adding or removing media updates the version snapshot."""
        line = self.env["website.page.version.product.image"].create(
            {
                "version_id": self.version.id,
                "name": "CP second",
                "sequence": 20,
                "image_1920": self.image_data,
            }
        )
        data = json.loads(self.version.product_snapshot)
        self.assertEqual(
            [item["name"] for item in data["gallery"]], ["CP gallery", "CP second"]
        )
        line.unlink()
        data = json.loads(self.version.product_snapshot)
        self.assertEqual([item["name"] for item in data["gallery"]], ["CP gallery"])

    def test_attribute_lines_update_snapshot(self):
        """The attribute lines are stored in the version snapshot."""
        self.version.attribute_line_ids.unlink()
        self.env["website.page.version.product.attribute"].create(
            {
                "version_id": self.version.id,
                "attribute_id": self.attribute.id,
                "value_ids": [(6, 0, self.attribute.value_ids.ids)],
            }
        )
        data = json.loads(self.version.product_snapshot)
        self.assertEqual(
            data["attribute_line_ids"][0]["attribute_id"], self.attribute.id
        )

    def test_unwrap_html_figures(self):
        """Imported figure tags are normalized before the HTML editor loads."""
        model = self.env["website.page.version"]
        html = (
            '<div><figure><figure><img src="/x.png"/></figure></figure>'
            "<figure></figure><p>Texto</p></div>"
        )
        clean = model._unwrap_html_figures(html)
        self.assertNotIn("<figure", clean)
        self.assertIn("<img", clean)
        self.assertIn("Texto", clean)

    def test_unwrap_html_figures_preserves_text_and_tails(self):
        values = (
            (
                "<p>Before</p><figure>Outer text<figure><b>A &amp; B</b>"
                "Inner tail</figure>Outer tail</figure>After<p>End</p>"
            ),
            "<figure>&lt;label&gt; &amp; text</figure> after",
            "<figure>One</figure>between<figure>Two</figure>after",
        )
        for html in values:
            with self.subTest(html=html):
                clean = self.env["website.page.version"]._unwrap_html_figures(html)
                original = lxml_html.fragment_fromstring(html, create_parent="div")
                normalized = lxml_html.fragment_fromstring(clean, create_parent="div")
                self.assertNotIn("<figure", clean)
                self.assertEqual(normalized.text_content(), original.text_content())

    def _set_invalid_language(self, version):
        self.env.cr.execute(
            "UPDATE website_page_version SET product_lang = %s WHERE id = %s",
            ("_default_product_lang", version.id),
        )
        version.invalidate_recordset(["product_lang", "product_snapshot"])

    def test_edit_ignores_invalid_product_language(self):
        """Editing a version with an invalid language stores a valid one."""
        version = self.version
        self._set_invalid_language(version)
        version.write({"description_ecommerce": "<p>NEW-VALID</p>"})
        data = json.loads(version.product_snapshot)
        lang = version._default_product_lang()
        self.assertNotIn("_default_product_lang", data["html"]["description_ecommerce"])
        self.assertIn("NEW-VALID", data["html"]["description_ecommerce"][lang])

    def test_default_language_is_the_site_language(self):
        """Without a request, the default language is the website one."""
        model = self.env["website.page.version"]
        self.assertEqual(
            model._default_product_lang(), self.website.default_lang_id.code
        )

    def test_valid_product_language_falls_back(self):
        """An empty version language resolves to the website default."""
        version = self.version
        self.env.cr.execute(
            "UPDATE website_page_version SET product_lang = NULL WHERE id = %s",
            (version.id,),
        )
        version.invalidate_recordset(["product_lang"])
        self.assertEqual(version._valid_product_lang(), version._default_product_lang())

    def test_pdp_body_reads_snapshot(self):
        """The builder body stored in the snapshot is exposed read-only."""
        data = json.loads(self.version.product_snapshot)
        data["html"].setdefault("pdp_body", {})[self.version.product_lang] = (
            "<section>BLOCK</section>"
        )
        self.version.write({"product_snapshot": json.dumps(data)})
        self.assertIn("BLOCK", self.version.pdp_body)

    def test_published_version_cannot_be_edited(self):
        """Published versions are frozen content."""
        self.version.action_activate()
        with self.assertRaises(UserError):
            self.version.write({"product_name": "Nope"})

    def test_ensure_product_lines_loads_legacy_versions(self):
        """Versions captured without lines mirror the snapshot on demand."""
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="legacy draft"
        )
        version.with_context(wpv_skip_line_sync=True).gallery_line_ids.unlink()
        version.with_context(wpv_skip_line_sync=True).attribute_line_ids.unlink()
        version.write({"product_content_loaded": False})
        version._ensure_product_lines()
        self.assertEqual(len(version.gallery_line_ids), 1)
        self.assertEqual(len(version.attribute_line_ids), 1)
        self.assertTrue(version.product_content_loaded)
