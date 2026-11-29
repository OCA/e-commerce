# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import datetime

from freezegun import freeze_time
from lxml import etree

from odoo.addons.base.tests.common import BaseCommon


class TestTermsAcceptance(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env["res.company"].create(
            {"name": "Terms Company", "terms_type": "plain"}
        )
        cls.website = cls.env["website"].create(
            {"name": "Terms Website", "company_id": cls.company.id}
        )
        cls.partner = cls.partner.with_context(website_id=cls.website.id)

    def _terms_accepted(self):
        self.partner.invalidate_recordset(["terms_accepted"])
        return self.partner.terms_accepted

    @freeze_time("2026-01-15 10:00:00")
    def test_terms_write_updates_date(self):
        self.company.invoice_terms_html = "<p>Terms</p>"
        self.assertEqual(self.company.terms_update_date, datetime(2026, 1, 15, 10))

    def test_terms_write_in_other_language_updates_date(self):
        self.env["res.lang"]._activate_lang("es_ES")
        with freeze_time("2026-01-15 10:00:00"):
            spanish_company = self.company.with_context(lang="es_ES")
            spanish_company.invoice_terms_html = "<p>Términos</p>"
        self.assertEqual(self.company.terms_update_date, datetime(2026, 1, 15, 10))

    def test_translation_dialog_updates_date(self):
        self.env["res.lang"]._activate_lang("es_ES")
        with freeze_time("2026-01-15 10:00:00"):
            self.company.update_field_translations(
                "invoice_terms_html", {"es_ES": "<p>Términos</p>"}
            )
        self.assertEqual(self.company.terms_update_date, datetime(2026, 1, 15, 10))

    def test_other_writes_keep_date(self):
        self.company.terms_type = "html"
        self.assertTrue(self.company.invoice_terms_html)
        self.assertFalse(self.company.terms_update_date)
        with freeze_time("2026-01-15 10:00:00"):
            self.company.invoice_terms_html = "<p>Terms</p>"
        with freeze_time("2026-02-01 08:00:00"):
            self.company.write({"phone": "+1 555 0100", "terms_type": "plain"})
            self.company.terms_type = "html"
        self.assertEqual(self.company.terms_update_date, datetime(2026, 1, 15, 10))

    def test_not_accepted_without_date(self):
        self.assertFalse(self._terms_accepted())

    def test_accepted_when_terms_never_updated(self):
        self.partner.terms_accepted_date = datetime(2026, 1, 15, 10)
        self.assertTrue(self._terms_accepted())

    def test_acceptance_older_than_terms(self):
        self.partner.terms_accepted_date = datetime(2026, 1, 10, 9)
        with freeze_time("2026-01-15 10:00:00"):
            self.company.invoice_terms_html = "<p>New terms</p>"
        self.assertFalse(self._terms_accepted())
        self.partner.terms_accepted_date = datetime(2026, 1, 15, 10)
        self.assertTrue(self._terms_accepted())
        self.partner.terms_accepted_date = datetime(2026, 1, 20, 12)
        self.assertTrue(self._terms_accepted())

    def test_backend_views_expose_fields(self):
        partner_arch = etree.fromstring(
            self.env["res.partner"].get_view(self.env.ref("base.view_partner_form").id)[
                "arch"
            ]
        )
        sale_group = partner_arch.xpath("//group[@name='sale']")[0]
        self.assertTrue(sale_group.xpath("field[@name='terms_accepted']"))
        date_node = sale_group.xpath("field[@name='terms_accepted_date']")[0]
        self.assertEqual(date_node.get("readonly"), "1")

        settings_arch = etree.fromstring(
            self.env["res.config.settings"].get_view(
                self.env.ref("base.res_config_settings_view_form").id
            )["arch"]
        )
        block = settings_arch.xpath("//div[@name='terms_update_date']")[0]
        self.assertEqual(block.get("invisible"), "terms_type != 'html'")
        self.assertTrue(
            block.getprevious().xpath("button[@name='action_update_terms']")
        )
        settings_node = block.xpath("field[@name='terms_update_date']")[0]
        self.assertEqual(settings_node.get("readonly"), "1")
        self.assertIn(
            "accept them again in the shop",
            block.xpath("div[contains(@class, 'text-muted')]")[0].text,
        )
        self.assertTrue(
            settings_arch.xpath(
                "//block[@id='website_shop_checkout']"
                "//field[@name='terms_acceptance_required']"
            )
        )
        settings_field = self.env["res.config.settings"]._fields["terms_update_date"]
        self.assertEqual(settings_field.string, "Terms Updated On")
        self.assertTrue(settings_field.help)
        partner_fields = self.env["res.partner"]._fields
        self.assertEqual(partner_fields["terms_accepted"].string, "Terms Accepted")
        self.assertEqual(
            partner_fields["terms_accepted_date"].string, "Terms Accepted On"
        )
