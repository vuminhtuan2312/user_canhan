from odoo import models, fields, api, _


class SupplierDiscount(models.Model):
    _name = 'supplier.discount'
    _description = 'Chiết khấu nhà cung cấp'
    _order = 'id desc'

    partner_id = fields.Many2one(comodel_name='res.partner', string='Nhà cung cấp', required=True,)
    product_id = fields.Many2one(comodel_name='product.product', string='Sản phẩm',)
    discount_type = fields.Selection(
        selection=[
            ('fixed', 'Chiết khấu cố định'),
            ('monthly', 'Chiết khấu tháng'),
            ('product', 'Chiết khấu sản phẩm'),
        ],
        string='Loại chiết khấu',
        required=True,)
    discount_percentage = fields.Float(string='% Chiết khấu',digits=(5, 2),)
    date_start = fields.Datetime(string='Thời gian bắt đầu',)
    date_end = fields.Datetime(string='Thời gian kết thúc',)
