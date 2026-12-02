# Nemo Guardian — Ứng dụng Chống Gian Lận & Xác Minh Bằng Chứng Chuyển Tiền / Anti-Fraud & Evidence Verification Web App

**Nemo Guardian** là ứng dụng web chống gian lận (Anti-Fraud) chạy trên trải nghiệm ví điện tử giả lập, bảo vệ khách hàng **trước khi chuyển tiền** và hỗ trợ bộ phận vận hành (**Operator**) điều tra bằng chứng, xử lý giao dịch tạm giữ, áp dụng hạn chế người nhận, gửi thông báo phòng ngừa theo phạm vi truy vết và theo dõi nhật ký kiểm toán bất biến.

*Nemo Guardian is an anti-fraud web application built around a synthetic wallet experience. It protects customers before transfers execute and equips operators to investigate reported evidence, review held transfers, manage recipient restrictions, publish trace-scoped precautionary notices, and inspect an append-only audit log.*

> Tài liệu chi tiết theo từng phân hệ / Detailed component documentation:
> - [Tài liệu tổng thể & Hợp đồng OpenAPI v1.7 (`docs/guardian/README.md`)](docs/guardian/README.md)
> - [Tài liệu Backend (`Backend/README.md`)](Backend/README.md)
> - [Tài liệu Frontend (`Frontend/README.md`)](Frontend/README.md)
> - [Tài liệu triển khai GCP CI/CD (`deploy/gcp/README.md`)](deploy/gcp/README.md)

---

## Mục lục / Table of Contents

1. [Tổng quan chức năng & Kiến trúc / Features & Architecture](#1-tổng-quan-chức-năng--kiến-trúc--features--architecture)
2. [Công nghệ sử dụng / Technology Stack](#2-công-nghệ-sử-dụng--technology-stack)
3. [Cách chạy dự án / How to Run](#3-cách-chạy-dự-án--how-to-run)
4. [Tài sản có sẵn, Thư viện mã nguồn mở & Công cụ AI đã dùng / Pre-existing Assets, Open-Source Libraries & AI Tools](#4-tài-sản-có-sẵn-thư-viện-mã-nguồn-mở--công-cụ-ai-đã-dùng--pre-existing-assets-open-source-libraries--ai-tools)
5. [Khai báo dữ liệu cá nhân & dữ liệu doanh nghiệp / Personal & Corporate Data Disclosure](#5-khai-báo-dữ-liệu-cá-nhân--dữ-liệu-doanh-nghiệp--personal--corporate-data-disclosure)

---

## 1. Tổng quan chức năng & Kiến trúc / Features & Architecture

| Vai trò / Role | Chức năng chính (VI) | Core Capabilities (EN) |
| --- | --- | --- |
| **Khách hàng (`CUSTOMER`)** | Chuyển tiền giả lập có đánh giá rủi ro theo lịch sử giao dịch & hạn chế người nhận (`ALLOW` / `WARN` / `HOLD`); tạm giữ & xác nhận lại giao dịch `READY`; kiểm tra tin nhắn/ảnh chụp bằng AI có dẫn nguồn; theo dõi hoàn tiền, thông báo, lịch sử gửi/nhận và gửi báo cáo. | Synthetic transfers with history-based behavioral & recipient risk controls (`ALLOW` / `WARN` / `HOLD`); hold reservations & customer reconfirmation for `READY` transfers; AI-assisted message/screenshot verification with source-linked dossiers; refund tracking, alerts, outgoing/incoming history, and report submission. |
| **Vận hành (`OPERATOR`)** | Hàng chờ **Báo cáo**, **Giao dịch tạm giữ**, **Hạn chế người nhận** và **Nhật ký kiểm toán**; điều tra báo cáo bằng AI chỉ đọc có giới hạn (bounded read-only tools) + truy vết mã tham chiếu chính xác; phê duyệt/từ chối giao dịch tạm giữ; tạo/thu hồi hạn chế `WARN`/`HOLD`; xem trước & gửi thông báo phòng ngừa theo lô truy vết. | **Reports**, **Held transfers**, **Recipient restrictions**, and **Audit log** views; bounded read-only AI investigation + exact reference-code tracing; hold approval/rejection; creating/revoking `WARN`/`HOLD` restrictions; previewing and publishing batch-scoped precautionary notices. |

### Nguyên tắc an toàn cốt lõi / Core Trust Boundaries

- **Máy chủ nắm quyền quyết định / Server-enforced authority**: Mọi xác thực phiên (HttpOnly cookies + CSRF token + `Origin` exact match), phân quyền theo vai trò, tính toán số dư/tạm giữ (khóa theo thứ tự nhất quán trên PostgreSQL) và áp dụng hạn chế đều thực thi hoàn toàn ở Backend.
- **AI chỉ đọc & có giới hạn / Bounded read-only AI**: Các công cụ AI chỉ được đọc dữ liệu thuộc phạm vi cho phép, chịu giới hạn thời gian (`20s`), số lượt gọi model (`3` cho khách hàng, `5` cho vận hành), số bước tra cứu (`4` tool calls) và hạn mức theo sandbox/ngày. Backend kiểm chứng trích dẫn/dữ liệu trước khi trả về hồ sơ (dossier); AI **không thể** chuyển tiền, hủy giao dịch, đổi chính sách hay gửi thông báo.

### Cấu trúc thư mục / Repository Structure

```text
.
├── Backend/                 # FastAPI modular monolith (Python 3.12, SQLAlchemy 2, Alembic, PostgreSQL)
│   ├── app/                 # api/, auth/, demo/, transfers/, risk/, operations/, evidence/, investigation/, maintenance.py
│   ├── migrations/          # Alembic migrations (0001_guardian, 0002_judge_auth — 22 tables)
│   ├── tests/               # Unit, contract, OpenAPI, and PostgreSQL integration tests
│   └── Dockerfile           # python:3.12-slim + tesseract-ocr-vie (non-root UID 10001)
├── Frontend/                # Next.js 16 App Router (React 19, TypeScript, Tailwind CSS 4, next-intl vi/en)
│   ├── src/                 # app/, features/{auth,home,transfer,operator}, components/, layouts/, hooks/, i18n/, lib/
│   ├── scripts/             # dev.mjs, generate-namespaces.mjs (strict i18n parity check)
│   └── Dockerfile           # Multi-stage Node 24 standalone production image
├── deploy/gcp/              # GCP Cloud Run + Cloud SQL release & private UAT seeding orchestration
├── docs/guardian/           # PRD, AI investigation spec, OpenAPI v1.7.0, schema.sql, UAT & evaluation results
└── .github/workflows/       # backend-ci, frontend-ci, deployment-ci, enforce-source-branch, gcp-deploy, gcp-seed-uat
```

---

## 2. Công nghệ sử dụng / Technology Stack

| Tầng / Layer | Công nghệ / Technologies |
| --- | --- |
| **Frontend** | Next.js `16.4.6` (App Router, Turbopack, React Compiler, `cacheComponents`, `partialPrefetching`, same-origin `/api/:path*` proxy), React `19.3.0`, TypeScript `5`, Tailwind CSS `4`, shadcn/ui (`base-lyra`, `@base-ui/react`), Phosphor Icons, `next-intl` (`vi` / `en`), TanStack Query `v5`, TanStack Table `v9`, Axios, Motion (`motion/react`), Sonner, Redux Toolkit |
| **Backend** | Python `3.12+`, FastAPI, Uvicorn, Pydantic Settings `v2`, SQLAlchemy `2.0`, Psycopg `3`, Alembic, Pillow, Boto3, HTTPX, `uv` (locked environment) |
| **Database** | PostgreSQL `16` (GCP Cloud SQL trên bản triển khai chính thức; Neon dev branch hoặc PostgreSQL cục bộ trong phát triển) |
| **Storage & OCR** | Private S3-compatible Object Storage (SigV4 path-style; Neon Object Storage trong dev / GCS cho cloud), Tesseract OCR (`tesseract-ocr-vie`) trích xuất tiếng Việt trong bộ nhớ |
| **AI Runtime** | Bộ adapter có thể hoán đổi (`bedrock_proxy`, AWS `bedrock` Converse trực tiếp, hoặc `openai_compatible`); kiểm thử thực tế với **Amazon Nova 2 Lite** (`global.amazon.nova-2-lite-v1:0`) |
| **Container & CI/CD** | Docker (`Backend/Dockerfile`, `Frontend/Dockerfile`), GCP Cloud Run (`asia-southeast1`), GitHub Actions (`backend-ci.yml`, `frontend-ci.yml`, `deployment-ci.yml`, `gcp-deploy.yml`, `gcp-seed-uat.yml`, `enforce-source-branch.yml`) |

---

## 3. Cách chạy dự án / How to Run

### Yêu cầu môi trường / Prerequisites

- **Node.js `20+`** và **npm** (cho `Frontend/`)
- **Python `3.12+`** và **[uv](https://docs.astral.sh/uv/getting-started/installation/)** — *hoặc* **Docker Desktop** (khuyến nghị nếu muốn chạy Backend có sẵn Tesseract OCR tiếng Việt)
- **PostgreSQL `16`** (chạy container Docker cục bộ hoặc dùng URL kết nối TLS của Neon/Supabase)

### Bước 1 — Khởi tạo PostgreSQL cục bộ (tùy chọn nếu chưa có DB) / Step 1 — Start Local PostgreSQL (Optional)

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
   > - Chỉ cần `DATABASE_URL`, toàn bộ luồng chuyển tiền, đánh giá rủi ro, tạm giữ, duyệt/từ chối, báo cáo, hạn chế, truy vết, thông báo và nhật ký kiểm toán đều hoạt động đầy đủ.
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
   - Mở `http://localhost:8080/api/v1/health` -> kết quả kỳ vọng: `{"status":"ok"}`.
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

- **Chế độ `demo` (`GUARDIAN_AUTH_MODE=demo`, mặc định cục bộ)**: Tại `/sign-in`, chọn kịch bản (`MAIN_REFUND`, `FALSE_POSITIVE`, `INSUFFICIENT_EVIDENCE`) và tài khoản giả lập (`Linh`, `An`, `Binh`, `Mai`, `Corner Cafe (synthetic)` hoặc `Ops`) trong một sandbox cô lập.
- **Chế độ `judge` (`GUARDIAN_AUTH_MODE=judge`)**: Tắt bộ chọn demo, đăng nhập bằng tài khoản được cấp qua CLI `uv run python -m app.provision_judge_suite` (chi tiết tại [Backend/README.md](Backend/README.md#judge-provisioning)).
- **Tác vụ bảo trì / Maintenance CLI** (hết hạn giao dịch tạm giữ, thu hồi lượt AI treo, dọn sandbox hết hạn):
  ```bash
  cd Backend
  uv run python -m app.maintenance
  ```

### Lệnh kiểm tra chất lượng & Kiểm thử / Verification & Tests

```bash
# Backend
cd Backend
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
uv run alembic heads

# Frontend
cd Frontend
npm run gen:i18n:strict
npm run typecheck
npm run lint
npm run build
```

*(Để chạy đầy đủ kiểm thử tích hợp PostgreSQL của Backend, đặt biến môi trường `TEST_DATABASE_URL` trỏ tới một database test riêng — xem [Backend/README.md](Backend/README.md#verification)).*

---

## 4. Tài sản có sẵn, Thư viện mã nguồn mở & Công cụ AI đã dùng / Pre-existing Assets, Open-Source Libraries & AI Tools

> **Tuyên bố minh bạch / Transparency Statement**: Ngoài các tài sản công khai chuẩn, thư viện mã nguồn mở và công cụ AI được liệt kê đầy đủ dưới đây, toàn bộ kiến trúc hệ thống, đặc tả, lược đồ cơ sở dữ liệu, mã nguồn nghiệp vụ Backend/Frontend, bộ kịch bản dữ liệu giả lập, kiểm thử tự động và tài liệu đều được nhóm xây dựng mới trong thời gian thi.
>
> *Except for the standard public assets, open-source libraries, and AI tools explicitly declared below, all system architecture, specifications, database schema/migrations, Backend/Frontend business logic, synthetic fixtures, automated tests, and documentation were newly developed during the competition.*

### 4.1 Tài sản có sẵn / Pre-existing Assets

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

> **Tài nguyên hạ tầng & dịch vụ bên thứ ba / Third-party Infrastructure**: Các tài nguyên đám mây/dịch vụ sử dụng trong quá trình phát triển và triển khai (GCP Cloud Run / Cloud SQL, AWS Bedrock, Neon PostgreSQL & Object Storage) được đội tự chuẩn bị và vận hành tuân thủ điều khoản nhà cung cấp (Điều 11 & Điều 28.2 Thể lệ).

### 4.2 Thư viện mã nguồn mở / Open-Source Libraries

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

### 4.3 Công cụ & Mô hình AI đã sử dụng / AI Tools & Models Used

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

> Toàn bộ mã nguồn và tài liệu có sự hỗ trợ của công cụ AI đều được thành viên nhóm trực tiếp xem xét, chỉnh sửa và xác minh bằng bộ kiểm thử tự động (`pytest`, `ruff`, `tsc --noEmit`, `eslint`, `next build`) cũng như kiểm thử chấp nhận (UAT).
>
> *All AI-assisted code and documentation were reviewed, edited, and verified by team members through automated checks (`pytest`, `ruff`, `tsc --noEmit`, `eslint`, `next build`) and hands-on UAT.*

---

## 5. Khai báo dữ liệu cá nhân & dữ liệu doanh nghiệp / Personal & Corporate Data Disclosure

> **Tuyên bố chính thức / Official Declaration**: Dự án **KHÔNG sử dụng bất kỳ dữ liệu cá nhân thật (PII), dữ liệu tài khoản ngân hàng/ví điện tử thật hay dữ liệu nội bộ của doanh nghiệp/tổ chức nào.** Toàn bộ danh tính, số dư, lịch sử chuyển tiền, đơn hàng, hoàn tiền, đối tác và nhật ký truy cập trong mã nguồn đều là **dữ liệu giả lập 100% (synthetic data)**.
>
> *This project uses **NO real personal data (PII), NO real financial/wallet records, and NO real corporate or proprietary customer data.** All identities, balances, transfers, orders, refunds, partners, and access logs in the codebase are **100% synthetic fixtures**.*

| Nhóm dữ liệu / Data Category | Nguồn dữ liệu / Source | Phạm vi sử dụng / Scope of Use | Căn cứ được phép sử dụng / Legal & Compliance Basis |
| --- | --- | --- | --- |
| **Tài khoản, ví, giao dịch, đơn hàng, hoàn tiền, đối tác & lô truy vết** (`Backend/app/demo/fixtures.py`) | 100% dữ liệu giả lập do nhóm tự tạo trong thời gian thi (tên giả lập `Linh`, `An`, `Binh`, `Mai`, `Corner Cafe (synthetic)`, `Ops`; mã ngân hàng giả `NEMO`/`DEMOBANK`; tài khoản giả `DEMO-WALLET-*`, `DEMO-ACCT-*`; cửa hàng `Nemo Demo Fashion (synthetic merchant)`; đối tác `PARTNER_A`/`PARTNER_B`). | Khởi tạo dữ liệu mẫu cô lập theo từng `sandbox_id` phục vụ demo, kiểm thử tự động và chấm thi; tự động dọn dẹp sau khi hết hạn sandbox (+ 24 giờ grace period) bằng `app.maintenance`. | Dữ liệu tổng hợp/giả lập tự tạo hoàn toàn, không chứa thông tin nhận dạng cá nhân thật hay dữ liệu doanh nghiệp thật. |
| **Bộ tình huống đánh giá AI & ảnh kiểm thử OCR** (`docs/guardian/results/`, `Backend/tests/fixtures/ocr_smoke_vie.png`) | 20 tình huống giả lập (`EVAL-01..EVAL-20`) và ảnh kiểm thử tổng hợp (`ocr_smoke_vie.png`) do nhóm tự biên soạn. Các tệp kết quả lưu trong Git (`2026-11-29-heldout-eval.csv`, `2026-11-29-heldout-eval-summary.json`) chỉ chứa chỉ số cấu trúc đã làm sạch, không lưu nội dung tin nhắn thô hay ảnh thô. | Đánh giá độ chính xác/độ trễ của AI so với baseline từ khóa và chạy smoke test OCR trên CI. | Dữ liệu giả lập do nhóm tự tạo, không sử dụng ảnh chụp thật của khách hàng hay dữ liệu thực tế từ doanh nghiệp. |
| **Nội dung văn bản / ảnh chụp người dùng tải lên khi trải nghiệm hoặc chấm thi** (Runtime uploads qua `POST /api/v1/analyses`) | Do người dùng thử nghiệm hoặc giám khảo chủ động nhập trong phiên sandbox cô lập của mình. | Lưu riêng tư theo `sandbox_id` trên private S3-compatible storage (chỉ đọc qua endpoint xác thực quyền sở hữu/Operator cùng sandbox, không công khai URL); chỉ dùng để phân tích trong phiên và tự động xóa vật lý khi sandbox hết hạn. Không dùng để huấn luyện mô hình. | Dữ liệu thử nghiệm do người dùng tự cung cấp trong phiên demo/chấm thi; khuyến nghị **không** tải lên thông tin tài chính hay dữ liệu cá nhân thật. |
| **Tài khoản đăng nhập chế độ Judge** (`GUARDIAN_AUTH_MODE=judge`, sinh bởi `app.provision_judge_suite`) | Chuỗi định danh và mật khẩu ngẫu nhiên do CLI của dự án tự sinh cho từng sandbox chấm thi; cơ sở dữ liệu chỉ lưu giá trị băm (hash), tệp phát hành lưu ngoài Git. | Cô lập không gian chấm thi giữa các giám khảo; không gắn với email, số điện thoại hay thông tin cá nhân thật. | Dữ liệu tài khoản thử nghiệm tạm thời, hết hạn và tự động thu hồi sau thời gian chấm thi. |
