// Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
// License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import configuratorTourUtils from "@sale/js/tours/product_configurator_tour_utils";
import {registry} from "@web/core/registry";
import {
    UOM_CHOICE,
    assertUoms,
    selectColor,
} from "@sale_product_packaging_variant/../tests/tours/tour_utils.esm";
import websiteConfiguratorTourUtils from "@website_sale/js/tours/product_configurator_tour_utils";

registry
    .category("web_tour.tours")
    .add("website_sale_product_packaging_variant_configurator", {
        steps: () => [
            {
                content: "Add the sofa to the cart, which opens the configurator",
                trigger: '.oe_product_cart:contains("Sofa")',
                run: "hover && click .o_wsale_product_btn_primary",
            },
            assertUoms(["Units", "Dozens"], "Units"),
            configuratorTourUtils.setProductUoM("Sofa", "Dozens"),
            configuratorTourUtils.assertProductPrice("Sofa", "120.00"),
            websiteConfiguratorTourUtils.assertProductStrikethroughPrice(
                "Sofa",
                "240.00"
            ),
            selectColor("blue"),
            {
                content: "The blue sofa has no packaging: no unit choice",
                trigger: `
                    ${configuratorTourUtils.productSelector("Sofa")}:contains("blue"):not(:has(${UOM_CHOICE}))
                `,
            },
            configuratorTourUtils.assertProductPrice("Sofa", "10.00"),
            websiteConfiguratorTourUtils.assertProductStrikethroughPrice(
                "Sofa",
                "20.00"
            ),
            selectColor("green"),
            assertUoms(["Units", "Pack of 6"], "Units"),
        ],
    });
