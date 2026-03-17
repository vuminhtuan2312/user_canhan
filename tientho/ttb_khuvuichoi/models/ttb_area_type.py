from odoo import models, fields

class TtbAreaType(models.Model):
    _name = 'ttb.area.type'
    _description = 'Loại khu vực (cấu hình)'

    name = fields.Char(string='Tên', required=True)
    code = fields.Char(string='Mã', required=True)
