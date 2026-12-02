# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json

from lxml import etree

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestProductDesign(TransactionCase):
    """The custom design lifecycle on products."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.website = cls.env.ref("website.default_website")
        cls.product = cls.env["product.template"].create(
            {
                "name": "Design Product",
                "is_published": True,
                "sale_ok": True,
                "website_id": cls.website.id,
                "website_description": "<p>Original long</p>",
                "description_ecommerce": "<p>Original short</p>",
            }
        )

    def _make_design(self):
        return self.env["product.design"].create({"product_tmpl_id": self.product.id})

    def test_compute_name_and_active_flag(self):
        """The computed name and active flag follow product and state."""
        design = self._make_design()
        self.assertEqual(design.name, f"{self.product.name} — custom design")
        self.assertFalse(design.is_design_active)
        design.state = "active"
        self.assertTrue(design.is_design_active)

    def test_design_name_tracks_product_name(self):
        design = self._make_design()
        self.assertIn("Design Product", design.name)
        self.product.name = "Renamed Product"
        self.assertIn("Renamed Product", design.name)

    def test_unique_active_partial_index(self):
        """A partial unique index guards one active design per product."""
        self.env.cr.execute(
            "SELECT 1 FROM pg_indexes WHERE tablename = 'product_design' "
            "AND indexname = 'product_design_product_unique_active'"
        )
        self.assertTrue(self.env.cr.fetchone())

    def test_action_activate_stores_backup_and_archives_others(self):
        """Activating snapshots the original content and archives conflicts."""
        design1 = self._make_design()
        design2 = self._make_design()
        design1.action_activate()
        self.assertEqual(design1.state, "active")
        self.assertIn("Original long", design1.backup_arch)
        self.assertTrue(design1.backup_product_snapshot)
        self.assertEqual(design1.backup_url, self.product._get_product_url())
        self.assertEqual(design1.backup_lang, self.website.default_lang_id.code)
        design2.action_activate()
        self.assertEqual(design1.state, "archived")
        self.assertEqual(design2.state, "active")

    def test_action_activate_idempotent_and_without_product(self):
        """Re-activating is a no-op; a design without product raises."""
        design = self._make_design()
        design.action_activate()
        self.assertTrue(design.action_activate())
        orphan = self.env["product.design"].new({})
        with self.assertRaises(UserError):
            orphan.action_activate()

    def test_action_deactivate(self):
        """Deactivating archives the design and restores the pre-activation state."""
        design = self._make_design()
        design.action_activate()
        self.product.write(
            {
                "name": "Changed live name",
                "website_description": "<p>Changed live</p>",
                "list_price": 99.0,
            }
        )
        design.action_deactivate()
        self.assertEqual(design.state, "archived")
        self.assertTrue(design.deactivated_at)
        self.assertIn("Original long", self.product.website_description)
        self.assertEqual(self.product.name, "Design Product")
        self.assertEqual(self.product.list_price, 1.0)

    def test_action_restore_backup(self):
        """Restoring writes the backup back into the product's backup language."""
        design = self._make_design()
        design.action_activate()
        self.product.write({"website_description": "<p>Changed live</p>"})
        design.action_restore_backup()
        payload = self.product.with_context(lang=design.backup_lang).website_description
        self.assertIn("Original long", payload)

    def test_restore_backup_rejects_unexpected_product_fields(self):
        version = self.env["website.page.version"].capture_product_snapshot(
            self.product
        )
        data = json.loads(version.product_snapshot)
        data["scalar"]["sale_ok"] = False
        design = self._make_design()
        design.write({"state": "active", "backup_product_snapshot": json.dumps(data)})
        with self.assertRaises(UserError):
            design.action_restore_backup()
        self.assertTrue(self.product.sale_ok)

    def test_action_restore_backup_without_backup_raises(self):
        """A design without backup raises on restore."""
        design = self._make_design()
        design.action_activate()
        design.write({"backup_arch": False, "backup_product_snapshot": False})
        with self.assertRaises(UserError):
            design.action_restore_backup()

    def test_archived_design_cannot_restore_backup(self):
        """An archived design cannot overwrite a newer active product state."""
        design = self._make_design()
        design.action_activate()
        design.action_deactivate()
        with self.assertRaises(UserError):
            design.action_deactivate()
        with self.assertRaises(UserError):
            design.action_restore_backup()

    def test_backup_product_snapshot_must_be_valid_json(self):
        """A malformed backup snapshot is rejected before it can be restored."""
        design = self._make_design()
        with self.assertRaises(ValidationError):
            design.backup_product_snapshot = "{not json"
        with self.assertRaises(ValidationError):
            design.backup_product_snapshot = '["html", "scalar"]'

    def test_get_original_description_uses_backup_lang(self):
        """The original description is resolved in the website default language."""
        design = self._make_design()
        lang = design._backup_lang()
        expected = f"<p>Desc {lang}</p>"
        self.product.with_context(lang=lang).write({"website_description": expected})
        self.assertEqual(design._get_original_description(), expected)

    def test_get_original_description_string(self):
        """The description is returned as a plain string."""
        design = self._make_design()
        desc = design._get_original_description()
        self.assertIn("Original long", desc)
        self.assertNotIsInstance(desc, dict)

    def test_get_active_design(self):
        """The product resolves its active design."""
        self.assertFalse(self.product._get_active_design())
        design = self._make_design()
        design.action_activate()
        self.assertEqual(self.product._get_active_design(), design)

    def test_backup_lang_without_website(self):
        """A product without website falls back to the environment language."""
        product = self.env["product.template"].create({"name": "No website"})
        design = self.env["product.design"].create({"product_tmpl_id": product.id})
        self.assertEqual(design._backup_lang(), self.env.lang or "en_US")

    def test_restore_backup_uses_arch_without_snapshot(self):
        """Legacy designs can restore the archived description."""
        design = self._make_design()
        design.action_activate()
        lang = self.website.default_lang_id.code
        design.write(
            {
                "backup_product_snapshot": False,
                "backup_arch": "<p>Legacy backup</p>",
                "backup_lang": lang,
            }
        )
        design.action_restore_backup()
        self.assertIn(
            "Legacy backup",
            self.product.with_context(lang=lang).website_description,
        )

    def test_restore_product_snapshot_without_snapshot(self):
        """A design without a product snapshot reports no restore."""
        design = self._make_design()
        self.assertFalse(design._restore_product_snapshot())


@tagged("post_install", "-at_install")
class TestProductTemplateVersioning(TransactionCase):
    """The versioning smart buttons on the product form."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.website = cls.env.ref("website.default_website")
        cls.product = cls.env["product.template"].create(
            {
                "name": "Smart Button Product",
                "is_published": True,
                "sale_ok": True,
                "website_id": cls.website.id,
            }
        )

    def test_compute_web_version_count(self):
        """The count follows the product versions."""
        self.assertEqual(self.product.web_version_count, 0)
        first = self.env["website.page.version"].capture_product_snapshot(
            self.product, name="v1"
        )
        self.env["website.page.version"].capture_product_snapshot(
            self.product, name="v2"
        )
        self.assertEqual(self.product.web_version_count, 2)
        first.unlink()
        self.assertEqual(self.product.web_version_count, 1)

    def test_action_view_web_versions(self):
        """The versions action is filtered to this product."""
        action = self.product.action_view_web_versions()
        self.assertEqual(action["res_model"], "website.page.version")
        self.assertEqual(action["domain"], [("product_id", "=", self.product.id)])
        self.assertEqual(action["context"]["default_target_type"], "product")

    def test_action_create_web_version(self):
        """The create action opens the unified wizard on the product target."""
        action = self.product.action_create_web_version()
        self.assertEqual(action["res_model"], "website.page.version.create.wizard")
        self.assertEqual(action["context"]["default_target_type"], "product")
        self.assertEqual(action["context"]["default_product_id"], self.product.id)
        self.assertFalse(action["context"]["default_page_id"])

    def test_variant_actions_use_the_product_template(self):
        attribute = self.env["product.attribute"].create({"name": "Version size"})
        values = self.env["product.attribute.value"].create(
            [
                {"name": name, "attribute_id": attribute.id}
                for name in ("Small", "Large")
            ]
        )
        self.env["product.template.attribute.line"].create(
            {
                "product_tmpl_id": self.product.id,
                "attribute_id": attribute.id,
                "value_ids": [(6, 0, values.ids)],
            }
        )
        variants = self.product.product_variant_ids
        self.assertEqual(len(variants), 2)
        for variant in variants:
            view_action = variant.action_view_web_versions()
            self.assertEqual(view_action["res_model"], "website.page.version")
            self.assertEqual(
                view_action["domain"], [("product_id", "=", self.product.id)]
            )
            self.assertEqual(
                view_action["context"]["default_product_id"], self.product.id
            )

            create_action = variant.action_create_web_version()
            self.assertEqual(
                create_action["res_model"], "website.page.version.create.wizard"
            )
            self.assertEqual(create_action["context"]["default_target_type"], "product")
            self.assertEqual(
                create_action["context"]["default_product_id"], self.product.id
            )

    def test_variant_form_exposes_version_buttons(self):
        view = self.env.ref("product.product_normal_form_view")
        arch = self.env["product.product"].get_view(view_id=view.id, view_type="form")[
            "arch"
        ]
        root = etree.fromstring(arch.encode())
        for name in ("action_view_web_versions", "action_create_web_version"):
            self.assertTrue(root.xpath(f"//button[@name='{name}']"))
