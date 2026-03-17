import xmlrpc.client
import sys

# Script để lấy cấu trúc bảng và tính tỷ lệ dữ liệu của bảng DmH trên MSSQL Augges
# Thông qua XML-RPC của Odoo gọi hàm từ ttb.tools (nếu có) hoặc in ra câu SQL cần chạy

print("Vui lòng chạy lệnh sau trên môi trường Odoo shell (odoo-bin shell -c odoo.conf -d tientho):")
print('-----------------------------------------------------------------------------------------')
print('''
env.cr.execute("SELECT 1") # Đảm bảo cursor hoạt động
conn = env['ttb.tools'].get_mssql_connection_send()
cursor = conn.cursor()

# 1. Đếm tổng số bản ghi
cursor.execute("SELECT COUNT(*) FROM DmH")
total_records = cursor.fetchone()[0]
print(f"Tổng số bản ghi DmH: {total_records}")

# 2. Lấy danh sách cột
cursor.execute("SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'DmH'")
columns = [row[0] for row in cursor.fetchall()]

# 3. Tính tỷ lệ từng cột
print("Các cột có tỷ lệ dữ liệu > 70%:")
for col in columns:
    try:
        query = f"SELECT COUNT({col}) FROM DmH WHERE {col} IS NOT NULL AND CAST({col} AS VARCHAR(MAX)) != ''"
        cursor.execute(query)
        filled = cursor.fetchone()[0]
        ratio = (filled / total_records) * 100 if total_records > 0 else 0
        if ratio > 70:
            print(f"- {col}: {ratio:.2f}% ({filled}/{total_records})")
    except Exception as e:
        # Bỏ qua các cột không parse được hoặc lỗi kiểu dữ liệu
        pass

cursor.close()
conn.close()
''')
print('-----------------------------------------------------------------------------------------')
