# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json
from unittest.mock import patch

from lxml import html as lxml_html

from odoo.exceptions import UserError, ValidationError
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

    def test_onchange_product_and_target(self):
        """The wizard fills and clears the target fields."""
        wizard = self.env["website.page.version.create.wizard"].new(
            {"target_type": "page", "page_id": self.page.id}
        )
        wizard.product_id = self.product
        wizard._onchange_product_id()
        self.assertEqual(wizard.product_url, self.product._get_product_url())
        self.assertIn("Wizard short", wizard.original_short)
        self.assertIn("Wizard long", wizard.original_long)
        wizard._onchange_target_type()
        self.assertFalse(wizard.page_id)
        self.assertFalse(wizard.product_id)
        self.assertFalse(wizard.product_url)
        self.assertFalse(wizard.original_short)
        self.assertFalse(wizard.original_long)

    def test_action_create_page_target_without_page_raises(self):
        """The product wizard delegates page validation to the base wizard."""
        wizard = self.env["website.page.version.create.wizard"].new(
            {"target_type": "page", "name": "No page"}
        )
        with self.assertRaises(UserError):
            wizard.action_create()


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

    def test_ensure_product_lines_skips_loaded_and_published(self):
        """Legacy line mirroring only applies to editable unloaded versions."""
        self.version._ensure_product_lines()
        published = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="published legacy"
        )
        published.write({"state": "published"})
        published._ensure_product_lines()
        self.assertEqual(self.version.product_content_loaded, True)
        self.assertEqual(published.product_content_loaded, True)

    def test_non_product_version_content_fields(self):
        """Page versions expose empty product content fields."""
        view = self.env["ir.ui.view"].create(
            {
                "name": "coverage page view",
                "type": "qweb",
                "key": "website_page_versioning.coverage_page",
                "arch_db": '<t t-name="website_page_versioning.coverage_page">'
                '<t t-call="website.layout"><main>Coverage</main></t></t>',
                "website_id": self.website.id,
            }
        )
        page = self.env["website.page"].create(
            {
                "name": "Coverage Page",
                "url": "/website_page_versioning_coverage",
                "website_id": self.website.id,
                "view_id": view.id,
            }
        )
        version = self.env["website.page.version"].capture_snapshot(page)
        self.assertFalse(version.product_name)
        self.assertFalse(version.description_ecommerce)
        self.assertFalse(version.website_description)
        self.assertFalse(version.pdp_body)
        self.assertEqual(version.list_price, 0.0)
        self.assertFalse(version.product_image_1920)
        version.write({"product_name": "ignored"})
        self.assertFalse(version.product_snapshot)

    def test_product_image_inverse_and_b64_none(self):
        """The product image inverse stores the binary in the snapshot."""
        self.version.write({"product_image_1920": self.image_data})
        data = json.loads(self.version.product_snapshot)
        self.assertTrue(data["image_1920"])
        self.assertIsNone(self.env["website.page.version"]._b64_str(None))

    def test_legacy_product_content_view_key(self):
        """A legacy content view is renamed to the new module prefix."""
        legacy_key = f"website_page_versioning.product_content_{self.version.id}"
        view = (
            self.env["ir.ui.view"]
            .with_context(website_id=False)
            .sudo()
            .create(
                {
                    "name": "legacy content",
                    "type": "qweb",
                    "key": legacy_key,
                    "website_id": False,
                }
            )
        )
        self.version._prepare_product_content_view()
        self.assertEqual(view.key, self.version._product_content_view_key())

    def test_empty_view_arch_and_html_helpers(self):
        """Empty and malformed HTML inputs are handled defensively."""
        model = self.env["website.page.version"]
        view = (
            self.env["ir.ui.view"]
            .with_context(website_id=False)
            .sudo()
            .create(
                {
                    "name": "empty content",
                    "type": "qweb",
                    "key": "website_page_versioning.empty_content",
                    "website_id": False,
                }
            )
        )
        model._write_view_archs(view, {})
        self.assertEqual(model._html_to_xml_fragment(""), "")
        self.assertIn("&lt;", model._html_to_xml_fragment("<"))
        self.assertEqual(model._extract_container_body(""), "")

    def test_attribute_lines_display_skips_missing(self):
        """A missing attribute is skipped in the comparison payload."""
        model = self.env["website.page.version"]
        self.assertEqual(
            model._attribute_lines_for_display(
                {"attribute_line_ids": [{"attribute_id": 999999}]}
            ),
            [],
        )

    def test_compare_hooks_for_page_version(self):
        """Page versions keep the base comparison hooks."""
        view = self.env["ir.ui.view"].create(
            {
                "name": "compare page view",
                "type": "qweb",
                "key": "website_page_versioning.compare_page",
                "arch_db": '<t t-name="website_page_versioning.compare_page">'
                '<t t-call="website.layout"><main>Compare</main></t></t>',
                "website_id": self.website.id,
            }
        )
        page = self.env["website.page"].create(
            {
                "name": "Compare Page",
                "url": "/website_page_versioning_compare_page",
                "website_id": self.website.id,
                "view_id": view.id,
            }
        )
        version = self.env["website.page.version"].capture_snapshot(page)
        self.assertEqual(version._wpv_compare_object(), page)
        self.assertEqual(version._wpv_compare_target_url(), page.url)
        self.assertEqual(version._wpv_compare_published_url(), page.url)
        self.assertEqual(version._wpv_compare_company(), self.website.company_id)
        self.assertIn("Compare", version.get_compare_archs()["draft"])

    def test_target_constraints(self):
        """Page and product targets reject mixed references."""
        view = self.env["ir.ui.view"].create(
            {
                "name": "target page view",
                "type": "qweb",
                "key": "website_page_versioning.target_page",
                "arch_db": '<t t-name="website_page_versioning.target_page">'
                '<t t-call="website.layout"><main>Target</main></t></t>',
                "website_id": self.website.id,
            }
        )
        page = self.env["website.page"].create(
            {
                "name": "Target Page",
                "url": "/website_page_versioning_target_page",
                "website_id": self.website.id,
                "view_id": view.id,
            }
        )
        model = self.env["website.page.version"]
        page_version = model.new(
            {
                "target_type": "page",
                "page_id": page.id,
                "product_id": self.product.id,
            }
        )
        with self.assertRaises(ValidationError):
            page_version._check_target()
        product_version = model.new({"target_type": "product"})
        with self.assertRaises(ValidationError):
            product_version._check_target()

    def test_single_published_product_error(self):
        """Two published versions of the same product are rejected."""
        first = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="first published"
        )
        second = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="second published"
        )
        first.write({"state": "published"})
        with self.assertRaises(ValidationError):
            second.write({"state": "published"})

    def test_media_and_attribute_line_write(self):
        """Writing media and attribute lines refreshes the snapshot."""
        self.version.gallery_line_ids[:1].write({"name": "Renamed media"})
        self.version.attribute_line_ids[:1].write({"sequence": 20})
        data = json.loads(self.version.product_snapshot)
        self.assertEqual(data["gallery"][0]["name"], "Renamed media")
        self.assertEqual(data["attribute_line_ids"][0]["sequence"], 20)
