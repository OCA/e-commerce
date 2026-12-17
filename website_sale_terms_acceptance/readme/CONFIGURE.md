To ask portal users to accept the terms in a website:

1.  Go to *Website \> Configuration \> Settings*, select the website and
    enable *Require Terms Acceptance* in *Shop - Checkout Process*. The
    option is disabled by default, so installing the module does not block
    anyone. It is set per website.
2.  Go to *Invoicing \> Configuration \> Settings* and enable *Default
    Terms & Conditions*.
3.  Select *Add a link to a Web Page*. The terms shown in the modal are the
    ones of the web page */terms* of the company of the website. With
    *Add a Note*, or with empty terms, portal users are not asked to accept
    anything.
4.  Click *Update Terms* to edit the page. *Terms Updated On* shows the
    last time the terms were saved.

![Require Terms Acceptance](../static/description/configure_require_terms.png)

![Terms settings](../static/description/configure_terms.png)

Saving the terms again, from the editor of */terms* or from the translations
dialog of the terms, sets *Terms Updated On* to the current date and asks
every portal user to accept them again.

To ask the acceptance also to visitors, install `website_require_login`
and add */shop* in *Website \> Configuration \> Authorization required
URLs*. Visitors then have to log in before they see the shop.
