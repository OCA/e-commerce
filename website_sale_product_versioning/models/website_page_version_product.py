# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json
from xml.sax.saxutils import escape

from lxml import etree
from lxml import html as lxml_html
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import SQL, html_sanitize


class WebsitePageVersionProduct(models.Model):
    """Allow a version to target a product instead of a website page.

    For a product the version stores the editable PDP content and, on
    activation, serves the linked ``product.design`` on the same /shop URL.
    """

    _inherit = "website.page.version"

    target_type = fields.Selection(
        selection_add=[("product", "Product")],
        ondelete={"product": "set default"},
    )
    page_id = fields.Many2one(
        comodel_name="website.page",
        ondelete="cascade",
        index=True,
        required=False,
    )
    product_id = fields.Many2one(
        comodel_name="product.template",
        ondelete="cascade",
        index=True,
        domain=[("is_published", "=", True)],
        help="Product whose editable PDP content is versioned. Only used when "
        "target_type == 'product'.",
    )
    product_snapshot = fields.Text(
        string="Product content snapshot",
        help="Serialized JSON dict with the versioned PDP content (text, price, "
        "photos, distribution, layout).",
    )
    design_id = fields.Many2one(
        comodel_name="product.design",
        ondelete="set null",
        copy=False,
        help="Product design served on the /shop URL when this version is "
        "activated. Links the unified version to the product design mechanism.",
    )
    product_lang = fields.Selection(
        selection="_selection_product_lang",
        string="Language",
        default=lambda self: self._default_product_lang(),
        help="Language of the editable texts of this product version.",
    )
    product_name = fields.Char(
        compute="_compute_product_content",
        inverse="_inverse_product_name",
        string="Product name",
    )
    description_ecommerce = fields.Html(
        compute="_compute_product_content",
        inverse="_inverse_description_ecommerce",
        string="Short description",
        sanitize_overridable=True,
        sanitize_attributes=False,
        sanitize_form=False,
    )
    website_description = fields.Html(
        compute="_compute_product_content",
        inverse="_inverse_website_description",
        string="Long description",
        sanitize_overridable=True,
        sanitize_attributes=False,
        sanitize_form=False,
    )
    list_price = fields.Float(
        compute="_compute_product_content",
        inverse="_inverse_list_price",
        string="Catalogue price",
    )
    pdp_body = fields.Html(
        compute="_compute_product_content",
        string="Additional content",
    )
    product_image_1920 = fields.Binary(
        compute="_compute_product_content",
        inverse="_inverse_product_image_1920",
        string="Main image",
    )
    product_currency_id = fields.Many2one(
        related="product_id.currency_id",
        string="Currency",
    )
    gallery_line_ids = fields.One2many(
        comodel_name="website.page.version.product.image",
        inverse_name="version_id",
        string="Media",
        copy=False,
    )
    attribute_line_ids = fields.One2many(
        comodel_name="website.page.version.product.attribute",
        inverse_name="version_id",
        string="Attributes",
        copy=False,
    )
    product_content_loaded = fields.Boolean(
        string="Product content loaded",
        copy=False,
        help="Technical flag: the media and attribute lines mirror the snapshot.",
    )

    _lang_product_fields = (
        "name",
        "description_ecommerce",
        "website_description",
        "pdp_body",
    )
    # Odoo terms-translate these core HTML fields; writing them with
    # ``with_context(lang=...)`` also rewrites the other languages.
    _raw_html_translation_fields = frozenset(
        {"description_ecommerce", "website_description"}
    )
    _scalar_product_fields = ("list_price",)

    @api.depends("page_id.website_id", "product_id.website_id")
    def _compute_website_id(self):
        for version in self:
            version.website_id = (
                version.page_id.website_id or version.product_id.website_id
            )

    @api.depends("website_id.company_id", "product_id.company_id")
    def _compute_company_id(self):
        for version in self:
            version.company_id = (
                version.product_id.company_id or version.website_id.company_id
            )

    def _snapshot_hash_payload(self):
        payload = super()._snapshot_hash_payload()
        payload["product"] = self.product_snapshot or ""
        return payload

    @api.depends(
        "arch_db_snapshot",
        "product_snapshot",
        "structure_snapshot_ids.arch_db_snapshot",
        "structure_snapshot_ids.view_key",
    )
    def _compute_snapshot_hash(self):
        return super()._compute_snapshot_hash()

    def _selection_product_lang(self):
        return self.env["res.lang"].get_installed()

    @api.model
    def _default_product_lang(self):
        """Return an installed language code for the version content."""
        installed = [code for code, _name in self._selection_product_lang()]
        website = self.env["website"].get_current_website()
        if not website:
            website = self.env["website"].search([], order="sequence, id", limit=1)
        candidates = [
            website.default_lang_id.code if website else False,
            self.env.lang,
            "en_US",
        ]
        for code in candidates:
            if code and code in installed:
                return code
        return installed[0] if installed else "en_US"

    def _valid_product_lang(self):
        """Return the version language, falling back to the default one.

        Versions created before the language selection existed may store an
        invalid code (the field default name) in ``product_lang``.
        """
        self.ensure_one()
        installed = dict(self._selection_product_lang())
        if self.product_lang in installed:
            return self.product_lang
        return self._default_product_lang()

    def _product_lang_value(self, data, fname):
        """Return the value of ``fname`` for the version language."""
        by_lang = (data.get("html") or {}).get(fname) or {}
        lang = self._valid_product_lang()
        return by_lang.get(lang, by_lang.get("en_US", ""))

    @staticmethod
    def _unwrap_html_figures(value):
        """Unwrap ``figure`` tags, like the HTML editor does on load.

        Imported descriptions may nest figures or leave them empty. The editor
        normalizes them and fails when a figure was already detached, so the
        form receives the same normalized markup it would produce.
        """
        if not value or "<figure" not in value:
            return value
        try:
            root = lxml_html.fragment_fromstring(value, create_parent="div")
        except (etree.ParserError, ValueError):
            return value
        figures = root.xpath(".//figure")
        if not figures:
            return value
        for figure in reversed(figures):
            figure.drop_tag()
        return escape(root.text or "") + "".join(
            lxml_html.tostring(child, encoding="unicode") for child in root
        )

    @api.depends("target_type", "product_lang", "product_snapshot")
    def _compute_product_content(self):
        for version in self:
            if version.target_type != "product":
                version.product_name = False
                version.description_ecommerce = False
                version.website_description = False
                version.pdp_body = False
                version.list_price = 0.0
                version.product_image_1920 = False
                continue
            data = version._product_content_snapshot()
            version.product_name = version._product_lang_value(data, "name")
            version.description_ecommerce = version._unwrap_html_figures(
                version._product_lang_value(data, "description_ecommerce")
            )
            version.website_description = version._unwrap_html_figures(
                version._product_lang_value(data, "website_description")
            )
            version.pdp_body = version._unwrap_html_figures(
                version._product_lang_value(data, "pdp_body")
            )
            version.list_price = (data.get("scalar") or {}).get("list_price", 0.0)
            version.product_image_1920 = data.get("image_1920") or False

    def _check_product_content_editable(self):
        if self.state not in ("draft", "scheduled"):
            raise UserError(
                self.env._(
                    "Only draft or scheduled versions can be edited. "
                    "Activated versions are published content."
                )
            )

    def _set_product_lang_value(self, fname, value):
        self.ensure_one()
        if self.target_type != "product":
            return
        self._check_product_content_editable()
        snapshot = self._product_content_snapshot()
        lang = self._valid_product_lang()
        snapshot.setdefault("html", {}).setdefault(fname, {})[lang] = value or ""
        self.write({"product_snapshot": json.dumps(snapshot)})
        self._invalidate_page_cache()

    def _inverse_product_name(self):
        for version in self:
            version._set_product_lang_value("name", version.product_name)

    def _inverse_description_ecommerce(self):
        for version in self:
            version._set_product_lang_value(
                "description_ecommerce", version.description_ecommerce
            )

    def _inverse_website_description(self):
        for version in self:
            version._set_product_lang_value(
                "website_description", version.website_description
            )

    def _set_product_scalar(self, fname, value):
        self.ensure_one()
        self._check_product_content_editable()
        snapshot = self._product_content_snapshot()
        snapshot.setdefault("scalar", {})[fname] = value
        self.write({"product_snapshot": json.dumps(snapshot)})
        self._invalidate_page_cache()

    def _inverse_list_price(self):
        for version in self:
            version._set_product_scalar("list_price", version.list_price or 0.0)

    def _inverse_product_image_1920(self):
        for version in self:
            version._check_product_content_editable()
            snapshot = version._product_content_snapshot()
            snapshot["image_1920"] = (
                version._b64_str(version.product_image_1920) or None
            )
            version.write({"product_snapshot": json.dumps(snapshot)})
            version._invalidate_page_cache()

    def _load_product_lines_from_snapshot(self):
        """Rebuild the media and attribute lines from the snapshot."""
        self.ensure_one()
        data = self._product_content_snapshot()
        version = self.with_context(wpv_skip_line_sync=True)
        version.gallery_line_ids.unlink()
        version.attribute_line_ids.unlink()
        version.write(
            {
                "gallery_line_ids": [
                    fields.Command.create(
                        {
                            "image_1920": item.get("image_1920"),
                            "name": item.get("name") or "",
                            "sequence": item.get("sequence") or 0,
                            "video_url": item.get("video_url") or "",
                        }
                    )
                    for item in data.get("gallery") or []
                ],
                "attribute_line_ids": [
                    fields.Command.create(
                        {
                            "attribute_id": item.get("attribute_id"),
                            "value_ids": [
                                fields.Command.set(item.get("value_ids") or [])
                            ],
                            "sequence": item.get("sequence") or 0,
                        }
                    )
                    for item in data.get("attribute_line_ids") or []
                    if item.get("attribute_id")
                ],
                "product_content_loaded": True,
            }
        )

    def _ensure_product_lines(self):
        """Mirror the snapshot into the lines for versions created before them."""
        for version in self:
            if version.target_type != "product" or version.product_content_loaded:
                continue
            if version.state not in ("draft", "scheduled"):
                continue
            version._load_product_lines_from_snapshot()

    def _sync_product_images_into_snapshot(self):
        if self.env.context.get("wpv_skip_line_sync"):
            return
        for version in self:
            if not version.product_content_loaded:
                continue
            version._check_product_content_editable()
            snapshot = version._product_content_snapshot()
            snapshot["gallery"] = [
                {
                    "image_1920": version._b64_str(line.image_1920),
                    "name": line.name or "",
                    "sequence": line.sequence or 0,
                    "video_url": line.video_url or "",
                }
                for line in version.gallery_line_ids.sorted("sequence")
            ]
            version.write({"product_snapshot": json.dumps(snapshot)})
            version._invalidate_page_cache()

    def _sync_product_attributes_into_snapshot(self):
        if self.env.context.get("wpv_skip_line_sync"):
            return
        for version in self:
            if not version.product_content_loaded:
                continue
            version._check_product_content_editable()
            snapshot = version._product_content_snapshot()
            snapshot["attribute_line_ids"] = [
                {
                    "attribute_id": line.attribute_id.id,
                    "value_ids": line.value_ids.ids,
                    "sequence": line.sequence or 0,
                }
                for line in version.attribute_line_ids.sorted("sequence")
                if line.attribute_id
            ]
            version.write({"product_snapshot": json.dumps(snapshot)})
            version._invalidate_page_cache()

    def web_read(self, specification):
        """Load the media and attribute lines when the form is opened."""
        if self.env.user.has_group("website.group_website_designer"):
            self._ensure_product_lines()
        return super().web_read(specification)

    def _stored_translations(self, product, fname):
        """Return the raw JSONB translations of ``fname`` for ``product``.

        Reading through the ORM returns the fallback language when a
        translation is missing, which would later be written as a real
        translation and could overwrite a newer one. The JSONB column keeps
        exactly the languages that exist.
        """
        self.env.cr.execute(
            SQL(
                "SELECT %s FROM product_template WHERE id = %s",
                SQL.identifier(fname),
                product.id,
            )
        )
        row = self.env.cr.fetchone()
        if not row or not row[0]:
            return {}
        return {str(lang): (value or "") for lang, value in row[0].items()}

    def _write_product_translations(self, product, fname, values):
        """Write per-language values into a translated product column.

        Odoo 19 stores translated fields as JSONB. Writing ``website_description``
        or ``description_ecommerce`` through ``with_context(lang=...).write()``
        uses term translation and can overwrite the other languages, so the
        frozen per-language values are written directly and merged with the
        languages already stored (activating an old version must not remove a
        translation added afterwards).
        """
        field = product._fields[fname]
        values = {
            str(lang): (
                field.convert_to_cache(value or "", product, validate=True) or ""
            )
            if field.type == "html"
            else value or ""
            for lang, value in values.items()
            if lang and value is not None
        }
        if not values:
            return
        product.flush_recordset([fname])
        stored = self._stored_translations(product, fname)
        target = {**stored, **values}
        if stored == target:
            return
        self.env.cr.execute(
            SQL(
                "UPDATE product_template SET %s = %s::jsonb, "
                "write_date = (now() at time zone 'UTC') WHERE id = %s",
                SQL.identifier(fname),
                json.dumps(target),
                product.id,
            )
        )
        product.invalidate_recordset()
        self.env.registry.clear_cache("templates")

    def _product_content_snapshot(self):
        """Return the parsed product snapshot {lang: {field: value}}."""
        try:
            return json.loads(self.product_snapshot or "{}")
        except (TypeError, ValueError):
            return {}

    def _active_lang_codes(self, product=None):
        website = (product.website_id if product else False) or self.env[
            "website"
        ].get_current_website()
        if website:
            languages = website.language_ids.filtered("active")
        else:
            languages = self.env["res.lang"].search([("active", "=", True)])
        fallback_languages = self.env["res.lang"].search(
            [
                ("active", "=", True),
                ("code", "in", (self.env.lang or "en_US", "en_US")),
            ]
        )
        languages |= fallback_languages
        return languages.mapped("code")

    @staticmethod
    def _b64_str(value):
        """Return a JSON-serializable base64 string for a binary field value."""
        if value is None:
            return None
        if isinstance(value, bytes):
            return value.decode("utf-8")
        return value

    @api.model
    def _product_snapshot_data(self, product):
        """Return the snapshot dict of ``product`` without creating a version."""
        product.ensure_one()
        product.flush_recordset(self._lang_product_fields)
        snapshot = {}
        snapshot["html"] = {
            fname: self._stored_translations(product, fname)
            for fname in self._lang_product_fields
        }
        snapshot["scalar"] = {
            fname: getattr(product, fname) for fname in self._scalar_product_fields
        }
        snapshot["image_1920"] = self._b64_str(product.image_1920)
        snapshot["gallery"] = [
            {
                "image_1920": self._b64_str(img.image_1920),
                "name": img.name or "",
                "sequence": img.sequence or 0,
                "video_url": img.video_url or "",
            }
            for img in product.product_template_image_ids.sorted("sequence")
        ]
        snapshot["attribute_line_ids"] = [
            {
                "attribute_id": line.attribute_id.id,
                "value_ids": line.value_ids.ids,
                "sequence": line.sequence or 0,
            }
            for line in product.attribute_line_ids.sorted("sequence")
        ]
        return snapshot

    @api.model
    def capture_product_snapshot(self, product, name=None, note=None, is_backup=False):
        """Create a frozen version of the whole PDP presentation of ``product``."""
        product.ensure_one()
        version = self.create(
            {
                "name": name or self._make_default_name(product),
                "target_type": "product",
                "product_id": product.id,
                "product_snapshot": json.dumps(self._product_snapshot_data(product)),
                "is_backup": is_backup,
                "note": note,
            }
        )
        version._load_product_lines_from_snapshot()
        return version

    def action_capture_snapshot(self):
        self.ensure_one()
        if self.target_type == "product" and self.product_id:
            if self.state not in ("draft", "scheduled"):
                raise UserError(
                    self.env._("Only draft or scheduled versions can be edited.")
                )
            self.write(
                {
                    "product_snapshot": json.dumps(
                        self._product_snapshot_data(self.product_id)
                    ),
                    "view_id": False,
                    "arch_db_snapshot": False,
                    "structure_snapshot_ids": [fields.Command.clear()],
                }
            )
            self._load_product_lines_from_snapshot()
            self._invalidate_page_cache()
            return True
        return super().action_capture_snapshot()

    def action_activate(self, backup=True):
        page_versions = self.filtered(lambda v: v.target_type == "page")
        product_versions = self.filtered(lambda v: v.target_type == "product")
        if page_versions:
            super(WebsitePageVersionProduct, page_versions).action_activate(
                backup=backup
            )
        for version in product_versions:
            version._activate_product_version()
        return True

    def action_deactivate(self):
        """Revert a product to the standard /shop rendering (archive design)."""
        for version in self.filtered(
            lambda v: v.target_type == "product" and v.design_id
        ):
            version.design_id.action_deactivate()
        return True

    def _activate_product_version(self):
        self.ensure_one()
        self._check_not_archived()
        if not self.product_snapshot:
            raise UserError(
                self.env._(
                    "Cannot activate a product version with an empty snapshot. "
                    "Capture the snapshot first."
                )
            )
        product = self.product_id.sudo()
        if not product.exists():
            raise UserError(self.env._("The product no longer exists."))
        self._lock_product(product)
        data = self._product_content_snapshot()
        required_keys = {
            "html",
            "scalar",
            "image_1920",
            "gallery",
            "attribute_line_ids",
        }
        if not isinstance(data, dict) or not required_keys.issubset(data):
            raise UserError(
                self.env._("The product snapshot is incomplete or invalid.")
            )
        self._check_product_snapshot_scalars(data)
        # Rollback snapshot of the state being replaced.
        self.env["website.page.version"].capture_product_snapshot(
            product, name=self._make_backup_name(product), is_backup=True
        )
        # Keep the public URL stable even when the version changes the name:
        # freeze the current slug before writing the snapshot.
        self._freeze_product_url_slug(product)
        # Serve the design on the /shop URL.
        design = self.design_id or self.env["product.design"].search(
            [("version_id", "=", self.id)], limit=1
        )
        if not design:
            design = self.env["product.design"].create(
                {
                    "product_tmpl_id": product.id,
                    "version_id": self.id,
                }
            )
            self.design_id = design
        design.action_activate()
        # Substitute the published content (the design kept a backup).
        self._restore_snapshot_into_product(product)
        # Keep a single published version per product.
        self.search(
            [
                ("product_id", "=", product.id),
                ("state", "=", "published"),
                ("id", "!=", self.id),
            ]
        ).write({"state": "archived"})
        self.state = "published"
        self._invalidate_page_cache()

    def _lock_product(self, product):
        self.env.cr.execute(
            "SELECT id FROM product_template WHERE id = %s FOR UPDATE",
            (product.id,),
        )

    def _freeze_product_url_slug(self, product):
        """Freeze the current public slug before the snapshot changes the name.

        Odoo builds the product URL from ``seo_name`` or, when empty, from the
        product name. Without this, activating a version that renames the
        product would change its public URL. The slug is only filled when it is
        empty; an explicit SEO name is respected.
        """
        for lang in self._active_lang_codes(product):
            product_lang = product.with_context(lang=lang)
            if product_lang.seo_name:
                continue
            name = product_lang.name
            if name:
                product_lang.write({"seo_name": self.env["ir.http"]._slugify(name)})
        product.invalidate_recordset(["seo_name", "website_url", "display_name"])

    def _check_product_snapshot_scalars(self, data):
        if not isinstance(data, dict):
            raise UserError(
                self.env._("The product snapshot is incomplete or invalid.")
            )
        scalar = data.get("scalar") or {}
        if not isinstance(scalar, dict) or any(
            name not in self._scalar_product_fields for name in scalar
        ):
            raise UserError(
                self.env._("The product snapshot is incomplete or invalid.")
            )

    def _restore_snapshot_into_product(self, product):
        """Write the whole version snapshot into the product (PDP presentation).

        Gallery images and attribute lines are upserted by identity (position
        for images, attribute for lines) instead of unlink+create, so ids are
        kept stable for unchanged content: deleting attribute lines would
        delete the product variants and referenced image ids.
        """
        self.ensure_one()
        data = self._product_content_snapshot()
        self._check_product_snapshot_scalars(data)
        for fname, by_lang in (data.get("html") or {}).items():
            if fname not in self._lang_product_fields or not isinstance(by_lang, dict):
                continue
            values = {lang: value or "" for lang, value in by_lang.items() if lang}
            if fname in self._raw_html_translation_fields:
                self._write_product_translations(product, fname, values)
            else:
                for lang, value in values.items():
                    product.with_context(lang=lang).write({fname: value})
        for fname, value in (data.get("scalar") or {}).items():
            product.write({fname: value})
        if "image_1920" in data:
            product.write({"image_1920": data.get("image_1920")})
        gallery = data.get("gallery") or []
        ProductImage = self.env["product.image"]
        images = product.product_template_image_ids.sorted("sequence")
        for index, item in enumerate(gallery):
            vals = {
                "image_1920": item.get("image_1920"),
                "name": item.get("name") or "",
                "sequence": item.get("sequence") or 0,
                "video_url": item.get("video_url") or "",
            }
            if index < len(images):
                images[index].write(vals)
            else:
                ProductImage.create({"product_tmpl_id": product.id, **vals})
        if len(images) > len(gallery):
            images[len(gallery) :].unlink()
        lines = data.get("attribute_line_ids") or []
        self._validate_attribute_lines(lines)
        AttrLine = self.env["product.template.attribute.line"]
        existing = product.attribute_line_ids
        by_attribute = {line.attribute_id.id: line for line in existing}
        kept_attributes = set()
        for item in lines:
            attribute_id = item.get("attribute_id")
            if not attribute_id:
                continue
            kept_attributes.add(attribute_id)
            vals = {
                "sequence": item.get("sequence") or 0,
                "value_ids": [(6, 0, item.get("value_ids") or [])],
            }
            line = by_attribute.get(attribute_id)
            if line:
                line.write(vals)
            else:
                AttrLine.create(
                    {
                        "product_tmpl_id": product.id,
                        "attribute_id": attribute_id,
                        **vals,
                    }
                )
        for line in existing:
            if line.attribute_id.id not in kept_attributes:
                line.unlink()

    def _validate_attribute_lines(self, lines):
        """Validate the attributes and values stored in a product snapshot."""
        Attribute = self.env["product.attribute"]
        AttributeValue = self.env["product.attribute.value"]
        for item in lines:
            attribute_id = item.get("attribute_id")
            if not attribute_id:
                continue
            attribute = Attribute.browse(attribute_id).exists()
            if not attribute:
                raise UserError(
                    self.env._("The attribute of this version no longer exists.")
                )
            value_ids = item.get("value_ids") or []
            values = AttributeValue.browse(value_ids).exists()
            if len(values) != len(set(value_ids)) or any(
                value.attribute_id != attribute for value in values
            ):
                raise UserError(
                    self.env._("The attribute values of this version are not valid.")
                )

    def _product_content_view_key(self):
        self.ensure_one()
        return f"website_sale_product_versioning.product_content_{self.id}"

    @api.ondelete(at_uninstall=False)
    def _unlink_product_content_views(self):
        for version in self.filtered(lambda item: item.target_type == "product"):
            key = version._product_content_view_key()
            legacy_key = key.replace(
                "website_sale_product_versioning.", "website_page_versioning.", 1
            )
            views = (
                self.env["ir.ui.view"]
                .with_context(website_id=False)
                .sudo()
                .search([("key", "in", (key, legacy_key))])
            )
            views.unlink()

    def _write_view_archs(self, view, archs):
        """Write per-language arch on the dedicated content view."""
        payload = {str(lang): (arch or "") for lang, arch in archs.items() if lang}
        if not payload:
            return
        self.env.cr.execute("SELECT arch_db FROM ir_ui_view WHERE id = %s", (view.id,))
        row = self.env.cr.fetchone()
        stored = (
            {str(lang): (value or "") for lang, value in row[0].items()}
            if row and row[0]
            else {}
        )
        target = {**stored, **payload}
        if stored == target:
            return
        self.env.cr.execute(
            "UPDATE ir_ui_view SET arch_db = %s::jsonb, "
            "write_date = (now() at time zone 'UTC') WHERE id = %s",
            (json.dumps(target), view.id),
        )
        view.invalidate_recordset(["arch_db", "arch", "write_date"])
        self.env.registry.clear_cache("templates")

    @staticmethod
    def _html_to_xml_fragment(html):
        """Serialize HTML content as an XML-safe fragment for a QWeb arch."""
        if not html:
            return ""
        try:
            root = lxml_html.fragment_fromstring(html, create_parent="div")
        except (etree.ParserError, ValueError):
            return escape(html)
        return escape(root.text or "") + "".join(
            etree.tostring(child, encoding="unicode", method="xml") for child in root
        )

    def _product_content_arch(self, view, body):
        key = self._product_content_view_key()
        body = self._html_to_xml_fragment(body)
        empty = " oe_empty" if not body else ""
        return (
            f'<t t-name="{key}">'
            f'<div class="container oe_structure{empty}" '
            f'data-oe-model="ir.ui.view" data-oe-id="{view.id}" '
            f'data-oe-field="arch" data-oe-xpath="/t/div">{body}</div>'
            "</t>"
        )

    def _prepare_product_content_view(self):
        """Create or refresh the dedicated view edited by the builder."""
        self.ensure_one()
        if self.target_type != "product" or not self.product_id:
            return self.env["ir.ui.view"]
        view_env = self.env["ir.ui.view"].with_context(website_id=False).sudo()
        key = self._product_content_view_key()
        legacy_key = key.replace(
            "website_sale_product_versioning.", "website_page_versioning.", 1
        )
        views = view_env.search([("key", "in", (key, legacy_key))])
        if not views:
            views = view_env.create(
                {
                    "name": self.name or key,
                    "type": "qweb",
                    "key": key,
                    "website_id": False,
                }
            )
        else:
            legacy_views = views.filtered(lambda view: view.key == legacy_key)
            if legacy_views:
                if views.filtered(lambda view: view.key == key):
                    legacy_views.unlink()
                else:
                    legacy_views.write({"key": key})
        data = self._product_content_snapshot()
        bodies = (data.get("html") or {}).get("pdp_body") or {}
        languages = set(self._active_lang_codes(self.product_id)) | set(bodies)
        for view in views:
            archs = {}
            for lang in languages:
                body = bodies.get(lang)
                if body is None:
                    body = bodies.get("en_US") or ""
                archs[lang] = self._product_content_arch(view, body)
            self._write_view_archs(view, archs)
        return views.filtered(lambda item: not item.website_id) or views[:1]

    @staticmethod
    def _extract_container_body(html):
        """Return the inner HTML of the content view container."""
        if not html:
            return ""
        try:
            root = lxml_html.fragment_fromstring(html, create_parent="div")
        except (etree.ParserError, ValueError):
            return ""
        containers = root.xpath(
            './/div[contains(concat(" ", normalize-space(@class), " "), " container ")]'
        )
        target = containers[0] if containers else root
        return (target.text or "") + "".join(
            lxml_html.tostring(child, encoding="unicode") for child in target
        )

    def _update_product_content_from_view(self, view):
        """Copy a builder-saved content view back into the version snapshot."""
        self.ensure_one()
        if self.target_type != "product":
            return
        self._check_product_content_editable()
        lang = (
            self.env.context.get("lang")
            or self.env.lang
            or self.product_id.website_id.default_lang_id.code
        )
        arch = view.with_context(lang=lang).arch_db or ""
        body = self._extract_container_body(arch)
        snapshot = self._product_content_snapshot()
        snapshot.setdefault("html", {})
        snapshot["html"].setdefault("pdp_body", {})
        snapshot["html"]["pdp_body"][lang] = body
        self.write({"product_snapshot": json.dumps(snapshot)})
        self._invalidate_page_cache()

    def action_edit_product_content(self):
        """Open the website builder on the product page with the draft loaded.

        Mirrors the page version behaviour: the same product URL opens in the
        builder with ``?wpv_version_id=<id>`` so the snapshot content is served
        (the design rendering with the version content) and the editor can
        work on it without publishing.
        """
        self.ensure_one()
        if self.target_type != "product":
            raise UserError(
                self.env._("This action is only available for product versions.")
            )
        self._check_not_archived()
        product = self.product_id
        if not product:
            raise UserError(self.env._("The version is not linked to a product."))
        self._prepare_product_content_view()
        from urllib.parse import quote

        path = f"{product._get_product_url()}?wpv_version_id={self.id}"
        query = quote(path, safe="")
        url = f"/odoo/action-website.website_preview?path={query}&enable_editor=1"
        return {
            "type": "ir.actions.act_url",
            "url": url,
            "target": "self",
        }

    def _wpv_compare_object(self):
        if self.target_type == "product":
            return self.product_id
        return super()._wpv_compare_object()

    def _wpv_compare_target_url(self):
        if self.target_type == "product":
            return self.product_id._get_product_url()
        return super()._wpv_compare_target_url()

    def _wpv_compare_published_url(self):
        if self.target_type == "product":
            return self._wpv_compare_target_url()
        return super()._wpv_compare_published_url()

    def _wpv_compare_company(self):
        if self.target_type == "product":
            return self.product_id.company_id or self.website_id.company_id
        return super()._wpv_compare_company()

    def get_compare_archs(self, lang=None):
        if self.target_type == "page":
            return super().get_compare_archs(lang)
        lang = lang or self.env.context.get("lang") or self.env.lang
        data = self._product_content_snapshot()
        draft = self._compare_payload(data, lang)
        published = ""
        if self.product_id:
            published = self._compare_payload(
                self._product_snapshot_data(self.product_id), lang
            )
        return {"published": published or "", "draft": draft or ""}

    def _attribute_lines_for_display(self, data):
        """Return draft attribute lines as readable names and values."""
        lines = []
        for item in data.get("attribute_line_ids") or []:
            attribute = (
                self.env["product.attribute"].browse(item.get("attribute_id")).exists()
            )
            if not attribute:
                continue
            values = (
                self.env["product.attribute.value"]
                .browse(item.get("value_ids") or [])
                .exists()
            )
            lines.append(
                {
                    "attribute": attribute.name,
                    "values": values.mapped("name"),
                }
            )
        return lines

    def _compare_payload(self, data, lang):
        """Human-readable compact payload for the diff (no base64 blobs)."""
        payload = {}
        for fname, by_lang in (data.get("html") or {}).items():
            payload[fname] = (by_lang or {}).get(lang, "")
        for fname, value in (data.get("scalar") or {}).items():
            payload[fname] = value
        if "attribute_line_ids" in data:
            payload["attribute_line_ids"] = self._attribute_lines_for_display(data)
        if "gallery" in data:
            payload["gallery"] = [
                {
                    "name": item.get("name") or "",
                    "sequence": item.get("sequence") or 0,
                    "video_url": item.get("video_url") or "",
                }
                for item in data.get("gallery") or []
            ]
        if "image_1920" in data:
            payload["main_image"] = bool(data.get("image_1920"))
        return json.dumps(payload, indent=1, sort_keys=True)

    def _get_preview_content(self, lang):
        """Return the draft content for ``lang`` as {field: value}.

        Pure read: the preview renders these values instead of mutating the
        live product. Media is included; attribute lines are also exposed as a
        readable summary so the draft shows them even though the live variant
        selector cannot be rebuilt without writing the product.
        """
        data = self._product_content_snapshot()
        if not data:
            return {}
        content = {}
        for fname, by_lang in (data.get("html") or {}).items():
            by_lang = by_lang or {}
            if lang in by_lang:
                value = by_lang[lang]
            else:
                value = by_lang.get("en_US") or next(iter(by_lang.values()), "")
            value = html_sanitize(value or "")
            content[fname] = value if fname == "name" else Markup(value or "")
        content.update(data.get("scalar") or {})
        if "image_1920" in data:
            content["image_1920"] = self._preview_binary(data.get("image_1920"))
        if "gallery" in data:
            content["gallery"] = [
                {
                    **item,
                    "image_1920": self._preview_binary(item.get("image_1920")),
                }
                for item in data.get("gallery") or []
            ]
        if "attribute_line_ids" in data:
            content["attribute_line_ids"] = data.get("attribute_line_ids") or []
            content["attribute_lines"] = self._attribute_lines_for_display(data)
        return content

    @staticmethod
    def _preview_binary(value):
        """Return a binary value as bytes, as ``image_data_uri`` expects.

        The snapshot keeps base64 as text so it is JSON serializable, but the
        QWeb helpers decode bytes.
        """
        if not value:
            return value
        return value.encode() if isinstance(value, str) else value

    @api.constrains("target_type", "page_id", "product_id")
    def _check_target(self):
        result = super()._check_target()
        for version in self:
            if version.target_type == "page" and version.product_id:
                raise ValidationError(
                    self.env._("A page version must reference only one website page.")
                )
            if version.target_type == "product" and (
                not version.product_id or version.page_id
            ):
                raise ValidationError(
                    self.env._("A product version must reference only one product.")
                )
        return result

    @api.constrains("state", "target_type", "product_id")
    def _check_single_published_product(self):
        for version in self.filtered(
            lambda item: (
                item.state == "published"
                and item.target_type == "product"
                and item.product_id
            )
        ):
            if self.search_count(
                [
                    ("product_id", "=", version.product_id.id),
                    ("target_type", "=", "product"),
                    ("state", "=", "published"),
                    ("id", "!=", version.id),
                ]
            ):
                raise ValidationError(
                    self.env._(
                        "Only one version of this product can be published at a "
                        "time. Activate another version instead."
                    )
                )


class WebsitePageVersionProductImage(models.Model):
    """Media of a product version, kept out of the published product."""

    _name = "website.page.version.product.image"
    _description = "Product Version Media"
    _order = "sequence, id"

    version_id = fields.Many2one(
        comodel_name="website.page.version",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=10)
    name = fields.Char()
    image_1920 = fields.Image(max_width=1920, max_height=1920)
    video_url = fields.Char(string="Video URL")

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.version_id._sync_product_images_into_snapshot()
        return records

    def write(self, vals):
        res = super().write(vals)
        self.version_id._sync_product_images_into_snapshot()
        return res

    def unlink(self):
        versions = self.version_id
        res = super().unlink()
        versions._sync_product_images_into_snapshot()
        return res


class WebsitePageVersionProductAttribute(models.Model):
    """Attributes of a product version, applied when it is activated."""

    _name = "website.page.version.product.attribute"
    _description = "Product Version Attribute"
    _order = "sequence, id"

    version_id = fields.Many2one(
        comodel_name="website.page.version",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=10)
    attribute_id = fields.Many2one(
        comodel_name="product.attribute",
        required=True,
        ondelete="restrict",
    )
    value_ids = fields.Many2many(
        comodel_name="product.attribute.value",
        relation="wpv_product_version_attr_value_rel",
        column1="version_line_id",
        column2="value_id",
        string="Values",
    )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.version_id._sync_product_attributes_into_snapshot()
        return records

    def write(self, vals):
        res = super().write(vals)
        self.version_id._sync_product_attributes_into_snapshot()
        return res

    def unlink(self):
        versions = self.version_id
        res = super().unlink()
        versions._sync_product_attributes_into_snapshot()
        return res
