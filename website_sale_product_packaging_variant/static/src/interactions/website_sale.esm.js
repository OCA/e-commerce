// Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
// License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import {WebsiteSale} from "@website_sale/interactions/website_sale";
import {patch} from "@web/core/utils/patch";

const ACTIVE_PILL_CLASSES = [
    "active",
    "border-primary",
    "text-primary-emphasis",
    "bg-primary-subtle",
];

patch(WebsiteSale.prototype, {
    /**
     * Only show the packagings of the selected variant.
     *
     * The page renders the packagings of all the variants, already hiding
     * the ones the variant it opens on doesn't have. Hide the ones the
     * selected variant doesn't have, and the whole block when only its base
     * unit is left. Select the unit the server priced the variant in, which is its
     * base unit when it doesn't have the selected packaging. A combination
     * without a variant yet offers the packagings shared by the product, which
     * the variant gets when it is created.
     *
     * @override
     */
    _onChangeCombination(ev, parent, combination) {
        super._onChangeCombination(...arguments);
        const inputs = [...parent.querySelectorAll('input[name="uom_id"]')];
        if (!inputs.length) {
            return;
        }
        const uomIds = inputs.map((input) => parseInt(input.value, 10));
        const availableUomIds = combination.available_uom_ids || uomIds;
        const selectedUomId =
            combination.uom_id || uomIds[inputs.findIndex((input) => input.checked)];
        inputs.forEach((input, index) => {
            const pill = input.closest(".o_variant_pills");
            input.checked = uomIds[index] === selectedUomId;
            pill.classList.toggle("d-none", !availableUomIds.includes(uomIds[index]));
            for (const cls of ACTIVE_PILL_CLASSES) {
                pill.classList.toggle(cls, input.checked);
            }
        });
        inputs[0]
            .closest(".js_add_cart_variants")
            .classList.toggle("d-none", availableUomIds.length < 2);
    },
});
