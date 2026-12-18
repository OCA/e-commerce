import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("website_sale_filter_product_brand", {
    steps: () => [
        {
            content: "Check brand",
            trigger: 'form[data-brand-filter-mode] input[name="brand"]',
            run: "click",
        },
        {
            // The attribute, unlike the property, is only set by the server
            content: "Brand should be checked once the shop is reloaded",
            trigger: 'form[data-brand-filter-mode] input[name="brand"][checked]',
        },
    ],
});

registry.category("web_tour.tours").add("website_sale_product_brand_landing_filter", {
    steps: () => [
        {
            content: "Filter the brand landing page by an attribute value",
            trigger: "#brand_landing_header",
        },
        {
            content: "Check an attribute value",
            trigger: "#products_grid_before input[name='attribute_value']",
            run: "click",
            expectUnloadPage: true,
        },
        {
            content: "The brand landing page is loaded again, filtered",
            trigger:
                "body:has(#brand_landing_header) #products_grid_before input[name='attribute_value'][checked]",
        },
    ],
});
