/* Copyright 2024 Tecnativa - Carlos Roca
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html) */

import * as tourUtils from "@website_sale/js/tours/tour_utils";
import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("test_assortment_with_no_purchase", {
    url: "/shop",
    steps: () => [
        {
            content: "The product tile shows the assortment message",
            trigger:
                ".oe_product_cart:contains(Test Product 1) .product_price .text-danger:has([data-icon='warning'])",
        },
        ...tourUtils.goToProductPage({productName: "Test Product 1", search: false}),
        {
            content: "The product page shows the assortment message",
            trigger: "#product_option_block .text-danger:has([data-icon='warning'])",
        },
        {
            content: "The add to cart button is disabled",
            trigger: "#add_to_cart_wrap button[name='add_to_cart']:disabled",
        },
        {
            content: "The assortment information is shown",
            trigger: "#product_full_assortment_description span[name='testing']",
        },
    ],
});
