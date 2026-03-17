from odoo import Command, models, fields, api, _, http
from odoo.http import request
from odoo.addons.stock_barcode.controllers.stock_barcode import StockBarcodeController

class StockBarcodeIncomingController(StockBarcodeController):

    @http.route('/stock_barcode/get_barcode_data', type='json', auth='user')
    def get_barcode_data(self, model, res_id):
        result = super().get_barcode_data(model, res_id)
        if result['data']['records']['stock.picking']:
            stock = request.env['stock.picking'].browse(result['data']['records']['stock.picking'][0].get('id'))
            if stock.picking_type_id.code == 'inventory_counting':
                if result['data']['records']['stock.move.line']:
                    for line in result['data']['records']['stock.move.line']:
                        move_id = line.get("move_id")
                        if move_id:
                            move = request.env['stock.move'].browse(move_id)
                            line['stock_qty'] = move.stock_qty
                            line['augges_qty_before_scan'] = move.augges_qty_before_scan or 0.0
                            line['original_quantity'] = sum(move.picking_id.inventory_origin_id.move_ids_without_package.filtered(lambda l: l.product_id == move.product_id).mapped('quantity')) if move.picking_id.inventory_origin_id else 0
                            if not move.picking_id.inventory_origin_id:
                                line['is_inventory_kk'] = False
                            else:
                                line['is_inventory_kk'] = True
                            if move.picking_id.mch_category_id != move.product_id.categ_id_level_2:
                                line['mch2_wrong'] = True
                            else:
                                line['mch2_wrong'] = False
                            if move.picking_id.inventory_origin_id:
                                diff_qty = sum(move.picking_id.inventory_origin_id.move_ids_without_package.filtered(lambda l: l.product_id == move.product_id).mapped('diff_qty'))
                            else:
                                diff_qty = move.diff_qty
                            line['diff_qty'] = diff_qty
                        line['create_user_login'] = request.env['res.users'].browse(line['create_uid']).login
                        line['login_user'] = request.env.user.login

                if result['data']['records']['stock.picking']:
                        if not stock.move_line_ids and stock.move_ids_without_package:
                            for line in stock.move_ids_without_package:
                                for move_line in line.move_line_ids:
                                    move_line.write({'picking_id': stock.id})
        return result


    @http.route('/stock_barcode/log_barcode_data', type='json', auth='user')
    def log_barcode_data(self, **kwargs):
        vals = {
            'barcode': kwargs.get('barcode', False),
            'res_id': kwargs.get('res_id', False),
            'log_type': kwargs.get('log_type', False),
        }
        extra = kwargs.get('extra', {})
        if 'model' in extra:
            vals['model'] = extra['model']
            vals['res_model'] = extra['model']
        else:
            vals['model'] = 'stock.picking'
            vals['res_model'] = 'stock.picking'

        if 'product_id' in extra:
            vals['product_id'] = extra['product_id']

        if 'quantity' in extra:
            vals['quantity'] = extra['quantity']

        if 'message' in extra:
            vals['message'] = str(extra['message'])

        if not vals.get('product_id') and vals.get('barcode'):
            product = request.env['product.product'].search([('barcode_search', '=', vals['barcode'])], limit=1)
            if product:
                vals['product_id'] = product.id

        request.env['scan.barcode.log'].create(vals)
