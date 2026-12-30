/** @odoo-module */

import {patch} from "@web/core/utils/patch";
import {DraftBanner} from "@website_page_versioning/js/draft_banner.esm";
import {WebsitePageVersioningPlugin} from "@website_page_versioning/js/website_page_versioning_plugin.esm";

const baseLoadVersions = DraftBanner.prototype.loadVersions;
const baseViewAllHref = Object.getOwnPropertyDescriptor(
    DraftBanner.prototype,
    "viewAllHref"
).get;

patch(DraftBanner.prototype, {
    get infoFields() {
        return ["name", "state", "page_id", "product_id", "target_type"];
    },

    async loadVersions() {
        if (this.state.info.target_type !== "product") {
            return baseLoadVersions.call(this);
        }
        const productId = this.state.info.product_id
            ? this.state.info.product_id[0]
            : false;
        return this.props.orm.searchRead(
            "website.page.version",
            [["product_id", "=", productId]],
            ["id", "name", "state"],
            {order: "capture_date desc, id desc"}
        );
    },

    get viewAllHref() {
        if (this.state.info.target_type !== "product") {
            return baseViewAllHref.call(this);
        }
        const productId = this.state.info.product_id
            ? this.state.info.product_id[0]
            : false;
        if (!productId) {
            return null;
        }
        return (
            "/odoo/action-website_page_versioning.action_website_page_version" +
            `?search_default_product_id=${productId}`
        );
    },
});

patch(WebsitePageVersioningPlugin.prototype, {
    isSupportedBuilderPage() {
        return !window.document.querySelector("#product_detail");
    },
});
