from odoo import fields, models, api


class TtbTaskReportLineHistory(models.Model):
    _name = 'ttb.task.report.line.history'
    _description = 'Lịch sử kết quả QA/QC'

    report_id = fields.Many2one(string='Phiếu đánh giá', comodel_name='ttb.task.report')
    cross_report_id = fields.Many2one(string='Phiếu chéo', comodel_name='ttb.task.report')
    score_type = fields.Selection([
        ('qa', 'QA'),
        ('qc', 'QC')
    ], string='Loại chấm')
    x_pass = fields.Boolean("Đạt")
    fail = fields.Boolean("Không đạt")
    note = fields.Text("Ghi chú")
    image_ids = fields.Many2many('ir.attachment', string='Hình ảnh')
    changed_by = fields.Many2one('res.users', string="Người thay đổi")
    changed_time = fields.Datetime(string="Thời gian thay đổi", default=fields.Datetime.now)
    template_line_id = fields.Many2one('ttb.task.template.line', string='Tiêu chí')
