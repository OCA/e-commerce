import {ShopPage} from "@website_sale/interactions/shop_page";
import {patch} from "@web/core/utils/patch";
import {redirect} from "@web/core/utils/urls";
import {rpc} from "@web/core/network/rpc";

const BRAND_FORM_SELECTOR = "form[data-brand-filter-mode]";

/**
 * Return the ids of the brands selected in the given query params.
 *
 * @param {URLSearchParams} searchParams
 * @returns {String[]}
 */
function getSelectedBrandIds(searchParams) {
    return [...searchParams.getAll("brand"), ...searchParams.getAll("brand_ids")]
        .flatMap((value) => value.split(","))
        .filter(Boolean);
}

patch(ShopPage.prototype, {
    start() {
        super.start(...arguments);
        for (const form of this.el.querySelectorAll(BRAND_FORM_SELECTOR)) {
            this.setupBrandFilter(form);
        }
    },

    setupBrandFilter(form) {
        const loadMoreButton = form.querySelector(".o_wsale_brand_load_more");
        if (loadMoreButton) {
            this.addListener(loadMoreButton, "click", (ev) =>
                this.loadMoreBrands(ev, form)
            );
        }
        for (const panel of form.querySelectorAll("[data-letter]")) {
            this.addListener(panel, "shown.bs.collapse", () =>
                this.loadBrandLetter(panel, form)
            );
            if (panel.classList.contains("show")) {
                this.loadBrandLetter(panel, form);
            }
        }
    },

    getBrandRpcParams(form, extraParams = {}) {
        const searchParams = new URL(window.location.href).searchParams;
        return {
            search: form.dataset.search || "",
            category_id: form.dataset.categoryId || false,
            // The controller keeps the attribute value params among them
            attribute_values: Object.fromEntries(searchParams),
            brand_ids: getSelectedBrandIds(searchParams),
            // The ids of the inputs differ in the sidebar and in the offcanvas
            id_prefix: form.dataset.brandIdPrefix,
            ...extraParams,
        };
    },

    async loadMoreBrands(ev, form) {
        const button = ev.currentTarget;
        button.disabled = true;
        const result = await this.waitFor(
            rpc(
                "/shop/brand_filter/load_more",
                this.getBrandRpcParams(form, {
                    offset: parseInt(button.dataset.offset || "0", 10),
                    limit: parseInt(form.dataset.brandLimit || "5", 10),
                    exclude_brand_ids: (button.dataset.excludeBrandIds || "")
                        .split(",")
                        .filter(Boolean),
                })
            )
        );
        form.querySelector("[data-brand-filter-items]").insertAdjacentHTML(
            "beforeend",
            result.html
        );
        if (result.has_more) {
            button.dataset.offset = result.next_offset;
            button.disabled = false;
        } else {
            button.remove();
        }
    },

    async loadBrandLetter(panel, form) {
        if (panel.dataset.loaded === "1") {
            return;
        }
        panel.dataset.loaded = "1";
        const button = panel.querySelector(".o_wsale_brand_letter_load_more");
        const result = await this.waitFor(
            rpc(
                "/shop/brand_filter/load_letter",
                this.getBrandRpcParams(form, {
                    letter: panel.dataset.letter,
                    offset: 0,
                    limit: parseInt(form.dataset.brandLetterLimit || "50", 10),
                })
            )
        );
        panel.querySelector("[data-brand-filter-items]").innerHTML = result.html;
        if (button && result.has_more) {
            button.dataset.offset = result.next_offset;
            button.classList.remove("d-none");
            this.addListener(button, "click", (ev) =>
                this.loadMoreBrandLetter(ev, panel, form)
            );
        }
    },

    async loadMoreBrandLetter(ev, panel, form) {
        const button = ev.currentTarget;
        button.disabled = true;
        const result = await this.waitFor(
            rpc(
                "/shop/brand_filter/load_letter",
                this.getBrandRpcParams(form, {
                    letter: panel.dataset.letter,
                    offset: parseInt(button.dataset.offset || "0", 10),
                    limit: parseInt(form.dataset.brandLetterLimit || "50", 10),
                })
            )
        );
        panel
            .querySelector("[data-brand-filter-items]")
            .insertAdjacentHTML("beforeend", result.html);
        if (result.has_more) {
            button.dataset.offset = result.next_offset;
            button.disabled = false;
        } else {
            button.remove();
        }
    },

    /**
     * The brands have their own form: its action holds the other filters, which
     * the super only reads from the inputs of the form.
     *
     * @override
     */
    _getSearchParams(form) {
        const searchParams = super._getSearchParams(...arguments);
        if (!form.matches(BRAND_FORM_SELECTOR)) {
            return searchParams;
        }
        for (const [key, value] of new URL(form.action).searchParams) {
            if (!searchParams.has(key)) {
                searchParams.set(key, value);
            }
        }
        const brandIds = [...form.querySelectorAll("input[name='brand']:checked")].map(
            (input) => input.value
        );
        searchParams.delete("brand");
        searchParams.delete("brand_ids");
        if (brandIds.length) {
            // One param: `/shop/reload` only gets one value per param
            searchParams.set("brand", [...new Set(brandIds)].join(","));
        }
        return searchParams;
    },

    /**
     * `/shop/reload` renders the shop, not a brand landing page: load the
     * landing page again instead.
     *
     * @override
     */
    async onChangeAttribute(ev) {
        if (!this.isBrandLandingPage()) {
            return super.onChangeAttribute(...arguments);
        }
        const form = ev.currentTarget.closest("form");
        const url = new URL(form.action);
        redirect(`${url.pathname}?${this._getSearchParams(form).toString()}`);
    },

    /**
     * @override
     */
    async onRibbonFilter(ev) {
        if (!this.isBrandLandingPage()) {
            return super.onRibbonFilter(...arguments);
        }
        redirect(ev.currentTarget.href);
    },

    isBrandLandingPage() {
        return Boolean(this.el.querySelector("#brand_landing_header"));
    },
});
