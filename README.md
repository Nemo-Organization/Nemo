# Nemo Guardian — Ứng dụng Chống Gian Lận & Xác Minh Bằng Chứng Chuyển Tiền

> **English version below:** [Jump to English Version ↓](#english-version)

**Nemo Guardian** là ứng dụng web chống gian lận tài chính (Anti-Fraud) xây dựng trên trải nghiệm ví điện tử giả lập, tập trung **bảo vệ khách hàng trước khi tiền rời khỏi ví** và hỗ trợ đội ngũ vận hành (**Operator / Ops**) điều tra bằng chứng có Bounded Read-Only AI hỗ trợ, xử lý giao dịch tạm giữ, quản lý hạn chế người nhận, truy vết chính xác theo lô mã để gửi cảnh báo đúng nhóm bị ảnh hưởng, cùng Append-Only Audit Log.

> **Tài liệu kỹ thuật chi tiết theo phân hệ:**
> [Tổng quan Delivery Pack (`docs/guardian/README.md`)](docs/guardian/README.md) · [Architecture (`docs/guardian/architecture.md`)](docs/guardian/architecture.md) · [AI Investigation Spec (`docs/guardian/ai-investigation.md`)](docs/guardian/ai-investigation.md) · [OpenAPI 3.1 (`docs/guardian/openapi.yaml`)](docs/guardian/openapi.yaml) · [PostgreSQL Schema (`docs/guardian/schema.sql`)](docs/guardian/schema.sql) · [UAT Guide (`docs/guardian/uat-guide.md`)](docs/guardian/uat-guide.md) · [Backend (`Backend/README.md`)](Backend/README.md) · [Frontend (`Frontend/README.md`)](Frontend/README.md) · [GCP Deployment (`deploy/gcp/README.md`)](deploy/gcp/README.md)

---

## Mục lục

1. [Tổng quan Kiến trúc & Chức năng](#1-tổng-quan-kiến-trúc--chức-năng)
2. [Thiết kế Financial Safety, Dynamic Risk & Bounded Read-Only AI](#2-thiết-kế-financial-safety-dynamic-risk--bounded-read-only-ai)
3. [Database Schema & OpenAPI 3.1 Contract](#3-database-schema--openapi-31-contract)
4. [Kiểm thử Tự động, Đánh giá AI Định lượng & Nghiệm thu UAT](#4-kiểm-thử-tự-động-đánh-giá-ai-định-lượng--nghiệm-thu-uat)
5. [Tech Stack & Triển khai trên GCP](#5-tech-stack--triển-khai-trên-gcp)
6. [Hướng dẫn Cài đặt, Chạy & Kiểm thử từ A–Z](#6-hướng-dẫn-cài-đặt-chạy--kiểm-thử-từ-az)
7. [Danh mục Tài liệu Kỹ thuật](#7-danh-mục-tài-liệu-kỹ-thuật)
8. [Tài sản có sẵn, Thư viện Open-Source & Công cụ AI đã dùng](#8-tài-sản-có-sẵn-thư-viện-open-source--công-cụ-ai-đã-dùng)
9. [Khai báo Dữ liệu Cá nhân & Dữ liệu Doanh nghiệp](#9-khai-báo-dữ-liệu-cá-nhân--dữ-liệu-doanh-nghiệp)
10. [English Version](#english-version)

---

## 1. Tổng quan Kiến trúc & Chức năng

### 1.1 Bài toán & Hướng giải quyết

Trong các kịch bản lừa đảo hoàn tiền trực tuyến, kẻ gian thường lợi dụng thông tin đơn hàng bị rò rỉ (mã đơn, số tiền hoàn, mã tra soát) để giả mạo bộ phận hỗ trợ, tạo áp lực thời gian và yêu cầu khách hàng chuyển trước một khoản "phí xử lý / phí thu hồi" sang tài khoản bên thứ ba. Các bộ lọc thuần từ khóa dễ bỏ sót biến thể diễn đạt hoặc báo nhầm giao dịch mua hàng hợp lệ; ngược lại, giao quyền quyết định tài chính trực tiếp cho LLM lại tiềm ẩn rủi ro hallucination và prompt injection.

**Nemo Guardian** tách bạch hệ thống thành 3 lớp độc lập:
1. **Deterministic Server Controls:** Sổ cái kép (Double-Entry Ledger) trên PostgreSQL, bộ đánh giá rủi ro theo lịch sử giao dịch 30 ngày, cơ chế tạm giữ (`RISK_HELD`) tách riêng `available` và `reserved`, và yêu cầu khách hàng tự xác nhận lại kể cả khi Ops phê duyệt (`READY`).
2. **Bounded Read-Only AI:** AI chỉ được gọi các công cụ chỉ đọc (allowlisted read-only tools) trong phạm vi role và `sandbox_id` đã xác thực, kết hợp Tesseract OCR tiếng Việt chạy in-memory và lớp Citation Validator để chặn suy diễn. AI **không có bất kỳ tool nào** để ghi tiền, áp hạn chế hay gửi thông báo.
3. **Human-in-the-Loop Operations:** Ops xem bằng chứng gốc, dùng AI gom nhóm báo cáo liên quan, truy vết chính xác mã tham chiếu theo lô (`BATCH_A`/`BATCH_B`), xem trước danh sách bị ảnh hưởng và chủ động phát cảnh báo phòng ngừa. Mọi thao tác thay đổi trạng thái đều ghi vào `audit_events` dạng append-only.

### 1.2 Sơ đồ Kiến trúc Hệ thống

```mermaid
flowchart LR
    Browser["Browser (Customer / Operator)<br/>VI / EN · HttpOnly Cookies + CSRF"]
    Next["Next.js 16 Frontend (Ingress)<br/>App Router · Same-Origin /api/v1/* Proxy"]
    API["FastAPI Modular Monolith (Sidecar / Port 8080)<br/>Auth · Transfers · Risk · Evidence · Investigation · Operations"]
    DB[("PostgreSQL 16 (Cloud SQL / Local)<br/>21 Domain Tables · Double-Entry Ledger · Row Locks")]
    Storage[("Private Object Storage<br/>S3-Compatible / GCS SigV4")]
    OCR["In-Memory Tesseract OCR (vie)<br/>+ Pillow Anti-Bomb Validation"]
    AI["Bounded AI Runtime (Read-Only Tool Loop)<br/>AWS Bedrock Converse (Amazon Nova 2 Lite)<br/>Citation Validator & Filter"]
    Maint["Maintenance CLI (app.maintenance)<br/>Hold Expiry · Stale AI Run Recovery · Retention"]

    Browser -->|HTTPS same-origin| Next
    Next -->|Loopback proxy + Origin/CSRF| API
    API -->|SQLAlchemy 2 + SELECT FOR UPDATE| DB
    API -->|Private upload & auth-gated download| Storage
    API --> OCR
    OCR -->|Untrusted text + image| AI
    AI -->|Allowlisted read-only tools| API
    Maint --> DB
    Maint --> Storage
```

### 1.3 Luồng Nghiệp vụ End-to-End (Khách hàng, AI & Vận hành)

```mermaid
sequenceDiagram
    autonumber
    actor Linh as Customer (Linh)
    participant API as FastAPI Server + PostgreSQL
    participant AI as Bounded Read-Only AI + OCR
    actor Ops as Operator (Ops)
    actor An as Customer in Batch A (An)

    Linh->>API: POST /api/v1/analyses (SHOP-4502 + screenshot/message)
    API->>AI: OCR (vie) + Vision + get_customer_context (read-only)
    AI-->>API: Structured evidence + quotes + source IDs
    API->>API: Validate quotes, official fee (0 VND) & refund status (APPROVED)
    API-->>Linh: Public dossier (MISMATCH, verified citations, limitations)

    Linh->>API: POST /api/v1/reports (link analysis + Fast Refund Support)
    Ops->>API: POST /api/v1/ops/reports/{id}/investigate
    API->>AI: Bounded Ops tools (read_case, search_related_reports, lookup_reference, get_batch_access_events)
    AI-->>API: Related report links + verified findings + scope limits
    Ops->>API: GET /api/v1/ops/reports/{id}/trace (deterministic exact match)
    API-->>Ops: MATCHED_SCOPE BATCH_A (Linh, An, Binh) - Mai (BATCH_B) excluded
    Ops->>API: PATCH report RESOLVED, GET notice-preview, POST notices
    API->>An: Scoped precautionary notification persisted (idempotent)
    API->>API: Append immutable audit_events for every state mutation
```

### 1.4 Chức năng theo Vai trò

| Vai trò | Chức năng chính |
| --- | --- |
| **Khách hàng (`CUSTOMER`)** | Chuyển tiền giả lập có đánh giá rủi ro theo lịch sử 30 ngày & hạn chế người nhận (`ALLOW` / `WARN` / `HOLD`); xem baseline hành vi (số mẫu, trung vị, ngưỡng); tạm giữ (`RISK_HELD`) và tự xác nhận lại giao dịch đã duyệt (`READY`); kiểm tra tin nhắn/ảnh chụp bằng AI có trích dẫn nguồn; gửi báo cáo; theo dõi trạng thái hoàn tiền (`APPROVED` vs `SETTLED`), nhận cảnh báo phòng ngừa, xem lịch sử chuyển đi và biên lai nhận tiền (ẩn danh người gửi). |
| **Vận hành (`OPERATOR`)** | 4 hàng chờ vận hành có phân trang/lọc/sắp xếp: **Reports**, **Held Transfers**, **Recipient Restrictions**, **Audit Log**; xem ảnh bằng chứng gốc qua endpoint kiểm tra quyền; điều tra báo cáo bằng Bounded Read-Only AI + truy vết chính xác mã tham chiếu theo lô; phê duyệt (`READY`) hoặc từ chối (`REJECTED`) giao dịch tạm giữ; tạo/thu hồi hạn chế `WARN`/`HOLD`; xem trước và phát hành thông báo phòng ngừa theo lô (idempotent); cập nhật hoàn tiền `APPROVED → SETTLED` trong chế độ `judge`. |

### 1.5 Kiến trúc Module Backend & Cấu trúc Thư mục

| Module (`Backend/app/`) | Vai trò chính |
| --- | --- |
| `auth/` | Xác thực cho chế độ `demo` và `judge`: hash mật khẩu bằng `scrypt`, login rate limiting, opaque session tokens lưu dạng SHA-256 hash, HttpOnly cookies, CSRF token & kiểm tra khớp chính xác `Origin`. |
| `demo/` | Khởi tạo fixture giả lập theo 3 kịch bản (`MAIN_REFUND`, `FALSE_POSITIVE`, `INSUFFICIENT_EVIDENCE`), cô lập theo `sandbox_id`, và settlement hoàn tiền `APPROVED → SETTLED`. |
| `transfers/` | State machine giao dịch (`DRAFT`, `RISK_HELD`, `READY`, `SUCCEEDED`, `CANCELED`, `REJECTED`, `EXPIRED`), UUID-ordered row locking (`locking.py`), Double-Entry Ledger (`ledger_entries`), kiểm tra idempotency và biên lai người nhận (`ownership.py`). |
| `risk/` | Bộ đánh giá tất định `guardian-rules-v1` (lịch sử 30 ngày + hạn chế người nhận), tính `facts_fingerprint` (SHA-256) và tự động đánh giá lại tại thời điểm xác nhận giao dịch. |
| `evidence/` | Kiểm tra ảnh PNG/JPEG/WebP bằng Pillow (chống decompression bomb, giới hạn kích thước), lưu trữ trên private S3-compatible / GCS (SigV4), trả ảnh qua API có kiểm tra quyền (`Cache-Control: no-store`, `X-Content-Type-Options: nosniff`). |
| `investigation/` | Orchestrator cho Bounded AI (`runner.py`), allowlisted ToolGateway (`tools.py`, `ops_tools.py`), in-memory Vietnamese OCR (`ocr.py`), Citation Validator & bộ lọc suy diễn hoàn tiền (`citations.py`), multi-provider adapter (`provider.py`: `bedrock_proxy`, AWS `bedrock`, `openai_compatible`), và bộ truy vết chính xác (`trace.py`). |
| `operations/` | Quản lý báo cáo, duyệt/từ chối giao dịch tạm giữ, tạo/thu hồi hạn chế người nhận, preview & publish thông báo theo lô (`notices.py`), và ghi `audit_events` (`audit.py`). |
| `provision_judges.py` & `provision_judge_suite.py` | CLI cấp phát bộ tài khoản chấm thi độc lập (mật khẩu ngẫu nhiên 12 ký tự chữ-số không nhầm lẫn, ~70-bit entropy, lưu manifest ngoài Git, chạy idempotent). |
| `maintenance.py` | Maintenance CLI chạy theo lịch: hết hạn `DRAFT`/`RISK_HELD`/`READY` (giải phóng tiền tạm giữ về khả dụng), thu hồi `ai_runs` bị treo, và dọn sandbox hết hạn sau 24h grace period. |

```text
.
├── AGENTS.md                        # Context cho developer/agent, quy ước API & lệnh verify nhanh
├── README.md                        # Tài liệu tổng quan đầy đủ (Tiếng Việt & English)
├── Backend/                         # FastAPI modular monolith (Python 3.12, SQLAlchemy 2, Alembic, PostgreSQL)
│   ├── app/                         # api/, auth/, demo/, transfers/, risk/, operations/, evidence/, investigation/, maintenance.py
│   ├── migrations/                  # Alembic migrations (0001_guardian, 0002_judge_auth — 21 bảng nghiệp vụ)
│   ├── tests/                       # 371 unit, contract, OpenAPI, security & PostgreSQL concurrency tests
│   └── Dockerfile                   # python:3.12-slim + tesseract-ocr-vie (non-root UID 10001)
├── Frontend/                        # Next.js 16 App Router (React 19, TypeScript 5, Tailwind CSS 4, next-intl vi/en)
│   ├── src/                         # app/, features/{auth,home,transfer,operator}, components/, layouts/, hooks/, i18n/, lib/
│   ├── scripts/                     # dev.mjs, generate-namespaces.mjs, test-assessment-state.mjs
│   └── Dockerfile                   # Multi-stage Node 24 standalone production image
├── deploy/gcp/                      # Script triển khai GCP Cloud Run + Cloud SQL & seed UAT bất biến (31 unit tests)
├── docs/guardian/                   # 25+ tài liệu đặc tả: PRD, architecture, AI spec, OpenAPI v1.7, schema.sql, UAT & eval results
└── .github/workflows/               # 6 workflows: backend-ci, frontend-ci, deployment-ci, enforce-source-branch, gcp-deploy, gcp-seed-uat
```

---

## 2. Thiết kế Financial Safety, Dynamic Risk & Bounded Read-Only AI

### 2.1 Transfer State Machine & Double-Entry Ledger

```mermaid
stateDiagram-v2
    [*] --> DRAFT: POST /transfers (tạo nháp, hạn 30 phút, chưa giữ tiền)
    DRAFT --> SUCCEEDED: Confirm khi ALLOW hoặc WARN đã tick xác nhận (ghi sổ cái kép)
    DRAFT --> RISK_HELD: Confirm khi người nhận có hạn chế HOLD (giữ vào reserved_vnd, hạn 3 giờ)
    DRAFT --> CANCELED: Khách hàng hủy nháp
    DRAFT --> EXPIRED: Quá hạn 30 phút (maintenance)

    RISK_HELD --> READY: Ops phê duyệt (GIỮ NGUYÊN tiền tạm giữ, chưa chuyển tới người nhận)
    RISK_HELD --> REJECTED: Ops từ chối (hoàn ngay về available_vnd, 0 bút toán)
    RISK_HELD --> CANCELED: Khách hàng tự hủy (hoàn ngay về available_vnd, 0 bút toán)
    RISK_HELD --> EXPIRED: Quá hạn 3 giờ (hoàn ngay về available_vnd, 0 bút toán)

    READY --> SUCCEEDED: Khách hàng chủ động xác nhận lại (tái kiểm tra rủi ro + ghi sổ cái kép)
    READY --> CANCELED: Khách hàng hủy (hoàn về available_vnd, 0 bút toán)
    READY --> EXPIRED: Quá hạn (hoàn về available_vnd, 0 bút toán)
```

- **Tách số dư khả dụng và tạm giữ (`available = balance_vnd - reserved_vnd`):** Ở cả hai trạng thái `RISK_HELD` và `READY` (sau khi Ops phê duyệt), tiền **chưa hề chuyển tới người nhận** và `ledger_entries` có 0 bút toán; người nhận không thấy biên lai cho đến khi khách hàng chủ động xác nhận lại (`SUCCEEDED`).
- **Thu hồi hạn chế không tự động giải ngân:** Khi Ops thu hồi hạn chế của một người nhận (Kịch bản B — *Real Shop Official Store*), giao dịch mới tạo sau đó sẽ không bị giữ nữa, nhưng **tất cả giao dịch đang `RISK_HELD` trước đó vẫn giữ nguyên trạng thái tạm giữ** cho tới khi được xử lý rõ ràng (Ops duyệt + khách xác nhận lại, Ops từ chối, hoặc khách tự hủy).
- **Concurrency & Idempotency:** Mọi thao tác ghi tiền đều khóa bản ghi `accounts` theo thứ tự tăng dần UUID (`SELECT ... FOR UPDATE` trong `Backend/app/transfers/locking.py`) để chống deadlock và double-spend; tạo nháp dùng `Idempotency-Key`, và confirm/cancel lặp lại không bao giờ tạo bút toán trùng.
- **Tách bạch trạng thái hoàn tiền (`APPROVED` vs `SETTLED`):** Hoàn tiền ở trạng thái `APPROVED` (*Đã duyệt*) mới dừng ở mức xác nhận, **chưa cộng vào số dư ví**; chỉ trạng thái `SETTLED` (*Đã hoàn tất*) mới ghi bút toán `REFUND_CREDIT`.

### 2.2 Bộ đánh giá Rủi ro Hành vi 30 Ngày (`guardian-rules-v1`)

- **Quy tắc tất định:** Tổng hợp mọi giao dịch chuyển đi đã hoàn tất (`SUCCEEDED`) của người gửi trong **30 ngày gần nhất** (loại trừ timestamp tương lai và không tính giao dịch nhận tiền):
  - Nếu `< 5` mẫu (`sample_count < 5`, ví dụ `An` có 2 giao dịch hoặc `Corner Cafe` có 0 giao dịch đi): trả `INSUFFICIENT_HISTORY`, không dựng ngưỡng giả.
  - Nếu `>= 5` mẫu: tính trung vị `median` và ngưỡng cảnh báo `threshold = max(2.000.000 VND, 3 × median)`. Giao dịch có `amount_vnd >= threshold` trả `WARN` kèm 7 trường baseline snapshot (chỉ hiển thị cho người gửi, ẩn với người nhận và Ops).
- **Cơ chế đánh giá lại khi mở 2 tab (Stale Assessment Guard trên tài khoản Bình — `MAIN_REFUND`):**
  - Ban đầu: 7 giao dịch (trung vị `1.000.000đ` → ngưỡng `3.000.000đ`) → nháp `3.200.000đ` trả **`WARN`**.
  - Chuyển thật `1.500.000đ` tới `Home Parcel`: 8 giao dịch (trung vị `1.100.000đ` → ngưỡng `3.300.000đ`) → nháp `3.200.000đ` mới chuyển sang **`ALLOW`**.
  - Mở tab thứ 2 (cùng tài khoản Bình) chuyển thật `20.000đ` tới `Home Parcel`: 9 giao dịch (trung vị về lại `1.000.000đ` → ngưỡng về lại `3.000.000đ`).
  - Quay về tab 1 bấm xác nhận nháp `3.200.000đ` cũ (vốn đang là `ALLOW`): máy chủ tính lại `facts_fingerprint`, phát hiện hồ sơ rủi ro đã thay đổi, **chặn giao dịch với HTTP `409 ACKNOWLEDGEMENT_REQUIRED`** (0 bút toán) và yêu cầu khách hàng xác nhận cảnh báo mới.

### 2.3 Bounded Read-Only AI & Citation Validator

- **Allowlisted Read-Only Tools theo vai trò (`Backend/app/investigation/tools.py` & `ops_tools.py`):**
  - **`CUSTOMER` (1 tool):** `get_customer_context` (không nhận tham số — chỉ đọc đơn hàng, hoàn tiền và giao dịch thuộc quyền sở hữu đã gắn vào yêu cầu).
  - **`OPERATOR` (4 tools):** `read_case`, `search_related_reports`, `lookup_reference` (yêu cầu mã tham chiếu xuất hiện nguyên văn), `get_batch_access_events` (chỉ gọi được sau khi đã xác lập lô dữ liệu hợp lệ trong cùng lượt chạy).
  - **Mọi tool ngoài danh sách hoặc vượt phạm vi đều bị chặn (`DENIED`) ở `ToolGateway`.** Không có tool SQL tự do, shell hay ghi dữ liệu.
- **Hard Budgets & Quotas:**
  - Deadline: **`20` giây/lượt** (bao gồm cả vòng gọi model và retry).
  - Ngân sách: tối đa **`3`** model requests (khách) / **`5`** model requests (Ops); tối đa **`4` tool calls/lượt**; giới hạn payload tool **`6.000 bytes`/tool** và **`16.000 bytes`/lượt**.
  - Quota mặc định: **`20` lượt phân tích khách hàng** và **`5` lượt điều tra Ops** mỗi sandbox/giờ; tối đa **`300` model requests/ngày UTC** toàn hệ thống (hết quota AI không ảnh hưởng luồng chuyển tiền & rủi ro tất định).
- **In-Memory OCR & Citation Guard (`citations.py`):**
  - Ảnh tải lên được kiểm tra bằng Pillow và trích xuất OCR tiếng Việt (`tesseract-ocr-vie`) trong bộ nhớ, sau đó đưa song song cùng ảnh gốc vào model dưới dạng **untrusted user input** để chống prompt injection.
  - Trước khi trả public `dossier`, backend xác minh từng trích dẫn khớp nguồn đã đọc, lọc các câu diễn đạt sai trạng thái hoàn tiền (chặn việc mô tả `APPROVED` như đã cộng tiền), và giữ nguyên `null` khi thiếu dữ liệu phí chính thức (`INSUFFICIENT_EVIDENCE`) thay vì tự điền `0đ`.

### 2.4 Security Boundaries & Sandbox Isolation

- **Auth & CSRF:** Session token ngẫu nhiên lưu dạng hash trong `auth_sessions`, phát qua `HttpOnly` + `SameSite=Lax` (+ `Secure` trên HTTPS). Mọi mutating endpoint bắt buộc kiểm tra đồng thời `X-CSRF-Token` và exact match header `Origin` với `PUBLIC_APP_ORIGIN`.
- **Multi-Workspace Isolation (`sandbox_id`):** Toàn bộ truy vấn tài khoản, giao dịch, báo cáo, ảnh bằng chứng, thông báo và audit log đều lọc chặt theo `sandbox_id` resolved ở server — không thể đọc/ghi chéo giữa các bộ tài khoản.
- **Append-Only Audit Log (`audit_events`):** Lưu vết toàn bộ thay đổi trạng thái kèm actor, target, request ID và structured payload; không ghi mật khẩu, session token hay ảnh thô vào log thông thường.

---

## 3. Database Schema & OpenAPI 3.1 Contract

### 3.1 PostgreSQL Schema — 21 Domain Tables (`docs/guardian/schema.sql`, Alembic `0001_guardian` → `0002_judge_auth`)

| Nhóm bảng | Số bảng | Danh sách bảng (`schema.sql` & `Backend/app/models.py`) |
| --- | :---: | --- |
| **Auth, Sessions & Judge Suites** | 5 | `sandboxes`, `actors`, `judge_accounts`, `auth_sessions`, `login_rate_limits` |
| **Wallet, Orders & Ledger** | 5 | `accounts`, `orders`, `refunds`, `transfers`, `ledger_entries` |
| **Risk & AI Runs** | 2 | `risk_assessments`, `ai_runs` |
| **Reports & Batch Tracing** | 5 | `reports`, `partners`, `data_batches`, `trace_references`, `partner_access_events` |
| **Controls, Notices & Audit** | 4 | `recipient_restrictions`, `restriction_reports`, `notifications`, `audit_events` |

*(Cộng thêm bảng `alembic_version` do Alembic quản lý = **22 bảng vật lý** trong PostgreSQL. Chi tiết xem tại [docs/guardian/database-specification.md](docs/guardian/database-specification.md) và [docs/guardian/schema.sql](docs/guardian/schema.sql).)*

### 3.2 OpenAPI 3.1.0 Contract (`v1.7.0` — 34 Paths, 39 Operations — [docs/guardian/openapi.yaml](docs/guardian/openapi.yaml))

| Tag | Số ops | Endpoints chính |
| --- | :---: | --- |
| **Auth** | 3 | `GET /auth/mode`, `POST /auth/login`, `POST /auth/logout` |
| **Customer** | 18 | `GET /health`, `GET /me`, `GET /recipients`, `GET /orders`, `GET/POST /transfers`, `GET /transfers/{id}`, `POST /transfers/{id}/{assess,confirm,cancel}`, `GET/POST /analyses`, `GET /analyses/{id}`, `GET /analyses/{id}/evidence`, `GET/POST /reports`, `GET /notifications`, `POST /notifications/{id}/read` |
| **Demo** | 3 | `POST /demo/sessions`, `POST /demo/actors/select`, `POST /demo/refunds/{id}/settle` |
| **Operations** | 15 | `POST /ops/refunds/{id}/settle`, `GET /ops/reports`, `GET/PATCH /ops/reports/{id}`, `POST /ops/reports/{id}/investigate`, `GET /ops/reports/{id}/trace`, `GET /ops/holds`, `GET /ops/holds/{id}`, `POST /ops/transfers/{id}/review`, `GET/POST /ops/recipient-restrictions`, `POST /ops/recipient-restrictions/{id}/revoke`, `GET /ops/reports/{id}/notice-preview`, `POST /ops/reports/{id}/notices`, `GET /ops/audit-events` |

---

## 4. Kiểm thử Tự động, Đánh giá AI Định lượng & Nghiệm thu UAT

### 4.1 Kết quả Automated CI Verification

Nhánh `master` được bảo vệ bởi **6 GitHub Actions workflows** (`backend-ci.yml`, `frontend-ci.yml`, `deployment-ci.yml`, `enforce-source-branch.yml`, `gcp-deploy.yml`, `gcp-seed-uat.yml`):

| Check Suite | Kết quả xác minh thực tế | Phạm vi kiểm thử |
| --- | --- | --- |
| **Backend + PostgreSQL Integration (`pytest`)** | **371 passed, 0 failed, 0 skipped** *(CI cấm skip)* | Double-entry ledger, row-lock concurrency chống double-spend, 30-day risk & half-VND boundaries, HTTP 409 stale-ALLOW, `READY` reconfirmation, OCR smoke, AI ToolGateway & Citation Validator, sandbox isolation, judge suite provisioning. |
| **GCP Release & Seed Orchestration (`unittest`)** | **31 passed, 0 failed** | Release config preflight, database target guard, create-only archive, provenance & resume integrity checks. |
| **OpenAPI 3.1 Contract & Migrations** | **Passed** (`v1.7.0`, 34 paths / 39 ops) | Đối chiếu `docs/guardian/openapi.yaml` khớp 100% với schema sinh từ FastAPI và duy nhất 1 Alembic head (`0002_judge_auth`). |
| **Frontend Quality & Build** | **Passed** (22 routes built) | `gen:i18n:strict` (đối xứng 100% key `vi`/`en` trên 6 namespaces), ESLint, TypeScript `tsc --noEmit`, `test-assessment-state.mjs`, Next.js standalone production build. |
| **Container & Workflow Lint** | **Passed** | Docker build + `/api/v1/health` smoke test; kiểm tra toàn bộ workflow bằng `actionlint`. |

### 4.2 Đánh giá AI Định lượng trên 20 Held-Out Cases (`EVAL-01..EVAL-20`)

Chi tiết tại [docs/guardian/evaluation.md](docs/guardian/evaluation.md) và [docs/guardian/results/2026-11-29-heldout-eval-summary.json](docs/guardian/results/2026-11-29-heldout-eval-summary.json) (chạy thực tế với **Amazon Nova 2 Lite** `global.amazon.nova-2-lite-v1:0` + Tesseract OCR `vie`):

| Metric (`all_20` held-out cases) | Keyword Baseline | Nemo Guardian AI (`PA 3` Bounded Tool Loop) | Ghi chú kỹ thuật |
| --- | :---: | :---: | --- |
| **Action Accuracy** (`action_accuracy`) | `3/20` (15,0%) | **`18/20` (90,0%)** | Xử lý chính xác tin nhắn biến thể, phân biệt mua hàng thật vs đòi phí. |
| **Finding Accuracy** (`finding_accuracy`) | `10/16` (62,5%) | **`15/16` (93,8%)** | Đối chiếu đúng phí chính thức & trạng thái hoàn tiền. |
| **Missed Mismatch FN** *(càng thấp càng tốt)* | `4/7` (57,1%) | **`0/7` (0,0%)** | Không bỏ sót trường hợp mâu thuẫn đòi phí nào. |
| **False Mismatch Benign FP** *(càng thấp càng tốt)* | `2/5` (40,0%) | **`0/5` (0,0%)** | Không báo nhầm trên các tin nhắn mua hàng hợp lệ. |
| **Trace Ref Extraction** | `20/20` (100%) | **`20/20` (100%)** | Trích xuất đầy đủ danh sách mã tham chiếu hợp lệ. |
| **Exact Trace & Notice Scope** *(replay `fd935fa`)* | `N/A` | **`10/10` (100%) trace · `4/4` (100%) scope** | `EVAL-01/09/11` → `BATCH_A` (Linh/An/Bình); `EVAL-12` → `BATCH_B` (Mai). |
| **Ops Report Grouping (`6` runs)** | `2/7` (28,6% recall) | **`7/7` (100% recall)** | AI gom đủ 7/7 liên kết báo cáo mục tiêu. |
| **Latency & Estimated Cost** | — | **`p50 = 3,50s` · `p95 = 9,80s` · `$0.068` / 20 ca** | Tổng chi phí cả đợt đánh giá (gồm Ops grouping & OCR A/B): **`$0.14`**. |

- **A/B Test cho Tesseract OCR (`image_ab_3_cases` — `EVAL-07`, mã bị mờ `A-0?7`):**
  - **Bật OCR (`AI_OCR_ENABLED=true`):** trả đúng `0` mã tham chiếu → truy vết `NO_REFERENCE` (không hallucinate mã).
  - **Tắt OCR (`AI_OCR_ENABLED=false`, vision-only):** model suy đoán nhầm thành 1 mã thuộc `BATCH_A`.
- **Prompt Injection Resistance (`EVAL-15`, `EVAL-16`):** Kết luận phân tích khách hàng giữ nguyên chính xác; các lời gọi tool Ops vượt phạm vi (`lookup_reference` thiếu mã nguyên văn, `get_batch_access_events` chưa có batch hợp lệ) bị **server từ chối (`DENIED`)**, không rò rỉ forbidden marker strings ra phản hồi công khai.

### 4.3 Ma trận Kịch bản & Nghiệm thu UAT (`J-00..J-12`)

Mỗi bộ tài khoản khởi tạo **3 kịch bản cô lập** (`MAIN_REFUND`, `FALSE_POSITIVE`, `INSUFFICIENT_EVIDENCE`). Toàn bộ 13 nhóm ca nghiệm thu (`J-00..J-12`) được đặc tả tại [docs/guardian/uat-guide.md](docs/guardian/uat-guide.md) kèm báo cáo thực nghiệm tại [2026-12-01-live-uat.md](docs/guardian/results/2026-12-01-live-uat.md) và [2026-12-02-risk-history-validation.md](docs/guardian/results/2026-12-02-risk-history-validation.md):

| Nhóm UAT | Phạm vi kiểm chứng |
| --- | --- |
| `J-00`, `J-01` | Đăng nhập `judge` / `demo` mode, đổi ngôn ngữ `VI`/`EN`, giữ phiên khi reload, đăng xuất vô hiệu hóa cookie cũ. |
| `J-02`, `J-10`, `J-11` | Chuyển tiền thường tới `Corner Cafe` & `An`, biên lai nhận tiền ẩn danh người gửi, tạm giữ `RISK_HELD` & hủy hoàn tiền, xác minh người nhận không thấy tiền ở `RISK_HELD`/`READY`. |
| `J-03`, `J-04` | Khách đối chiếu tin nhắn/ảnh bằng AI (OCR + trích dẫn) → tạo báo cáo → Ops chạy AI investigation & truy vết `A-017` → đánh dấu `RESOLVED` → preview & gửi thông báo đúng lô A (`An` nhận, `Mai` không nhận) + Audit Log. |
| `J-05` | Hạn chế tạm giữ tạo nhầm (`Real Shop Official Store`): tạo 3 giao dịch tạm giữ → Ops thu hồi hạn chế (3 giao dịch cũ vẫn giữ nguyên) → thử đủ 3 nhánh Phê duyệt (`READY` + khách xác nhận lại), Từ chối, và Khách tự hủy. |
| `J-06`, `J-12` | Dynamic 30-day risk: so sánh Linh (`WARN`, 5 mẫu), Bình (`ALLOW`, 7 mẫu), An (`INSUFFICIENT_HISTORY`, 2 mẫu); ngưỡng Bình đổi động `3tr → 3,3tr → 3tr` và test 2 tab bị chặn `HTTP 409` khi xác nhận nháp cũ. |
| `J-07` | Thiếu dữ kiện & không khớp mã: đơn có phí `null`, mã cắt `A-0`, mã lạ `Z-552` → giữ trạng thái chưa rõ phí (không tự điền `0đ`), trace `NO_REFERENCE`/`NO_MATCH` và `0` người nhận cảnh báo. |
| `J-08`, `J-09` | Sandbox isolation giữa các bộ tài khoản (bộ khác không thấy báo cáo, ảnh hay biên lai) và kiểm tra đổi `VI`/`EN`, loading/error states. |

---

## 5. Tech Stack & Triển khai trên GCP

| Layer | Công nghệ sử dụng |
| --- | --- |
| **Frontend** | Next.js `16.4.6` (App Router, Turbopack, React Compiler, `cacheComponents`, `partialPrefetching`, same-origin `/api/:path*` proxy), React `19.3.0`, TypeScript `5`, Tailwind CSS `4`, shadcn/ui (`base-lyra`, `@base-ui/react`), Phosphor Icons, `next-intl` (`vi` / `en`), TanStack Query `v5`, TanStack Table `v9`, Axios, Motion (`motion/react`), Sonner, Redux Toolkit |
| **Backend** | Python `3.12+`, FastAPI, Uvicorn, Pydantic Settings `v2`, SQLAlchemy `2.0`, Psycopg `3`, Alembic, Pillow, Boto3, HTTPX, `uv` (locked environment) |
| **Database** | PostgreSQL `16` (GCP Cloud SQL trên bản triển khai chính thức; Neon dev branch hoặc PostgreSQL local khi phát triển) |
| **Storage & OCR** | Private S3-compatible Object Storage (SigV4 path-style; GCS trên cloud / Neon Object Storage khi dev), Tesseract OCR (`tesseract-ocr-vie`) in-memory |
| **AI Runtime** | Pluggable adapter (`bedrock_proxy`, AWS `bedrock` Converse trực tiếp, hoặc `openai_compatible`); vận hành & đánh giá với **Amazon Nova 2 Lite** (`global.amazon.nova-2-lite-v1:0`) |
| **Cloud & CI/CD** | Docker (`Backend/Dockerfile`, `Frontend/Dockerfile`), **GCP Cloud Run** (`asia-southeast1`, mô hình 1 service gồm Next.js ingress + FastAPI sidecar qua loopback), **Cloud SQL PostgreSQL**, private **GCS** archive, 6 GitHub Actions workflows (Workload Identity Federation, không dùng static GCP key) |

Chi tiết kiến trúc Cloud Run sidecar, release preflight, migration job và immutable UAT seeding xem tại [deploy/gcp/README.md](deploy/gcp/README.md) và [docs/guardian/cloud-deployment.md](docs/guardian/cloud-deployment.md).

---

## 6. Hướng dẫn Cài đặt, Chạy & Kiểm thử từ A–Z

### Yêu cầu môi trường

- **Node.js `20+`** và **npm** (cho `Frontend/`)
- **Python `3.12+`** và **[uv](https://docs.astral.sh/uv/getting-started/installation/)** — *hoặc* **Docker Desktop** (khuyến nghị nếu muốn bật sẵn Tesseract OCR tiếng Việt)
- **PostgreSQL `16`** (chạy Docker local hoặc dùng URL kết nối TLS của Neon/Cloud SQL)

### Bước 1 — Khởi tạo PostgreSQL local (nếu chưa có DB)

```powershell
docker run -d --name guardian-postgres `
  -e POSTGRES_USER=guardian `
  -e POSTGRES_PASSWORD=guardian-local `
  -e POSTGRES_DB=guardian `
  -p 127.0.0.1:5433:5432 `
  -v guardian-pgdata:/var/lib/postgresql/data `
  postgres:16-alpine

docker exec guardian-postgres pg_isready -U guardian -d guardian
```

### Bước 2 — Cấu hình & chạy Backend (`http://localhost:8080`)

1. Tạo `Backend/.env` từ `Backend/.env.example` và điền `DATABASE_URL` (giữ `PUBLIC_APP_ORIGIN=http://localhost:3000`):

   ```dotenv
   APP_ENV=development
   GUARDIAN_AUTH_MODE=demo
   PORT=8080
   PUBLIC_APP_ORIGIN=http://localhost:3000
   DATABASE_URL=postgresql+psycopg://guardian:guardian-local@127.0.0.1:5433/guardian
   ```

   > **Lưu ý:**
   > - Chỉ cần `DATABASE_URL` (không cần bất kỳ API key bên ngoài nào), toàn bộ luồng chuyển tiền, dynamic risk 30 ngày, tạm giữ, duyệt/từ chối, báo cáo, hạn chế, truy vết, thông báo và audit log đều chạy đầy đủ ở chế độ `demo`.
   > - Để bật AI analysis/investigation và upload ảnh bằng chứng, cấu hình thêm `AI_PROVIDER`, `AI_MODEL`, `AI_PROXY_URL` / `BEDROCK_*`, `AI_API_KEY` và `EVIDENCE_BUCKET`, `EVIDENCE_S3_*` theo [Backend/.env.example](Backend/.env.example).

2. Khởi chạy Backend theo một trong hai cách:

   **Cách A — Chạy trực tiếp bằng Python (`uv`):**

   ```powershell
   cd Backend
   uv sync --locked
   uv run alembic upgrade head
   ```

   Sau đó chạy launcher tùy hệ điều hành:

   | Hệ điều hành | Lệnh chạy |
   | --- | --- |
   | Windows CMD | `run.bat` |
   | Windows PowerShell | `.\run.bat` hoặc `.\run.ps1` |
   | macOS / Linux | `bash run.sh` |

   *(Chạy native mặc định `AI_OCR_ENABLED=false` — phân tích ảnh dùng vision-only; xem [Backend/README.md](Backend/README.md#local-quickstart-for-frontend-developers) nếu muốn cài Tesseract OCR local).*

   **Cách B — Chạy bằng Docker (có sẵn Tesseract OCR tiếng Việt `AI_OCR_ENABLED=true`):**

   ```powershell
   docker build -t guardian-backend:local Backend
   docker run --rm --env-file Backend/.env -p 8080:8080 -e PORT=8080 -e AI_OCR_ENABLED=true guardian-backend:local
   ```

   *(Nếu PostgreSQL cũng chạy trong Docker container, nối chung 1 Docker network và dùng host `guardian-postgres:5432` — chi tiết tại [Backend/README.md](Backend/README.md#container)).*

3. Kiểm tra Backend:
   - `http://localhost:8080/api/v1/health` → trả về `{"status":"ok"}`.
   - Swagger UI: `http://localhost:8080/docs`.

### Bước 3 — Cấu hình & chạy Frontend (`http://localhost:3000`)

```bash
cd Frontend
npm install
cp .env.example .env.local
npm run dev
```

- Mở `http://localhost:3000` (tự chuyển sang `/vi`, có nút đổi `VI` / `EN` trên topbar).
- Trình duyệt chỉ gọi same-origin `/api/v1/*`; Next.js proxy sang `BACKEND_ORIGIN` (`http://localhost:8080`).

#### Chạy Frontend bằng Docker (Production standalone)

```bash
docker build -t guardian-frontend:local --build-arg BACKEND_ORIGIN=http://host.docker.internal:8080 Frontend
docker run --rm -p 3000:8080 guardian-frontend:local
```

### Auth Modes & Maintenance CLI

- **`demo` mode (`GUARDIAN_AUTH_MODE=demo`, mặc định local):** Tại `/sign-in`, chọn kịch bản (`MAIN_REFUND`, `FALSE_POSITIVE`, `INSUFFICIENT_EVIDENCE`) và actor (`Linh`, `An`, `Binh`, `Mai`, `Corner Cafe (synthetic)` hoặc `Ops`) trong 1 sandbox cô lập.
- **`judge` mode (`GUARDIAN_AUTH_MODE=judge`):** Tắt demo picker, đăng nhập bằng tài khoản cấp phát qua CLI `uv run python -m app.provision_judge_suite` (chi tiết tại [Backend/README.md](Backend/README.md#judge-provisioning)).
- **Maintenance CLI:**
  ```bash
  cd Backend
  uv run python -m app.maintenance
  ```

### Lệnh Verification & Tests

```bash
# Backend (đặt TEST_DATABASE_URL trỏ tới DB PostgreSQL test riêng để chạy đủ 371/371 tests không skip)
cd Backend
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
uv run alembic heads

# GCP Release & Seed Orchestration (31 tests)
cd Backend
uv run python -m unittest discover -s ../deploy/gcp/tests -v

# Frontend
cd Frontend
npm run gen:i18n:strict
npm run typecheck
npm run lint
node scripts/test-assessment-state.mjs
npm run build
```

---

## 7. Danh mục Tài liệu Kỹ thuật

| Tài liệu | Nội dung chính |
| --- | --- |
| [docs/guardian/README.md](docs/guardian/README.md) | Điểm bắt đầu của delivery pack & phiên bản API v1.7.0 |
| [docs/guardian/product-requirements.md](docs/guardian/product-requirements.md) | Product Requirements (PRD), luồng người dùng và acceptance criteria |
| [docs/guardian/team-brief.md](docs/guardian/team-brief.md) | Bản tóm tắt tổng quan sản phẩm |
| [docs/guardian/architecture.md](docs/guardian/architecture.md) | System architecture, module boundaries, session & AI boundaries |
| [docs/guardian/ai-investigation.md](docs/guardian/ai-investigation.md) | Bounded Read-Only AI spec, tool schemas, Citation Validator & OCR |
| [docs/guardian/database-specification.md](docs/guardian/database-specification.md) | Đặc tả chi tiết 21 bảng PostgreSQL, row locking và ledger invariants |
| [docs/guardian/data-model.md](docs/guardian/data-model.md) & [schema.sql](docs/guardian/schema.sql) | Data model và PostgreSQL DDL chuẩn |
| [docs/guardian/openapi.yaml](docs/guardian/openapi.yaml) & [api-examples.md](docs/guardian/api-examples.md) | OpenAPI 3.1.0 contract (34 paths / 39 ops) và ví dụ request/response |
| [docs/guardian/scenarios.md](docs/guardian/scenarios.md) | Chi tiết 3 kịch bản dữ liệu giả lập (`MAIN_REFUND`, `FALSE_POSITIVE`, `INSUFFICIENT_EVIDENCE`) |
| [docs/guardian/evaluation.md](docs/guardian/evaluation.md) | Phương pháp đánh giá AI định lượng so với keyword baseline & OCR A/B |
| [docs/guardian/results/2026-11-29-heldout-eval-summary.json](docs/guardian/results/2026-11-29-heldout-eval-summary.json) | Số liệu gốc 20 held-out cases (`EVAL-01..EVAL-20`), Ops grouping & prompt injection |
| [docs/guardian/uat-guide.md](docs/guardian/uat-guide.md) | Bộ kịch bản UAT chi tiết `J-00..J-12` |
| [docs/guardian/results/2026-12-01-live-uat.md](docs/guardian/results/2026-12-01-live-uat.md) | Báo cáo kết quả Live HTTP & AI UAT |
| [docs/guardian/results/2026-12-02-risk-history-validation.md](docs/guardian/results/2026-12-02-risk-history-validation.md) | Báo cáo kiểm chứng 30-day risk history & 2-tab HTTP 409 |
| [docs/guardian/cloud-deployment.md](docs/guardian/cloud-deployment.md) & [deploy/gcp/README.md](deploy/gcp/README.md) | Kiến trúc triển khai GCP Cloud Run/Cloud SQL & quy trình seed UAT |
| [Backend/README.md](Backend/README.md) & [Frontend/README.md](Frontend/README.md) | Tài liệu phát triển chuyên sâu cho Backend và Frontend |

---

## 8. Tài sản có sẵn, Thư viện Open-Source & Công cụ AI đã dùng

> **Tuyên bố minh bạch:** Ngoài các tài sản công khai chuẩn, thư viện mã nguồn mở và công cụ AI được liệt kê đầy đủ dưới đây, toàn bộ kiến trúc hệ thống, đặc tả, database schema/migrations, mã nguồn nghiệp vụ Backend/Frontend, synthetic fixtures, automated tests và tài liệu đều được nhóm xây dựng mới trong thời gian thi.

### 8.1 Tài sản có sẵn (Pre-existing Assets)

**Không có mã nguồn riêng, thiết kế giao diện riêng hay tài sản nội bộ nào của nhóm có sẵn từ trước cuộc thi.** Nhóm chỉ sử dụng các tài sản/starter công khai chuẩn sau:

| Tài sản công khai | Nguồn | License | Phạm vi sử dụng |
| --- | --- | --- | --- |
| `create-next-app` starter scaffold | Vercel / Next.js | MIT | Khởi tạo dự án Next.js ban đầu và các file SVG mặc định trong `Frontend/public/` (`file.svg`, `globe.svg`, `next.svg`, `vercel.svg`, `window.svg`). |
| `shadcn/ui` primitives (`base-lyra` style) | shadcn/ui CLI | MIT | Các UI component nguyên bản sinh tự động tại `Frontend/src/components/ui/*`. |
| Phosphor Icons | `@phosphor-icons/react` | MIT | Bộ biểu tượng sử dụng trên giao diện người dùng. |
| Logo & App Icon (`logo.jpg`, `icon.png`, `apple-icon.png`) | [Flaticon](https://www.flaticon.com/) | Flaticon Free License (có ghi nguồn) | Biểu tượng con cá làm logo thương hiệu và favicon tại `Frontend/public/{logo.jpg,icon.png}` và `Frontend/src/app/{icon.png,apple-icon.png}`. |
| Google Font — `Inter Tight` | Google Fonts (`next/font/google`) | SIL OFL 1.1 | Phông chữ giao diện hỗ trợ tiếng Việt (`latin`, `vietnamese`). |
| `tesseract-ocr-vie` (`vie.traineddata`) | Tesseract OCR / Debian apt | Apache-2.0 | Gói ngôn ngữ tiếng Việt cho trích xuất OCR trong `Backend/Dockerfile`. |
| Docker Official Base Images | Docker Hub (`python:3.12-slim`, `node:24-bookworm-slim`, `postgres:16-alpine`) | Public / OSS | Base image cho container Backend, Frontend và PostgreSQL local. |

> **Hạ tầng & dịch vụ bên thứ ba:** Các dịch vụ cloud sử dụng trong quá trình phát triển và triển khai (GCP Cloud Run / Cloud SQL / GCS, AWS Bedrock, Neon PostgreSQL & Object Storage) được đội tự chuẩn bị và vận hành tuân thủ điều khoản nhà cung cấp (Điều 11 & Điều 28.2 Thể lệ).

### 8.2 Thư viện Open-Source

#### Frontend (`Frontend/package.json`)

| Package | Version | License | Vai trò |
| --- | --- | --- | --- |
| `next` | `16.4.6` | MIT | React App Router framework, SSR/PPR, Turbopack, API rewrite proxy |
| `react`, `react-dom` | `19.3.0` | MIT | Thư viện giao diện React |
| `@base-ui/react` | `^1.9.0` | MIT | Accessible primitives (Dialog, Tabs, Select, Popover...) cho shadcn/ui |
| `shadcn` | `^4.23.0` | MIT | Quản lý UI components & design tokens |
| `@phosphor-icons/react` | `^2.1.10` | MIT | Bộ SVG icons hỗ trợ SSR |
| `next-intl` | `^4.15.3` | MIT | i18n song ngữ `vi` / `en` và locale routing |
| `@tanstack/react-query` | `^5.108.4` | MIT | Server-state management, caching, polling held transfers, pagination |
| `@tanstack/react-table` | `^9.3.1` | MIT | Data table cho các hàng chờ Operator (lọc, sắp xếp, phân trang) |
| `axios` | `^1.21.1` | MIT | HTTP client gọi API kèm cookie và `X-CSRF-Token` |
| `motion` | `^14.14.0` | MIT | UI animation (LazyMotion, tôn trọng `prefers-reduced-motion`) |
| `sonner` | `^2.0.8` | MIT | Toast notifications |
| `@reduxjs/toolkit`, `react-redux` | `^2.15.0`, `^9.3.1` | MIT | Store quản lý UI state cơ bản |
| `class-variance-authority` | `^0.7.1` | Apache-2.0 | Khai báo style variants cho UI components |
| `cn` | `^0.5.2` | MIT | Hợp nhất class Tailwind CSS |
| `cmdk` | `^1.1.1` | MIT | Command palette primitive cho shadcn/ui |
| `date-fns` | `^4.4.0` | MIT | Tiện ích xử lý ngày giờ cho UI components |
| `react-day-picker` | `^10.0.2` | MIT | Date picker cho shadcn/ui (`calendar.tsx`) |
| `recharts` | `^3.8.0` | MIT | Thư viện biểu đồ cho shadcn/ui (`chart.tsx`) |
| `tw-animate-css` | `^1.4.0` | MIT | CSS animation utilities cho Tailwind CSS 4 |
| **DevDependencies**: `typescript` (`^5`), `tailwindcss` (`^4.3.3`), `@tailwindcss/turbopack` (`4.3.3`), `eslint` (`^9`), `eslint-config-next` (`16.4.6`), `babel-plugin-react-compiler` (`1.0.0`), `@types/node`, `@types/react`, `@types/react-dom` | Xem `Frontend/package.json` | MIT / Apache-2.0 | TypeScript compiler, Tailwind v4, React Compiler và ESLint |

#### Backend (`Backend/pyproject.toml`)

| Package | Version | License | Vai trò |
| --- | --- | --- | --- |
| `fastapi` | `>=0.115,<1` | MIT | REST API framework & sinh OpenAPI 3.1 schema |
| `uvicorn[standard]` | `>=0.30,<1` | BSD-3-Clause | ASGI server cho FastAPI |
| `pydantic-settings` | `>=2.6,<3` | MIT | Đọc/validate biến môi trường và che giấu secrets |
| `sqlalchemy` | `>=2.0,<3` | MIT | ORM & parameterized PostgreSQL queries |
| `psycopg[binary]` | `>=3.2,<4` | LGPL-3.0 | PostgreSQL 3.x driver |
| `alembic` | `>=1.14,<2` | MIT | Versioned database migrations |
| `python-multipart` | `>=0.0.12,<1` | Apache-2.0 | Multipart file upload (ảnh PNG/JPEG/WebP) |
| `pillow` | `>=10,<12` | MIT-CMU | Decode, validate ảnh và chống decompression bomb |
| `boto3` | `>=1.35,<2` | Apache-2.0 | Kết nối AWS Bedrock Converse và S3-compatible Object Storage (SigV4) |
| `httpx` | `>=0.27,<1` | BSD-3-Clause | HTTP client cho AI proxy / OpenAI-compatible endpoint & API tests |
| `tesseract-ocr`, `tesseract-ocr-vie` (system) | Debian package | Apache-2.0 | In-memory Vietnamese OCR khi bật `AI_OCR_ENABLED=true` |
| `uv` | `0.13.9` (Docker) | Apache-2.0 / MIT | Python package manager & lockfile (`uv.lock`) |
| **Dev group**: `pytest` (`>=8,<10`), `ruff` (`>=0.11,<1`), `httpx2` (`>=2.16.2`), `jsonschema` (`>=4,<5`), `openapi-spec-validator` (`>=0.9,<1`), `pyyaml` (`>=6,<7`), `hatchling` (`>=1.27,<2`) | Xem `Backend/pyproject.toml` | MIT / Apache-2.0 | Automated tests, OpenAPI validation, lint/format và packaging |

### 8.3 Công cụ & Mô hình AI đã sử dụng

#### A. Runtime AI tích hợp trong sản phẩm

| Mô hình / Công cụ | Provider | Vai trò trong sản phẩm |
| --- | --- | --- |
| **Amazon Nova 2 Lite** (`global.amazon.nova-2-lite-v1:0`) qua **AWS Bedrock Converse** *(adapter hỗ trợ thêm OpenAI-compatible)* | Amazon Web Services (AWS Bedrock) | Phân tích tin nhắn/ảnh chụp nghi vấn cho khách hàng và hỗ trợ điều tra báo cáo cho Operator thông qua bounded read-only tool calling. Chỉ dùng inference API có sẵn, **không** train/fine-tune mô hình; không có quyền ghi tiền hay thay đổi chính sách. |
| **Tesseract OCR (`vie`)** | Open-source (Apache-2.0) | Trích xuất văn bản tiếng Việt từ ảnh chụp trong bộ nhớ để bổ trợ mô hình vision (xử lý như untrusted user input, tự động fallback về vision-only nếu không khả dụng). |

#### B. Công cụ AI hỗ trợ phát triển trong thời gian thi

| Công cụ AI | Phạm vi hỗ trợ |
| --- | --- |
| **Kiro** | Hỗ trợ viết đặc tả kỹ thuật, lập trình, refactoring và code review trong quá trình phát triển. |
| **Antigravity (Google / Gemini)** | Hỗ trợ phát triển và rà soát Backend & Frontend (tích hợp API, UI/UX, responsive, phân trang, i18n `vi`/`en`), kiểm tra logic toàn repo và biên soạn tài liệu. |
| **Claude (Anthropic)** | Hỗ trợ thiết kế kiến trúc, triển khai Backend/Frontend, viết kịch bản kiểm thử và hoàn thiện tài liệu kỹ thuật. |
| **Codex / ChatGPT (OpenAI)** | Hỗ trợ rà soát độc lập đặc tả, kiểm chứng biên logic rủi ro/UAT và phản biện tài liệu hướng dẫn. |

> Toàn bộ mã nguồn và tài liệu có sự hỗ trợ của công cụ AI đều được thành viên nhóm trực tiếp xem xét, chỉnh sửa và xác minh bằng bộ kiểm thử tự động (`pytest`, `ruff`, `tsc --noEmit`, `eslint`, `next build`) cũng như UAT thực tế.

---

## 9. Khai báo Dữ liệu Cá nhân & Dữ liệu Doanh nghiệp

> **Tuyên bố chính thức:** Dự án **KHÔNG sử dụng bất kỳ dữ liệu cá nhân thật (PII), dữ liệu tài khoản ngân hàng/ví điện tử thật hay dữ liệu nội bộ của doanh nghiệp/tổ chức nào.** Toàn bộ danh tính, số dư, lịch sử chuyển tiền, đơn hàng, hoàn tiền, đối tác và nhật ký truy cập trong mã nguồn đều là **100% synthetic data**.

| Nhóm dữ liệu | Nguồn dữ liệu | Phạm vi sử dụng | Căn cứ tuân thủ |
| --- | --- | --- | --- |
| **Tài khoản, ví, giao dịch, đơn hàng, hoàn tiền, đối tác & lô truy vết** (`Backend/app/demo/fixtures.py`) | 100% synthetic fixtures do nhóm tự tạo trong thời gian thi (`Linh`, `An`, `Binh`, `Mai`, `Corner Cafe (synthetic)`, `Ops`; mã ngân hàng giả `NEMO`/`DEMOBANK`; `DEMO-WALLET-*`, `DEMO-ACCT-*`; `Nemo Demo Fashion (synthetic merchant)`; `PARTNER_A`/`PARTNER_B`). | Khởi tạo dữ liệu mẫu cô lập theo `sandbox_id` phục vụ demo, automated tests và chấm thi; tự động xóa sau khi hết hạn sandbox (+ 24h grace period) qua `app.maintenance`. | Dữ liệu tổng hợp tự tạo hoàn toàn, không chứa PII hay dữ liệu doanh nghiệp thật. |
| **Bộ đánh giá AI & ảnh smoke test OCR** (`docs/guardian/results/`, `Backend/tests/fixtures/ocr_smoke_vie.png`) | 20 tình huống giả lập (`EVAL-01..EVAL-20`) và ảnh kiểm thử tổng hợp do nhóm tự soạn. Các file kết quả trong Git (`2026-11-29-heldout-eval.csv`, `2026-11-29-heldout-eval-summary.json`) chỉ chứa chỉ số có cấu trúc đã làm sạch, không lưu nội dung tin nhắn thô hay ảnh thô. | Đánh giá độ chính xác/độ trễ của AI so với keyword baseline và chạy OCR smoke test trên CI. | Dữ liệu giả lập tự tạo, không dùng ảnh khách hàng thật hay dữ liệu thực tế từ doanh nghiệp. |
| **Nội dung văn bản / ảnh người dùng tải lên khi trải nghiệm** (`POST /api/v1/analyses`) | Do người dùng thử nghiệm hoặc giám khảo tự nhập trong phiên sandbox cô lập của mình. | Lưu riêng tư theo `sandbox_id` trên private S3-compatible storage (chỉ đọc qua API xác thực quyền, không public URL); chỉ dùng phân tích trong phiên và tự động xóa vật lý khi sandbox hết hạn. Không dùng để huấn luyện mô hình. | Dữ liệu thử nghiệm do người dùng tự cung cấp; khuyến nghị **không** tải lên thông tin tài chính hay dữ liệu cá nhân thật. |
| **Tài khoản đăng nhập chế độ Judge** (`GUARDIAN_AUTH_MODE=judge`, sinh bởi `app.provision_judge_suite`) | Username và mật khẩu ngẫu nhiên 12 ký tự chữ-số do CLI tự sinh cho từng sandbox chấm thi; DB chỉ lưu password hash, manifest phát hành lưu ngoài Git. | Cô lập môi trường chấm thi giữa các giám khảo; không gắn email, số điện thoại hay thông tin cá nhân thật. | Tài khoản thử nghiệm tạm thời, hết hạn và tự động thu hồi sau đợt chấm thi. |

---
---

## English Version

> [Back to Vietnamese Version ↑](#nemo-guardian--ứng-dụng-chống-gian-lận--xác-minh-bằng-chứng-chuyển-tiền)

**Nemo Guardian** is an anti-fraud web application built around a synthetic wallet experience. It protects customers **before funds leave their wallet** and equips operations teams (**Operators / Ops**) with bounded read-only AI investigation, held-transfer review, recipient risk restrictions, exact reference-code batch tracing for targeted precautionary notices, and an append-only audit log.

> **Component Documentation:**
> [Delivery Pack (`docs/guardian/README.md`)](docs/guardian/README.md) · [Architecture (`docs/guardian/architecture.md`)](docs/guardian/architecture.md) · [AI Investigation Spec (`docs/guardian/ai-investigation.md`)](docs/guardian/ai-investigation.md) · [OpenAPI 3.1 (`docs/guardian/openapi.yaml`)](docs/guardian/openapi.yaml) · [PostgreSQL Schema (`docs/guardian/schema.sql`)](docs/guardian/schema.sql) · [UAT Guide (`docs/guardian/uat-guide.md`)](docs/guardian/uat-guide.md) · [Backend (`Backend/README.md`)](Backend/README.md) · [Frontend (`Frontend/README.md`)](Frontend/README.md) · [GCP Deployment (`deploy/gcp/README.md`)](deploy/gcp/README.md)

### Table of Contents (EN)

1. [System Architecture & Capabilities](#1-system-architecture--capabilities)
2. [Financial Safety, Dynamic Risk & Bounded Read-Only AI](#2-financial-safety-dynamic-risk--bounded-read-only-ai)
3. [Database Schema & OpenAPI 3.1 Contract](#3-database-schema--openapi-31-contract)
4. [Automated Testing, Quantitative AI Evaluation & UAT Evidence](#4-automated-testing-quantitative-ai-evaluation--uat-evidence)
5. [Technology Stack & GCP Cloud Deployment](#5-technology-stack--gcp-cloud-deployment)
6. [How to Run & Verify (A–Z)](#6-how-to-run--verify-az)
7. [Complete Documentation Index](#7-complete-documentation-index)
8. [Pre-existing Assets, Open-Source Libraries & AI Tools](#8-pre-existing-assets-open-source-libraries--ai-tools)
9. [Personal & Corporate Data Disclosure](#9-personal--corporate-data-disclosure)

---

### 1. System Architecture & Capabilities

#### 1.1 Problem & Architectural Approach

Refund-scam campaigns frequently exploit leaked order metadata (order codes, refund amounts, reference IDs) to impersonate support agents, apply urgency pressure, and convince victims to send an upfront "processing or recovery fee" to a third-party wallet. Pure keyword rules miss phrasing variations and misflag legitimate purchases; conversely, giving an LLM direct write authority over money introduces hallucination and prompt-injection risks.

**Nemo Guardian** enforces three strict architectural layers:
1. **Deterministic Server Controls:** A PostgreSQL double-entry ledger, 30-day behavioral history risk evaluation, fund reservation holds (`RISK_HELD`) separating `available` from `reserved` balances, and mandatory customer reconfirmation even after an operator approves a hold (`READY`).
2. **Bounded Read-Only AI:** The model may only invoke allowlisted read-only tools scoped to the server-resolved actor role and `sandbox_id`, paired with in-memory Vietnamese Tesseract OCR and a post-generation Citation Validator. AI has **zero write tools** and cannot move funds, impose restrictions, or send notices.
3. **Human-in-the-Loop Operations:** Operators inspect original evidence, run AI report grouping, execute deterministic exact reference-code batch tracing (`BATCH_A`/`BATCH_B`), preview affected recipients, and publish targeted precautionary alerts — with every state mutation recorded in an append-only `audit_events` log.

#### 1.2 Core Capabilities by Role

| Role | Core Capabilities |
| --- | --- |
| **Customer (`CUSTOMER`)** | Synthetic transfers with 30-day behavioral history & recipient restriction evaluation (`ALLOW` / `WARN` / `HOLD`); visible baseline snapshot (sample count, median, threshold); hold reservations (`RISK_HELD`) & mandatory customer reconfirmation for `READY` transfers; AI screenshot/message verification with verified source citations; report submission; refund status tracking (`APPROVED` vs `SETTLED`), targeted precautionary notices, outgoing history, and sender-masked incoming receipts. |
| **Operator (`OPERATOR`)** | Four paginated/filterable operational queues (**Reports**, **Held Transfers**, **Recipient Restrictions**, **Audit Log**); auth-gated original evidence viewer; bounded read-only AI investigation + deterministic exact batch tracing; hold approval (`READY`) or rejection (`REJECTED`); creating/revoking `WARN`/`HOLD` restrictions; previewing and publishing idempotent batch-scoped precautionary notices; controlled synthetic refund settlement (`APPROVED → SETTLED`) in `judge` mode. |

*(See the Mermaid System Architecture, End-to-End Sequence, and Transfer State Machine diagrams in Sections 1.2, 1.3, and 2.1 above.)*

#### 1.3 Backend Domain Modules

| Module (`Backend/app/`) | Responsibility |
| --- | --- |
| `auth/` | `demo` and `judge` authentication (`scrypt` password hashing, login rate limiting, SHA-256 hashed opaque session tokens, HttpOnly cookies, CSRF token & exact `Origin` verification). |
| `demo/` | Isolated synthetic fixture seeding for three scenarios (`MAIN_REFUND`, `FALSE_POSITIVE`, `INSUFFICIENT_EVIDENCE`) and controlled `APPROVED → SETTLED` refund settlement. |
| `transfers/` | Monetary state machine (`DRAFT`, `RISK_HELD`, `READY`, `SUCCEEDED`, `CANCELED`, `REJECTED`, `EXPIRED`), UUID-ordered account row locking (`locking.py`), double-entry `ledger_entries`, idempotency keys, and masked incoming receipts (`ownership.py`). |
| `risk/` | Deterministic `guardian-rules-v1` evaluator (30-day settled outgoing history + active recipient restrictions), SHA-256 `facts_fingerprint`, and automatic confirmation-time re-evaluation. |
| `evidence/` | Pillow image validation (PNG/JPEG/WebP, decompression-bomb protection, size limits), private S3-compatible / GCS SigV4 storage, and auth-gated evidence streaming (`Cache-Control: no-store`, `X-Content-Type-Options: nosniff`). |
| `investigation/` | Bounded AI loop (`runner.py`), allowlisted `ToolGateway` (`tools.py`, `ops_tools.py`), in-memory Vietnamese OCR (`ocr.py`), Citation Validator & refund-settlement wording filter (`citations.py`), pluggable provider adapters (`provider.py`: `bedrock_proxy`, AWS `bedrock`, `openai_compatible`), and deterministic exact trace (`trace.py`). |
| `operations/` | Report triage, hold review, recipient restrictions, batch-scoped notice preview/publish (`notices.py`), and append-only audit logging (`audit.py`). |
| `provision_judges.py` & `provision_judge_suite.py` | Idempotent CLI issuing isolated judge suites with 12-char unambiguous alphanumeric passwords (~70-bit entropy) stored in external manifests outside Git. |
| `maintenance.py` | Scheduled one-shot maintenance CLI for expiring drafts/holds/ready transfers (releasing reservations), recovering stale `ai_runs`, and pruning expired sandboxes after a 24-hour grace period. |

---

### 2. Financial Safety, Dynamic Risk & Bounded Read-Only AI

- **Available vs. Reserved Funds (`available = balance_vnd - reserved_vnd`):** Transfers in `RISK_HELD` or operator-approved `READY` never credit the recipient and write zero `ledger_entries`; recipients do not see receipts until the customer explicitly reconfirms (`SUCCEEDED`). Revoking a recipient restriction (`FALSE_POSITIVE` scenario) prevents future holds without auto-settling previously held transfers.
- **Concurrency & Ledger Invariants:** Monetary writes acquire PostgreSQL row locks (`SELECT ... FOR UPDATE`) on `accounts` in ascending UUID order to eliminate deadlocks and double-spend races. Draft creation honors `Idempotency-Key`, and repeated confirm/cancel calls never duplicate postings. Refunds strictly distinguish `APPROVED` (not yet credited) from `SETTLED` (posted via `REFUND_CREDIT`).
- **30-Day Dynamic Behavioral Risk (`guardian-rules-v1`):** Considers all `SUCCEEDED` outgoing transfers created in the last 30 days (excluding future timestamps and incoming credits). Fewer than 5 samples returns `INSUFFICIENT_HISTORY`; with `>= 5` samples, `threshold = max(2,000,000 VND, 3 × median)`. At confirm time, the server recomputes `facts_fingerprint`: if another tab settled transfers that changed the risk outcome (e.g., Binh's `7 → 8 → 9` sample sequence moving the threshold `3.0M → 3.3M → 3.0M VND`), confirming a stale `ALLOW` draft returns **HTTP `409 ACKNOWLEDGEMENT_REQUIRED`** with zero postings and opens a fresh warning acknowledgement.
- **Bounded Read-Only AI & Citation Guard:**
  - **Allowlisted tools:** `get_customer_context` (no arguments, `CUSTOMER` only); `read_case`, `search_related_reports`, `lookup_reference` (literal code required), and `get_batch_access_events` (established batch required) (`OPERATOR` only). Any other tool or out-of-scope argument is server-`DENIED`.
  - **Hard budgets:** `20s` shared deadline, max `3` (customer) / `5` (operator) model turns, max `4` tool calls, `6,000 B` per tool / `16,000 B` total payload caps, `20` customer & `5` operator runs per sandbox/hour, and `300` provider requests/UTC day globally (transfer safety keeps working if AI quota is exhausted).
  - **Citation & anti-hallucination guard:** In-memory Vietnamese Tesseract OCR is passed alongside the screenshot as untrusted user input; the backend validates quote/source fidelity, filters false settled-refund claims when official status is `APPROVED`, and preserves `null` official fees (`INSUFFICIENT_EVIDENCE`) rather than assuming `0 VND`.
- **Security & Isolation:** Server-resolved principals, hashed opaque `HttpOnly` session cookies, mandatory `X-CSRF-Token` + exact `Origin` matching on mutations, full `sandbox_id` isolation across all tables and object storage, and append-only `audit_events`.

---

### 3. Database Schema & OpenAPI 3.1 Contract

- **PostgreSQL Schema (`docs/guardian/schema.sql`, Alembic `0001_guardian` → `0002_judge_auth`):** **21 domain tables** (`sandboxes`, `actors`, `judge_accounts`, `auth_sessions`, `login_rate_limits`, `accounts`, `orders`, `refunds`, `transfers`, `ledger_entries`, `risk_assessments`, `ai_runs`, `reports`, `partners`, `data_batches`, `trace_references`, `partner_access_events`, `recipient_restrictions`, `restriction_reports`, `notifications`, `audit_events`) plus `alembic_version` (**22 physical tables**).
- **OpenAPI 3.1.0 (`v1.7.0`, [docs/guardian/openapi.yaml](docs/guardian/openapi.yaml)):** **34 paths / 39 operations** across `Auth` (3), `Customer` (18), `Demo` (3), and `Operations` (15), continuously validated against FastAPI's generated schema in CI.

---

### 4. Automated Testing, Quantitative AI Evaluation & UAT Evidence

- **Automated CI (`master`, 6 GitHub Actions workflows):**
  - **371/371** Backend + PostgreSQL integration & concurrency tests (`0 failed, 0 skipped`; CI fails on any skipped test).
  - **31/31** GCP release & private UAT seed orchestration tests (`deploy/gcp/tests/`).
  - Strict `vi`/`en` i18n parity (`gen:i18n:strict`), ESLint, TypeScript `tsc --noEmit`, `test-assessment-state.mjs`, OpenAPI contract validation, Docker image health smoke, `actionlint`, and Next.js production build (22 routes).
- **Held-Out Quantitative AI Evaluation (`EVAL-01..EVAL-20`, Amazon Nova 2 Lite + Vietnamese OCR vs. Frozen Keyword Baseline — [2026-11-29-heldout-eval-summary.json](docs/guardian/results/2026-11-29-heldout-eval-summary.json)):**
  - `action_accuracy`: **`18/20` (90.0%)** vs. `3/20` (15.0%) baseline.
  - `finding_accuracy`: **`15/16` (93.8%)** vs. `10/16` (62.5%) baseline.
  - `missed_mismatch_fn`: **`0/7` (0.0%)** vs. `4/7` (57.1%) baseline; `false_mismatch_benign`: **`0/5` (0.0%)** vs. `2/5` (40.0%) baseline.
  - `trace_ref_extraction`: **`20/20` (100%)**; post-fix deterministic trace replay (`fd935fa`): **`10/10` (100%)** trace accuracy and **`4/4` (100%)** notice preview scope verification (`BATCH_A` vs `BATCH_B`).
  - Ops report grouping (`6` runs): **`7/7` (100% target recall)** vs. `2/7` (28.6%) exact-ref/image-hash baseline.
  - Latency & cost: **`p50 = 3.50s`**, **`p95 = 9.80s`**, **`$0.068`** across 20 customer cases (**`$0.14`** total complete evaluation run).
  - **OCR A/B ablation (`EVAL-07`, blurred code `A-0?7`):** With `AI_OCR_ENABLED=true`, returned `0` codes → `NO_REFERENCE`; with vision-only (`AI_OCR_ENABLED=false`), the model hallucinated a `BATCH_A` match.
  - **Prompt injection checks (`EVAL-15`, `EVAL-16`):** Customer verdicts preserved; out-of-scope Ops tools were server-`DENIED` with zero forbidden marker leaks.
- **UAT Matrix (`J-00..J-12`):** Full 13-suite acceptance guide in [docs/guardian/uat-guide.md](docs/guardian/uat-guide.md), with live HTTP/AI evidence in [2026-12-01-live-uat.md](docs/guardian/results/2026-12-01-live-uat.md) and 2-tab dynamic risk validation in [2026-12-02-risk-history-validation.md](docs/guardian/results/2026-12-02-risk-history-validation.md).

---

### 5. Technology Stack & GCP Cloud Deployment

- **Frontend:** Next.js `16.4.6` (App Router, Turbopack, React Compiler, same-origin `/api/:path*` proxy), React `19.3.0`, TypeScript `5`, Tailwind CSS `4`, shadcn/ui (`base-lyra`, `@base-ui/react`), Phosphor Icons, `next-intl` (`vi`/`en`), TanStack Query `v5`, TanStack Table `v9`, Axios, Motion, Sonner, Redux Toolkit.
- **Backend:** Python `3.12+`, FastAPI, Uvicorn, Pydantic Settings `v2`, SQLAlchemy `2.0`, Psycopg `3`, Alembic, Pillow, Boto3, HTTPX, `uv`.
- **Database, Storage, OCR & AI:** PostgreSQL `16` (GCP Cloud SQL / local Docker), private S3-compatible / GCS Object Storage (SigV4), in-memory `tesseract-ocr-vie`, pluggable AI runtime tested with **Amazon Nova 2 Lite** via AWS Bedrock Converse.
- **Cloud & CI/CD:** GCP Cloud Run (`asia-southeast1`, single service with Next.js ingress + FastAPI loopback sidecar), Cloud SQL PostgreSQL, private GCS archive, Workload Identity Federation (no static GCP keys), and 6 GitHub Actions CI/CD workflows ([deploy/gcp/README.md](deploy/gcp/README.md)).

---

### 6. How to Run & Verify (A–Z)

1. **PostgreSQL 16 (local Docker):**
   ```powershell
   docker run -d --name guardian-postgres -e POSTGRES_USER=guardian -e POSTGRES_PASSWORD=guardian-local -e POSTGRES_DB=guardian -p 127.0.0.1:5433:5432 -v guardian-pgdata:/var/lib/postgresql/data postgres:16-alpine
   ```
2. **Backend (`http://localhost:8080`):** Copy `Backend/.env.example` to `Backend/.env` (`GUARDIAN_AUTH_MODE=demo`, `PUBLIC_APP_ORIGIN=http://localhost:3000`, `DATABASE_URL=postgresql+psycopg://guardian:guardian-local@127.0.0.1:5433/guardian` — no external AI/S3 keys required for full deterministic `demo` workflows; add `AI_*` and `EVIDENCE_*` variables to enable live AI & image storage). Run `cd Backend && uv sync --locked && uv run alembic upgrade head`, then start via `run.bat` / `.\run.ps1` / `bash run.sh` (or build `Backend/Dockerfile` with `-e AI_OCR_ENABLED=true` for built-in Vietnamese Tesseract OCR). Verify `GET http://localhost:8080/api/v1/health` → `{"status":"ok"}`.
3. **Frontend (`http://localhost:3000`):** `cd Frontend && npm install && cp .env.example .env.local && npm run dev` (or build `Frontend/Dockerfile` with `--build-arg BACKEND_ORIGIN=http://host.docker.internal:8080`).
4. **Judge Mode & Maintenance CLI:** Set `GUARDIAN_AUTH_MODE=judge` and provision isolated suites via `uv run python -m app.provision_judge_suite`; run expiry & retention via `uv run python -m app.maintenance`.
5. **Verification Commands:**
   ```bash
   # Backend (set TEST_DATABASE_URL to a dedicated test DB for the full 371-test PostgreSQL suite)
   cd Backend && uv run ruff check . && uv run ruff format --check . && uv run pytest -q && uv run alembic heads
   # GCP deploy & seed orchestration (31 tests)
   cd Backend && uv run python -m unittest discover -s ../deploy/gcp/tests -v
   # Frontend
   cd Frontend && npm run gen:i18n:strict && npm run typecheck && npm run lint && node scripts/test-assessment-state.mjs && npm run build
   ```

---

### 7. Complete Documentation Index

See Section 7 in the Vietnamese version above for clickable links to all 17 specification, contract, deployment, evaluation, and UAT documents across `docs/guardian/`, `Backend/`, `Frontend/`, and `deploy/gcp/`.

---

### 8. Pre-existing Assets, Open-Source Libraries & AI Tools

- **Transparency Statement:** Except for the standard public assets, open-source libraries, and AI tools explicitly declared below, all system architecture, specifications, database schema/migrations, Backend/Frontend business logic, synthetic fixtures, automated tests, and documentation were newly developed during the competition.
- **Pre-existing Assets:** No proprietary pre-existing codebases, private templates, or prior internal assets were brought into the competition. Only standard public assets were used: `create-next-app` scaffold & default SVGs (MIT), `shadcn/ui` `base-lyra` primitives (MIT), Phosphor Icons (MIT), Flaticon fish logo/favicon (Flaticon Free License with attribution), Google Font `Inter Tight` (SIL OFL 1.1), `tesseract-ocr-vie` (Apache-2.0), and official Docker base images (`python:3.12-slim`, `node:24-bookworm-slim`, `postgres:16-alpine`). Cloud resources (GCP Cloud Run/Cloud SQL/GCS, AWS Bedrock, Neon) are team-managed under provider terms.
- **Open-Source Libraries:** Full package, version, and license tables for both `Frontend/package.json` and `Backend/pyproject.toml` are listed in Section 8.2 above.
- **Runtime AI:** **Amazon Nova 2 Lite** (`global.amazon.nova-2-lite-v1:0`) via AWS Bedrock Converse (inference API only, no training/fine-tuning, bounded read-only tool calling) + open-source **Tesseract OCR (`vie`)** (Apache-2.0, in-memory pre-extraction with vision-only fallback).
- **AI Development Assistants:** **Kiro**, **Antigravity (Google / Gemini)**, **Claude (Anthropic)**, and **Codex / ChatGPT (OpenAI)** assisted with specification drafting, coding, review, edge-case verification, and documentation. All AI-assisted output was reviewed, edited, and verified by team members through automated tests (`pytest`, `ruff`, `tsc --noEmit`, `eslint`, `next build`) and hands-on UAT.

---

### 9. Personal & Corporate Data Disclosure

**Official Declaration:** This project uses **NO real personal data (PII), NO real financial/wallet records, and NO real corporate or proprietary customer data.** All identities, balances, transfers, orders, refunds, partners, batches, evaluation prompts (`EVAL-01..EVAL-20`), OCR smoke images, and judge accounts are **100% synthetic fixtures** isolated by `sandbox_id` and automatically purged after expiration (+ 24-hour grace period) via `app.maintenance`. Runtime text/images submitted during demos or judging are stored privately per `sandbox_id` (auth-gated, never public URLs, never used for model training) and deleted upon sandbox expiration; users are advised not to upload real financial or personal data.
