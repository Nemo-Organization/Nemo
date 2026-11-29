# Guardian Trace Seed Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal** — Dùng hai báo cáo độc lập để minh họa cách Guardian khoanh vùng lô dữ liệu hoàn tiền, đồng thời kiểm tra các ca thiếu bằng chứng và xử lý đúng khi khớp nhiều lô.

**Architecture** — Dùng các sandbox, đối tác, mã đã cấp và nhật ký truy cập hiện có. Chuẩn bị báo cáo bổ sung bằng tài khoản Customer trong workspace mới, qua luồng gửi báo cáo hiện có. Ops dùng AI để tìm và đọc bằng chứng liên quan, dùng kết quả truy vết từ PostgreSQL để chọn lô thông báo.

**Tech stack** — FastAPI, PostgreSQL, Next.js, next-intl, pytest và Chrome.

**Spec** — [Dữ liệu mẫu và kịch bản](../../guardian/scenarios.md), [điều tra AI](../../guardian/ai-investigation.md), [hướng dẫn UAT](../../guardian/uat-guide.md).

## Phạm vi

- Đề xuất dùng dữ liệu nền hiện có gồm 7 đơn, 12 giao dịch lịch sử, hai đối tác và hai lô mỗi workspace. Tạo thêm báo cáo có chủ đích để chứng minh hành vi khác nhau. Bổ sung một báo cáo An cho mỗi workspace chính qua luồng sản phẩm, giữ fixture mặc định để các bộ dữ liệu và test hiện có tiếp tục dùng được.
- Toàn bộ nội dung, đối tác, lô, ảnh và tài khoản đều là dữ liệu thử. Bản ghi `READ` thể hiện quyền truy cập đã thực hiện. Kết luận trên màn Ops là “Khoanh vùng lô cần điều tra. Chưa xác định nguồn tiết lộ.”
- Giữ schema, OpenAPI, tên ba kịch bản và cấu trúc prompt phân tích hiện hành. Mã, trích dẫn, bản chép và dữ liệu gốc giữ nguyên. Dùng các bộ tài khoản giám khảo riêng cho từng workspace. Ca điều tra hai lô dùng workspace QA riêng.
- Test mặc định dùng PostgreSQL tạm và model dựng sẵn. Giữ manifest ngoài Git và log. Đội triển khai cấp tài khoản trên staging sau khi migration, HTTPS và proxy đã được xác nhận.

## Dữ liệu và tiêu chí

| Ca | Chuẩn bị | Kết quả cần thấy |
| --- | --- | --- |
| Hai báo cáo độc lập | An báo trước rằng một tin nhắn về đơn `SHOP-4518` nhắc `A-018`. Linh gửi báo cáo mới về `SHOP-4502`, `A-017` và phí 20.000đ. Soạn hai tin riêng, cùng nhắc phí hoàn tiền và cùng người nhận Fast Refund Support, có lời văn riêng. | Từng mã khớp chính xác với lô A. Partner A có bản ghi `READ` trước báo cáo. Báo cáo của An có thể là đầu mối liên quan nếu Ops AI trích được nguồn. Xem trước có Linh, An, Bình. Mai ở ngoài phạm vi. |
| Đối chứng khác lô | Trong workspace QA, Mai báo tin có `B-001` từ lô B. | Nhật ký của Partner B và audience chỉ có Mai. |
| Khớp hai lô | Trong workspace QA, Customer gửi một báo cáo có hai mã `A-017` và `B-001` trong mô tả, ghi rõ hai tin đã nhận. | Mỗi lô có nhóm nhật ký riêng, tổng 4 khách được ghi nhãn là tổng trên cả hai lô. Ops chọn lô A hoặc B và kiểm tra đúng audience trước khi gửi. |
| Thiếu mã hoặc mã không có trong hệ thống | Dùng ba mẫu chỉ có `SHOP-4502`, mã bị cắt `A-0`, và mã đúng định dạng nhưng chưa cấp `Z-552`. | Hai mẫu đầu trả `NO_REFERENCE`, mẫu cuối trả `NO_MATCH`. Cả ba không mở luồng thông báo theo lô. |
| Ảnh chuyển tiếp | Tạo bản sao một ảnh chứa `A-017` và ghi rõ nguồn là ảnh chuyển tiếp. | Mã vẫn khoanh được lô A. Cảnh báo về nguồn ảnh vẫn xuất hiện. Hai bản sao không được kể là hai nguồn độc lập. |

## Task 1 — Chuẩn bị bộ dữ liệu và chạy thử

**Files** — Cập nhật `docs/guardian/scenarios.md` và `docs/guardian/uat-guide.md`. Tái sử dụng `Backend/app/demo/fixtures.py`, `Backend/app/provision_judges.py` và `POST /api/v1/reports`.

- [ ] Dùng CLI hiện tại tạo batch `MAIN_REFUND` gồm 3 workspace giám khảo + 1 dự phòng. Cấp thêm 1 workspace `INSUFFICIENT_EVIDENCE` và 1 workspace QA `MAIN_REFUND` cho người xác nhận. Chạy `generate` và `apply` theo [Backend README](../../../Backend/README.md#judge-provisioning) với tên batch mới và ngày hết hạn bao trùm đợt chấm.
- [ ] Đăng nhập An trong từng workspace chính, chọn Fast Refund Support (synthetic) và gửi một báo cáo mới. Dùng nội dung mẫu “Tôi nhận một tin nhắn yêu cầu nộp phí trước khi hoàn tiền cho đơn SHOP-4518. Mã trong tin là A-018.” Đội triển khai xác nhận báo cáo đã có trong hàng đợi trước khi cấp tài khoản. Nếu dùng API trong bước chuẩn bị, giữ nguyên `client_request_id` khi retry cùng báo cáo.
- [ ] Giữ tài khoản Linh ở trạng thái đầu ca. Người chấm gửi ca A-017 trên web, sau đó đăng nhập Ops cùng workspace để xem bằng chứng. Kịch bản trình bày phần đối chiếu của AI, mã và lô do backend xác nhận, cuối cùng là danh sách nhận thông báo.
- [ ] Trên PostgreSQL tạm, xác nhận hai báo cáo của An và Linh trong cùng workspace trả mã tương ứng và cùng `batch_id`. Preview A có 3 khách. Phát hành một lần, xác nhận An nhận còn Mai không nhận. Ops workspace khác mở báo cáo theo ID phải nhận 404. Lặp lệnh provision cùng manifest xác nhận không tạo thêm workspace. Dùng batch mới để làm mới dữ liệu trước đợt chấm.

## Task 2 — Kiểm tra và sửa cách hiển thị nhiều lô

**Files** — `Frontend/src/features/operator/components/investigation/trace-result-section.tsx`, `Frontend/src/features/operator/components/report/report-detail-view.tsx`, `Frontend/src/i18n/messages/{en,vi}/operator.json`. Tái sử dụng `TraceDto` và preview theo `batch_id`.

- [ ] Chuẩn bị ca hai lô trên Chrome. Xác nhận lỗi hiện tại là phần nhật ký dùng nhãn lô đầu tiên và preview cố định theo lô đầu tiên.
- [ ] Gộp mã và nhật ký theo `batch_id`. Hiển thị `candidate_customer_count` là tổng khách riêng biệt trên các lô. Dùng selector chỉ khi có nhiều lô, tiếp tục dùng trực tiếp lô duy nhất trong ca chính. Khi chuyển lô, bỏ trạng thái xác nhận cũ và chờ preview mới.
- [ ] Kiểm thử trình duyệt với các ca trong bảng. Ca hai lô phải xem trước được A có 3 khách và B có 1 khách. Thử đổi lô trong lúc đang xác nhận để kiểm tra nút phát hành chỉ dùng preview vừa xác nhận. Thử `NO_REFERENCE`, `NO_MATCH` và chuyển EN/VI. Chạy `npm run gen:i18n:strict`, `npm run lint` và `npm run build` từ `Frontend/`.

## Task 3 — Xác nhận EN/VI trước khi phát hành

**Files** — Mở rộng kiểm tra tại `Backend/tests/test_investigation_language.py`. Đối chiếu `Frontend/src/features/transfer/services/analyses.service.ts`, `Frontend/src/features/operator/services/reports.service.ts` và `Backend/app/investigation/language.py`.

- [ ] Với model dựng sẵn, kiểm tra bốn tổ hợp Customer/Ops × EN/VI. Mỗi request mới phải đưa đúng hướng dẫn ngôn ngữ vào system prompt. Đổi locale khi mở kết quả đã lưu phải cập nhật nhãn và trạng thái, giữ nguyên văn bản nguồn và prose đã sinh. Gửi lại cùng khóa idempotency phải trả kết quả cũ, không gọi lại model.
- [ ] Kiểm tra Chrome gửi header đúng khi thực sự bấm **Analyze** hoặc **Investigate**. Dùng cùng dữ liệu `SHOP-4502`/`A-017`, xác nhận các mã, số tiền, trích dẫn và giá trị enum giữ nguyên ở cả hai locale. Chạy `uv run pytest tests/test_investigation_language.py tests/test_trace.py` từ `Backend/` trên DB tạm.
- [ ] Nếu đội triển khai chốt bước nghiệm thu trên model Nova đã cấu hình, thực hiện tối đa 4 lượt nghiệp vụ trên staging riêng, một lượt mới cho mỗi tổ hợp. Ghi số request provider thật từ telemetry. Với giới hạn mặc định 3 request Customer và 5 request Ops mỗi lượt, ngân sách tối đa là 16 request provider. Dừng khi lỗi quota hoặc timeout, ghi nhận trạng thái và giữ cặp kết quả để đối chiếu. Kiểm tra prose đúng ngôn ngữ, mã và trích dẫn đúng nguồn, kết luận không vượt bằng chứng.

## Khi chốt bàn giao

- Báo cáo An đã có trước khi giao tài khoản, còn báo cáo Linh và thông báo lô A do chính giám khảo tạo.
- Các ca một lô, hai lô, mã thiếu và mã chưa cấp có kết quả quan sát được. Có kết quả kiểm tra cùng workspace và khác workspace.
- Ghi riêng mức kiểm chứng đường locale và chất lượng câu trả lời Nova. Nếu có kết quả live, ghi ngày, model, số lần gọi và điều kiện chạy.
