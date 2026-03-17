# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import timedelta


class TtbTaskDelayConfirmWizard(models.TransientModel):
    _name = 'ttb.task.delay.confirm.wizard'
    _description = 'Wizard Quản lý xác nhận Hoãn/Hủy'

    task_id = fields.Many2one('ttb.operational.task', string='Công việc', required=True)
    
    # Các trường hiển thị lại (Readonly)
    reason_id = fields.Many2one('ttb.pause.reason', string='Lý do nhân viên báo', readonly=True)
    note = fields.Text(string='Ghi chú của nhân viên', readonly=True)
    
    # Trường Quản lý nhập (bắt buộc chỉ khi không phải công việc báo hủy)
    delay_until = fields.Datetime(string='Hoãn đến khi')
    
    # Công việc báo với lý do để hủy => POPUP ẩn cột Thiết lập thời gian, xác nhận sẽ chuyển Hủy và xóa các đầu việc cùng tên khung giờ sau
    is_cancel_reason_task = fields.Boolean(compute='_compute_is_cancel_reason_task', string='Là báo hủy')

    @api.depends('task_id', 'task_id.state', 'task_id.delay_reason_id', 'task_id.delay_reason_id.is_cancel_reason')
    def _compute_is_cancel_reason_task(self):
        for wiz in self:
            t = wiz.task_id
            wiz.is_cancel_reason_task = (
                t.state == 'temp_cancel'
                or (t.delay_reason_id and t.delay_reason_id.is_cancel_reason)
            )

    def action_confirm_manager(self):
        self.ensure_one()
        task = self.task_id
        is_cancel = self.is_cancel_reason_task

        if is_cancel:
            # Xác nhận Hủy: không cần delay_until, chuyển sang Hủy và xóa các đầu công việc cùng tên (cùng template+area) tại khung giờ sau
            task.write({'state': 'cancel'})
            task._unlink_subsequent_same_type_in_area()
            if task.employee_id.user_id:
                task.activity_schedule(
                    act_type_xmlid='mail.mail_activity_data_todo',
                    user_id=task.employee_id.user_id.id,
                    summary=_('Yêu cầu hủy công việc đã được xác nhận. Công việc và các khung giờ sau cùng tên đã bị hủy.'),
                    note=_('Công việc: %s', task.name),
                )
            return {'type': 'ir.actions.act_window_close'}

        # Xác nhận Hoãn: giữ logic cũ (thiết lập thời gian hoãn)
        if not self.delay_until:
            raise UserError(_("Vui lòng chọn thời gian hoãn đến khi."))
        if self.delay_until < fields.Datetime.now():
            raise UserError(_("Thời gian hoãn không hợp lệ. Vui lòng chọn thời gian hoãn lớn hơn thời gian hiện tại."))

        duration = (task.template_id and task.template_id.duration_minutes) or 15
        duration_use = max(duration, 15)
        end_by_delay_calc = self.delay_until + timedelta(minutes=duration_use)
        old_planned_end = task.planned_date_end

        if old_planned_end and end_by_delay_calc < old_planned_end:
            planned_date_end_by_delay = False
        else:
            planned_date_end_by_delay = end_by_delay_calc

        task.write({
            'state': 'delayed',
            'delay_until': self.delay_until,
            'planned_date_end_by_delay': planned_date_end_by_delay,
        })

        task._unlink_subsequent_same_type_in_area()

        if task.employee_id.user_id:
            delay_until_str = fields.Datetime.to_string(self.delay_until) if self.delay_until else ''
            task.activity_schedule(
                act_type_xmlid='mail.mail_activity_data_todo',
                user_id=task.employee_id.user_id.id,
                summary=_('Yêu cầu tạm hoãn của bạn đã được hoãn đến %s', delay_until_str),
                note=_('Công việc: %s', task.name),
            )

        return {'type': 'ir.actions.act_window_close'}
