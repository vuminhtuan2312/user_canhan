from odoo import api, fields, models
import logging
_logger = logging.getLogger(__name__)


class SupplierInfo(models.Model):
    _inherit = 'product.supplierinfo'

    augges_code = fields.Char("Auggess Code", index=True)

    @api.model
    def sync_create(self):
        """Hàm đồng bộ dữ liệu bảng giá từ Augges về Odoo"""
        conn = self.env['ttb.tools'].get_mssql_connection()
        cursor = conn.cursor()

        last_sync_id = int(self.env['ttb.tools'].get_mssql_config("mssql.product_supplierinfo.last_sync_id_create", "0"))
        
        while True:

            # Lấy dữ liệu từ bảng sản phẩm MSSQL
            cursor.execute(f"""
SELECT top 1000
    SlNxD.ID_Hang,
    SlNxD.ID_Dt,
    SlNxD.Don_Gia1
FROM
    SlNxD
    JOIN (
        SELECT
            SlNxD.ID_Hang,
            SlNxD.ID_Dt,
            SlNxD.SNgay,
            MAX(ID) AS ID,
            MAX(Stt) AS Stt
        FROM
            SlNxD
            JOIN (
                SELECT
                    SlNxD.ID_Hang,
                    SlNxD.ID_Dt,
                    MAX(SlNxD.SNgay) AS SNgay
                FROM
                    SlNxD
                    JOIN SlNxM ON SlNxM.ID = SlNxD.ID
                    JOIN DmNx ON DmNx.ID = SlNxM.ID_Nx
                WHERE
                    DmNx.Ma_Ct = 'NM'
                GROUP BY
                    SlNxD.ID_Hang,
                    SlNxD.ID_Dt
            ) AS xxx ON xxx.ID_Hang = SlNxD.ID_Hang
            AND xxx.ID_Dt = SlNxD.ID_Dt
            AND xxx.SNgay = SlNxD.SNgay
        GROUP BY
            SlNxD.ID_Hang,
            SlNxD.ID_Dt,
            SlNxD.SNgay
    ) yyy ON yyy.ID_Hang = SlNxD.ID_Hang
    AND yyy.ID_Dt = SlNxD.ID_Dt
    AND yyy.SNgay = SlNxD.SNgay
    AND yyy.ID = SlNxD.ID
    AND yyy.Stt = SlNxD.Stt

    AND SlNxD.ID_Hang > {last_sync_id}
order by SlNxD.ID_Hang asc
            """)

            product_prices = cursor.fetchall()
            if not product_prices: break

            for row in product_prices:
                augges_id_product = row.ID_Hang
                augges_id_vendor = row.ID_Dt

                product = self.env['product.template'].search([('augges_id', '=', augges_id_product)])
                if not product: continue
                vendor = self.env['res.partner'].search([('augges_id', '=', augges_id_vendor)])
                if not vendor: continue

                augges_code = '%s-%s' % (product.augges_id, vendor.augges_id)
                # Kiểm tra nếu sản phẩm đã tồn tại trong Odoo
                existed = self.sudo().with_context(active_test=False).search([("augges_code", "=", augges_code)], limit=1)

                if not existed:
                    self.create({
                        'augges_code': augges_code,
                        'product_tmpl_id': product.id,
                        'partner_id': vendor.id,
                        'price': row.Don_Gia1,
                        'date_start': '2024-04-01',
                        'date_end': '9999-01-01',
                    })
                    _logger.info(f"Created new vendor price: {augges_code}")

                last_sync_id = max(last_sync_id, augges_id_product)
            self.env["ir.config_parameter"].sudo().set_param("mssql.product_supplierinfo.last_sync_id_create", str(last_sync_id))
            self.env.cr.commit()  # Commit từng bản ghi sau khi insert/update
        
        # Cập nhật ID lớn nhất đã đồng bộ
        self.env["ir.config_parameter"].sudo().set_param("mssql.product_supplierinfo.last_sync_id_create", str(last_sync_id))

        cursor.close()
        conn.close()
        _logger.info("vendor price create completed successfully!")

    @api.model
    def load(self, fields, data):
        """
        Ghi đè trực tiếp hàm load() của base_import để tối ưu tìm kiếm quan hệ
        Biến độ phức tạp của name_search từ O(N) thành O(1) in-memory
        """
        # Tránh can thiệp gián đoạn bằng cách copy fields và data ra list mới
        new_fields = list(fields)
        new_data = [list(row) for row in data]
        # Cấu hình field nào cần Cache map ID dựa trên các trường search điển hình
        optimize_config = {
            'partner_id': {
                'model': 'res.partner',
                'search_fields': ['ref', 'name', 'vat'],
            },
            'product_tmpl_id': {
                'model': 'product.template',
                'search_fields': ['default_code', 'barcode', 'name'],
            },
            'product_id': {
                'model': 'product.product',
                'search_fields': ['default_code', 'barcode', 'name'],
            }
        }
        for field_name, config in optimize_config.items():
            # Chỉ tối ưu nếu Field đó được người dùng chọn import
            if field_name in new_fields:
                idx = new_fields.index(field_name)

                # 1. Thu thập toàn bộ các Text từ file import (chỉ lấy unique set để giảm query)
                raw_values = {
                    str(row[idx]).strip()
                    for row in new_data
                    if row[idx] and str(row[idx]).strip()
                }
                if not raw_values:
                    continue
                # 2. Xây dựng domain search gồm nhiều trường (Mã, Barcode, Text) với điều kiện OR
                domain = []
                for s_field in config['search_fields']:
                    domain = ['|'] + domain if domain else domain
                    domain.append((s_field, 'in', list(raw_values)))
                # 3. Query 1 Lần Duy Nhất (Bulk Fetch) từ DB
                fetch_fields = ['id'] + config['search_fields']
                records = self.env[config['model']].with_context(active_test=False).search_read(
                    domain, fetch_fields
                )
                # 4. Đưa vào Map Dictionary in-memory
                id_map = {}
                for rec in records:
                    for s_field in config['search_fields']:
                        val = rec.get(s_field)
                        if val:
                            id_map[str(val).strip()] = rec['id']
                # 5. Ghi đè: Thay Text tham chiếu bằng ID Database (Integer)
                for row in new_data:
                    cell_val = str(row[idx]).strip() if row[idx] else False
                    if cell_val and cell_val in id_map:
                        row[idx] = id_map[cell_val]
                # 6. Ép chuẩn Import: Thêm Hậu tố "/.id" để chặn cơ chế name_search của thằng base_import sau class này
                new_fields[idx] = f'{field_name}/.id'

        # Đẩy trả ngược data sạch đã được gán ID cho base_import xử lý bước Save
        return super(SupplierInfo, self).load(new_fields, new_data)
