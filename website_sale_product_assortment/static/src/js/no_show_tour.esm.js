/* Copyright 2024 Tecnativa - Carlos Roca
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html) */

import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("test_assortment_with_no_show", {
    url: "/shop",
    steps: () => [
        {
            content: "The shop shows products",
            trigger: "#products_grid .oe_product_cart",
        },
        {
            content: "The product excluded by the assortment is not shown",
            trigger:
                "#products_grid:not(:has(.oe_product_cart:contains(Test Product 1)))",
        },
    ],
});
