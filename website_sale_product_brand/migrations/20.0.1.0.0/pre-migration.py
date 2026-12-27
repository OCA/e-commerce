# Copyright 2026 The O-Team (https://the-o-team.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).


def migrate(cr, version):
    """Empty the 18.0 views of this module before the 20.0 ones load.

    Until this module's templates reload them, its 18.0 views keep their 18.0
    arch on the 20.0 shop templates, which moved the attribute filters into
    ``website_sale.product_attribute_filters_form``: the first 20.0 template
    loaded validates the shop page with the old xpaths on it and the update
    stops. An empty arch is replaced on reload; the views 20.0 no longer
    defines are deleted by Odoo at the end of the update.

    A website-specific copy follows the reload only while its arch equals the
    view's (``ir.ui.view._load_records_write``), so the unedited copies are
    emptied with their view. An edited copy keeps its 18.0 arch: it is
    switched off.
    """
    cr.execute(
        """
        WITH views AS (
            SELECT view.id, view.key, view.arch_db
              FROM ir_ui_view view
              JOIN ir_model_data imd
                ON imd.model = 'ir.ui.view' AND imd.res_id = view.id
             WHERE imd.module = 'website_sale_product_brand'
               AND view.inherit_id IS NOT NULL
        )
        UPDATE ir_ui_view copy
           SET active = FALSE
          FROM views
         WHERE copy.key = views.key
           AND copy.website_id IS NOT NULL
           AND copy.arch_db IS DISTINCT FROM views.arch_db
        """
    )
    cr.execute(
        """
        WITH views AS (
            SELECT view.id, view.key, view.arch_db
              FROM ir_ui_view view
              JOIN ir_model_data imd
                ON imd.model = 'ir.ui.view' AND imd.res_id = view.id
             WHERE imd.module = 'website_sale_product_brand'
               AND view.inherit_id IS NOT NULL
        )
        UPDATE ir_ui_view copy
           SET arch_db = jsonb_build_object('en_US', '<data/>')
          FROM views
         WHERE copy.id = views.id
            OR (
                copy.key = views.key
                AND copy.website_id IS NOT NULL
                AND copy.arch_db = views.arch_db
            )
        """
    )
