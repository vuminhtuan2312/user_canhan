from odoo import api, fields, models, _


class ScanBarcodeLog(models.Model):
    _name = "scan.barcode.log"
    _description = "Log quét mã vạch sản phẩm"

    barcode = fields.Char('Barcode đã quét')
    is_found = fields.Boolean('Tìm thấy sản phẩm')
    message = fields.Text("Thông tin")
