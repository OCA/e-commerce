// Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
// License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import {registry} from "@web/core/registry";

function selectValue(attribute, value) {
    return {
        content: `Select ${attribute} ${value}`,
        trigger: `input.js_variant_change[data-attribute-name="${attribute}"][data-value-name="${value}"]`,
        run: "click",
    };
}

function selectColor(color) {
    return selectValue("Color", color);
}

const NO_UNIT_CHOICE = {
    content: "No unit choice",
    trigger: '.js_add_cart_variants.d-none:has(input[name="uom_id"]):not(:visible)',
};

function checkUnits(content, trigger, visibleUnits, selectedUnit) {
    return {
        content,
        trigger,
        run() {
            const pills = [...document.querySelectorAll("li.o_variant_pills")].filter(
                (pill) => pill.querySelector('input[name="uom_id"]')
            );
            const visible = pills
                .filter((pill) => !pill.classList.contains("d-none"))
                .map((pill) => pill.innerText.trim());
            if (JSON.stringify(visible) !== JSON.stringify(visibleUnits)) {
                throw new Error(`Expected units ${visibleUnits}, got ${visible}`);
            }
            const selected = pills.find((pill) => pill.querySelector("input").checked);
            if (selected?.innerText.trim() !== selectedUnit) {
                throw new Error(`Expected ${selectedUnit} selected`);
            }
        },
    };
}

registry.category("web_tour.tours").add("website_sale_product_packaging_variant", {
    steps: () => [
        checkUnits(
            "The red sofa offers its dozen",
            // The page renders the packagings of the red sofa only
            'li.o_variant_pills:has(input[name="uom_id"]):contains("Pack of 6"):not(:visible)',
            ["Units", "Dozens"],
            "Units"
        ),
        {
            content: "Select the dozen",
            trigger: 'li.o_variant_pills:has(input[name="uom_id"]):contains("Dozens")',
            run: "click",
        },
        {
            trigger:
                'li.o_variant_pills.active:has(input[name="uom_id"]):contains("Dozens")',
        },
        selectColor("blue"),
        NO_UNIT_CHOICE,
        selectColor("green"),
        checkUnits(
            "The green sofa only offers its pack of 6, back to units",
            'li.o_variant_pills:has(input[name="uom_id"]):contains("Pack of 6")',
            ["Units", "Pack of 6"],
            "Units"
        ),
        {
            content: "Select the pack of 6",
            trigger:
                'li.o_variant_pills:has(input[name="uom_id"]):contains("Pack of 6")',
            run: "click",
        },
        {
            content: "Add to cart",
            trigger: "#product_detail form #add_to_cart",
            run: "click",
        },
        {
            content: "The green sofa is in the cart",
            trigger: ".my_cart_quantity:contains(1)",
        },
    ],
});

registry
    .category("web_tour.tours")
    .add("website_sale_product_packaging_variant_dynamic", {
        steps: () => [
            checkUnits(
                "The A table offers the shared pack of 6",
                '.js_add_cart_variants:has(input[name="uom_id"]):visible',
                ["Units", "Pack of 6"],
                "Units"
            ),
            selectValue("Size", "B"),
            checkUnits(
                "The B table also offers its dozen",
                'li.o_variant_pills:has(input[name="uom_id"]):contains("Dozens"):visible',
                ["Units", "Pack of 6", "Dozens"],
                "Units"
            ),
            selectValue("Size", "C"),
            checkUnits(
                "The C table, not created yet, offers the shared pack of 6",
                'li.o_variant_pills:has(input[name="uom_id"]):contains("Dozens"):not(:visible)',
                ["Units", "Pack of 6"],
                "Units"
            ),
        ],
    });
