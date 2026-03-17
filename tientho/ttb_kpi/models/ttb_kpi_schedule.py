from odoo import api, models, fields

class TtbKpiSchedule(models.Model):
    _name = 'ttb.kpi.schedule'
    _description = 'KPI Schedule'

    kpi_type_id = fields.Many2one('ttb.kpi.type', string='Loại KPI')
    day_of_week = fields.Selection([
        ('0', 'Thứ 2'),
        ('1', 'Thứ 3'),
        ('2', 'Thứ 4'),
        ('3', 'Thứ 5'),
        ('4', 'Thứ 6'),
        ('5', 'Thứ 7'),
        ('6', 'Chủ nhật'),
    ], string="Ngày sinh phiếu")

    deadline = fields.Selection([
        ('0', 'Thứ 2'),
        ('1', 'Thứ 3'),
        ('2', 'Thứ 4'),
        ('3', 'Thứ 5'),
        ('4', 'Thứ 6'),
        ('5', 'Thứ 7'),
        ('6', 'Chủ nhật'),
    ], string="Hạn chấm của phiếu")

    interval_type = fields.Selection([
        ('weekly', 'Hàng tuần'),
        ('biweekly', 'Cách tuần'),
    ], default='weekly', string='Tần xuất')
