// Copyright 2021 Tecnativa - Carlos Roca
// License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import {ProductPage} from "@website_sale/interactions/product_page";
import {markup} from "@odoo/owl";
import {patch} from "@web/core/utils/patch";
import {renderToElement} from "@web/core/utils/render";

patch(ProductPage.prototype, {
    /**
     * @override
     */
    async _onChangeCombination(ev, parent, combination) {
        await super._onChangeCombination(...arguments);
        this._onChangeCombinationAssortment(ev, parent, combination);
    },

    /**
     * Disable the purchase of the selected variant when an assortment prevents it,
     * and show the assortment message and information.
     *
     * @param {Event} ev
     * @param {Element} parent
     * @param {Object} combination
     */
    _onChangeCombinationAssortment(ev, parent, combination) {
        if (!combination.product_id) {
            return;
        }
        this.el
            .querySelectorAll(
                `#message_unavailable_${combination.product_template_id}, #product_full_assortment_description`
            )
            .forEach((el) => el.remove());
        if (!combination.product_avoid_purchase) {
            return;
        }
        parent
            .querySelectorAll('#add_to_cart_wrap button[name="add_to_cart"]')
            .forEach((el) => {
                el.disabled = true;
                el.classList.add("disabled");
            });
        const message = renderToElement(
            "website_sale_product_assortment.product_availability",
            combination
        );
        const optionBlock = parent.querySelector("#product_option_block");
        if (message && optionBlock) {
            this.insert(message, optionBlock, "afterbegin");
        }
        const productDetail = this.el.querySelector("#product_detail");
        if (combination.assortment_information && productDetail) {
            this.insert(
                renderToElement(
                    "website_sale_product_assortment.assortment_information",
                    {
                        assortment_information: markup(
                            combination.assortment_information
                        ),
                    }
                ),
                productDetail,
                "afterend"
            );
        }
    },
});
