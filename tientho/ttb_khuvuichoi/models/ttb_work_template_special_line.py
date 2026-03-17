# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class TtbWorkTemplateSpecialLine(models.Model):
    _name = 'ttb.work.template.special.line'
    _description = 'Lịch áp dụng đặc biệt (Mẫu công việc)'
    _order = 'template_id, dayofweek, id'

    template_id = fields.Many2one(
        'ttb.work.template',
        string='Mẫu công việc',
        required=True,
        ondelete='cascade',
    )

    name = fields.Char(string='Tên')

    dayofweek = fields.Selection(
        selection=[
            ('0', 'Thứ Hai'),
            ('1', 'Thứ Ba'),
            ('2', 'Thứ Tư'),
            ('3', 'Thứ Năm'),
            ('4', 'Thứ Sáu'),
            ('5', 'Thứ Bảy'),
            ('6', 'Chủ Nhật'),
        ],
        string='Ngày trong tuần',
        required=True,
        default='0',
    )

    repeat_minutes = fields.Integer(string='Tần suất thực hiện (phút)', required=True, default=60)

    apply_date_from = fields.Date(string='Áp dụng từ ngày')
    apply_date_to = fields.Date(string='Áp dụng đến ngày')

    @api.constrains('repeat_minutes')
    def _check_repeat_minutes(self):
        for rec in self:
            if rec.repeat_minutes is not None and rec.repeat_minutes <= 0:
                raise ValidationError(_('Tần suất thực hiện (phút) phải lớn hơn 0.'))

    @api.constrains('apply_date_from', 'apply_date_to')
    def _check_apply_date_range(self):
        for rec in self:
            if rec.apply_date_from and rec.apply_date_to and rec.apply_date_from > rec.apply_date_to:
                raise ValidationError(_('Khoảng ngày áp dụng không hợp lệ (Từ ngày > Đến ngày).'))

