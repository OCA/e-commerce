/* Copyright 2024 Tecnativa - Carlos Roca
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html) */

import * as tourUtils from "@website_sale/js/tours/tour_utils";
import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("test_assortment_with_no_restriction", {
    url: "/shop",
    steps: () => [
        {
            content: "The product is not flagged as unavailable",
            trigger:
                ".oe_product_cart:contains(Test Product 1):not(:has([id^='message_unavailable_']))",
        },
        ...tourUtils.addToCart({
            productName: "Test Product 1",
            search: false,
            expectUnloadPage: true,
        }),
        tourUtils.goToCart(),
        ...tourUtils.assertCartContains({productName: "Test Product 1"}),
    ],
});
