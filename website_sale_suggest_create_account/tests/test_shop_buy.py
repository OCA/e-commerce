# Copyright (C) 2020 Alexandre Díaz - Tecnativa S.L.
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl.html).
import odoo.tests
from odoo.tests import new_test_user

from odoo.addons.base.tests.common import DISABLED_MAIL_CONTEXT


@odoo.tests.tagged("post_install", "-at_install")
class TestUi(odoo.tests.HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, **DISABLED_MAIL_CONTEXT))
        cls.env["product.template"].create(
            {
                "name": "Suggest Account Product",
                "type": "consu",
                "sale_ok": True,
                "website_published": True,
                "list_price": 100.0,
            }
        )
        portal_user = new_test_user(
            cls.env,
            login="suggest_portal",
            password="suggest_portal",
            groups="base.group_portal",
            name="Suggest Portal",
        )
        # Ensure that 'vat' is not empty for compatibility with
        # website_sale_vat_required module
        portal_user.partner_id.write(
            {
                "email": "suggest_portal@example.com",
                "phone": "+32 470 12 34 56",
                "street": "Rue de la Loi 16",
                "city": "Brussels",
                "zip": "1000",
                "country_id": cls.env.ref("base.be").id,
                "vat": "BE0477472701",
            }
        )

    def test_01_shop_buy(self):
        current_website = self.env["website"].get_current_website()
        current_website.write(
            {"account_on_checkout": "disabled", "auth_signup_uninvited": "b2c"}
        )
        self.env.ref(
            "website_sale_suggest_create_account.navigation_buttons"
        ).active = True
        self.start_tour("/shop", "shop_buy_checkout_suggest_account_website")
