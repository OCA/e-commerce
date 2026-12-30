# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json
from datetime import datetime
from urllib.parse import quote_plus, urlparse

from freezegun import freeze_time
from lxml import html

from odoo.tests import HttpCase, new_test_user, tagged

from odoo.addons.base.tests.common import DISABLED_MAIL_CONTEXT
from odoo.addons.http_routing.models.ir_http import slug

TERMS = "<p>Orders placed before noon ship the same day.</p>"


@tagged("post_install", "-at_install")
class TestTermsGate(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, **DISABLED_MAIL_CONTEXT))
        cls.website = cls.env["website"].get_current_website()
        cls.website.terms_acceptance_required = True
        cls.company = cls.website.company_id
        with freeze_time("2026-01-01 08:00:00"):
            cls.company.write({"terms_type": "html", "invoice_terms_html": TERMS})
        cls.env["ir.config_parameter"].set_param("account.use_invoice_terms", True)
        cls.category = cls.env["product.public.category"].create({"name": "Breads"})
        cls.product = cls.env["product.product"].create(
            {"name": "Baguette", "sale_ok": True, "website_published": True}
        )
        cls.portal_user = new_test_user(
            cls.env, login="terms_portal", groups="base.group_portal"
        )
        cls.internal_user = new_test_user(
            cls.env, login="terms_internal", groups="base.group_user"
        )

    def _get_page(self, url):
        response = self.url_open(url, allow_redirects=False)
        self.assertEqual(response.status_code, 200, url)
        return html.fromstring(response.content)

    def _get_modal_form(self, page):
        forms = page.xpath("//form[@action='/terms/accept']")
        return forms[0] if forms else None

    def _get_terms_modal(self, page):
        return self._get_modal_form(page).xpath("ancestor::div[hasclass('modal')]")[0]

    def _assert_redirects_to_shop(self, response):
        self.assertEqual(response.status_code, 303, response.url)
        self.assertEqual(urlparse(response.headers["Location"]).path, "/shop")

    def _portal_order_lines(self):
        return self.env["sale.order.line"].search(
            [("order_partner_id", "=", self.portal_user.partner_id.id)]
        )

    def test_shop_shows_terms_modal(self):
        self.authenticate("terms_portal", "terms_portal")
        category_url = "/shop/category/%s" % slug(self.category)
        for url in ("/shop", "/shop/page/2", category_url):
            page = self._get_page(url)
            modal = self._get_terms_modal(page)
            self.assertEqual(
                modal.xpath(".//h4")[0].text_content(), "Terms and Conditions"
            )
            self.assertIn(
                "Orders placed before noon ship the same day.",
                modal.xpath(".//div[hasclass('modal-body')]")[0].text_content(),
            )
            form = self._get_modal_form(page)
            self.assertEqual(form.get("method"), "post")
            self.assertTrue(form.xpath(".//input[@name='csrf_token']/@value"))
            self.assertEqual(form.xpath(".//input[@name='redirect']/@value"), [url])
            self.assertEqual(
                form.xpath(".//input[@name='terms_version']/@value"),
                ["2026-01-01 08:00:00"],
            )
            self.assertEqual(form.xpath(".//button")[0].text_content(), "I AGREE")
            self.assertEqual(
                modal.xpath(".//a[hasclass('btn')]")[0].text_content(), "I DISAGREE"
            )

    def test_accept_stores_date_and_unblocks(self):
        self.authenticate("terms_portal", "terms_portal")
        category_url = "/shop/category/%s" % slug(self.category)
        form = self._get_modal_form(self._get_page(category_url))
        token = form.xpath(".//input[@name='csrf_token']/@value")[0]
        version = form.xpath(".//input[@name='terms_version']/@value")[0]
        with freeze_time("2026-01-15 10:00:00"):
            response = self.url_open(
                "/terms/accept",
                data={
                    "csrf_token": token,
                    "redirect": category_url,
                    "terms_version": version,
                },
                allow_redirects=False,
            )
        self.assertEqual(response.status_code, 303)
        self.assertEqual(urlparse(response.headers["Location"]).path, category_url)
        partner = self.portal_user.partner_id
        self.assertEqual(partner.terms_accepted_date, datetime(2026, 1, 15, 10))
        self.assertEqual(partner.terms_accepted_company_id, self.company)
        self.assertEqual(partner.terms_accepted_update_date, datetime(2026, 1, 1, 8))
        self.assertIsNone(self._get_modal_form(self._get_page("/shop")))
        self._get_page("/shop/cart")

    def test_accept_outdated_terms_not_recorded(self):
        self.authenticate("terms_portal", "terms_portal")
        form = self._get_modal_form(self._get_page("/shop"))
        token = form.xpath(".//input[@name='csrf_token']/@value")[0]
        version = form.xpath(".//input[@name='terms_version']/@value")[0]
        with freeze_time("2026-01-10 09:00:00"):
            self.company.invoice_terms_html = "<p>Orders ship the next day.</p>"
        with freeze_time("2026-01-15 10:00:00"):
            response = self.url_open(
                "/terms/accept",
                data={
                    "csrf_token": token,
                    "redirect": "/shop",
                    "terms_version": version,
                },
                allow_redirects=False,
            )
        self._assert_redirects_to_shop(response)
        self.assertFalse(self.portal_user.partner_id.terms_accepted_date)
        page = self._get_page("/shop")
        self.assertIn(
            "Orders ship the next day.",
            self._get_terms_modal(page)
            .xpath(".//div[hasclass('modal-body')]")[0]
            .text_content(),
        )
        self.assertEqual(
            self._get_modal_form(page).xpath(".//input[@name='terms_version']/@value"),
            ["2026-01-10 09:00:00"],
        )

    def test_acceptance_of_other_company_not_valid(self):
        other_company = self.env["res.company"].create({"name": "Other Bakery"})
        # Same version as the terms of the website's company.
        with freeze_time("2026-01-01 08:00:00"):
            other_company.write(
                {"terms_type": "html", "invoice_terms_html": "<p>Other terms</p>"}
            )
        self.assertEqual(
            other_company.terms_update_date, self.company.terms_update_date
        )
        with freeze_time("2026-01-15 10:00:00"):
            self.portal_user.partner_id._accept_terms(other_company)
        self.authenticate("terms_portal", "terms_portal")
        self.assertIsNotNone(self._get_modal_form(self._get_page("/shop")))
        self._assert_redirects_to_shop(
            self.url_open("/shop/cart", allow_redirects=False)
        )

    def test_pending_user_blocked_outside_listing(self):
        self.authenticate("terms_portal", "terms_portal")
        form = self._get_modal_form(self._get_page("/shop"))
        token = form.xpath(".//input[@name='csrf_token']/@value")[0]
        for url in (
            "/shop/cart",
            "/shop/%s" % slug(self.product.product_tmpl_id),
            "/shop/checkout",
            "/shop/confirm_order",
            "/shop/payment",
        ):
            self._assert_redirects_to_shop(self.url_open(url, allow_redirects=False))
        response = self.url_open(
            "/shop/cart/update",
            data={
                "csrf_token": token,
                "product_id": self.product.id,
                "add_qty": 1,
            },
            allow_redirects=False,
        )
        self._assert_redirects_to_shop(response)
        response = self.url_open(
            "/shop/cart/update_json",
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": {"product_id": self.product.id, "add_qty": 1},
                }
            ),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 200)
        error = response.json()["error"]
        self.assertEqual(error["data"]["name"], "odoo.exceptions.UserError")
        self.assertEqual(
            error["data"]["message"],
            "Accept the terms and conditions to continue shopping.",
        )
        self.assertFalse(self._portal_order_lines())

    def test_accept_redirect_stays_local(self):
        self.authenticate("terms_portal", "terms_portal")
        form = self._get_modal_form(self._get_page("/shop"))
        token = form.xpath(".//input[@name='csrf_token']/@value")[0]
        response = self.url_open(
            "/terms/accept",
            data={"csrf_token": token, "redirect": "https://example.com/x"},
            allow_redirects=False,
        )
        location = urlparse(response.headers["Location"])
        self.assertIn(location.netloc, ("", urlparse(self.base_url()).netloc))
        self.assertEqual(location.path, "/x")

    def test_disagree_link_logs_out(self):
        self.authenticate("terms_portal", "terms_portal")
        page = self._get_page("/shop")
        link = self._get_terms_modal(page).xpath(".//a[hasclass('btn')]")[0]
        self.assertEqual(
            link.get("href"),
            "/web/session/logout?redirect=%s"
            % quote_plus("/web/login?redirect=%s" % quote_plus("/shop")),
        )
        response = self.url_open(link.get("href"))
        self.assertEqual(urlparse(response.url).path, "/web/login")
        response = self.url_open("/my", allow_redirects=False)
        self.assertEqual(urlparse(response.headers["Location"]).path, "/web/login")

    def test_internal_user_not_asked(self):
        self.authenticate("terms_internal", "terms_internal")
        self.assertIsNone(self._get_modal_form(self._get_page("/shop")))
        self._get_page("/shop/cart")

    def test_no_modal_when_not_required(self):
        self.website.terms_acceptance_required = False
        self.authenticate("terms_portal", "terms_portal")
        self.assertIsNone(self._get_modal_form(self._get_page("/shop")))
        self._get_page("/shop/cart")

    def test_no_modal_when_terms_disabled(self):
        self.env["ir.config_parameter"].set_param("account.use_invoice_terms", False)
        self.authenticate("terms_portal", "terms_portal")
        self.assertIsNone(self._get_modal_form(self._get_page("/shop")))
        self._get_page("/shop/cart")

    def test_no_modal_with_plain_terms(self):
        self.company.terms_type = "plain"
        self.authenticate("terms_portal", "terms_portal")
        self.assertIsNone(self._get_modal_form(self._get_page("/shop")))
        self._get_page("/shop/cart")

    def test_no_modal_with_empty_terms(self):
        self.company.invoice_terms_html = "<p><br></p>"
        self.authenticate("terms_portal", "terms_portal")
        self.assertIsNone(self._get_modal_form(self._get_page("/shop")))
        self._get_page("/shop/cart")

    def test_public_user_unchanged(self):
        self.assertIsNone(self._get_modal_form(self._get_page("/shop")))
        self._get_page("/shop/cart")
