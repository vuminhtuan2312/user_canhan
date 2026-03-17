# -*- coding: utf-8 -*-
import logging
import csv
import os
import tempfile
from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class InventoryAuggesStockSnapshot(models.Model):
    _name = "inventory.augges.stock.snapshot"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Snapshot tồn Augges phục vụ kiểm kê"
    _order = "warehouse_id, product_id"

    branch_id = fields.Many2one("ttb.branch", string="Cơ sở", index=True, tracking=True)
    warehouse_id = fields.Many2one("stock.warehouse", string="Kho cơ sở", index=True, tracking=True)
    product_id = fields.Many2one("product.product", string="Sản phẩm", index=True, tracking=True)
    qty = fields.Float(string="Số lượng tồn", required=True, tracking=True)
    augges_warehouse_id = fields.Integer(string="ID kho Augges", index=True)
    augges_product_id = fields.Integer(string="ID sản phẩm Augges", index=True)
    synced_at = fields.Datetime(string="Thời điểm đồng bộ", readonly=True)

    @api.model
    def cron_sync_from_augges(self):
        self.sync_from_augges()

    @api.model
    def action_sync_now(self):
        self.sync_from_augges()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Thành công"),
                "message": _("Đã đồng bộ snapshot tồn Augges."),
                "type": "success",
            },
        }

    @api.model
    def sync_from_augges(self):
        """B1: archive old snapshot; B2: full insert via COPY; B3: update mapped ids."""
        now = fields.Datetime.now()
        self._archive_current_snapshot(now)
        self._sync_full_snapshot(now)

    @api.model
    def _archive_current_snapshot(self, archived_at):
        self.env.cr.execute(
            """
            INSERT INTO inventory_augges_stock_snapshot_history (
                branch_id,
                warehouse_id,
                product_id,
                qty,
                augges_warehouse_id,
                augges_product_id,
                synced_at,
                archived_at
            )
            SELECT
                branch_id,
                warehouse_id,
                product_id,
                qty,
                augges_warehouse_id,
                augges_product_id,
                synced_at,
                %s
            FROM inventory_augges_stock_snapshot
            """,
            (archived_at,),
        )
        self.env.cr.execute("DELETE FROM inventory_augges_stock_snapshot")

    @api.model
    def _sync_full_snapshot(self, synced_at):
        day = fields.Date.today()
        nam = day.strftime("%Y")
        sngay = day.strftime("%y%m%d")
        dau_nam = day.strftime("%y0101")

        query = f"""
            SELECT ID_Kho, ID_Hang, SUM(Sl_Cky) AS SL_Ton
            FROM (
                SELECT Htk.ID_Kho, Htk.ID_Hang, SUM(Htk.So_Luong) AS Sl_Cky
                FROM Htk
                WHERE HTK.Nam = {nam} AND HtK.ID_Dv = 0 AND Htk.Mm = 1 AND Htk.ID_Kho IS NOT NULL
                GROUP BY Htk.ID_Kho, Htk.ID_Hang

                UNION ALL
                SELECT SlNxM.ID_Kho, SlNxD.ID_Hang,
                    SUM(CASE WHEN DmNx.Ma_Ct IN ('NK','NM','PN','NS','NL') THEN SlNxD.So_Luong ELSE -SlNxD.So_Luong END) AS Sl_Cky
                FROM SlNxD
                LEFT JOIN SlNxM ON SlNxD.ID = SlNxM.ID
                LEFT JOIN DmNx ON SlNxM.ID_Nx = DmNx.ID
                WHERE SlNxM.Sngay >= '{dau_nam}' AND SlNxM.Sngay <= '{sngay}' AND SlNxM.ID_Dv = 0 AND SlNxD.ID_Kho IS NOT NULL
                GROUP BY SlNxM.ID_Kho, SlNxD.ID_Hang

                UNION ALL
                SELECT SlBlM.ID_Kho, SlBlD.ID_Hang, SUM(-SlBlD.So_Luong) AS Sl_Cky
                FROM SlBlD
                LEFT JOIN SlBlM ON SlBlD.ID = SlBlM.ID
                WHERE SlBlM.Sngay >= '{dau_nam}' AND SlBlM.Sngay <= '{sngay}' AND SlBlM.ID_Dv = 0 AND ISNULL(SlBlD.ID_Kho, SlBlM.ID_Kho) IS NOT NULL
                GROUP BY SlBlM.ID_Kho, SlBlD.ID_Hang

                UNION ALL
                SELECT SlDcD.ID_KhoX AS ID_Kho, SlDcD.ID_Hang, SUM(-SlDcD.So_Luong) AS Sl_Cky
                FROM SlDcD
                LEFT JOIN SlDcM ON SlDcD.ID = SlDcM.ID
                WHERE SlDcM.Sngay >= '{dau_nam}' AND SlDcM.Sngay <= '{sngay}' AND SlDcM.ID_Dv = 0 AND SlDcD.ID_KhoX IS NOT NULL
                GROUP BY SlDcD.ID_KhoX, SlDcD.ID_Hang

                UNION ALL
                SELECT SlDcD.ID_KhoN AS ID_Kho, SlDcD.ID_Hang, SUM(SlDcD.So_Luong) AS Sl_Cky
                FROM SlDcD
                LEFT JOIN SlDcM ON SlDcD.ID = SlDcM.ID
                WHERE SlDcM.Sngay >= '{dau_nam}' AND SlDcM.Sngay <= '{sngay}' AND SlDcM.ID_Dv = 0 AND SlDcD.ID_KhoN IS NOT NULL
                GROUP BY SlDcD.ID_KhoN, SlDcD.ID_Hang
            ) AS Dt_Hang
            GROUP BY ID_Kho, ID_Hang
            HAVING SUM(Sl_Cky) <> 0
        """

        conn = self.env["ttb.tools"].get_mssql_connection()
        cursor = conn.cursor()
        temp_file = tempfile.NamedTemporaryFile(
            delete=False,
            suffix=".csv",
            mode="w",
            newline="",
            encoding="utf-8",
        )
        inserted_count = 0
        try:
            # B2. Lấy tồn mới từ Augges và stream ra CSV theo batch để giảm RAM
            cursor.execute(query)
            writer = csv.writer(temp_file)

            while True:
                rows = cursor.fetchmany(10000)
                if not rows:
                    break
                for row in rows:
                    writer.writerow([
                        row[0],  # ID_Kho
                        row[1],  # ID_Hang
                        row[2],  # SL_Ton
                    ])
                    inserted_count += 1
        finally:
            temp_file.close()
            cursor.close()
            conn.close()

        if inserted_count == 0:
            if os.path.exists(temp_file.name):
                os.unlink(temp_file.name)
            _logger.info("AUGGES snapshot sync done: fetched=0, inserted=0")
            return

        # B3. Insert full snapshot theo cơ chế COPY CSV
        try:
            with open(temp_file.name, "r", encoding="utf-8") as file_stream:
                self.env.cr.copy_expert(
                    """
                    COPY inventory_augges_stock_snapshot (augges_warehouse_id, augges_product_id, qty)
                    FROM STDIN WITH CSV
                    """,
                    file_stream,
                )
        finally:
            if os.path.exists(temp_file.name):
                os.unlink(temp_file.name)

        # B4. Update mapping ids + thời gian sau khi insert
        self.env.cr.execute(
            """
            UPDATE inventory_augges_stock_snapshot s
            SET
                warehouse_id = sw.id,
                branch_id = sw.ttb_branch_id
            FROM stock_warehouse sw
            WHERE sw.id_augges = s.augges_warehouse_id
            """
        )
        self.env.cr.execute(
            """
            UPDATE inventory_augges_stock_snapshot s
            SET product_id = pp.id
            FROM product_template pt
            JOIN product_product pp ON pp.product_tmpl_id = pt.id
            WHERE pt.augges_id = s.augges_product_id
            """
        )
        self.env.cr.execute(
            """
            UPDATE inventory_augges_stock_snapshot
            SET synced_at = %s
            """,
            (synced_at,),
        )
        _logger.info("AUGGES snapshot sync done: fetched=%s, inserted=%s", inserted_count, inserted_count)


class InventoryAuggesStockSnapshotHistory(models.Model):
    _name = "inventory.augges.stock.snapshot.history"
    _description = "Lịch sử snapshot tồn Augges phục vụ kiểm kê"
    _order = "archived_at desc, warehouse_id, product_id"

    branch_id = fields.Many2one("ttb.branch", string="Cơ sở", index=True)
    warehouse_id = fields.Many2one("stock.warehouse", string="Kho cơ sở", index=True)
    product_id = fields.Many2one("product.product", string="Sản phẩm", index=True)
    qty = fields.Float(string="Số lượng tồn", required=True)
    augges_warehouse_id = fields.Integer(string="ID kho Augges", index=True)
    augges_product_id = fields.Integer(string="ID sản phẩm Augges", index=True)
    synced_at = fields.Datetime(string="Thời điểm đồng bộ")
    archived_at = fields.Datetime(string="Thời điểm lưu lịch sử", required=True, index=True)
