# Frontend ↔ OpenAPI v1.5.0 Integration & Gap Status

Tài liệu đối chiếu màn hình nghiệp vụ trong `Frontend/` với [openapi.yaml](./openapi.yaml) (**`v1.5.0`**). Các bảng nghiệp vụ dưới đây mô tả phần tích hợp có từ v1.4; phần xác thực judge được bổ sung ở mục 1.5.

> **Trạng thái tích hợp (29/11/2026):**
> - Toàn bộ tính năng `transfer` và `operator` đã **nối trực tiếp API thật** qua Axios + TanStack Query và proxy same-origin của Next.js (`/api/:path*` → `${BACKEND_ORIGIN ?? "http://localhost:8080"}/api/:path*`).
> - Toàn bộ dữ liệu mock (`transfer.mock.ts`, `operator.mock.ts`, `home.mock.ts`, `evaluate-risk.ts`, `analyze-message.ts`, `use-mock-investigation.ts`, `use-recipient-restriction.ts`, `use-transfer-recipients.ts`) đã được **xóa bỏ**.
> - Phiên làm việc sandbox (`MAIN_REFUND`) được tự động khởi tạo ở nền qua `<SessionGate role="CUSTOMER" | "OPERATOR">` (`GET /me` → `POST /demo/sessions` → `POST /demo/actors/select`), không hiển thị thanh demo UI.
>
> **Cập nhật xác thực (30/11/2026):** đăng nhập judge và logout thu hồi phiên được thêm theo OpenAPI v1.5.0. Đây là cập nhật mã local; xác minh runtime qua PostgreSQL và trình duyệt còn chờ, xem [validation record](validation.md).

## 0. Xác thực và chọn chế độ (OpenAPI v1.5.0)

| Chế độ từ `GET /api/v1/auth/mode` | Sign-in | Session và điều hướng | Quyền phía server |
| --- | --- | --- | --- |
| `demo` | Giữ bộ chọn ba kịch bản và actor picker hiện tại. | Demo controller tạo sandbox; `/me` xác thực actor hiện hành. | Demo session, actor selection và demo refund settlement chỉ hoạt động khi server ở demo mode. |
| `judge` | Username/password gửi tới `POST /api/v1/auth/login`; lỗi sai credentials/rate-limit được hiển thị trong form. | Cookie actor HttpOnly; `/me` khôi phục actor/sandbox sau reload. Điều hướng dùng role trả về từ BE. Logout gọi `POST /api/v1/auth/logout`, thu hồi phiên rồi xóa cookie/cache theo identity. | Tạo demo session và đổi demo actor bị chặn; thao tác settlement chỉ dành cho OPERATOR cùng sandbox. Customer không được gọi Ops write. |

`GET /api/v1/auth/mode` là nguồn sự thật; FE không suy ra mode từ local storage/cookie. Các bảng dưới đây vẫn áp dụng cho luồng nghiệp vụ dùng chung của demo và judge; **frontend browser smoke, reload, session expiry và cookie forwarding chưa được nghiệm thu ở HTTPS**.

---

## 1. Đối chiếu API đã nối theo Feature

### 1.1. Feature `home` (`src/features/home/`)
- Giao diện tĩnh (Hero + 4 thẻ giới thiệu tính năng + điều hướng `/transfer`, `/operator`). Không cần API.

### 1.2. Feature `transfer` — Khách hàng (`src/features/transfer/`)

| Khối UI trên Frontend | API đã nối (`openapi.yaml` v1.5.0) | Trạng thái | Ghi chú tích hợp |
| --- | --- | --- | --- |
| Tóm tắt số dư (`BalanceSummary`) | `GET /api/v1/me` | **Đã nối đủ** | Đọc `accounts[0]` (`balance_vnd`, `reserved_vnd`, `available_vnd`). |
| Chọn người nhận (`TransferForm`) | `GET /api/v1/recipients` | **Đã nối** | Bỏ tag hạn chế trên thẻ chọn nhanh theo nguyên tắc tín hiệu rủi ro chỉ lấy từ `assess`/`confirm`. |
| Tạo, đánh giá, xác nhận, hủy giao dịch (`TransferForm` + `RiskResult`) | `POST /api/v1/transfers`, `POST /api/v1/transfers/{id}/assess`, `POST /api/v1/transfers/{id}/confirm`, `POST /api/v1/transfers/{id}/cancel` | **Đã nối đủ** | Flow 3 bước (`DRAFT` → `assess` → `confirm`), xử lý `409 ACKNOWLEDGEMENT_REQUIRED`, hỗ trợ xác nhận lại khi `READY`. |
| Phân tích tin nhắn / ảnh (`ScreenshotAnalysis` + `AnalysisResultCard`) | `GET /api/v1/analyses`, `POST /api/v1/analyses`, `GET /api/v1/analyses/{id}/evidence` | **Đã nối đủ** | Hỗ trợ upload ảnh (PNG/JPEG/WebP ≤ 5 MiB) hoặc dán text, liên kết giao dịch (`GET /transfers`) & đơn hàng (`GET /orders`), lưu/khôi phục lịch sử phân tích khi reload. |
| Bối cảnh hoàn tiền (`RefundContext`) | `GET /api/v1/orders` | **Đã nối** | Lọc các đơn có `refund != null`; chỉ hiển thị `settled_at` khi đã tất toán (`SETTLED`). |
| Cảnh báo & cập nhật (`AlertsList`) | `GET /api/v1/notifications`, `POST /api/v1/notifications/{id}/read` | **Đã nối** | Hỗ trợ đánh dấu đã đọc; nhãn loại (`risk`/`refund`/`info`) suy ra từ tiêu đề & nội dung trên client. |
| Giao dịch gần đây (`RecentTransfers`) | `GET /api/v1/transfers`, `POST /api/v1/transfers/{id}/confirm`, `POST /api/v1/transfers/{id}/cancel` | **Đã nối đủ** | Hiển thị đủ 7 trạng thái; hỗ trợ hủy (`DRAFT`/`RISK_HELD`/`READY`) và xác nhận lại khi `READY`. |
| Báo cáo (`ReportsPanel`) | `GET /api/v1/reports`, `POST /api/v1/reports` | **Đã nối** | Gắn tùy chọn `transfer_id` và `analysis_id`; bỏ dropdown `category` vì schema `Report` không có cột này. |

### 1.3. Feature `operator` — Vận hành (`src/features/operator/`)

| Khối UI trên Frontend | API đã nối (`openapi.yaml` v1.5.0) | Trạng thái | Ghi chú tích hợp |
| --- | --- | --- | --- |
| Hàng đợi Báo cáo (`OperatorView` + `report-columns`) | `GET /api/v1/ops/reports` | **Đã nối** | Hiển thị `id`, `recipient`, `status`, `narrative`, `created_at`; bỏ cột `type`/`priority` không có trong OpenAPI. |
| Hàng đợi Tạm giữ (`OperatorView` + `hold-columns`) | `GET /api/v1/ops/holds` | **Đã nối đủ** | Dùng `customer_name`, `amount_vnd`, `status`, `expires_at` từ v1.4. |
| Chi tiết Báo cáo (`ReportDetailView` + `EvidenceCard` + `ReportReviewActions`) | `GET /api/v1/ops/reports/{id}`, `PATCH /api/v1/ops/reports/{id}`, `GET /api/v1/analyses/{id}/evidence` | **Đã nối đủ** | Dùng đầy đủ các trường v1.4 (`reporter`, `recipient`, `linked_transfer`, `linked_order_reference`, `active_restriction`, `restriction_history`, `latest_investigation`). |
| Điều tra AI & Truy vết (`InvestigationCard`) | `POST /api/v1/ops/reports/{id}/investigate`, `GET /api/v1/ops/reports/{id}/trace` | **Đã nối đủ** | Hiển thị số bước công cụ (`dossier.activity.length`) và `ran_at` thay cho `model_calls`/`tool_calls`; khôi phục `latest_investigation` khi reload. |
| Hạn chế người nhận (`RecipientDecisionCard`) | `POST /api/v1/ops/recipient-restrictions`, `POST /api/v1/ops/recipient-restrictions/{id}/revoke` | **Đã nối đủ** | Yêu cầu lý do khi thu hồi; giới hạn `expires_at` nằm trong thời hạn sandbox; khóa nút tạo mới khi báo cáo chưa `RESOLVED` hoặc khi mở từ màn Hold. |
| Xem trước & gửi cảnh báo theo lô (`ReportNoticeCard`) | `GET /api/v1/ops/reports/{id}/notice-preview`, `POST /api/v1/ops/reports/{id}/notices` | **Đã nối đủ** | Dùng `batch_label`, `suggested_title`, `suggested_body`, `recipient_orders`, `already_published`. |
| Chi tiết Lệnh tạm giữ (`HoldDetailView` + `HoldDecisionCard` + `HoldSignalBoxes`) | `GET /api/v1/ops/holds/{id}`, `POST /api/v1/ops/transfers/{id}/review` | **Đã nối đủ** | Dùng `OpsHoldDetail` v1.4 (`transfer`, `customer`, `linked_analysis`, `active_restriction`, `restriction_history`). |

### 1.4. Các API có trong `openapi.yaml` chưa hiển thị UI riêng
- `GET /api/v1/health` — healthcheck hạ tầng.
- `POST /api/v1/demo/refunds/{id}/settle` — nút tất toán demo (đã ẩn khỏi UI theo yêu cầu bỏ thanh demo).
- `GET /api/v1/ops/audit-events` — nhật ký kiểm toán sandbox (đã có service/hook `useOpsAuditEventsQuery`, chưa dựng tab UI riêng).

---

## 2. Các mục giữ nguyên không thêm vào Backend (theo rule Guardian & schema 161 cột)

Các trường từng xuất hiện trong UI mock trước đây đã được điều chỉnh hoặc lược bỏ trên Frontend để giữ nguyên `schema.sql` và nguyên tắc an toàn:

1. **Không tạo restriction với `evidence_report_ids: []` từ màn Hold** — OpenAPI bắt buộc ≥ 1 báo cáo `RESOLVED` cùng người nhận; `HoldDetailView` chỉ cho phép xem & thu hồi hạn chế đang hiệu lực.
2. **Không hiển thị `model_calls` / `tool_calls`** trong `InvestigationCard` — thay bằng trạng thái chạy, `dossier.activity.length`, và `ran_at`.
3. **Không hiển thị tag hạn chế trên nút chọn nhanh người nhận (`GET /recipients`)** — tín hiệu rủi ro luôn lấy từ `assess`/`confirm`.
4. **Lược bỏ các trường không có trong `schema.sql`**: `Report.category`, `Report.priority`, `evidence.file_name`, `Refund.updated_at` (chỉ hiển thị `settled_at` khi đã tất toán).
5. **`Notice.kind`** — không thêm cột DB; FE phân loại badge hiển thị (`risk` / `refund` / `info`) từ tiêu đề & nội dung thông báo.
