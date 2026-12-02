# Chuẩn bị seed hàng loạt khi deploy

Tài liệu này ghi các bước chuẩn bị cho đội deploy sau khi bản lịch sử rủi ro được review và phát hành. Chưa có workspace nào trên Cloud SQL được tạo bởi tài liệu này. Neon chỉ dùng cho development.

Luồng GCP tự động hiện tại nằm trong [hướng dẫn thiết lập và vận hành CI/CD](../../deploy/gcp/README.md): release `master` chỉ migrate/deploy; workflow seed riêng chạy thủ công với `new` hoặc `resume`. Seed lấy đúng API digest đang phục vụ, lưu archive riêng tư bất biến trước apply và resume bằng archive gốc, không tạo lại tài khoản. Người vận hành tải guide đã điền 51 vị trí đăng nhập và 10 handout từ bucket, rồi cập nhật/phát bản Drive riêng tư bằng tay. Chưa có project, IAM hoặc hosted UAT được nghiệm thu; lượt Neon và tài liệu Drive hiện tại không đổi. Các lệnh CLI bên dưới dành cho phương án operator-hosted riêng, không chạy song song với workflow production.

## Lượt UAT development ngày 2/12/2026

Đã áp dụng batch riêng `uat-20261202-risk17` lên Neon development từ source `912f231`: 10 bộ, 30 workspace, 180 tài khoản. Seed hoàn tất lúc 18:20:56 +07; hạn dùng 15/12/2026 lúc 23:59:59 +07. Đã đối chiếu toàn bộ mật khẩu với hash, 17 giao dịch seed/workspace, baseline Bình 7 mẫu / trung vị 1.000.000 / ngưỡng 3.000.000 VND, số dư Bình 5.000.000 và Cafe 1.900.000. Ba batch dev cũ được giữ nguyên. Không chạy giao dịch test trên các workspace mới khi xác minh.

Đây là suite UAT development, không phải dữ liệu Cloud SQL hay bộ đã được nghiệm thu cho chấm chính thức. Manifest, handout và hồ sơ provisioning có quyền truy cập riêng ngoài Git. Tài liệu Google Drive của đội UAT điền thông tin đăng nhập tại từng bước; bản trong repository chỉ giữ placeholder. Chạy backend ở `judge` mode theo [hướng dẫn UAT](uat-guide.md#khởi-động-lượt-uat-local-dùng-neon-development), vì việc seed không đổi cấu hình đăng nhập của ứng dụng.

## Cấu trúc và nguồn dữ liệu

- Một suite gồm 10 bộ giám khảo, mỗi bộ có ba sandbox: `MAIN_REFUND`, `FALSE_POSITIVE` và `INSUFFICIENT_EVIDENCE`. Tổng cộng 30 sandbox, mỗi sandbox sáu tài khoản, tức 180 thông tin đăng nhập.
- Các sandbox cùng kịch bản được tạo từ cùng một recipe trong `Backend/app/demo/fixtures.py`, với UUID và tài khoản riêng. Lịch sử, số dư, ledger, báo cáo và quyền truy cập sau đó độc lập giữa các sandbox.
- Manifest lưu thông tin tài khoản, kịch bản và hạn dùng; **manifest không chứa hoặc khóa mã nguồn seed**. Bản backend thực thi lệnh `apply` mới quyết định dữ liệu khởi tạo. Cần ghi SHA hoặc digest image backend đã review cùng batch, thời điểm tạo, hạn dùng, target database và người thực hiện vào hồ sơ vận hành riêng.
- Sandbox cũ tiếp tục mang dữ liệu cũ. Apply lại cùng manifest kiểm tra tài khoản và giữ nguyên trạng thái, không đặt lại giao dịch. Tạo batch và thư mục mới nếu cần bộ dữ liệu mới.

## Trước khi cấp bộ chấm

1. Đội deploy chọn project GCP, Cloud SQL PostgreSQL, kết nối và quyền riêng cho tài khoản provisioning theo [GCP runbook](cloud-deployment.md). Xác nhận database đích và migration head `0002_judge_auth` trước khi ghi dữ liệu.
2. Chốt revision đã review. Kiểm tra backend dùng để seed chạy đúng SHA/digest đó và UI/API cùng bản tương thích. Chọn hạn sandbox bao phủ toàn bộ buổi chấm và thời gian dự phòng, dùng múi giờ `+07:00`.
3. Tạo một workspace smoke riêng từ cùng revision, không lấy một trong 30 workspace của giám khảo. Chạy các ca rủi ro, chuyển/nhận và hoàn tiền. Chỉ sau khi smoke pass mới cấp suite mới.
4. Seed profile Bình có giao dịch đủ điều kiện cũ nhất ở 12 ngày trước thời điểm tạo; dưới rule 30 ngày, các mốc số liệu trong UAT chỉ ổn định đến trước khi giao dịch đó quá 30 ngày. Ghi thời điểm seed và test; tạo batch mới nếu cần một bộ dữ liệu sạch sau mốc này.

## Tạo và áp dụng suite

Từ `Backend/` của bản đã khóa, với thư mục cha riêng tư đã tồn tại ngoài repository, chạy lệnh generate với tên batch mới và hạn thực tế:

```text
uv run python -m app.provision_judge_suite generate --batch <ten-batch-moi> --expires-at <YYYY-MM-DDTHH:MM:SS+07:00> --out <thu-muc-moi-rieng-tu-ngoai-repo>
uv run python -m app.provision_judge_suite apply --suite <cung-thu-muc-rieng-tu>
```

Lệnh apply cần `DATABASE_URL` của tài khoản provisioning, được cấu hình riêng trên host có kết nối Cloud SQL. Không dán URL database, mật khẩu hay nội dung manifest vào terminal ghi log, Git hoặc PR. Công cụ kiểm tra 10 handout khớp ba manifest trước khi ghi. Mỗi kịch bản áp dụng trong một transaction; nếu bị dừng giữa các kịch bản, retry bằng chính thư mục đó và cùng revision. Một suite mới hoàn tất báo 30 workspace được tạo; retry báo các workspace đã tồn tại.

## Đối chiếu sau seed

Đối chiếu 10 handout, ba kịch bản và sáu vai mỗi kịch bản; giữ ba manifest và `suite.json` cho người vận hành. Đăng nhập trên workspace smoke để xác nhận Linh 10.000.000đ, Bình 5.000.000đ và Corner Cafe 1.900.000đ; so sánh cùng giao dịch 2.500.000đ theo ca UAT cho Linh và Bình. Kiểm tra nhận tiền, HOLD/READY, báo cáo và phân quyền giữa các workspace. Ghi kết quả thực tế, revision và thời gian.

Sau khi kiểm tra HTTPS và các ca trong [UAT guide](uat-guide.md), gửi riêng từng `judge-01.json` đến `judge-10.json` cho đúng giám khảo kèm URL và hướng dẫn. Đừng dùng tài khoản smoke đã thay đổi dữ liệu làm bộ giám khảo. Workspace hết hạn sẽ ngừng truy cập; job maintenance có thể dọn dữ liệu sau thời gian grace 24 giờ. Việc chạy job, kết nối storage và khôi phục dữ liệu thuộc [GCP runbook](cloud-deployment.md).
