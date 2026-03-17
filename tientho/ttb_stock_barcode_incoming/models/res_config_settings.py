from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    augges_qty_threshold = fields.Integer(
        string="Ngưỡng tồn Augges cho phép nhập tay",
        config_parameter="ttb_stock_barcode_incoming.augges_qty_threshold",
        default=20,
        help="Với phiếu kiểm kê, nút +1/Sửa thông tin chỉ hiển thị khi tồn Augges >= ngưỡng này.",
    )
