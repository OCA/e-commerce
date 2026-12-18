// Copyright 2021 Tecnativa - Carlos Roca
// License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import {Interaction} from "@web/public/interaction";
import {registry} from "@web/core/registry";
import {renderToElement} from "@web/core/utils/render";
import {rpc} from "@web/core/network/rpc";

export class WebsiteSaleProductAssortmentListPreview extends Interaction {
    static selector = "#products_grid";

    async willStart() {
        this.productEls = {};
        for (const el of this.el.querySelectorAll(
            ".oe_product_cart[data-product-template-id]"
        )) {
            this.productEls[el.dataset.productTemplateId] = el;
        }
        const productTemplateIds = Object.keys(this.productEls).map(Number);
        this.productValues = productTemplateIds.length
            ? await rpc("/sale/get_info_assortment_preview", {
                  product_template_ids: productTemplateIds,
              })
            : [];
    }

    start() {
        for (const product of this.productValues) {
            this.renderProductAssortment(this.productEls[product.id], product);
        }
    }

    /**
     * Show the "not available" message on the product tile and disable its
     * "add to cart" button.
     *
     * @param {Element} productEl
     * @param {Object} product
     */
    renderProductAssortment(productEl, product) {
        if (!productEl) {
            return;
        }
        const message = renderToElement(
            "website_sale_product_assortment.product_availability",
            {
                message_unavailable: product.message_unavailable,
                product_template_id: product.id,
            }
        );
        const priceEl = productEl.querySelector(".product_price");
        if (message && priceEl) {
            this.insert(message, priceEl);
        }
        productEl.querySelectorAll('button[name="add_to_cart"]').forEach((el) => {
            el.disabled = true;
            el.classList.add("disabled");
        });
    }
}

registry
    .category("public.interactions")
    .add(
        "website_sale_product_assortment.list_preview",
        WebsiteSaleProductAssortmentListPreview
    );
