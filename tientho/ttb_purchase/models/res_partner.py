import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_vendor = fields.Boolean(string='Là Nhà cung cấp', default=False)
    ttb_consign = fields.Boolean(string='Ký gửi', default=False)
    ttb_stock_limit = fields.Float(string='Hạn mức nhập kho vượt nhu cầu', default=0)

    phone = fields.Char(string='Điện thoại', required=True)
    street = fields.Char(string='Đường', required=True)
    street2 = fields.Char(string='Đường 2', required=True)
    city = fields.Char(string='Thành phố', required=True)
    state_id = fields.Many2one(string='Trạng thái', comodel_name='res.country.state', required=True)
    country_id = fields.Many2one(string='Quốc gia', comodel_name='res.country', required=True)

    def write(self, vals):
        res = super().write(vals)
        if 'is_vendor' in vals:
            if vals['is_vendor']:
                partners_to_update = self.filtered(lambda p: p.supplier_rank == 0)
                if partners_to_update:
                    super(ResPartner, partners_to_update).write({'supplier_rank': 1})
            else:
                super(ResPartner, self).write({'supplier_rank': 0})
        return res

    def _increase_rank(self, field, n=1):
        if field == 'supplier_rank':
            allowed = self.filtered('is_vendor')
            if allowed:
                return super(ResPartner, allowed)._increase_rank(field, n)
            return
        return super()._increase_rank(field, n)

    def action_sync_existing_vendors(self):
        """Server action: Đồng bộ NCC cũ - set is_vendor = True cho partner có supplier_rank > 0"""
        partners = self.env['res.partner'].sudo().search([
            ('supplier_rank', '>', 0),
            ('active', '=', True),
            ('is_vendor', '=', False),
        ])
        if partners:
            super(ResPartner, partners).write({'is_vendor': True})

        remaining = self.env['res.partner'].sudo().search_count([
            ('supplier_rank', '>', 0),
            ('active', '=', True),
            ('is_vendor', '=', False),
        ])
        _logger.info(
            'Đồng bộ NCC hoàn tất: cập nhật %d NCC, còn lại chưa đồng bộ: %d records.',
            len(partners), remaining
        )
