# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import difflib
import json

from lxml import etree

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.website_sale.tests.common import MockRequest


def _make_page(env, website, key, name, url, arch=None):
    view = env["ir.ui.view"].create(
        {
            "name": key,
            "type": "qweb",
            "key": key,
            "arch_db": arch
            or (
                f'<t name="Test" t-name="{key}">'
                f'<t t-call="website.layout"><main>Hello {name}</main></t>'
                "</t>"
            ),
            "website_id": website.id,
        }
    )
    page = env["website.page"].create(
        {
            "name": name,
            "url": url,
            "website_id": website.id,
            "view_id": view.id,
            "website_published": True,
        }
    )
    return page, view


@tagged("post_install", "-at_install")
class TestProductVersionActions(TransactionCase):
    """Product version actions: content editing, draft save, capture."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.website = cls.env.ref("website.default_website")
        cls.product = cls.env["product.template"].create(
            {
                "name": "Actions Product",
                "is_published": True,
                "sale_ok": True,
                "website_id": cls.website.id,
                "website_description": "<p>Actions long</p>",
                "description_ecommerce": "<p>Actions short</p>",
            }
        )

    def _draft(self):
        return self.env["website.page.version"].capture_product_snapshot(
            self.product, name="actions draft"
        )

    def test_action_deactivate_archives_design(self):
        """Deactivating a published product version archives its design."""
        version = self._draft()
        version.action_activate()
        self.assertTrue(version.design_id.is_design_active)
        version.action_deactivate()
        self.assertFalse(version.design_id.is_design_active)
        self.assertEqual(version.design_id.state, "archived")

    def test_action_edit_product_content(self):
        """The content edit action opens the product URL in the builder."""
        version = self._draft()
        action = version.action_edit_product_content()
        self.assertIn(f"wpv_version_id%3D{version.id}", action["url"])

    def test_action_edit_archived_product_rejected(self):
        version = self._draft()
        version.action_archive()
        with self.assertRaises(UserError):
            version.action_edit_product_content()

    def test_activate_archived_product_version_raises(self):
        version = self._draft()
        version.write({"state": "archived"})
        with self.assertRaises(UserError):
            version.action_activate()

    def test_capture_published_product_version_rejected(self):
        version = self._draft()
        version.action_activate()
        with self.assertRaises(UserError):
            version.action_capture_snapshot()

    def test_action_edit_product_content_rejects_page_version(self):
        """Page versions cannot open the product content editor."""
        page, _ = _make_page(
            self.env,
            self.website,
            "website_page_versioning.test_pva_page",
            "PVA Page",
            "/website_page_versioning_pva_page",
        )
        version = self.env["website.page.version"].capture_snapshot(page)
        with self.assertRaises(UserError):
            version.action_edit_product_content()

    def test_action_capture_snapshot_product(self):
        """Recapturing refreshes the snapshot from the live product."""
        version = self._draft()
        self.product.write({"description_ecommerce": "<p>New short</p>"})
        version.action_capture_snapshot()
        data = json.loads(version.product_snapshot)
        self.assertIn(
            "New short", data["html"]["description_ecommerce"].get("en_US", "")
        )

    def test_product_capture_snapshot_respects_state(self):
        version = self._draft()
        for state in ("draft", "scheduled", "published", "archived"):
            with self.subTest(state=state):
                version.state = state
                if state in ("draft", "scheduled"):
                    self.assertTrue(version.action_capture_snapshot())
                else:
                    with self.assertRaises(UserError):
                        version.action_capture_snapshot()

    def test_technical_snapshots_do_not_use_ace(self):
        for model, field_names in (
            ("website.page.version", ("arch_db_snapshot", "product_snapshot")),
            ("product.design", ("backup_product_snapshot",)),
        ):
            arch = self.env[model].get_view(view_type="form")["arch"]
            root = etree.fromstring(arch.encode())
            for name in field_names:
                nodes = root.xpath(f"//field[@name='{name}']")
                self.assertTrue(nodes)
                self.assertTrue(all(node.get("widget") != "ace" for node in nodes))

    def test_prepare_product_content_view(self):
        """The builder gets a dedicated view for the product content."""
        version = self._draft()
        view = version._prepare_product_content_view()
        self.assertTrue(view)
        self.assertEqual(view.key, version._product_content_view_key())
        arch = view.with_context(lang="en_US").arch_db
        self.assertIn(f'data-oe-id="{view.id}"', arch)
        self.assertIn("container oe_structure", arch)
        self.assertIn('data-oe-field="arch"', arch)

    def test_unlink_removes_product_content_view(self):
        version = self._draft()
        view = version._prepare_product_content_view()
        version.unlink()
        self.assertFalse(view.exists())

    def test_save_product_content_view_updates_snapshot(self):
        """Saving the dedicated view recaptures the product content."""
        version = self._draft()
        view = version._prepare_product_content_view()
        body = (
            '<div class="container oe_structure" data-oe-model="ir.ui.view" '
            f'data-oe-id="{view.id}" data-oe-field="arch" '
            'data-oe-xpath="/t/div" data-oe-type="html">'
            "<p>BUILDER-BODY</p></div>"
        )
        lang = self.website.default_lang_id.code
        view.with_context(website_id=self.website.id, lang=lang).save(
            body, xpath="/t/div"
        )
        data = json.loads(version.product_snapshot)
        self.assertIn("BUILDER-BODY", data["html"]["pdp_body"].get(lang, ""))

    def test_save_product_content_view_recaptures_website_copy(self):
        version = self._draft()
        view = version._prepare_product_content_view()
        specific = self.env["ir.ui.view"].create(
            {
                "name": view.name,
                "type": "qweb",
                "key": view.key,
                "arch_db": view.with_context(lang="en_US").arch_db,
                "website_id": self.website.id,
            }
        )
        body = '<div class="container oe_structure"><p>SITE COPY</p></div>'
        with MockRequest(self.env, website=self.website):
            view.with_context(lang="en_US").save(body, xpath="/t/div")
        self.assertIn("SITE COPY", specific.with_context(lang="en_US").arch_db)
        data = json.loads(version.product_snapshot)
        self.assertIn("SITE COPY", data["html"]["pdp_body"]["en_US"])

    def test_save_product_content_view_respects_state(self):
        for state in ("draft", "scheduled", "published", "archived"):
            with self.subTest(state=state):
                version = self._draft()
                view = version._prepare_product_content_view()
                version.state = state
                before = version.product_snapshot
                before_arch = view.arch_db
                body = '<div class="container oe_structure"><p>BUILDER CHANGE</p></div>'
                if state in ("draft", "scheduled"):
                    view.with_context(lang="en_US").save(body, xpath="/t/div")
                    self.assertIn("BUILDER CHANGE", version.product_snapshot)
                else:
                    with self.assertRaises(UserError):
                        view.with_context(lang="en_US").save(body, xpath="/t/div")
                    with self.assertRaises(UserError):
                        version._update_product_content_from_view(view)
                    self.assertEqual(version.product_snapshot, before)
                    self.assertEqual(view.arch_db, before_arch)

    def test_restore_rejects_unexpected_scalar_fields(self):
        version = self._draft()
        data = json.loads(version.product_snapshot)
        data["html"]["name"]["en_US"] = "Unexpected product name"
        data["scalar"]["sale_ok"] = False
        version.product_snapshot = json.dumps(data)
        original_name = self.product.name
        with self.assertRaises(UserError):
            version._restore_snapshot_into_product(self.product.sudo())
        self.assertEqual(self.product.name, original_name)
        self.assertTrue(self.product.sale_ok)

    def test_activation_rejects_unexpected_scalar_fields_before_changes(self):
        version = self._draft()
        data = json.loads(version.product_snapshot)
        data["scalar"]["sale_ok"] = False
        version.product_snapshot = json.dumps(data)
        with self.assertRaises(UserError):
            version.action_activate()
        self.assertTrue(self.product.sale_ok)
        self.assertFalse(version.design_id)

    def test_activate_product_without_snapshot_raises(self):
        """A product version with an empty snapshot cannot be activated."""
        version = self._draft()
        self.env.cr.execute(
            "UPDATE website_page_version SET product_snapshot = '' WHERE id = %s",
            (version.id,),
        )
        version.invalidate_recordset(["product_snapshot"])
        with self.assertRaises(UserError):
            version._activate_product_version()

    def test_snapshot_parsing_tolerates_corruption(self):
        """A corrupted snapshot parses as an empty dict."""
        version = self._draft()
        self.env.cr.execute(
            "UPDATE website_page_version SET product_snapshot = '{bad' WHERE id = %s",
            (version.id,),
        )
        version.invalidate_recordset(["product_snapshot"])
        self.assertEqual(version._product_content_snapshot(), {})

    def test_restore_gallery_shrink_and_attribute_create(self):
        """Restoring removes extra images and creates missing lines."""
        attr = self.env["product.attribute"].create(
            {"name": "Restore Color", "value_ids": [(0, 0, {"name": "R"})]}
        )
        self.env["product.template.attribute.line"].create(
            {
                "product_tmpl_id": self.product.id,
                "attribute_id": attr.id,
                "value_ids": [(6, 0, attr.value_ids.ids)],
            }
        )
        for index in range(3):
            self.env["product.image"].create(
                {
                    "product_tmpl_id": self.product.id,
                    "name": f"old-{index}",
                    "sequence": index,
                }
            )
        other_attr = self.env["product.attribute"].create(
            {"name": "Restore Size", "value_ids": [(0, 0, {"name": "L"})]}
        )
        version = self._draft()
        data = json.loads(version.product_snapshot)
        data["gallery"] = [
            {"image_1920": None, "name": "kept", "sequence": 0},
        ]
        data["attribute_line_ids"] = [
            {
                "attribute_id": attr.id,
                "value_ids": attr.value_ids.ids,
                "sequence": 0,
            },
            {
                "attribute_id": other_attr.id,
                "value_ids": other_attr.value_ids.ids,
                "sequence": 1,
            },
            {"attribute_id": False, "value_ids": [], "sequence": 2},
        ]
        version.write({"product_snapshot": json.dumps(data)})
        version._restore_snapshot_into_product(self.product)
        names = self.product.product_template_image_ids.sorted("sequence").mapped(
            "name"
        )
        self.assertEqual(names, ["kept"])
        self.assertEqual(len(self.product.attribute_line_ids), 2)

    def test_restore_rejects_missing_attribute(self):
        """A snapshot referencing a deleted attribute fails clearly."""
        version = self._draft()
        data = json.loads(version.product_snapshot)
        data["attribute_line_ids"] = [
            {"attribute_id": 9999999, "value_ids": [], "sequence": 0}
        ]
        version.write({"product_snapshot": json.dumps(data)})
        with self.assertRaises(UserError):
            version._restore_snapshot_into_product(self.product)

    def test_restore_main_image_and_compare_payload_lengths(self):
        """The main image is restored and counts are part of the diff."""
        version = self._draft()
        data = json.loads(version.product_snapshot)
        data["image_1920"] = (
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
        )
        data["gallery"] = [
            {"image_1920": None, "name": "g1", "sequence": 0},
            {"image_1920": None, "name": "g2", "sequence": 1},
        ]
        attr = self.env["product.attribute"].create(
            {"name": "Payload Color", "value_ids": [(0, 0, {"name": "PC"})]}
        )
        data["attribute_line_ids"] = [
            {"attribute_id": attr.id, "value_ids": attr.value_ids.ids}
        ]
        version.write({"product_snapshot": json.dumps(data)})
        version._restore_snapshot_into_product(self.product)
        self.assertEqual(self.product.image_1920.decode(), data["image_1920"])
        payload = json.loads(
            version._compare_payload(json.loads(version.product_snapshot), "en_US")
        )
        self.assertEqual(len(payload["gallery"]), 2)
        self.assertEqual(
            payload["attribute_line_ids"],
            [{"attribute": "Payload Color", "values": ["PC"]}],
        )

    def test_preview_content_empty_snapshot(self):
        """An empty snapshot yields an empty preview content dict."""
        version = self._draft()
        self.env.cr.execute(
            "UPDATE website_page_version SET product_snapshot = '' WHERE id = %s",
            (version.id,),
        )
        version.invalidate_recordset(["product_snapshot"])
        self.assertEqual(version._get_preview_content("en_US"), {})

    def test_product_diff_with_published(self):
        """The unified diff covers product versions."""
        version = self._draft()
        self.product.write({"description_ecommerce": "<p>Live</p>"})
        archs = version.get_compare_archs("en_US")
        diff = version._get_diff_with_published("en_US")
        self.assertIn("--- published", diff)
        self.assertEqual(
            diff,
            "\n".join(
                difflib.unified_diff(
                    archs["published"].splitlines(),
                    archs["draft"].splitlines(),
                    fromfile="published",
                    tofile=version.name or "version",
                    lineterm="",
                )
            ),
        )

    def test_extract_container_body(self):
        """The content view extractor keeps nested content."""
        model = self.env["website.page.version"]
        html = (
            '<t t-name="content"><div class="container">'
            '<p>INNER</p><div class="row"><p>ROW</p></div><p>AFTER</p>'
            "</div></t>"
        )
        body = model._extract_container_body(html)
        self.assertIn("INNER", body)
        self.assertIn("ROW", body)
        self.assertIn("AFTER", body)

    def test_check_target_page_without_page(self):
        """A page version without a page is rejected."""
        with self.assertRaises(UserError):
            self.env["website.page.version"].create(
                {"name": "No page", "target_type": "page"}
            )

    def test_check_target_product_without_product(self):
        """A product version without a product is rejected."""
        with self.assertRaises(UserError):
            self.env["website.page.version"].create(
                {"name": "No product", "target_type": "product"}
            )
