/* Copyright 2026 Camptocamp SA
 * License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl). */

import {patch} from "@web/core/utils/patch";
import {ProductPage} from "@website_sale/interactions/product_page";

patch(ProductPage.prototype, {
    async _onChangeCombination(ev, parent, combination) {
        const res = await super._onChangeCombination(...arguments);
        const extraFields = combination.variant_extra_fields;
        if (!extraFields) {
            return res;
        }
        const container =
            this.el.querySelector("#o_wsale_extra_fields") ||
            document.querySelector("#o_wsale_extra_fields");
        if (!container) {
            return res;
        }
        for (const [name, value] of Object.entries(extraFields)) {
            for (const fieldEl of container.querySelectorAll(
                `[data-extra-field="${name}"]`
            )) {
                const valueEl = fieldEl.querySelector(".o_wsale_extra_field_value");
                if (!valueEl) {
                    continue;
                }
                // Values are rendered server side by the ir.qweb.field converters.
                valueEl.innerHTML = value || "";
                fieldEl.classList.toggle("d-none", !value);
            }
        }
        const hasVisibleField = Boolean(
            container.querySelector(".o_wsale_extra_field:not(.d-none)")
        );
        container.classList.toggle("d-none", !hasVisibleField);
        if (container.previousElementSibling?.tagName === "HR") {
            container.previousElementSibling.classList.toggle(
                "d-none",
                !hasVisibleField
            );
        }
        return res;
    },
});
