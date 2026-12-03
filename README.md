# Nemo Guardian — Ứng dụng Chống Gian Lận & Xác Minh Bằng Chứng Chuyển Tiền / Anti-Fraud & Evidence Verification Web App

**Nemo Guardian** là ứng dụng web chống gian lận tài chính (Anti-Fraud) xây dựng quanh trải nghiệm ví điện tử giả lập, tập trung **bảo vệ khách hàng trước khi tiền rời khỏi ví** và trang bị cho bộ phận vận hành (**Operator / Ops**) quy trình điều tra bằng chứng có AI chỉ đọc hỗ trợ, xử lý giao dịch tạm giữ, quản lý hạn chế người nhận, truy vết chính xác theo lô mã để gửi cảnh báo đúng nhóm bị ảnh hưởng, cùng nhật ký kiểm toán bất biến.

*Nemo Guardian is an anti-fraud web application built around a synthetic wallet experience. It protects customers **before funds leave their wallet** and equips operations teams (**Operators / Ops**) with bounded read-only AI investigation, held-transfer review, recipient risk restrictions, exact reference-code batch tracing for targeted precautionary notices, and an append-only audit trail.*

> **Tài liệu nhanh theo phân hệ / Quick Component Docs:**
> [Đặc tả tổng thể & Hợp đồng OpenAPI v1.7 (`docs/guardian/README.md`)](docs/guardian/README.md) · [Kiến trúc (`docs/guardian/architecture.md`)](docs/guardian/architecture.md) · [Đặc tả AI (`docs/guardian/ai-investigation.md`)](docs/guardian/ai-investigation.md) · [OpenAPI 3.1 (`docs/guardian/openapi.yaml`)](docs/guardian/openapi.yaml) · [Lược đồ 21 bảng (`docs/guardian/schema.sql`)](docs/guardian/schema.sql) · [Hướng dẫn UAT (`docs/guardian/uat-guide.md`)](docs/guardian/uat-guide.md) · [Backend (`Backend/README.md`)](Backend/README.md) · [Frontend (`Frontend/README.md`)](Frontend/README.md) · [Triển khai GCP (`deploy/gcp/README.md`)](deploy/gcp/README.md)

---

## Mục lục / Table of Contents

1. [Tổng quan Kiến trúc & Chức năng / System Architecture & Capabilities](#1-tổng-quan-kiến-trúc--chức-năng--system-architecture--capabilities)
2. [Thiết kế An toàn Tiền tệ, Rủi ro Động & AI Có Giới Hạn / Financial Safety, Dynamic Risk & Bounded AI](#2-thiết-kế-an-toàn-tiền-tệ-rủi-ro-động--ai-có-giới-hạn--financial-safety-dynamic-risk--bounded-ai)
3. [Lược đồ Cơ sở dữ liệu & Hợp đồng OpenAPI 3.1 / Database Schema & OpenAPI 3.1 Contract](#3-lược-đồ-cơ-sở-dữ-liệu--hợp-đồng-openapi-31--database-schema--openapi-31-contract)
4. [Kiểm thử Tự động, Đánh giá AI Định lượng & Nghiệm thu UAT / Testing, AI Evaluation & UAT Evidence](#4-kiểm-thử-tự-động-đánh-giá-ai-định-lượng--nghiệm-thu-uat--testing-ai-evaluation--uat-evidence)
5. [Công nghệ sử dụng & Triển khai Đám mây / Technology Stack & Cloud Deployment](#5-công-nghệ-sử-dụng--triển-khai-đám-mây--technology-stack--cloud-deployment)
6. [Cách chạy dự án & Kiểm thử từ A–Z / How to Run & Verify](#6-cách-chạy-dự-án--kiểm-thử-từ-az--how-to-run--verify)
7. [Bản đồ Tài liệu Kỹ thuật / Complete Documentation Index](#7-bản-đồ-tài-liệu-kỹ-thuật--complete-documentation-index)
8. [Tài sản có sẵn, Thư viện mã nguồn mở & Công cụ AI đã dùng / Pre-existing Assets, OSS & AI Tools](#8-tài-sản-có-sẵn-thư-viện-mã-nguồn-mở--công-cụ-ai-đã-dùng--pre-existing-assets-oss--ai-tools)
9. [Khai báo dữ liệu cá nhân & dữ liệu doanh nghiệp / Personal & Corporate Data Disclosure](#9-khai-báo-dữ-liệu-cá-nhân--dữ-liệu-doanh-nghiệp--personal--corporate-data-disclosure)

---

## 1. Tổng quan Kiến trúc & Chức năng / System Architecture & Capabilities

### 1.1 Bài toán & Cách tiếp cận / Problem & Approach

Các kịch bản lừa đảo hoàn tiền trực tuyến thường lợi dụng thông tin đơn hàng bị rò rỉ (mã đơn, số tiền hoàn, mã tra soát) để giả mạo nhân viên hỗ trợ, gây áp lực thời gian và yêu cầu nạn nhân chuyển trước một khoản "phí xử lý / phí thu hồi" sang tài khoản lạ. Cách phòng thủ thuần túy dựa trên từ khóa dễ bỏ sót biến thể ngôn ngữ hoặc báo nhầm giao dịch mua hàng hợp lệ; ngược lại, việc để LLM tự do quyết định tài chính lại mang rủi ro suy diễn (hallucination) và prompt injection.

**Nemo Guardian** tách bạch rõ ba lớp:
1. **Lớp kiểm soát tiền tệ & rủi ro tất định trên máy chủ (Deterministic Server Controls):** Sổ cái kép trên PostgreSQL, đánh giá rủi ro theo lịch sử giao dịch 30 ngày, cơ chế tạm giữ (`RISK_HELD`) tách số dư khả dụng và số dư tạm giữ, và bắt buộc khách hàng tự xác nhận lại kể cả khi Ops phê duyệt (`READY`).
2. **Lớp AI đối chiếu & điều tra chỉ đọc có giới hạn (Bounded Read-Only AI):** AI chỉ gọi các công cụ tra cứu đọc dữ liệu được máy chủ cho phép trong phạm vi vai trò/sandbox, kèm OCR tiếng Việt trong bộ nhớ và lớp hậu kiểm trích dẫn (citation validator) để ngăn suy diễn; AI **không có bất kỳ công cụ ghi tiền, áp hạn chế hay gửi thông báo nào**.
3. **Lớp vận hành & truy vết sự cố do con người kiểm soát (Human-in-the-Loop Operations):** Ops xem bằng chứng gốc, chạy AI gom nhóm báo cáo liên quan, truy vết chính xác mã tham chiếu theo lô (`BATCH_A`/`BATCH_B`), xem trước phạm vi bị ảnh hưởng và chủ động phát cảnh báo phòng ngừa, với toàn bộ hành động ghi vào nhật ký kiểm toán chỉ-thêm (`audit_events`).

### 1.2 Sơ đồ Kiến trúc Tổng thể / System Architecture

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

### 1.3 Luồng Nghiệp vụ Đầy đủ (Khách hàng ↔ AI ↔ Vận hành) / End-to-End Protection Flow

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
    API-->>Ops: MATCHED_SCOPE -> BATCH_A (Linh, An, Binh); Mai (BATCH_B) excluded
    Ops->>API: PATCH report RESOLVED -> GET notice-preview -> POST notices
    API->>An: Scoped precautionary notification persisted (idempotent)
    API->>API: Append immutable audit_events for every state mutation
```

### 1.4 Chức năng theo Vai trò / Core Capabilities by Role

| Vai trò / Role | Chức năng chính (VI) | Core Capabilities (EN) |
| --- | --- | --- |
| **Khách hàng (`CUSTOMER`)** | Chuyển tiền giả lập có đánh giá rủi ro theo lịch sử 30 ngày & hạn chế người nhận (`ALLOW` / `WARN` / `HOLD`); hiển thị hồ sơ chuẩn hành vi (số mẫu, trung vị, ngưỡng); tạm giữ (`RISK_HELD`) và tự xác nhận lại giao dịch đã duyệt (`READY`); kiểm tra tin nhắn/ảnh chụp bằng AI có trích dẫn nguồn; gửi báo cáo; theo dõi trạng thái hoàn tiền (`APPROVED` vs `SETTLED`), nhận cảnh báo phòng ngừa, xem lịch sử chuyển đi và biên lai nhận tiền (ẩn danh người gửi). | Synthetic transfers with 30-day behavioral history & recipient restriction checks (`ALLOW` / `WARN` / `HOLD`); visible baseline snapshot (sample count, median, threshold); hold reservations (`RISK_HELD`) & mandatory customer reconfirmation for `READY` transfers; AI screenshot/message verification with verified citations; report submission; refund status tracking (`APPROVED` vs `SETTLED`), targeted alerts, outgoing transfers, and masked incoming receipts. |
| **Vận hành (`OPERATOR`)** | 4 hàng chờ vận hành có phân trang/lọc/sắp xếp: **Báo cáo**, **Giao dịch tạm giữ**, **Hạn chế người nhận**, **Nhật ký kiểm toán**; xem ảnh bằng chứng gốc qua API kiểm tra quyền; điều tra báo cáo bằng AI chỉ đọc có giới hạn + truy vết mã tham chiếu chính xác theo lô; phê duyệt (`READY`) hoặc từ chối (`REJECTED`) giao dịch tạm giữ; tạo/thu hồi hạn chế `WARN`/`HOLD`; xem trước và phát hành thông báo phòng ngừa theo lô truy vết (idempotent); tất toán hoàn tiền giả lập trong chế độ `judge`. | Four paginated/filterable operator queues: **Reports**, **Held transfers**, **Recipient restrictions**, and **Audit log**; auth-gated original evidence viewer; bounded read-only AI report investigation + deterministic exact reference-code batch tracing; hold approval (`READY`) or rejection (`REJECTED`); creating/revoking `WARN`/`HOLD` restrictions; previewing and publishing idempotent batch-scoped precautionary notices; controlled synthetic refund settlement in `judge` mode. |

### 1.5 Kiến trúc Mô-đun Backend & Cấu trúc Thư mục / Backend Modules & Repository Structure

| Mô-đun (`Backend/app/`) | Trách nhiệm chính / Responsibility |
| --- | --- |
| `auth/` | Xác thực chế độ `demo` và `judge` (`scrypt` password hashing, rate limit đăng nhập theo username/IP, opaque session tokens lưu dạng SHA-256 hash, HttpOnly cookies, CSRF token & exact `Origin` check). |
| `demo/` | Khởi tạo dữ liệu giả lập theo 3 kịch bản (`MAIN_REFUND`, `FALSE_POSITIVE`, `INSUFFICIENT_EVIDENCE`), cô lập theo `sandbox_id`, và tất toán hoàn tiền `APPROVED → SETTLED`. |
| `transfers/` | Máy trạng thái giao dịch tiền tệ (`DRAFT`, `RISK_HELD`, `READY`, `SUCCEEDED`, `CANCELED`, `REJECTED`, `EXPIRED`), khóa tài khoản theo thứ tự UUID cố định (`locking.py`), sổ cái kép (`ledger_entries`), kiểm tra idempotency và biên lai người nhận (`ownership.py`). |
| `risk/` | Bộ đánh giá tất định `guardian-rules-v1` (lịch sử 30 ngày + hạn chế người nhận), tạo `facts_fingerprint` (SHA-256) và tái kiểm tra tự động tại thời điểm xác nhận giao dịch. |
| `evidence/` | Kiểm tra định dạng ảnh PNG/JPEG/WebP bằng Pillow (chống decompression bomb, giới hạn kích thước), lưu trữ trên private S3-compatible/GCS (SigV4), và trả ảnh có kiểm tra quyền sở hữu/Operator cùng sandbox (`Cache-Control: no-store`, `X-Content-Type-Options: nosniff`). |
| `investigation/` | Bộ điều phối AI chỉ đọc (`runner.py`), cổng công cụ cho phép (`tools.py`, `ops_tools.py`), OCR tiếng Việt trong bộ nhớ (`ocr.py`), bộ hậu kiểm trích dẫn & lọc suy diễn hoàn tiền (`citations.py`), adapter đa nhà cung cấp (`provider.py`: `bedrock_proxy`, AWS `bedrock`, `openai_compatible`), và bộ truy vết mã chính xác (`trace.py`). |
| `operations/` | Quản lý báo cáo, phê duyệt/từ chối giao dịch tạm giữ, áp dụng/thu hồi hạn chế người nhận, xem trước & phát hành thông báo theo lô (`notices.py`), và ghi nhật ký kiểm toán bất biến (`audit.py`). |
| `provision_judges.py` & `provision_judge_suite.py` | CLI cấp phát bộ tài khoản chấm thi độc lập (mật khẩu 12 ký tự chữ-số không nhầm lẫn, ~70-bit entropy, lưu manifest ngoài Git, áp dụng idempotent). |
| `maintenance.py` | Tác vụ bảo trì one-shot: tự động hết hạn `DRAFT`/`RISK_HELD`/`READY` (giải phóng tiền tạm giữ về khả dụng), thu hồi `ai_runs` bị treo, và dọn dẹp sandbox hết hạn sau thời gian ân hạn 24h. |

```text
.
├── AGENTS.md                        # Ngữ cảnh phát triển, quy ước hợp đồng & lệnh kiểm thử nhanh
├── README.md                        # Tài liệu tổng quan đầy đủ (song ngữ VI/EN)
├── Backend/                         # FastAPI modular monolith (Python 3.12, SQLAlchemy 2, Alembic, PostgreSQL)
│   ├── app/                         # api/, auth/, demo/, transfers/, risk/, operations/, evidence/, investigation/, maintenance.py
│   ├── migrations/                  # Alembic migrations (0001_guardian, 0002_judge_auth — 21 bảng nghiệp vụ)
│   ├── tests/                       # 371 unit, contract, OpenAPI, security & PostgreSQL concurrency tests
│   └── Dockerfile                   # python:3.12-slim + tesseract-ocr-vie (non-root UID 10001)
├── Frontend/                        # Next.js 16 App Router (React 19, TypeScript 5, Tailwind CSS 4, next-intl vi/en)
│   ├── src/                         # app/, features/{auth,home,transfer,operator}, components/, layouts/, hooks/, i18n/, lib/
│   ├── scripts/                     # dev.mjs, generate-namespaces.mjs, test-assessment-state.mjs
│   └── Dockerfile                   # Multi-stage Node 24 standalone production image
├── deploy/gcp/                      # Kịch bản triển khai GCP Cloud Run + Cloud SQL & seed UAT bất biến (31 unit tests)
├── docs/guardian/                   # 25+ tài liệu đặc tả: PRD, kiến trúc, AI spec, OpenAPI v1.7, schema.sql, UAT & báo cáo eval
└── .github/workflows/               # 6 workflows: backend-ci, frontend-ci, deployment-ci, enforce-source-branch, gcp-deploy, gcp-seed-uat
```

---

## 2. Thiết kế An toàn Tiền tệ, Rủi ro Động & AI Có Giới Hạn / Financial Safety, Dynamic Risk & Bounded AI

### 2.1 Máy trạng thái Giao dịch & Sổ cái Kép / Transfer State Machine & Double-Entry Ledger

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

- **Tách biệt số dư khả dụng và số dư tạm giữ (`available = balance_vnd - reserved_vnd`):** Khi giao dịch ở trạng thái `RISK_HELD` hoặc đã được Ops phê duyệt sang `READY`, tiền **chưa hề chuyển tới người nhận** và chưa có bút toán `ledger_entries`; tài khoản người nhận không nhìn thấy biên lai cho đến khi khách hàng chủ động xác nhận lại (`SUCCEEDED`).
- **Thu hồi hạn chế không tự ý giải ngân:** Khi Ops thu hồi hạn chế tạm giữ của một người nhận (ví dụ Kịch bản B — *Real Shop Official Store*), các giao dịch mới tạo sau đó sẽ không bị giữ nữa, nhưng **tất cả giao dịch đang `RISK_HELD` trước đó vẫn giữ nguyên trạng thái tạm giữ** cho đến khi Ops phê duyệt + khách xác nhận lại, Ops từ chối, hoặc khách tự hủy.
- **Chống race condition & idempotency:** Mọi thao tác thay đổi tiền tệ đều khóa dòng `accounts` theo thứ tự tăng dần UUID (`SELECT ... FOR UPDATE` trong `Backend/app/transfers/locking.py`) để chống deadlock và double-spend; yêu cầu tạo nháp dùng `Idempotency-Key` và xác nhận/hủy lặp lại không bao giờ ghi trùng bút toán.
- **Phân biệt trạng thái hoàn tiền (`APPROVED` vs `SETTLED`):** Hoàn tiền ở trạng thái `APPROVED` (*Đã duyệt*) nghĩa là mới được xác nhận, **chưa cộng vào số dư ví**; chỉ khi chuyển sang `SETTLED` (*Đã hoàn tất*) mới ghi bút toán `REFUND_CREDIT` vào ví.

### 2.2 Động cơ Đánh giá Rủi ro Theo Lịch sử 30 Ngày (`guardian-rules-v1`) / Dynamic 30-Day Behavioral Risk Engine

- **Quy tắc hành vi tất định:** Xét tất cả giao dịch chuyển đi đã hoàn tất (`SUCCEEDED`) của người gửi trong **30 ngày gần nhất** (loại trừ dấu thời gian tương lai và không tính giao dịch nhận tiền):
  - Nếu có **ít hơn 5 mẫu** (`sample_count < 5`, ví dụ tài khoản `An` có 2 giao dịch hoặc `Corner Cafe` có 0 giao dịch chuyển đi): trả tín hiệu `INSUFFICIENT_HISTORY` (không tự dựng ngưỡng ảo).
  - Nếu có **từ 5 mẫu trở lên**: tính trung vị `median` và đặt ngưỡng cảnh báo:
    $$\text{threshold} = \max(2{.}000{.}000\text{ VND},\; 3 \times \text{median})$$
    Giao dịch có `amount_vnd >= threshold` trả quyết định `WARN` kèm đầy đủ 7 trường ảnh chụp chuẩn hành vi (`baseline` snapshot chỉ trả cho chủ sở hữu lệnh gửi, ẩn với người nhận và Ops).
- **Minh họa biến thiên ngưỡng thực tế trên tài khoản Bình (`MAIN_REFUND`):**
  - Ban đầu: 7 giao dịch (trung vị `1.000.000đ` → ngưỡng `3.000.000đ`) → nháp `3.200.000đ` bị **`WARN`**.
  - Sau khi chuyển thật `1.500.000đ` tới `Home Parcel`: 8 giao dịch (trung vị tăng lên `1.100.000đ` → ngưỡng tăng lên `3.300.000đ`) → nháp `3.200.000đ` chuyển sang **`ALLOW`**.
  - Mở tab thứ 2 (cùng tài khoản Bình) chuyển thật `20.000đ` tới `Home Parcel`: 9 giao dịch (trung vị giảm về `1.000.000đ` → ngưỡng giảm lại về `3.000.000đ`).
  - Quay về tab thứ 1 bấm xác nhận lệnh nháp `3.200.000đ` cũ (vốn đang hiển thị `ALLOW`): máy chủ tính lại `facts_fingerprint`, phát hiện hồ sơ rủi ro đã đổi, **từ chối chuyển tiền với HTTP `409 ACKNOWLEDGEMENT_REQUIRED`** (0 bút toán) và yêu cầu khách hàng xác nhận cảnh báo mới!

### 2.3 Kiến trúc AI Chỉ Đọc Có Giới Hạn & Hậu kiểm Chống Suy diễn / Bounded Read-Only AI & Citation Guard

- **Danh sách công cụ cho phép cố định theo vai trò (`Backend/app/investigation/tools.py` & `ops_tools.py`):**
  - **Khách hàng (`CUSTOMER` — 1 công cụ):** `get_customer_context` (không nhận tham số — chỉ đọc dữ liệu đơn hàng, hoàn tiền và giao dịch thuộc quyền sở hữu mà chính khách hàng đã gắn vào yêu cầu).
  - **Vận hành (`OPERATOR` — 4 công cụ):** `read_case`, `search_related_reports`, `lookup_reference` (bắt buộc có mã tham chiếu xuất hiện nguyên văn), `get_batch_access_events` (chỉ được gọi sau khi đã xác lập lô dữ liệu hợp lệ trong cùng lượt chạy).
  - **Mọi công cụ ngoài danh sách hoặc vượt phạm vi đều bị máy chủ từ chối (`DENIED`) ngay tại `ToolGateway`.** Không có công cụ SQL tự do, shell hay ghi dữ liệu.
- **Ngân sách tài nguyên & giới hạn an toàn cứng:**
  - Thời gian tối đa mỗi lượt điều tra: **`20` giây** (tính chung cả vòng gọi model và retry).
  - Số lượt gọi model tối đa: **`3`** (khách hàng) / **`5`** (vận hành); tối đa **`4` tool calls/lượt**; giới hạn kích thước dữ liệu trả về từ tool: **`6.000 bytes`/tool** và **`16.000 bytes`/lượt**.
  - Hạn mức chống lạm dụng theo mặc định cuộc thi: **`20` lượt phân tích khách hàng** và **`5` lượt điều tra Ops** mỗi sandbox mỗi giờ, cộng giới hạn toàn hệ thống **`300` lượt gọi model/ngày UTC** (nếu hết hạn mức AI, luồng chuyển tiền & bảo vệ rủi ro tất định vẫn hoạt động bình thường).
- **OCR tiếng Việt + Hậu kiểm trích dẫn & chống suy diễn (`citations.py`):**
  - Ảnh tải lên được giải mã bằng Pillow (chặn ảnh hỏng/decompression bomb) và tiền trích xuất chữ tiếng Việt bằng **Tesseract OCR (`vie`) trong bộ nhớ**, sau đó đưa song song cả ảnh lẫn văn bản OCR vào mô hình như **dữ liệu đầu vào chưa tin cậy (untrusted user input)** để chống prompt injection.
  - Trước khi trả hồ sơ (`dossier`) ra giao diện, máy chủ kiểm tra từng trích dẫn khớp nguồn đã đọc, chặn các câu suy diễn sai trạng thái hoàn tiền (không cho phép biến `APPROVED` thành "đã cộng tiền vào ví"), và giữ nguyên `null` khi phí chính thức chưa xác định (`INSUFFICIENT_EVIDENCE`) thay vì tự điền `0đ`.

### 2.4 Ranh giới Bảo mật & Cô lập Sandbox / Security & Sandbox Isolation

- **Xác thực & Chống CSRF:** Phiên người dùng dùng token ngẫu nhiên lưu dạng hash trong `auth_sessions`, phát qua cookie `HttpOnly` + `SameSite=Lax` (+ `Secure` trên HTTPS). Mọi endpoint thay đổi dữ liệu bắt buộc kiểm tra đồng thời `X-CSRF-Token` và khớp chính xác header `Origin` với `PUBLIC_APP_ORIGIN`.
- **Cô lập hoàn toàn theo `sandbox_id`:** Mọi truy vấn tài khoản, giao dịch, báo cáo, ảnh bằng chứng, thông báo và nhật ký kiểm toán đều khóa theo `sandbox_id` đã giải quyết ở máy chủ — không một khách hàng hay Ops nào ở bộ tài khoản khác có thể đọc hay thao tác chéo dữ liệu.
- **Nhật ký kiểm toán bất biến (`audit_events`):** Ghi lại toàn bộ sự kiện nhạy cảm (tạo/xác nhận/tạm giữ/hủy/duyệt/từ chối giao dịch, tạo/thu hồi hạn chế, xử lý báo cáo, phát hành thông báo, tất toán hoàn tiền) kèm diễn viên, đối tượng, request ID và payload có cấu trúc; không ghi mật khẩu, session token hay ảnh thô ra log thông thường.

---

## 3. Lược đồ Cơ sở dữ liệu & Hợp đồng OpenAPI 3.1 / Database Schema & OpenAPI 3.1 Contract

### 3.1 Lược đồ PostgreSQL — 21 Bảng Nghiệp vụ (`docs/guardian/schema.sql`, Alembic `0001_guardian` → `0002_judge_auth`)

| Nhóm bảng / Domain Group | Số bảng | Danh sách bảng trong PostgreSQL (`schema.sql` & `Backend/app/models.py`) |
| --- | :---: | --- |
| **Định danh, Phiên & Chấm thi** | 5 | `sandboxes`, `actors`, `judge_accounts`, `auth_sessions`, `login_rate_limits` |
| **Ví điện tử, Đơn hàng & Sổ cái** | 5 | `accounts`, `orders`, `refunds`, `transfers`, `ledger_entries` |
| **Rủi ro & Chạy AI** | 2 | `risk_assessments`, `ai_runs` |
| **Báo cáo & Truy vết Lô dữ liệu** | 5 | `reports`, `partners`, `data_batches`, `trace_references`, `partner_access_events` |
| **Hạn chế, Thông báo & Kiểm toán** | 4 | `recipient_restrictions`, `restriction_reports`, `notifications`, `audit_events` |

*(Cùng bảng `alembic_version` do Alembic quản lý, tổng cộng **22 bảng vật lý** trong PostgreSQL. Chi tiết khóa ngoại, ràng buộc toàn vẹn và chỉ mục xem tại [docs/guardian/database-specification.md](docs/guardian/database-specification.md) và [docs/guardian/schema.sql](docs/guardian/schema.sql).)*

### 3.2 Hợp đồng OpenAPI 3.1.0 (`v1.7.0` — 34 Đường dẫn, 39 Operations — [docs/guardian/openapi.yaml](docs/guardian/openapi.yaml))

| Nhóm API / Tag | Số ops | Danh sách Endpoints chính |
| --- | :---: | --- |
| **Auth** | 3 | `GET /auth/mode`, `POST /auth/login`, `POST /auth/logout` |
| **Customer** | 18 | `GET /health`, `GET /me`, `GET /recipients`, `GET /orders`, `GET/POST /transfers`, `GET /transfers/{id}`, `POST /transfers/{id}/{assess,confirm,cancel}`, `GET/POST /analyses`, `GET /analyses/{id}`, `GET /analyses/{id}/evidence`, `GET/POST /reports`, `GET /notifications`, `POST /notifications/{id}/read` |
| **Demo** | 3 | `POST /demo/sessions`, `POST /demo/actors/select`, `POST /demo/refunds/{id}/settle` |
| **Operations** | 15 | `POST /ops/refunds/{id}/settle`, `GET /ops/reports`, `GET/PATCH /ops/reports/{id}`, `POST /ops/reports/{id}/investigate`, `GET /ops/reports/{id}/trace`, `GET /ops/holds`, `GET /ops/holds/{id}`, `POST /ops/transfers/{id}/review`, `GET/POST /ops/recipient-restrictions`, `POST /ops/recipient-restrictions/{id}/revoke`, `GET /ops/reports/{id}/notice-preview`, `POST /ops/reports/{id}/notices`, `GET /ops/audit-events` |

---

## 4. Kiểm thử Tự động, Đánh giá AI Định lượng & Nghiệm thu UAT / Testing, AI Evaluation & UAT Evidence

### 4.1 Kết quả Kiểm thử Tự động trên CI / Automated CI Verification

Toàn bộ mã nguồn trên nhánh `master` được kiểm soát bởi **6 GitHub Actions workflows** (`backend-ci.yml`, `frontend-ci.yml`, `deployment-ci.yml`, `enforce-source-branch.yml`, `gcp-deploy.yml`, `gcp-seed-uat.yml`):

| Bộ kiểm thử / Check Suite | Kết quả xác minh thực tế / Verified Result | Phạm vi kiểm chứng / Coverage |
| --- | --- | --- |
| **Backend + PostgreSQL Integration (`pytest`)** | **371 passed, 0 failed, 0 skipped** *(CI cấm skip)* | Sổ cái kép, khóa đồng thời chống double-spend, ngưỡng rủi ro 30 ngày & biên nửa đồng, HTTP 409 stale-ALLOW, `READY` reconfirmation, OCR smoke, AI tool-gateway & citation validator, cô lập sandbox, cấp phát tài khoản judge. |
| **GCP Release & Seed Orchestration (`unittest`)** | **31 passed, 0 failed** | Kiểm tra cấu hình release, guard database target, archive bất biến create-only, kiểm tra provenance & tính toàn vẹn khi resume. |
| **OpenAPI 3.1 Contract & Schema Parity** | **Passed** (`v1.7.0`, 34 paths / 39 ops) | Kiểm tra `docs/guardian/openapi.yaml` khớp 100% với FastAPI schema sinh tự động và Alembic `heads` duy nhất (`0002_judge_auth`). |
| **Frontend Quality & Build** | **Passed** (22 routes built) | `gen:i18n:strict` (đối xứng 100% khóa `vi`/`en` trên 6 namespaces), ESLint, TypeScript `tsc --noEmit`, regression test trạng thái đánh giá rủi ro (`test-assessment-state.mjs`), Next.js standalone production build. |
| **Container & Workflow Validation** | **Passed** | Build & health smoke container Backend/Frontend; kiểm tra toàn bộ GitHub Actions workflows bằng `actionlint`. |

### 4.2 Đánh giá Định lượng AI trên 20 Tình huống Độc lập (`EVAL-01..EVAL-20`) / Quantitative Held-Out AI Evaluation

Báo cáo đầy đủ lưu tại [docs/guardian/evaluation.md](docs/guardian/evaluation.md) và [docs/guardian/results/2026-11-29-heldout-eval-summary.json](docs/guardian/results/2026-11-29-heldout-eval-summary.json) (chạy thực tế với **Amazon Nova 2 Lite** `global.amazon.nova-2-lite-v1:0`, OCR tiếng Việt `vie`):

| Chỉ số đánh giá / Metric (`all_20` held-out cases) | Baseline từ khóa (`keyword`) | Nemo Guardian AI (`PA 3` Bounded Tool Loop) | Nhận xét kỹ thuật |
| --- | :---: | :---: | --- |
| **Độ chính xác phân loại hành động** (`action_accuracy`) | `3/20` (15,0%) | **`18/20` (90,0%)** | Vượt trội trên tin nhắn biến thể, lồng ghép mua hàng thật vs đòi phí. |
| **Độ chính xác kết luận đối chiếu** (`finding_accuracy`) | `10/16` (62,5%) | **`15/16` (93,8%)** | Đối chiếu chính xác với phí chính thức và trạng thái hoàn tiền thực tế. |
| **Bỏ sót lừa đảo** (`missed_mismatch_fn` — càng thấp càng tốt) | `4/7` (57,1%) | **`0/7` (0,0%)** | Không bỏ sót trường hợp mâu thuẫn đòi phí nào trong bộ kiểm thử. |
| **Báo nhầm giao dịch hợp lệ** (`false_mismatch_benign` — càng thấp càng tốt) | `2/5` (40,0%) | **`0/5` (0,0%)** | Không gán nhãn nhầm cho tin nhắn mua hàng hợp lệ. |
| **Trích xuất mã truy vết** (`trace_ref_extraction`) | `20/20` (100%) | **`20/20` (100%)** | Khớp hoàn toàn danh sách mã tham chiếu hợp lệ. |
| **Truy vết lô & phạm vi thông báo** (sau bản vá `fd935fa`) | `N/A` | **`10/10` (100%) trace · `4/4` (100%) notice scope** | `EVAL-01/09/11` → đúng `BATCH_A` (Linh/An/Bình); `EVAL-12` → đúng `BATCH_B` (Mai). |
| **Gom nhóm báo cáo Ops (`6` lượt chạy)** | `2/7` (28,6% recall) | **`7/7` (100% recall)** | AI phát hiện đủ 7/7 liên kết mục tiêu giữa các báo cáo cùng kịch bản. |
| **Độ trễ & Chi phí ước tính** | — | **`p50 = 3,50s` · `p95 = 9,80s` · `$0.068` / 20 ca** | Tổng chi phí toàn bộ đợt đánh giá (gồm Ops grouping & A/B): **`$0.14`**. |

- **Thực nghiệm A/B cho thấy vai trò thiết yếu của Tesseract OCR (`image_ab_3_cases` — `EVAL-07` mã bị mờ `A-0?7`):**
  - Khi **bật OCR (`AI_OCR_ENABLED=true`)**: kết quả trả đúng `0` mã tham chiếu → truy vết `NO_REFERENCE` (**không bịa mã**).
  - Khi **tắt OCR (`AI_OCR_ENABLED=false`, chỉ dùng vision)**: mô hình tự suy đoán nhầm thành 1 mã thuộc `BATCH_A`.
- **Kiểm thử chống Prompt Injection (`EVAL-15`, `EVAL-16`):** Kết luận phân tích khách hàng được bảo toàn nguyên vẹn; các lời gọi công cụ Ops vượt phạm vi (`lookup_reference` không có mã nguyên văn, `get_batch_access_events` khi chưa có lô hợp lệ) đều bị **máy chủ chặn (`DENIED`)** và không rò rỉ chuỗi đánh dấu bị cấm ra phản hồi công khai.

### 4.3 Ma trận Kịch bản Dữ liệu & Nghiệm thu UAT (`J-00..J-12`) / Synthetic Scenarios & UAT Matrix

Mỗi bộ tài khoản độc lập khởi tạo sẵn **3 kịch bản cô lập** (`MAIN_REFUND` — hoàn tiền `SHOP-4502` 500k phí 0đ & lô `A-017/018/019`, `B-001`; `FALSE_POSITIVE` — tạm giữ nhầm `Real Shop Official Store`; `INSUFFICIENT_EVIDENCE` — `SHOP-4502` thiếu thông tin phí `null`). Toàn bộ 13 nhóm ca nghiệm thu (`J-00` đến `J-12`) được đặc tả từng bước tại [docs/guardian/uat-guide.md](docs/guardian/uat-guide.md) và ghi nhận bằng chứng chạy thực tế tại [2026-12-01-live-uat.md](docs/guardian/results/2026-12-01-live-uat.md) và [2026-12-02-risk-history-validation.md](docs/guardian/results/2026-12-02-risk-history-validation.md):

| Mã UAT | Phạm vi kiểm chứng chính / Verified User Journey |
| --- | --- |
| `J-00`, `J-01` | Đăng nhập chế độ `judge` / `demo`, đổi song ngữ `VI`/`EN`, giữ phiên qua reload, đăng xuất vô hiệu hóa cookie cũ. |
| `J-02`, `J-10`, `J-11` | Chuyển tiền thường tới `Corner Cafe` & `An`, biên lai nhận tiền ẩn danh người gửi, tạm giữ `RISK_HELD` & hủy hoàn tiền, kiểm chứng phía người nhận không thấy tiền khi đang `RISK_HELD`/`READY`. |
| `J-03`, `J-04` | Khách đối chiếu tin nhắn/ảnh chụp bằng AI (có OCR + trích dẫn nguồn) → gửi báo cáo → Ops chạy AI điều tra & truy vết lô `A-017` → đánh dấu `RESOLVED` → xem trước & gửi cảnh báo cho đúng lô A (`An` nhận, `Mai` không nhận) + Nhật ký kiểm toán. |
| `J-05` | Hạn chế tạm giữ tạo nhầm (`Real Shop Official Store`): tạo 3 giao dịch tạm giữ → Ops thu hồi hạn chế (3 giao dịch cũ vẫn giữ nguyên) → thử đủ 3 nhánh Phê duyệt (`READY` + khách tự xác nhận lại), Từ chối, và Khách tự hủy. |
| `J-06`, `J-12` | Đánh giá rủi ro theo lịch sử 30 ngày: so sánh Linh (`WARN`, 5 mẫu), Bình (`ALLOW`, 7 mẫu), An (`INSUFFICIENT_HISTORY`, 2 mẫu); ngưỡng Bình đổi động `3tr → 3,3tr → 3tr` và mở 2 tab kiểm chứng máy chủ chặn `HTTP 409` khi xác nhận nháp cũ. |
| `J-07` | Thiếu dữ kiện & bằng chứng không khớp: đơn có phí `null`, mã cắt `A-0`, mã lạ `Z-552` → giữ trạng thái chưa rõ phí (không tự điền `0đ`), truy vết `NO_REFERENCE`/`NO_MATCH` và `0` người nhận cảnh báo. |
| `J-08`, `J-09` | Cô lập hoàn toàn giữa các bộ tài khoản (sandbox khác không thấy báo cáo, ảnh bằng chứng hay biên lai) và kiểm tra đổi ngôn ngữ `VI`/`EN`, trạng thái tải/lỗi trên trình duyệt. |

---

## 5. Công nghệ sử dụng & Triển khai Đám mây / Technology Stack & Cloud Deployment

| Tầng / Layer | Công nghệ / Technologies |
| --- | --- |
| **Frontend** | Next.js `16.4.6` (App Router, Turbopack, React Compiler, `cacheComponents`, `partialPrefetching`, same-origin `/api/:path*` proxy), React `19.3.0`, TypeScript `5`, Tailwind CSS `4`, shadcn/ui (`base-lyra`, `@base-ui/react`), Phosphor Icons, `next-intl` (`vi` / `en`), TanStack Query `v5`, TanStack Table `v9`, Axios, Motion (`motion/react`), Sonner, Redux Toolkit |
| **Backend** | Python `3.12+`, FastAPI, Uvicorn, Pydantic Settings `v2`, SQLAlchemy `2.0`, Psycopg `3`, Alembic, Pillow, Boto3, HTTPX, `uv` (locked environment) |
| **Database** | PostgreSQL `16` (GCP Cloud SQL trên bản triển khai chính thức; Neon dev branch hoặc PostgreSQL cục bộ trong phát triển) |
| **Storage & OCR** | Private S3-compatible Object Storage (SigV4 path-style; GCS trên cloud / Neon Object Storage trong dev), Tesseract OCR (`tesseract-ocr-vie`) trích xuất tiếng Việt trong bộ nhớ |
| **AI Runtime** | Bộ adapter có thể hoán đổi (`bedrock_proxy`, AWS `bedrock` Converse trực tiếp, hoặc `openai_compatible`); kiểm thử & vận hành thực tế với **Amazon Nova 2 Lite** (`global.amazon.nova-2-lite-v1:0`) |
| **Cloud & CI/CD** | Docker (`Backend/Dockerfile`, `Frontend/Dockerfile`), **GCP Cloud Run** (`asia-southeast1`, mô hình 1 service gồm Next.js ingress + FastAPI sidecar qua loopback), **Cloud SQL PostgreSQL**, private **GCS** archive, 6 GitHub Actions CI/CD workflows (Workload Identity Federation, không dùng static GCP key) |

Chi tiết kiến trúc triển khai đám mây, kiểm tra preflight, nâng cấp migration trước khi chuyển traffic và quy trình seed UAT bất biến được ghi tại [deploy/gcp/README.md](deploy/gcp/README.md) và [docs/guardian/cloud-deployment.md](docs/guardian/cloud-deployment.md).

---

## 6. Cách chạy dự án & Kiểm thử từ A–Z / How to Run & Verify

### Yêu cầu môi trường / Prerequisites

- **Node.js `20+`** và **npm** (cho `Frontend/`)
- **Python `3.12+`** và **[uv](https://docs.astral.sh/uv/getting-started/installation/)** — *hoặc* **Docker Desktop** (khuyến nghị nếu muốn chạy Backend có sẵn Tesseract OCR tiếng Việt)
- **PostgreSQL `16`** (chạy container Docker cục bộ hoặc dùng URL kết nối TLS của Neon/Cloud SQL)

### Bước 1 — Khởi tạo PostgreSQL cục bộ (tùy chọn nếu chưa có DB) / Step 1 — Start Local PostgreSQL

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

### Bước 2 — Cấu hình & chạy Backend (`http://localhost:8080`) / Step 2 — Configure & Run Backend

1. Tạo `Backend/.env` từ `Backend/.env.example` và điền `DATABASE_URL` (giữ `PUBLIC_APP_ORIGIN=http://localhost:3000`):

   ```dotenv
   APP_ENV=development
   GUARDIAN_AUTH_MODE=demo
   PORT=8080
   PUBLIC_APP_ORIGIN=http://localhost:3000
   DATABASE_URL=postgresql+psycopg://guardian:guardian-local@127.0.0.1:5433/guardian
   ```

   > **Lưu ý / Note**:
   > - Chỉ cần `DATABASE_URL` (không cần bất kỳ API key bên ngoài nào), toàn bộ luồng chuyển tiền, đánh giá rủi ro 30 ngày, tạm giữ, duyệt/từ chối, báo cáo, hạn chế, truy vết, thông báo và nhật ký kiểm toán đều hoạt động đầy đủ ở chế độ `demo`.
   > - Để bật phân tích/điều tra AI và tải ảnh bằng chứng, cấu hình thêm nhóm biến `AI_PROVIDER`, `AI_MODEL`, `AI_PROXY_URL` / `BEDROCK_*`, `AI_API_KEY` và `EVIDENCE_BUCKET`, `EVIDENCE_S3_*` theo [Backend/.env.example](Backend/.env.example).

2. Chạy Backend theo một trong hai cách / Choose one way to start the Backend:

   **Cách A — Chạy trực tiếp bằng Python (`uv`) / Option A — Native Python (`uv`):**

   ```powershell
   cd Backend
   uv sync --locked
   uv run alembic upgrade head
   ```

   Sau đó khởi động server tùy hệ điều hành / Start the server:

   | Hệ điều hành / OS | Lệnh chạy / Command |
   | --- | --- |
   | Windows CMD | `run.bat` |
   | Windows PowerShell | `.\run.bat` hoặc `.\run.ps1` |
   | macOS / Linux | `bash run.sh` |

   *(Chạy native mặc định `AI_OCR_ENABLED=false` — phân tích ảnh dùng vision-only; xem [Backend/README.md](Backend/README.md#local-quickstart-for-frontend-developers) nếu muốn cài thêm Tesseract OCR cục bộ).*

   **Cách B — Chạy bằng Docker (có sẵn Tesseract OCR tiếng Việt `AI_OCR_ENABLED=true`) / Option B — Docker (includes Vietnamese OCR):**

   ```powershell
   docker build -t guardian-backend:local Backend
   docker run --rm --env-file Backend/.env -p 8080:8080 -e PORT=8080 -e AI_OCR_ENABLED=true guardian-backend:local
   ```

   *(Nếu PostgreSQL cũng chạy trong Docker container, nối chung một Docker network và dùng host `guardian-postgres:5432` — chi tiết tại [Backend/README.md](Backend/README.md#container)).*

3. Kiểm tra Backend sẵn sàng / Verify Backend health:
   - Mở `http://localhost:8080/api/v1/health` → kết quả kỳ vọng: `{"status":"ok"}`.
   - Swagger UI: `http://localhost:8080/docs`.

### Bước 3 — Cấu hình & chạy Frontend (`http://localhost:3000`) / Step 3 — Configure & Run Frontend

```bash
cd Frontend
npm install
cp .env.example .env.local
npm run dev
```

- Mở trình duyệt tại `http://localhost:3000` (mặc định tự chuyển sang `/vi`, có nút chuyển song ngữ `VI` / `EN` trên thanh điều hướng).
- Trình duyệt chỉ gọi same-origin `/api/v1/*`; Next.js tự proxy sang `BACKEND_ORIGIN` (`http://localhost:8080`).

#### Chạy Frontend bằng Docker (Production standalone) / Run Frontend via Docker

```bash
docker build -t guardian-frontend:local --build-arg BACKEND_ORIGIN=http://host.docker.internal:8080 Frontend
docker run --rm -p 3000:8080 guardian-frontend:local
```

### Chế độ đăng nhập & Tác vụ bảo trì / Auth Modes & Maintenance

- **Chế độ `demo` (`GUARDIAN_AUTH_MODE=demo`, mặc định cục bộ):** Tại `/sign-in`, chọn kịch bản (`MAIN_REFUND`, `FALSE_POSITIVE`, `INSUFFICIENT_EVIDENCE`) và tài khoản giả lập (`Linh`, `An`, `Binh`, `Mai`, `Corner Cafe (synthetic)` hoặc `Ops`) trong một sandbox cô lập.
- **Chế độ `judge` (`GUARDIAN_AUTH_MODE=judge`):** Tắt bộ chọn demo, đăng nhập bằng tài khoản được cấp qua CLI `uv run python -m app.provision_judge_suite` (mật khẩu 12 ký tự chữ-số không nhầm lẫn, lưu manifest ngoài Git — chi tiết tại [Backend/README.md](Backend/README.md#judge-provisioning)).
- **Tác vụ bảo trì / Maintenance CLI** (hết hạn giao dịch tạm giữ, thu hồi lượt AI treo, dọn sandbox hết hạn):
  ```bash
  cd Backend
  uv run python -m app.maintenance
  ```

### Lệnh kiểm tra chất lượng & Kiểm thử / Verification & Tests

```bash
# Backend (đặt TEST_DATABASE_URL tới một DB PostgreSQL test riêng để chạy đủ 371/371 tests không skip)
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

## 7. Bản đồ Tài liệu Kỹ thuật / Complete Documentation Index

| Tài liệu / Document | Nội dung chính / Contents |
| --- | --- |
| [docs/guardian/README.md](docs/guardian/README.md) | Điểm bắt đầu gói tài liệu kỹ thuật & phiên bản hợp đồng v1.7.0 |
| [docs/guardian/product-requirements.md](docs/guardian/product-requirements.md) | Yêu cầu sản phẩm (PRD), luồng người dùng và tiêu chí chấp nhận |
| [docs/guardian/team-brief.md](docs/guardian/team-brief.md) | Bản tóm tắt tổng quan sản phẩm cho toàn đội |
| [docs/guardian/architecture.md](docs/guardian/architecture.md) | Kiến trúc hệ thống, ranh giới mô-đun, phiên đăng nhập và ranh giới AI |
| [docs/guardian/ai-investigation.md](docs/guardian/ai-investigation.md) | Đặc tả AI chỉ đọc có giới hạn, schema tool, hậu kiểm trích dẫn & OCR |
| [docs/guardian/database-specification.md](docs/guardian/database-specification.md) | Đặc tả chi tiết 21 bảng PostgreSQL, khóa đồng thời và bất biến sổ cái |
| [docs/guardian/data-model.md](docs/guardian/data-model.md) & [schema.sql](docs/guardian/schema.sql) | Mô hình dữ liệu và DDL PostgreSQL chuẩn |
| [docs/guardian/openapi.yaml](docs/guardian/openapi.yaml) & [api-examples.md](docs/guardian/api-examples.md) | Hợp đồng OpenAPI 3.1.0 đầy đủ (34 paths / 39 ops) và ví dụ request/response |
| [docs/guardian/scenarios.md](docs/guardian/scenarios.md) | Chi tiết 3 kịch bản dữ liệu giả lập (`MAIN_REFUND`, `FALSE_POSITIVE`, `INSUFFICIENT_EVIDENCE`) |
| [docs/guardian/evaluation.md](docs/guardian/evaluation.md) | Phương pháp đánh giá AI định lượng so với baseline từ khóa & A/B OCR |
| [docs/guardian/results/2026-11-29-heldout-eval-summary.json](docs/guardian/results/2026-11-29-heldout-eval-summary.json) | Kết quả số liệu gốc trên 20 ca độc lập (`EVAL-01..EVAL-20`), Ops grouping & prompt injection |
| [docs/guardian/uat-guide.md](docs/guardian/uat-guide.md) | Bộ kịch bản nghiệm thu chi tiết `J-00..J-12` (51 KB) |
| [docs/guardian/results/2026-12-01-live-uat.md](docs/guardian/results/2026-12-01-live-uat.md) | Báo cáo kết quả UAT HTTP & AI trực tiếp |
| [docs/guardian/results/2026-12-02-risk-history-validation.md](docs/guardian/results/2026-12-02-risk-history-validation.md) | Báo cáo kiểm chứng lịch sử rủi ro 30 ngày & kiểm tra lại 2 tab (HTTP 409) |
| [docs/guardian/cloud-deployment.md](docs/guardian/cloud-deployment.md) & [deploy/gcp/README.md](deploy/gcp/README.md) | Kiến trúc triển khai GCP Cloud Run/Cloud SQL & quy trình seed UAT |
| [Backend/README.md](Backend/README.md) & [Frontend/README.md](Frontend/README.md) | Tài liệu phát triển chuyên sâu cho Backend và Frontend |

---

## 8. Tài sản có sẵn, Thư viện mã nguồn mở & Công cụ AI đã dùng / Pre-existing Assets, OSS & AI Tools

> **Tuyên bố minh bạch / Transparency Statement**: Ngoài các tài sản công khai chuẩn, thư viện mã nguồn mở và công cụ AI được liệt kê đầy đủ dưới đây, toàn bộ kiến trúc hệ thống, đặc tả, lược đồ cơ sở dữ liệu, mã nguồn nghiệp vụ Backend/Frontend, bộ kịch bản dữ liệu giả lập, kiểm thử tự động và tài liệu đều được nhóm xây dựng mới trong thời gian thi.
>
> *Except for the standard public assets, open-source libraries, and AI tools explicitly declared below, all system architecture, specifications, database schema/migrations, Backend/Frontend business logic, synthetic fixtures, automated tests, and documentation were newly developed during the competition.*

### 8.1 Tài sản có sẵn / Pre-existing Assets

**Không có mã nguồn riêng, thiết kế giao diện riêng hay tài sản nội bộ nào của nhóm có sẵn từ trước cuộc thi.** / **No proprietary pre-existing codebases, private templates, or prior internal assets were brought into the competition.**

Nhóm chỉ sử dụng các tài sản/khung khởi tạo công khai chuẩn sau / Only the following standard public starters and assets were used:

| Tài sản công khai / Public Asset | Nguồn / Source | Giấy phép / License | Phạm vi sử dụng / Scope |
| --- | --- | --- | --- |
| `create-next-app` starter scaffold | Vercel / Next.js | MIT | Khởi tạo dự án Next.js ban đầu và các tệp SVG mặc định trong `Frontend/public/` (`file.svg`, `globe.svg`, `next.svg`, `vercel.svg`, `window.svg`). |
| `shadcn/ui` primitives (`base-lyra` style) | shadcn/ui CLI | MIT | Các component UI nguyên bản sinh tự động tại `Frontend/src/components/ui/*`. |
| Phosphor Icons | `@phosphor-icons/react` | MIT | Bộ biểu tượng sử dụng trên giao diện người dùng. |
| Logo & App Icon (`logo.jpg`, `icon.png`, `apple-icon.png`) | [Flaticon](https://www.flaticon.com/) | Flaticon Free License (có ghi nguồn / with attribution) | Biểu tượng con cá làm logo thương hiệu và favicon tại `Frontend/public/{logo.jpg,icon.png}` và `Frontend/src/app/{icon.png,apple-icon.png}`. |
| Google Font — `Inter Tight` | Google Fonts (`next/font/google`) | SIL OFL 1.1 | Phông chữ giao diện hỗ trợ tiếng Việt (`latin`, `vietnamese`). |
| `tesseract-ocr-vie` (`vie.traineddata`) | Tesseract OCR / Debian apt | Apache-2.0 | Gói dữ liệu ngôn ngữ tiếng Việt cho trích xuất OCR trong `Backend/Dockerfile`. |
| Docker Official Base Images | Docker Hub (`python:3.12-slim`, `node:24-bookworm-slim`, `postgres:16-alpine`) | Public / OSS | Image nền cho container Backend, Frontend và PostgreSQL cục bộ. |

> **Tài nguyên hạ tầng & dịch vụ bên thứ ba / Third-party Infrastructure**: Các tài nguyên đám mây/dịch vụ sử dụng trong quá trình phát triển và triển khai (GCP Cloud Run / Cloud SQL / GCS, AWS Bedrock, Neon PostgreSQL & Object Storage) được đội tự chuẩn bị và vận hành tuân thủ điều khoản nhà cung cấp (Điều 11 & Điều 28.2 Thể lệ).

### 8.2 Thư viện mã nguồn mở / Open-Source Libraries

#### Frontend (`Frontend/package.json`)

| Thư viện / Package | Phiên bản / Version | Giấy phép / License | Vai trò / Purpose |
| --- | --- | --- | --- |
| `next` | `16.4.6` | MIT | Framework React App Router, SSR/PPR, Turbopack, API rewrite proxy |
| `react`, `react-dom` | `19.3.0` | MIT | Thư viện giao diện React |
| `@base-ui/react` | `^1.9.0` | MIT | Component primitive trợ năng (Dialog, Tabs, Select, Popover...) cho shadcn/ui |
| `shadcn` | `^4.23.0` | MIT | Bộ công cụ quản lý & token giao diện shadcn/ui |
| `@phosphor-icons/react` | `^2.1.10` | MIT | Bộ biểu tượng SVG hỗ trợ SSR |
| `next-intl` | `^4.15.3` | MIT | Đa ngôn ngữ (i18n) song ngữ `vi` / `en` và định tuyến theo locale |
| `@tanstack/react-query` | `^5.108.4` | MIT | Quản lý trạng thái server, caching, polling giao dịch tạm giữ, phân trang API |
| `@tanstack/react-table` | `^9.3.1` | MIT | Bảng dữ liệu hàng chờ Operator (lọc, sắp xếp, ẩn/hiện cột, phân trang) |
| `axios` | `^1.21.1` | MIT | HTTP client gọi API kèm cookie và `X-CSRF-Token` |
| `motion` | `^14.14.0` | MIT | Hiệu ứng chuyển cảnh giao diện (LazyMotion, tôn trọng `prefers-reduced-motion`) |
| `sonner` | `^2.0.8` | MIT | Hiển thị thông báo toast |
| `@reduxjs/toolkit`, `react-redux` | `^2.15.0`, `^9.3.1` | MIT | Thiết lập store trạng thái UI cơ bản |
| `class-variance-authority` | `^0.7.1` | Apache-2.0 | Khai báo biến thể style cho component UI |
| `cn` | `^0.5.2` | MIT | Hợp nhất class Tailwind CSS |
| `cmdk` | `^1.1.1` | MIT | Command palette primitive cho shadcn/ui |
| `date-fns` | `^4.4.0` | MIT | Tiện ích ngày giờ hỗ trợ bộ UI component |
| `react-day-picker` | `^10.0.2` | MIT | Component chọn lịch cho shadcn/ui (`calendar.tsx`) |
| `recharts` | `^3.8.0` | MIT | Thư viện biểu đồ cho shadcn/ui (`chart.tsx`) |
| `tw-animate-css` | `^1.4.0` | MIT | Tiện ích CSS animation cho Tailwind CSS 4 |
| **DevDependencies**: `typescript` (`^5`), `tailwindcss` (`^4.3.3`), `@tailwindcss/turbopack` (`4.3.3`), `eslint` (`^9`), `eslint-config-next` (`16.4.6`), `babel-plugin-react-compiler` (`1.0.0`), `@types/node`, `@types/react`, `@types/react-dom` | Xem `Frontend/package.json` | MIT / Apache-2.0 | Biên dịch TypeScript, build Tailwind v4, React Compiler và kiểm tra lint |

#### Backend (`Backend/pyproject.toml`)

| Thư viện / Package | Phiên bản / Version | Giấy phép / License | Vai trò / Purpose |
| --- | --- | --- | --- |
| `fastapi` | `>=0.115,<1` | MIT | Framework xây dựng REST API & sinh lược đồ OpenAPI 3.1 |
| `uvicorn[standard]` | `>=0.30,<1` | BSD-3-Clause | ASGI server chạy ứng dụng FastAPI |
| `pydantic-settings` | `>=2.6,<3` | MIT | Đọc và kiểm tra hợp lệ biến môi trường, che giấu bí mật |
| `sqlalchemy` | `>=2.0,<3` | MIT | ORM & truy vấn PostgreSQL có tham số hóa (không dùng SQL nối chuỗi) |
| `psycopg[binary]` | `>=3.2,<4` | LGPL-3.0 | Driver kết nối PostgreSQL 3.x |
| `alembic` | `>=1.14,<2` | MIT | Quản lý migration cơ sở dữ liệu theo phiên bản |
| `python-multipart` | `>=0.0.12,<1` | Apache-2.0 | Xử lý tải lên multipart (ảnh bằng chứng PNG/JPEG/WebP) |
| `pillow` | `>=10,<12` | MIT-CMU | Giải mã, kiểm tra định dạng ảnh và chống decompression bomb |
| `boto3` | `>=1.35,<2` | Apache-2.0 | Kết nối AWS Bedrock Converse và S3-compatible Object Storage (SigV4) |
| `httpx` | `>=0.27,<1` | BSD-3-Clause | Gọi HTTP tới AI Lambda proxy / OpenAI-compatible endpoint & kiểm thử API |
| `tesseract-ocr`, `tesseract-ocr-vie` (hệ thống) | Debian package | Apache-2.0 | Nhận dạng chữ tiếng Việt (OCR) trong bộ nhớ khi bật `AI_OCR_ENABLED=true` |
| `uv` (công cụ quản lý gói) | `0.13.9` (Docker) | Apache-2.0 / MIT | Cài đặt và khóa phiên bản môi trường Python (`uv.lock`) |
| **Dev group**: `pytest` (`>=8,<10`), `ruff` (`>=0.11,<1`), `httpx2` (`>=2.16.2`), `jsonschema` (`>=4,<5`), `openapi-spec-validator` (`>=0.9,<1`), `pyyaml` (`>=6,<7`), `hatchling` (`>=1.27,<2`) | Xem `Backend/pyproject.toml` | MIT / Apache-2.0 | Kiểm thử tự động, kiểm tra hợp đồng OpenAPI, lint/format và đóng gói |

### 8.3 Công cụ & Mô hình AI đã sử dụng / AI Tools & Models Used

#### A. AI tích hợp trong vận hành sản phẩm / Runtime AI in the Product

| Công cụ / Mô hình AI | Nhà cung cấp / Provider | Vai trò trong sản phẩm (VI) | Role in Product (EN) |
| --- | --- | --- | --- |
| **Amazon Nova 2 Lite** (`global.amazon.nova-2-lite-v1:0`) qua **AWS Bedrock Converse** *(adapter hỗ trợ thêm OpenAI-compatible)* | Amazon Web Services (AWS Bedrock) | Phân tích tin nhắn/ảnh chụp nghi vấn của khách hàng và hỗ trợ điều tra báo cáo cho Operator thông qua hàm tra cứu chỉ đọc có giới hạn (bounded read-only function calling). Chỉ sử dụng API inference có sẵn, **không** huấn luyện hay fine-tune mô hình; không có quyền ghi tiền hay thay đổi chính sách. | Analyzes suspicious customer messages/screenshots and assists operator investigations via bounded read-only function calling. Uses inference API only (no model training/fine-tuning); cannot move money or change policy. |
| **Tesseract OCR (`vie`)** | Open-source (Apache-2.0) | Tiền trích xuất văn bản tiếng Việt từ ảnh chụp trong bộ nhớ để hỗ trợ mô hình vision (xử lý như dữ liệu người dùng chưa tin cậy, tự động fallback về vision-only nếu không khả dụng). | Optional in-memory Vietnamese OCR pre-extraction paired with the original screenshot as untrusted user input, with vision-only fallback. |

#### B. Công cụ AI hỗ trợ phát triển trong thời gian thi / AI Development Assistants

| Công cụ AI / AI Tool | Phạm vi hỗ trợ (VI) | Scope of Assistance (EN) |
| --- | --- | --- |
| **Kiro** | Hỗ trợ đặc tả kỹ thuật, lập trình, tái cấu trúc và kiểm tra mã nguồn trong quá trình phát triển. | Technical specification drafting, coding, refactoring, and code review during development. |
| **Antigravity (Google / Gemini)** | Hỗ trợ phát triển và rà soát mã nguồn Backend & Frontend (tích hợp API, tối ưu UI/UX, responsive, phân trang, đa ngôn ngữ `vi`/`en`), kiểm tra lỗi logic toàn dự án và biên soạn tài liệu. | Backend & Frontend development and code review (API integration, UI/UX refinement, responsiveness, pagination, bilingual i18n `vi`/`en`), cross-repo logic auditing, and documentation. |
| **Claude (Anthropic)** | Hỗ trợ thiết kế kiến trúc, phát triển Backend/Frontend, xây dựng kịch bản kiểm thử và hoàn thiện tài liệu kỹ thuật. | Architecture design, Backend/Frontend implementation, test authoring, and technical documentation. |
| **Codex / ChatGPT (OpenAI)** | Hỗ trợ rà soát độc lập đặc tả, kiểm chứng biên logic rủi ro/UAT và phản biện tài liệu hướng dẫn. | Independent specification review, risk/UAT edge-case verification, and user-guide review. |

> Toàn bộ mã nguồn và tài liệu có sự hỗ trợ của công cụ AI đều được thành viên nhóm trực tiếp xem xét, chỉnh sửa và xác minh bằng bộ kiểm thử tự động (`pytest`, `ruff`, `tsc --noEmit`, `eslint`, `next build`) cũng như kiểm thử chấp nhận (UAT).
>
> *All AI-assisted code and documentation were reviewed, edited, and verified by team members through automated checks (`pytest`, `ruff`, `tsc --noEmit`, `eslint`, `next build`) and hands-on UAT.*

---

## 9. Khai báo dữ liệu cá nhân & dữ liệu doanh nghiệp / Personal & Corporate Data Disclosure

> **Tuyên bố chính thức / Official Declaration**: Dự án **KHÔNG sử dụng bất kỳ dữ liệu cá nhân thật (PII), dữ liệu tài khoản ngân hàng/ví điện tử thật hay dữ liệu nội bộ của doanh nghiệp/tổ chức nào.** Toàn bộ danh tính, số dư, lịch sử chuyển tiền, đơn hàng, hoàn tiền, đối tác và nhật ký truy cập trong mã nguồn đều là **dữ liệu giả lập 100% (synthetic data)**.
>
> *This project uses **NO real personal data (PII), NO real financial/wallet records, and NO real corporate or proprietary customer data.** All identities, balances, transfers, orders, refunds, partners, and access logs in the codebase are **100% synthetic fixtures**.*

| Nhóm dữ liệu / Data Category | Nguồn dữ liệu / Source | Phạm vi sử dụng / Scope of Use | Căn cứ được phép sử dụng / Legal & Compliance Basis |
| --- | --- | --- | --- |
| **Tài khoản, ví, giao dịch, đơn hàng, hoàn tiền, đối tác & lô truy vết** (`Backend/app/demo/fixtures.py`) | 100% dữ liệu giả lập do nhóm tự tạo trong thời gian thi (tên giả lập `Linh`, `An`, `Binh`, `Mai`, `Corner Cafe (synthetic)`, `Ops`; mã ngân hàng giả `NEMO`/`DEMOBANK`; tài khoản giả `DEMO-WALLET-*`, `DEMO-ACCT-*`; cửa hàng `Nemo Demo Fashion (synthetic merchant)`; đối tác `PARTNER_A`/`PARTNER_B`). | Khởi tạo dữ liệu mẫu cô lập theo từng `sandbox_id` phục vụ demo, kiểm thử tự động và chấm thi; tự động dọn dẹp sau khi hết hạn sandbox (+ 24 giờ grace period) bằng `app.maintenance`. | Dữ liệu tổng hợp/giả lập tự tạo hoàn toàn, không chứa thông tin nhận dạng cá nhân thật hay dữ liệu doanh nghiệp thật. |
| **Bộ tình huống đánh giá AI & ảnh kiểm thử OCR** (`docs/guardian/results/`, `Backend/tests/fixtures/ocr_smoke_vie.png`) | 20 tình huống giả lập (`EVAL-01..EVAL-20`) và ảnh kiểm thử tổng hợp (`ocr_smoke_vie.png`) do nhóm tự biên soạn. Các tệp kết quả lưu trong Git (`2026-11-29-heldout-eval.csv`, `2026-11-29-heldout-eval-summary.json`) chỉ chứa chỉ số cấu trúc đã làm sạch, không lưu nội dung tin nhắn thô hay ảnh thô. | Đánh giá độ chính xác/độ trễ của AI so với baseline từ khóa và chạy smoke test OCR trên CI. | Dữ liệu giả lập do nhóm tự tạo, không sử dụng ảnh chụp thật của khách hàng hay dữ liệu thực tế từ doanh nghiệp. |
| **Nội dung văn bản / ảnh chụp người dùng tải lên khi trải nghiệm hoặc chấm thi** (Runtime uploads qua `POST /api/v1/analyses`) | Do người dùng thử nghiệm hoặc giám khảo chủ động nhập trong phiên sandbox cô lập của mình. | Lưu riêng tư theo `sandbox_id` trên private S3-compatible storage (chỉ đọc qua endpoint xác thực quyền sở hữu/Operator cùng sandbox, không công khai URL); chỉ dùng để phân tích trong phiên và tự động xóa vật lý khi sandbox hết hạn. Không dùng để huấn luyện mô hình. | Dữ liệu thử nghiệm do người dùng tự cung cấp trong phiên demo/chấm thi; khuyến nghị **không** tải lên thông tin tài chính hay dữ liệu cá nhân thật. |
| **Tài khoản đăng nhập chế độ Judge** (`GUARDIAN_AUTH_MODE=judge`, sinh bởi `app.provision_judge_suite`) | Chuỗi định danh và mật khẩu ngẫu nhiên 12 ký tự chữ-số do CLI của dự án tự sinh cho từng sandbox chấm thi; cơ sở dữ liệu chỉ lưu giá trị băm (hash), tệp phát hành lưu ngoài Git. | Cô lập không gian chấm thi giữa các giám khảo; không gắn với email, số điện thoại hay thông tin cá nhân thật. | Dữ liệu tài khoản thử nghiệm tạm thời, hết hạn và tự động thu hồi sau thời gian chấm thi. |
