# CẤU HÌNH GOOGLE ANTIGRAVITY CHO DỰ ÁN ODOO 18

## 1. Nguyên tắc cốt lõi (Core Principles)
- **Tuyệt đối không** sửa đổi mã nguồn lõi (base code) của Odoo. Mọi thay đổi phải được thực hiện thông qua cơ chế kế thừa (inheritance) trong thư mục `custom_addons`.
- Mã nguồn phải tuân thủ tiêu chuẩn PEP 8 cho Python và chuẩn Odoo Guidelines.
- Phiên bản môi trường: Python 3.10+ và Odoo 18.0.

## 2. Quy tắc Backend (Python ORM)
- Sử dụng API mới của Odoo (`@api.model`, `@api.depends`, `@api.constrains`, `@api.onchange`).
- Khi kế thừa model, luôn sử dụng `_inherit = 'tên.model'`.
- Tối ưu hóa truy vấn cơ sở dữ liệu: Hạn chế vòng lặp FOR gọi ORM. Sử dụng `mapped()`, `filtered()`, và `search()` hiệu quả.
- Luôn xử lý đa ngôn ngữ: Các chuỗi (strings) hiển thị cho người dùng phải được bọc trong hàm `_()`.

## 3. Quy tắc Frontend (Views & OWL)
- **Views (XML):** - Đặt `id` rõ ràng và duy nhất. 
  - Sử dụng XPath (`<xpath expr="..." position="...">`) chính xác để can thiệp vào view gốc.
  - Ưu tiên sử dụng `t-out` thay vì `t-esc` trong QWeb để tránh lỗi XSS.
- **JavaScript/UI:** Bắt buộc sử dụng OWL (Odoo Web Library) phiên bản mới nhất cho các component giao diện. Không sử dụng các legacy widget của bản cũ.

## 4. Bảo mật và Quyền (Security)
- Mọi model mới bắt buộc phải có khai báo quyền trong file `security/ir.model.access.csv`.
- Nếu có logic phân quyền phức tạp, phải tạo Record Rules trong tệp XML thuộc thư mục `security/`.

## 5. Quản lý Phiên bản (Git Workflow)
- Phải hỏi trước khi tạo nhánh mới hoặc commit lên git
- Trước khi viết code mới, tự động tạo một nhánh (branch) Git theo định dạng: `feature/tên-tính-năng` hoặc `bugfix/mã-lỗi`.
- Viết commit message rõ ràng, tóm tắt sự thay đổi (VD: `[FIX] sale_custom: resolve discount calculation error`). Không commit các file tạm hoặc database lớn.