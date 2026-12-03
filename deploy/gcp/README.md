# GCP CI/CD — thiết lập và vận hành

**Trạng thái:** mã triển khai có trong repository; chưa có project/WIF/Cloud SQL được cấu hình hoặc nghiệm thu trong công việc này. Các lệnh bên dưới là mẫu cho người vận hành thực hiện sau khi điền giá trị đã duyệt. Không có lệnh GCP nào được chạy để viết tài liệu này. Neon development, các batch đã cấp và tài liệu Drive hiện tại được giữ nguyên.

## 1. Luồng phát hành

- PR và push vào `dev`/`master` chạy các kiểm tra có liên quan. Backend dùng PostgreSQL dùng một lần; frontend kiểm tra locale, lint, kiểu dữ liệu, hồi quy xác nhận và build production. Các job này chỉ có `contents: read`.
- [Deploy GCP](../../.github/workflows/gcp-deploy.yml) chỉ phát hành khi push `master` hoặc chạy thủ công với branch `master`. Backend CI, Frontend CI và Deployment checks phải qua trước job có WIF. Job dùng environment `production`.
- Cùng một SHA tạo image `api` và `web`; release dùng digest. Kiểm tra cấu hình, đích database và cấu hình `Settings` của đúng API image phải qua trước migration. Migration chỉ `upgrade head`; sau đó thay cặp web/API và kiểm tra `/vi/sign-in`, `/api/v1/health`, `/api/v1/auth/mode` = `judge`.
- [Seed private UAT batch](../../.github/workflows/gcp-seed-uat.yml) chạy thủ công, chỉ trên `master`, sau khi release đã chạy tốt. Release không seed/reset/downgrade database.
- Hai workflow cùng nhóm `guardian-production-database`, `cancel-in-progress: false`. Không hủy một lượt đang migration hoặc apply để chen lượt khác vào.

## 2. Chuẩn bị GCP một lần

1. Chốt project có billing, region `asia-southeast1`, ngân sách, người phụ trách và thời điểm dừng tài nguyên. Bật API: Cloud Run, Cloud SQL Admin, Artifact Registry, Secret Manager, Cloud Storage, IAM, Security Token Service và Service Account Credentials. Bật Cloud Scheduler khi chuẩn bị maintenance.
2. Tạo Docker Artifact Registry cùng region, mặc định repository `guardian`. Tạo Cloud SQL PostgreSQL 16 và database `guardian` hoặc tên trong `GCP_DATABASE_NAME`. Bật backup, point-in-time recovery, deletion protection; ghi connection name `PROJECT_ID:REGION:INSTANCE`.
3. Đường kết nối hiện tại dùng public IP của Cloud SQL, **không thêm authorized network**: Cloud Run dùng Unix socket; runner Ubuntu dùng Cloud SQL Auth Proxy với WIF. Nếu project bắt buộc private IP, phải chuẩn bị đường mạng cho runner và sửa/kiểm chứng phương án đó trước khi chạy workflow.
4. Tạo bucket evidence riêng tư. Adapter hiện tại dùng S3/XML với HMAC; kiểm chứng upload/read/delete, MIME, chữ ký và tệp 5 MiB trên bucket thật trước nghiệm thu. Cloud Storage endpoint là `https://storage.googleapis.com`; `EVIDENCE_S3_REGION` phải là giá trị đã kiểm chứng. Chưa có adapter GCS ADC thay thế trong pipeline này.
5. Tạo **bucket UAT riêng**: bật uniform bucket-level access (UBLA), public access prevention = `enforced`; không cấp public reader. Chốt retention/lifecycle phù hợp thời gian cần resume và lưu hồ sơ. Workflow đọc metadata và sẽ dừng nếu UBLA/PAP chưa đúng.
6. Tạo các service account và các phiên bản Secret Manager theo hai mục tiếp theo. Không tạo/tải service-account JSON key.

### Database và secret URL

Tạo bốn PostgreSQL login riêng: migration, API, provisioning và maintenance. Dùng role không phải superuser; kiểm tra cách tạo user để không vô tình nhận `cloudsqlsuperuser`. Migration sở hữu schema/DDL; API chỉ có quyền ứng dụng cần, đặc biệt ledger/audit theo mô hình append-only; provisioning có quyền tạo suite/account/fixture; maintenance có quyền đọc, cập nhật và dọn dữ liệu theo CLI. DB admin chuẩn bị `pgcrypto` nếu migration role không được tạo extension. Sau mỗi migration, kiểm tra quyền trên bảng/sequence mới bằng đúng từng login; IAM không thay thế PostgreSQL grants.

Lưu URL riêng cho từng login trong Secret Manager. Dùng đúng driver, tên database thuần và đúng socket; URI-encode username/password, không percent-encode tên database:

```text
postgresql+psycopg://USER:ENCODED_PASSWORD@/guardian?host=/cloudsql/PROJECT_ID:REGION:INSTANCE
```

`GCP_DATABASE_NAME` mặc định `guardian`; nếu đổi, chỉ dùng chữ ASCII, số, dấu `.`, `_`, `-` và đổi đồng bộ URL của mọi workload. Guard kiểm tra URL secret trước migration và trước API startup, đối chiếu project/region/instance/database đã cấu hình. Secret provisioning cũng phải trỏ cùng đích; seed chỉ đổi socket thành loopback của proxy trong tệp tạm riêng tư. Không dùng URL Neon hoặc hostname PostgreSQL từ xa cho luồng này. Nhập secret qua kênh riêng tư của operator; không đưa giá trị vào câu lệnh, repository, log hay GitHub artifact.

### Quyền theo workload

Tất cả service account khai báo cho workflow thuộc project đích. Cấp quyền ở tài nguyên nhỏ nhất; nếu dùng custom role, kiểm chứng permission bằng đúng workflow trước nghiệm thu.

| Danh tính | Quyền cần cấp |
| --- | --- |
| Operator bootstrap | Tạo tài nguyên, IAM/WIF, DB grants và secret versions; thiết lập public IAM một lần. Quyền quản trị này không chuyển cho GitHub. |
| Deploy SA (`GCP_DEPLOY_SERVICE_ACCOUNT`) | `roles/artifactregistry.writer` trên repository; quyền Cloud Run tạo/cập nhật service, tạo/cập nhật/chạy job và xem execution/operation (có thể bắt đầu từ `roles/run.developer` trong project chuyên dụng rồi thu hẹp); `roles/iam.serviceAccountUser` chỉ trên runtime và migration SA. Không cấp `secretmanager.versions.access`, quyền provisioning hoặc quyền bucket UAT. |
| Runtime SA | `roles/cloudsql.client`; `roles/secretmanager.secretAccessor` trên runtime DB secret và đúng từng AI/evidence secret. Cloud Run web và API **chia sẻ service account**; chỉ container API được inject DB/AI/evidence secrets. |
| Migration SA | `roles/cloudsql.client`; `roles/secretmanager.secretAccessor` chỉ trên migration DB secret. Không cần AI/evidence/provisioning secret. |
| Seed SA (`GCP_SEED_SERVICE_ACCOUNT`) | Đọc service và revision (`run.services.get`, `run.revisions.get`); `roles/artifactregistry.reader` trên repository; `roles/cloudsql.client`; accessor chỉ trên provisioning DB secret. Bucket UAT: custom role gồm **`storage.buckets.get`, `storage.objects.get`, `storage.objects.create`**, gắn trên bucket. Không có update/delete/overwrite hoặc quyền deploy/migrate. |
| Maintenance SA / Scheduler SA | Maintenance: Cloud SQL client, DB secret riêng và evidence access phục vụ xóa; Scheduler: `roles/run.invoker` trên maintenance job. Thiết lập riêng theo [runbook maintenance](../../docs/guardian/cloud-deployment.md#7-expiry-and-retention-job). |

Cloud Run service agent cần quyền kéo image; kiểm tra quyền mặc định trong cùng project/repository. HMAC evidence gắn với principal có quyền object create/get/delete cần cho API và cleanup; không dùng principal lưu archive UAT. Quyền bucket UAT không gồm delete nên không thay được object đã có; upload còn dùng `--if-generation-match=0`. Người tải archive chỉ được cấp quyền đọc phù hợp. Xem [Cloud Run IAM](https://docs.cloud.google.com/iam/docs/roles-permissions/run), [quyền truy cập secret](https://docs.cloud.google.com/run/docs/configuring/services/secrets), [Storage permissions](https://docs.cloud.google.com/storage/docs/access-control/iam-permissions).

### WIF: chỉ repository đã chốt và `master`

Tạo pool/provider OIDC với issuer `https://token.actions.githubusercontent.com`. Map:

```text
google.subject=assertion.sub
attribute.repository_id=assertion.repository_id
attribute.repository_owner_id=assertion.repository_owner_id
attribute.ref=assertion.ref
```

Provider attribute condition dưới đây dùng ID đã đối chiếu cho repository hiện tại: repository `1467391480`, owner `359811113`. Nếu dùng repository khác, lấy lại hai **ID số thật** từ GitHub:

```text
assertion.repository_owner_id == '359811113' &&
assertion.repository_id == '1467391480' &&
assertion.ref == 'refs/heads/master' &&
assertion.event_name in ['push', 'workflow_dispatch']
```

Trên từng deploy/seed SA, cấp `roles/iam.workloadIdentityUser` cho principal set của đúng repository:

```text
principalSet://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/POOL_ID/attribute.repository_id/1467391480
```

`PROJECT_NUMBER` là số project chứa pool, không phải project ID. Không cấp cho toàn pool. Điều kiện `ref` cần kiểm tra trực tiếp vì job dùng environment `production` có OIDC `sub` theo environment. Bảo vệ branch `master`, bảo vệ thay đổi workflow và giới hạn environment `production` vào `master`; đặt reviewer nếu quy trình đội yêu cầu. PR/fork/`dev` không được nhận identity triển khai. [Hướng dẫn WIF chính thức](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines).

### Tạo service giữ URL trước release đầu

Pipeline cần service tồn tại để đọc URL ổn định và giữ public IAM. Operator chạy mẫu Bash sau **một lần**, sau khi thay toàn bộ placeholder. Image hello chỉ làm placeholder, không nhận DB secret hoặc tài khoản UAT:

```bash
gcloud run deploy SERVICE_NAME --project=PROJECT_ID --region=REGION \
  --image=us-docker.pkg.dev/cloudrun/container/hello \
  --service-account=RUNTIME_SA_EMAIL --port=8080 \
  --execution-environment=gen2 --no-allow-unauthenticated
gcloud run services describe SERVICE_NAME --project=PROJECT_ID --region=REGION \
  --format='value(status.url)'
gcloud run services add-iam-policy-binding SERVICE_NAME \
  --project=PROJECT_ID --region=REGION \
  --member=allUsers --role=roles/run.invoker
```

Chỉ cấp public IAM sau khi chủ project duyệt; nếu organization policy cấm `allUsers`, dừng để thống nhất phương án public tương thích. Pipeline không tự sửa IAM. Mặc định dùng `status.url` làm browser origin; custom domain cần TLS/DNS đã hoạt động và `GCP_PUBLIC_APP_ORIGIN` đúng origin HTTPS, không path/query. Public Cloud Run cho phép mở trang; ứng dụng vẫn yêu cầu đăng nhập `judge`. [Public Cloud Run](https://docs.cloud.google.com/run/docs/authenticating/public).

## 3. GitHub environment `production`

Trong repository → Settings → Environments → `production` → Variables, đặt các tên dưới đây. Repository variables cũng được GitHub kế thừa, nhưng environment giúp quản lý rõ đích production. Tất cả là cấu hình hoặc **tham chiếu secret**, không phải giá trị mật khẩu/key.

| Variable | Giá trị |
| --- | --- |
| `GCP_PROJECT_ID` | Project ID đã duyệt. |
| `GCP_REGION` | Mặc định `asia-southeast1`. |
| `GCP_SERVICE` | Mặc định `guardian`, trùng placeholder service. |
| `GCP_ARTIFACT_REPOSITORY` | Mặc định `guardian`. |
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | `projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/POOL_ID/providers/PROVIDER_ID`. |
| `GCP_CLOUD_SQL_CONNECTION` | `PROJECT_ID:REGION:INSTANCE`, phải cùng project/region ở trên. |
| `GCP_DATABASE_NAME` | Tùy chọn, mặc định `guardian`; đồng bộ với DB secret. |
| `GCP_DEPLOY_SERVICE_ACCOUNT` | Email deploy SA. |
| `GCP_RUNTIME_SERVICE_ACCOUNT` | Email runtime SA. |
| `GCP_MIGRATION_SERVICE_ACCOUNT` | Email migration SA. |
| `GCP_MIGRATION_DB_SECRET` | `SECRET_NAME:NUMERIC_VERSION` cho migration. |
| `GCP_RUNTIME_DB_SECRET` | `SECRET_NAME:NUMERIC_VERSION` cho API; khác migration secret. |
| `GCP_PUBLIC_APP_ORIGIN` | Tùy chọn; bỏ trống để dùng service URL, hoặc origin HTTPS custom đã duyệt. |
| `GCP_API_ENV_JSON` | JSON map các giá trị AI/evidence không bí mật; bắt buộc đủ cấu hình bên dưới. |
| `GCP_API_SECRETS_JSON` | JSON map tên biến → `SECRET_NAME:NUMERIC_VERSION`; không dùng `latest` hoặc giá trị key. |
| `GCP_SEED_SERVICE_ACCOUNT` | Email seed SA. |
| `GCP_PROVISIONING_DB_SECRET` | `SECRET_NAME:NUMERIC_VERSION` cho provisioning, không dùng API/migration login. |
| `GCP_UAT_BUCKET` | Tên bucket UAT riêng tư, không thêm `gs://`. |
| `GCP_SQL_PROXY_IMAGE` | Tùy chọn; để trống dùng official proxy 2.21.0 đã pin bên dưới. Override chỉ nhận official image kèm digest đã xác minh. |
| `GCP_UAT_CONTACT` | Tùy chọn, một dòng ≤200 ký tự; mặc định `Ban tổ chức / UAT operator`. |

Proxy mặc định:

```text
gcr.io/cloud-sql-connectors/cloud-sql-proxy:2.21.0@sha256:0b4577061002d9326daa1f59ae0e4dff80f06992951e87074fb16e19e23f28fd
```

### AI và evidence bắt buộc

`GCP_API_ENV_JSON` phải có `AI_PROVIDER` (`bedrock_proxy`, `openai_compatible` hoặc `bedrock`), `AI_MODEL`, `EVIDENCE_BUCKET`, `EVIDENCE_S3_ENDPOINT`, `EVIDENCE_S3_REGION`. Với `bedrock_proxy`/`openai_compatible`, cần `AI_PROXY_URL` HTTPS và tham chiếu `AI_API_KEY` trong secret map. Với Bedrock, cần `AI_API_KEY` hoặc cặp `BEDROCK_ACCESS_KEY_ID`/`BEDROCK_SECRET_ACCESS_KEY` theo provider đã kiểm chứng. Evidence luôn cần tham chiếu `EVIDENCE_S3_ACCESS_KEY_ID` và `EVIDENCE_S3_SECRET_ACCESS_KEY`.

Hai map chỉ nhận string. Các khóa tùy chọn được phép: `AI_CUSTOMER_MODEL`, `AI_OPS_MODEL`, `AI_TIMEOUT_SECONDS`, `AI_MAX_MODEL_REQUESTS`, `AI_OPS_MAX_MODEL_REQUESTS`, `AI_MAX_TOOL_CALLS`, `AI_MAX_OUTPUT_TOKENS`, `AI_OCR_ENABLED`, `AI_OCR_LANG`, `AI_DAILY_GLOBAL_LIMIT`, `BEDROCK_REGION`, `HOLD_TTL_SECONDS`; secret map còn nhận `BEDROCK_SESSION_TOKEN`. Không ghi đè `DATABASE_URL`, `PORT`, auth, origin hoặc pool bằng các map này. Tham khảo [Backend configuration](../../Backend/README.md#configuration); kiểm tra trên đúng release image sẽ bắt giá trị sai phạm vi trước migration. Không để `{}` rồi kỳ vọng AI/storage tự hoạt động.

Mẫu cho `bedrock_proxy` — thay mọi giá trị viết hoa bằng cấu hình đã duyệt; số phiên bản secret phải là số thật. Với `GCP_API_ENV_JSON`:

```json
{"AI_PROVIDER":"bedrock_proxy","AI_MODEL":"MODEL_ID_DA_DUYET","AI_PROXY_URL":"https://HOST_PROXY_DA_DUYET","EVIDENCE_BUCKET":"BUCKET_EVIDENCE","EVIDENCE_S3_ENDPOINT":"https://storage.googleapis.com","EVIDENCE_S3_REGION":"REGION_DA_KIEM_CHUNG"}
```

Với `GCP_API_SECRETS_JSON`:

```json
{"AI_API_KEY":"PROXY_SECRET:NUMERIC_VERSION","EVIDENCE_S3_ACCESS_KEY_ID":"EVIDENCE_ACCESS_SECRET:NUMERIC_VERSION","EVIDENCE_S3_SECRET_ACCESS_KEY":"EVIDENCE_KEY_SECRET:NUMERIC_VERSION"}
```

## 4. Phát hành lần đầu và các lần tiếp theo

1. Xác nhận bootstrap xong, quyền/grants đúng và các secret version đã bật. Với DB có dữ liệu, tạo recovery point/backup trước thay đổi schema.
2. Review và đưa thay đổi qua `dev` vào `master` theo branch policy. Push `master` tự chạy release; hoặc Actions → **Deploy GCP** → Run workflow → branch `master` để chạy lại SHA đã chọn.
3. Theo dõi ba gate, bước kiểm tra cấu hình trước cloud auth, build/push, `Settings` preflight, migration, deploy và smoke. Preflight chạy Docker offline bằng đúng API digest, kiểm tra cấu hình không bí mật trước khi cập nhật job; không truy xuất secret hoặc kết nối SQL. Job `GCP_SERVICE-migrate` kiểm tra URL DB thật trước Alembic; API kiểm tra URL runtime trước startup, sau khi migration đã qua. Nếu guard hoặc migration lỗi, không chuyển sang seed. Xem execution/revision tương ứng bằng kênh quản trị; không in secret hoặc stderr riêng tư để debug trong GitHub.
4. Lưu SHA, digest web/API, revision, DB migration head, phiên bản secret và URL trong hồ sơ release. Service dùng Cloud Run v1 manifest với annotation `run.googleapis.com/cloudsql-instances` gắn socket vào workload; hai container chung SA. Chỉ API nhận DB secret. Web ingress 8080 → API loopback 8081; một API worker, concurrency 10, tối đa hai instance.
5. Chạy [hosted acceptance](../../docs/guardian/cloud-deployment.md#8-hosted-acceptance-gates) trên workspace smoke riêng: cookie/CSRF/Origin, quyền vai trò/cô lập workspace, transfer/receipt, AI provider/OCR và evidence thật. Health và auth-mode pass chưa thay thế các ca này. Sau đó mới cấp batch UAT.

Nếu deploy/smoke lỗi sau migration, schema đã có thể nâng cấp: kiểm tra execution và traffic trước thao tác tiếp. Chỉ chuyển traffic về revision cũ khi tương thích schema; không tự downgrade hoặc seed lại để chữa deploy. Các revision/image/secret cũ cần được giữ đủ thời gian rollback. Job maintenance/scheduler là bootstrap riêng theo runbook cũ; release này không tự cập nhật chúng. Khi đổi logic maintenance hoặc schema liên quan, operator phải cập nhật maintenance job sang API digest tương thích và kiểm chứng execution.

## 5. Cấp batch UAT mới hoặc resume

Actions → **Seed private UAT batch** → Run workflow → branch **`master`**:

| Input | `new` | `resume` |
| --- | --- | --- |
| `action` | `new` | `resume` |
| `batch` | Tên mới 1–37 ký tự; bắt đầu bằng chữ thường/số, phần còn lại chữ thường/số/`.`/`_`/`-`. | Chính xác tên batch đã lưu. |
| `expires_at` | ISO date-time trong tương lai, có offset, ví dụ định dạng `YYYY-MM-DDTHH:MM:SS+07:00`; chọn hạn thực tế. | Để trống; không thay hạn. Hạn gốc vẫn phải còn hiệu lực. |

Workflow yêu cầu một revision `Ready` nhận 100% traffic, có source SHA và API digest trong registry đã cấu hình. Nó pull chính image đó, kiểm tra source label, generate suite và điền hướng dẫn riêng tư. Không dùng recipe từ checkout để thay image đang phục vụ.

`new` lưu **một archive** `gs://GCP_UAT_BUCKET/uat/BATCH.tar.gz` bằng create-only precondition **trước lần apply đầu tiên**. Archive chứa `suite/suite.json`, ba manifest `refund.json`/`correction.json`/`evidence.json`, 10 handout `suite/judge-01.json`…`judge-10.json`, `provenance.json` và `uat-guide.md`. Một suite mới có 30 workspace, 180 tài khoản. Guide đã điền **51 vị trí username/password**, gồm các workspace dành riêng để tránh dùng lại dữ liệu đã thay đổi giữa các ca.

Nếu fail sau khi lưu archive, giữ nguyên object và chạy `resume` cùng batch. Resume tải archive gốc, kiểm tra checksum, API digest/source SHA, project/SQL/service/origin và expiry; không generate credential mới. Apply từng kịch bản theo transaction và giữ semantics duplicate/reapply của CLI: dữ liệu đã cấp không reset. Nếu release đã thay đổi, workflow dừng; khôi phục đúng release chỉ khi phù hợp schema và được operator quyết định, hoặc cấp batch mới sau khi kiểm tra. Không sửa provenance hay thay archive để ép resume. Nếu chưa có archive, xác nhận chưa apply trước khi chạy `new` lại.

### Nhận hướng dẫn và phát cho đội UAT

Operator có quyền đọc bucket tải **đúng object batch**, trên máy/thư mục riêng tư ngoài repository. Mẫu Bash; `PRIVATE_DIRECTORY` phải tồn tại, chỉ operator truy cập và có đích trống để giải nén:

```bash
umask 077
gcloud storage cp gs://UAT_BUCKET/uat/BATCH.tar.gz PRIVATE_DIRECTORY/BATCH.tar.gz
tar -tzf PRIVATE_DIRECTORY/BATCH.tar.gz
tar -xzf PRIVATE_DIRECTORY/BATCH.tar.gz -C PRIVATE_DIRECTORY
```

Không dùng shared terminal/log capture cho nội dung tệp. Đối chiếu provenance với hồ sơ release, đủ 10 handout và guide không còn placeholder. Chạy smoke trên bộ riêng; tránh làm thay đổi suite sẽ cấp. `uat-guide.md` chứa toàn bộ tài khoản phục vụ các ca, nên chỉ phát cho nhóm UAT được phép; handout từng judge chỉ gửi đúng người nhận. Operator chuyển/publish guide riêng tư lên Drive theo quyền đã chốt và thông báo URL/batch/hạn dùng. Workflow **không upload GitHub artifact và không cập nhật/ghi đè Google Drive**. Giữ archive gốc để resume; đừng thay tài liệu UAT đã cấp bằng một batch khác mà không thông báo.

## 6. Phạm vi đã và chưa kiểm chứng

Các kiểm tra local/CI kiểm chứng hợp đồng workflow, render, input guard, archive/resume và hành vi ứng dụng trên PostgreSQL dùng một lần. GCP IAM/WIF thật, secret contents, Cloud SQL grants/kết nối, HMAC interoperability, migration/deploy cloud, maintenance schedule và hosted UAT vẫn cần thực hiện/nghiệm thu khi có project. Ghi kết quả thực tế theo [cloud runbook](../../docs/guardian/cloud-deployment.md) và [seed notes](../../docs/guardian/seed-deployment-notes.md); không coi tài liệu setup là bằng chứng đã deploy.
