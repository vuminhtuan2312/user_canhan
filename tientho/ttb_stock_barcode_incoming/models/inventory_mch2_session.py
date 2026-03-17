from odoo import models, fields

class InventoryMCH2Session(models.Model):
    _name = 'inventory.mch2.session'
    _description = 'Phiên kiểm kê MCH2'

    # Đợt kiểm kê tổng
    inventory_id = fields.Many2one(
        'period.inventory',
        string='Đợt kiểm kê',
        required=True
    )

    # Nhóm MCH2 đang kiểm kê
    mch2 = fields.Char(
        string='MCH2'
    )

    # Trạng thái workflow
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('in_progress', 'In Progress'),
            ('done', 'Done'),
            ('cancel', 'Cancel'),
            ('closing', 'Closing'),
        ],
        string='Trạng thái',
        default='draft',
        tracking=True
    )

    # Thời điểm bắt đầu
    start_time = fields.Datetime(
        string='Thời điểm bắt đầu'
    )

    # Thời điểm kết thúc
    end_time = fields.Datetime(
        string='Thời điểm kết thúc'
    )

    # Danh sách phiếu kiểm kê
    phieu_kk_ids = fields.One2many(
        'stock.picking',
        'phieu_kk_id',
        string='Danh sách phiếu KK'
    )

    # Danh sách phiếu hậu kiểm 1
    hk1_ids = fields.One2many(
        'stock.picking',
        'hk1_id',
        string='Danh sách phiếu HK1'
    )

    # Phiếu hậu kiểm A (sản phẩm chưa kiểm kê)
    hk_a_ids = fields.One2many(
        'stock.picking',
        'hk_a_id',
        string='Danh sách phiếu HK-A'
    )

    is_auto_create_hka_picking = fields.Boolean(
        string='Đã tự động tạo phiếu HK-A',
        default=False,
    )

    def _cron_auto_create_hka_picking(self):
        session = self.search([('state', '=', 'closing')], limit=1)
        lines = self.env['inventory.augges.stock.sync'].search([
            ('mch2', '=', session.mch2),
            ('is_inventoried', '=', False),
            ('has_mch2', '=', True),
            ('qty', '!=', 0),
        ], order='augges_sync_order')
        if not lines:
            session.state = 'done'
            return
        batch_size = 20
        batches = [lines[i:i + batch_size] for i in range(0, len(lines), batch_size)]
        picking_type = self.env['stock.picking.type'].search([
            ('code', '=', 'inventory_counting')
        ], limit=1)

        for index, batch in enumerate(batches, start=1):
            picking = self.env['stock.picking'].create({
                'picking_type_id': picking_type.id,
                'origin': f"[{session.mch2_code} | {session.mch2_name}-SP không kiểm kê-{index}]",
            })

        move_vals = []

        for line in batch:
            move_vals.append({
                'name': line.product_id.display_name,
                'product_id': line.product_id.id,
                'product_uom_qty': 0,
                'product_uom': line.product_id.uom_id.id,
                'picking_id': picking.id,
                'line_state': 'pending'
            })

        self.env['stock.move'].create(move_vals)

        session.is_auto_create_hka_picking = True
