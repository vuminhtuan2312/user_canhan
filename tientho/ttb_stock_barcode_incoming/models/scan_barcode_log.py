import ast
import json
from pprint import pformat

from odoo import api, fields, models
from odoo.http import request as http_request


class ScanBarcodeLog(models.Model):
    _inherit = "scan.barcode.log"
    _order = "create_date desc, id desc"

    picking_id = fields.Many2one("stock.picking", string="Tên phiếu", index=True)
    quantity = fields.Float("Số lượng")
    product_id = fields.Many2one("product.product", string="Sản phẩm", index=True)
    res_id = fields.Integer(string="Record ID", index=True)
    model = fields.Char(string="Model", index=True, default="stock.picking")
    res_model = fields.Char(string="Res Model", index=True, default="stock.picking")
    phone_info = fields.Text(string="Điện thoại")
    phone_type = fields.Selection(
        [("android", "Android"), ("ios", "Ios"), ("pc", "Pc"), ("other", "Khác")],
        string="Loại điện thoại",
        index=True,
    )
    network_ip = fields.Char(string="Ip mạng", index=True)
    product_barcode_all = fields.Char(
        string="Toàn bộ mã sản phẩm",
        compute="_compute_product_barcode_all",
        store=True,
    )
    message_display = fields.Text(
        string="Thông tin (hiển thị)",
        compute="_compute_message_display",
    )
    log_type = fields.Selection([
        ("scan", "Quét mã"),
        ("increase", "Tăng số lượng"),
        ("decrease", "Giảm số lượng"),
        ("add", "Tăng giảm số lượng"),
        ("set", "Nhập số lượng"),
        ("open", "Quét mã mở formview"),
    ], "Loại log")

    def init(self):
        """Backfill picking_id from legacy res_id/res_model during module updates."""
        self.env.cr.execute(
            """
            UPDATE scan_barcode_log AS log
               SET picking_id = log.res_id
             WHERE log.picking_id IS NULL
               AND log.res_id IS NOT NULL
               AND COALESCE(log.res_model, log.model, 'stock.picking') = 'stock.picking'
               AND EXISTS (
                   SELECT 1
                     FROM stock_picking sp
                    WHERE sp.id = log.res_id
               )
            """
        )

    @api.model
    def _extract_request_metadata(self):
        req = getattr(http_request, "httprequest", None)
        if not req:
            return {}

        user_agent = req.user_agent
        user_agent_string = (user_agent.string or req.headers.get("User-Agent") or "").strip()
        agent_info = {
            "user_agent": user_agent_string,
            "browser": user_agent.browser or "",
            "version": user_agent.version or "",
            "platform": user_agent.platform or "",
            "language": req.headers.get("Accept-Language"),
        }
        info_text = pformat(agent_info, width=120, compact=False, sort_dicts=False)

        ua_lower = user_agent_string.lower()
        if "android" in ua_lower:
            phone_type = "android"
        elif any(token in ua_lower for token in ("iphone", "ipad", "ipod", "ios")):
            phone_type = "ios"
        elif user_agent_string:
            phone_type = "pc"
        else:
            phone_type = "other"

        ip_address = (
            req.headers.get("X-Forwarded-For")
            or req.headers.get("X-Real-IP")
            or req.environ.get("REMOTE_ADDR")
            or req.remote_addr
            or ""
        )
        if "," in ip_address:
            ip_address = ip_address.split(",")[0].strip()

        return {
            "phone_info": info_text,
            "phone_type": phone_type,
            "network_ip": ip_address,
        }

    @api.model_create_multi
    def create(self, vals_list):
        request_metadata = self._extract_request_metadata()
        for vals in vals_list:
            if request_metadata:
                vals.setdefault("phone_info", request_metadata.get("phone_info"))
                vals.setdefault("phone_type", request_metadata.get("phone_type"))
                vals.setdefault("network_ip", request_metadata.get("network_ip"))

            if vals.get("res_model") and not vals.get("model"):
                vals["model"] = vals["res_model"]
            elif vals.get("model") and not vals.get("res_model"):
                vals["res_model"] = vals["model"]

            target_model = vals.get("res_model") or vals.get("model")
            target_id = vals.get("res_id")
            if not vals.get("picking_id") and target_model == "stock.picking" and target_id:
                vals["picking_id"] = target_id

            if vals.get("product_id"):
                continue
            barcode = vals.get("barcode")
            if barcode:
                product = self.env["product.product"].search([("barcode_search", "=", barcode)], limit=1)
                if product:
                    vals["product_id"] = product.id
        return super().create(vals_list)

    @api.depends("product_id")
    def _compute_product_barcode_all(self):
        for rec in self:
            product = rec.product_id
            if not product:
                rec.product_barcode_all = False
                continue

            unique = []
            seen = set()
            for code in [
                product.barcode,
                product.default_code,
                product.barcode_k,
                product.barcode_vendor,
            ]:
                for item in str(code or "").split(","):
                    value = item.strip()
                    if not value or value in seen:
                        continue
                    seen.add(value)
                    unique.append(value)
            rec.product_barcode_all = ",".join(unique) if unique else False

    @api.depends("message")
    def _compute_message_display(self):
        for rec in self:
            raw_message = rec.message or ""
            formatted = raw_message
            if raw_message:
                stripped = raw_message.strip()
                parsed = None
                try:
                    parsed = json.loads(stripped)
                except Exception:
                    try:
                        parsed = ast.literal_eval(stripped)
                    except Exception:
                        parsed = None
                if parsed is not None:
                    formatted = pformat(parsed, width=120, compact=False, sort_dicts=False)
            rec.message_display = formatted
