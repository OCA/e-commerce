import * as tourUtils from "@website_sale/js/tours/tour_utils";
import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("shop_buy_checkout_suggest_account_website", {
    url: "/shop",
    steps: () => [
        // Shop Page
        ...tourUtils.searchProduct("Suggest Account Product", {select: true}),
        {
            trigger: "#product_detail form #add_to_cart",
            run: "click",
        },
        tourUtils.goToCart(),
        // Cart page
        {
            content: "Process Checkout is not highlighted",
            trigger: "a[name='website_sale_main_button'].btn-secondary",
        },
        {
            trigger: "a.btn-primary[href='/web/login?redirect=/shop/checkout']",
            run: "click",
            expectUnloadPage: true,
        },
        // Login Page
        {
            trigger: "#login",
            run: "edit suggest_portal",
        },
        {
            trigger: "#password",
            run: "edit suggest_portal",
        },
        {
            trigger: "form.oe_login_form button[type='submit']",
            run: "click",
            expectUnloadPage: true,
        },
        // Checkout Page
        {
            content: "Process Checkout is highlighted once logged in",
            trigger: "a[name='website_sale_main_button'].btn-primary",
        },
        tourUtils.confirmOrder(),
        {
            trigger: "#payment_method",
        },
        // The End
    ],
});
