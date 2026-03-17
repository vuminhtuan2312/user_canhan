# -*- coding: utf-8 -*-
from odoo import models, fields, api

class TtbWorkTemplate(models.Model):
    # Đổi tên từ ttb.task.template thành ttb.work.template để tránh trùng lặp
    _name = 'ttb.work.template'
    _description = 'Mẫu công việc'
    _order = 'name'

    name = fields.Char(string='Tên công việc', required=True)
    description = fields.Html(string='Hướng dẫn thực hiện')
    expected_result = fields.Text(string='Kết quả đầu ra')
    avoid_errors = fields.Text(string='Lỗi cần tránh')
    
    duration_minutes = fields.Integer(string='Số phút thực hiện')
    frequency_minutes = fields.Integer(string='Tần suất lặp lại (phút)', help="Tần suất lặp lại trong ca")

    is_special_apply = fields.Boolean(string='Áp dụng đặc biệt', default=False)
    special_line_ids = fields.One2many(
        comodel_name='ttb.work.template.special.line',
        inverse_name='template_id',
        string='Lịch áp dụng đặc biệt',
    )
    
    area_ids = fields.Many2many(
        comodel_name='ttb.area',
        string='Khu vực áp dụng'
    )
    area_type = fields.Selection(
        selection='_get_area_type_selection',
        string='Loại khu vực',
        compute='_compute_area_type',
        store=True,
    )
    
    is_active = fields.Boolean(string='Đang hoạt động', default=True)

    def _get_area_type_selection(self):
        """Dùng chung selection với ttb.area (trường type)."""
        return self.env['ttb.area']._fields['type'].selection

    @api.depends('area_ids', 'area_ids.type')
    def _compute_area_type(self):
        for rec in self:
            if not rec.area_ids:
                rec.area_type = False
                continue
            # Bỏ qua các khu vực chưa cấu hình Loại khu vực (type = False)
            types = list({t for t in rec.area_ids.mapped('type') if t})
            if len(types) == 1:
                rec.area_type = types[0]
            else:
                rec.area_type = False