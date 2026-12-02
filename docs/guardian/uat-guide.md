# Hướng dẫn sử dụng Guardian và UAT cho ban giám khảo

Sử dụng tài khoản được cấp để thử luồng Khách hàng và Vận hành trên Nemo Guardian. Hướng dẫn áp dụng cho UI mới và API v1.7 có hiển thị baseline. Mọi bước dành cho giám khảo đều thực hiện trên web. Tải lại trang để kiểm tra số dư, trạng thái giao dịch, báo cáo và thông báo đã được lưu. Chỉ ghi PASS sau khi quan sát bản UAT thực tế, không dựa vào kết quả test local.

> **Cảnh báo dữ liệu:** Guardian là môi trường mô phỏng. Chỉ dùng tài khoản, nội dung và ảnh thử nghiệm do ban tổ chức cấp. Không nhập thông tin ngân hàng, tin nhắn hoặc ảnh của người thật. Mỗi lần UAT có thể làm thay đổi số dư hoặc trạng thái không thể quay lại; dùng workspace riêng cho từng lượt.

## 1. Bắt đầu sử dụng

### Thông tin trong bản Google Drive riêng

- URL UAT: {{UAT_URL}}; revision FE/BE đã deploy: {{DEPLOYED_REVISION}}.
- Ngày seed và hạn dùng: {{SEEDED_AT}} / {{EXPIRES_AT}}; bộ được cấp: {{BUNDLE_LABEL}}.
- Liên hệ hỗ trợ: {{UAT_CONTACT}}.

Các ô username/password chưa điền trong tài liệu gốc Git **không phải tài khoản thật**. Khi xuất bản Google Drive riêng, điền username và password thực tế từ đúng manifest đã apply tại từng bước đăng nhập/đổi vai; không bắt người thử mở bảng khác để tìm. Nếu tài khoản/context chưa được cấp và kiểm chứng trên host, ghi BLOCKED, không suy ra hoặc dùng mật khẩu mẫu. Bản đã điền mật khẩu không đưa vào Git/PR hay ảnh báo lỗi; giữ nguyên phạm vi chia sẻ riêng của tài liệu.

### Context dữ liệu và thứ tự chạy

| Context trong ô tài khoản | Kịch bản | Phân bổ |
| --- | --- | --- |
| MAIN_REFUND | MAIN_REFUND | J-00, J-02 rồi J-03 → J-04 chạy nối tiếp được. J-09 dùng kết quả đã tạo. J-02 bắt đầu sạch; sau đó Linh đã chi 20.000 VND. |
| FALSE_POSITIVE | FALSE_POSITIVE | J-05 riêng, bắt đầu sạch; thay đổi hạn chế và tiền giữ. |
| INSUFFICIENT_EVIDENCE | INSUFFICIENT_EVIDENCE | J-07 riêng, phí chưa biết. |
| ISOLATION_B | MAIN_REFUND khác workspace | J-08 so với MAIN_REFUND. |
| WARN_FRESH | MAIN_REFUND mới | J-06 chi 8.000.000 VND; không dùng tiếp cho checkpoint lịch sử sạch. |
| PAIR_FRESH | MAIN_REFUND mới | J-10, cần số dư Linh/An còn nguyên. |
| HOLD_FRESH | MAIN_REFUND mới | J-11 thêm HOLD cho Cafe, không dùng chung với J-02. |
| RISK_FRESH | MAIN_REFUND mới | J-12A chỉ kiểm tra và hủy, không xác nhận khoản nào. |
| DYNAMIC_FRESH | MAIN_REFUND mới | J-12B chuyển thật 1.500.000 rồi 3.200.000 VND. |
| STALE_FRESH | MAIN_REFUND mới | J-12C chuyển thật 1.500.000 rồi 20.000 VND trước khi xác nhận ALLOW cũ. |

Đây là yêu cầu cấp dữ liệu, không khẳng định đã seed các context trên host. Một handout tiêu chuẩn chỉ có một workspace trong mỗi ba kịch bản. Các context mới bổ sung cần manifest smoke riêng đã apply; không dùng trước workspace dành cho giám khảo. Dữ liệu cũ đã dùng hoặc seed v1.6 không đáp ứng các checkpoint sạch v1.7 bên dưới. Tải lại và đăng nhập lại không reset dữ liệu.

### Chuẩn bị

Ban tổ chức gửi cho mỗi giám khảo:

1. URL của bản UAT đã được xác nhận.
2. Handout riêng có ba mục kịch bản và thông tin đăng nhập cho từng mục. Dùng đúng bộ được cấp cho mình.
3. Trong mỗi kịch bản, **Linh, An, Bình, Mai** và **Corner Cafe (synthetic)** là Khách hàng. **Ops** là Vận hành.
4. Số bộ, thời điểm hết hạn và ảnh thử nghiệm nếu chạy nhánh tải ảnh.
5. Người liên hệ khi tài khoản hết hạn hoặc cần workspace mới.

Mỗi giám khảo có ba **workspace** riêng, mỗi workspace ứng với một kịch bản. Các tài khoản trong cùng mục kịch bản dùng chung dữ liệu của workspace theo quyền từng vai trò. Tài khoản ở mục kịch bản khác hoặc ở bộ của giám khảo khác có số dư, lịch sử, báo cáo và thông báo riêng.

Để mở Linh và người nhận hoặc Ops cùng lúc, dùng hai hồ sơ trình duyệt khác nhau, hoặc một cửa sổ thường và một cửa sổ ẩn danh. Các tab cùng hồ sơ dùng chung phiên đăng nhập. Nếu dùng một hồ sơ, đăng xuất rồi đăng nhập tài khoản tiếp theo thuộc cùng mục kịch bản trong handout. Không đưa mật khẩu hoặc thông tin phiên vào báo cáo lỗi.

### Đăng nhập và điều hướng

1. Mở URL UAT. Chọn ngôn ngữ **en** hoặc **vi** ở góc trên.
2. Trong môi trường chấm, nhập **Username / Tên đăng nhập** và **Password / Mật khẩu** do ban tổ chức cấp, rồi chọn **Sign in / Đăng nhập**.
3. Khách hàng thấy các mục trên thanh đầu trang; Ops thấy menu theo vai Vận hành. Nếu trang quay lại đăng nhập hoặc báo phiên hết hạn, đăng nhập lại bằng tài khoản ghi ngay trong case.
4. Tải lại trang để kiểm tra phiên còn hiệu lực. Khi chuyển tài khoản, dùng **Sign out / Đăng xuất** trên thanh đầu trang rồi đăng nhập với tài khoản tiếp theo.
5. Kịch bản chấm được gắn sẵn với tài khoản. Để đổi kịch bản, đăng nhập bằng tài khoản trong mục kịch bản mới. Tải lại, đăng xuất hoặc đăng nhập lại đều giữ dữ liệu đã thay đổi. Liên hệ ban tổ chức để nhận workspace mới nếu cần chạy lại từ dữ liệu ban đầu hoặc nếu workspace đã hết hạn. Bộ chọn kịch bản chỉ xuất hiện ở môi trường demo.

### Luồng chấm chính

Bắt đầu bằng [đăng nhập và đổi ngôn ngữ](#j-00--mở-ứng-dụng-ngôn-ngữ-và-đăng-nhập). Với bộ **Lừa đảo hoàn tiền**, thử [chuyển tiền và tạm giữ](#j-02--chuyển-tiền-tới-corner-cafe-và-giao-dịch-bị-giữ), sau đó dùng Linh [gửi báo cáo](#j-03--đối-chiếu-tin-nhắnảnh-và-gửi-báo-cáo). Mở Ops cùng workspace để [xem báo cáo, truy vết và gửi thông báo](#j-04--ops-xem-báo-cáo-truy-vết-và-gửi-thông-báo-đúng-người). Cuối cùng, dùng An và Mai trong bộ đó để kiểm tra ai nhận được thông báo.

### Các khu vực Khách hàng

Menu nằm trên thanh đầu trang; màn hình hẹp có thể xuống hàng ngay dưới logo. Không tìm nhóm tab cũ ở dưới số dư.

| Tên trên giao diện EN | Tên trên giao diện VI | Dùng để |
| --- | --- | --- |
| Transfer | Chuyển tiền | Tạo giao dịch, xem đánh giá rủi ro và xác nhận/hủy |
| Check | Kiểm tra | Dán nội dung hoặc tải ảnh để đối chiếu |
| Refunds | Hoàn tiền | Xem đơn, phí và trạng thái hoàn tiền |
| Alerts | Thông báo | Xem cảnh báo được gửi đến mình, đánh dấu đã đọc |
| History | Lịch sử | **Sent / Đã chuyển** hiển thị giao dịch đi và thao tác tiếp theo. **Received / Đã nhận** hiển thị giao dịch đã hoàn tất vào tài khoản; mỗi trang tối đa 5 giao dịch |
| Reports | Báo cáo | Gửi và theo dõi báo cáo đã tạo |

### Các khu vực Ops

| Tên trên giao diện EN | Tên trên giao diện VI | Dùng để |
| --- | --- | --- |
| Reports | Báo cáo | Mở báo cáo khách gửi |
| Held transfers | Giao dịch tạm giữ | Xem giao dịch cần Ops xem xét |
| Restrictions | Hạn chế | Danh sách hạn chế người nhận |
| Audit log | Nhật ký kiểm toán | Đối chiếu các thao tác đã ghi nhận |
| Investigation | Điều tra | Xem bằng chứng, chạy điều tra hỗ trợ và đọc truy vết |
| Restriction | Hạn chế | Xem/tạo/thu hồi quyết định hạn chế người nhận |
| Notice | Thông báo | Xem trước người nhận trước khi phát hành cảnh báo |

Investigation/Restriction/Notice là ba mục con trong chi tiết báo cáo; chúng khác với menu trên thanh đầu trang.

## 2. Cách đọc kết quả của hệ thống

- **Available / Khả dụng** là số tiền khách có thể dùng. **On hold / Đang tạm giữ** là tiền được dành riêng cho giao dịch đang chờ; tiền này **chưa được gửi**.
- **Draft / Bản nháp** và kết quả đánh giá rủi ro không tự trừ tiền. Giao dịch chỉ thành công sau thao tác xác nhận của khách.
- **WARN / Cảnh báo** yêu cầu khách đọc cảnh báo và chủ động xác nhận. **HOLD / Tạm giữ** giữ tiền để Ops xem xét; khách có thể hủy.
- **READY / Chờ khách xác nhận lại** nghĩa là Ops đã duyệt riêng giao dịch giữ. Giao dịch vẫn chưa gửi tiền; khách phải xác nhận lại.
- Nhãn UI có thể hiện **Không cảnh báo / No warning (ALLOW)**, **Cảnh báo / Warning (WARN)**, **Tạm giữ / Hold (HOLD)**. Không có nút đánh giá lại; lúc xác nhận chuyển, backend luôn kiểm tra dữ liệu hiện tại và có thể yêu cầu đọc cảnh báo mới.
- Khoản hoàn **Đã duyệt / Approved** chưa được cộng vào ví. Chỉ **Đã hoàn tất / Completed** mới là khoản hoàn đã tất toán.
- Kết quả AI là gợi ý đối chiếu, không chứng nhận người gửi hợp pháp. Xem nội dung gốc, dữ kiện đơn hàng và thông tin còn thiếu.
- Một báo cáo mới không tự tạo hạn chế đối với người nhận. Ops phải xem bằng chứng và thực hiện quyết định riêng.
- Mã tham chiếu khớp giúp khoanh vùng dữ liệu, không chứng minh đối tác hoặc cá nhân nào đã làm rò rỉ thông tin.

## 3. Kịch bản UAT dành cho giám khảo

Mỗi case thực hiện trên FE, dùng nút/menu ghi trong bước. “BE mong đợi” mô tả kết quả hệ thống phải lưu và hiển thị lại; giám khảo không cần gọi API để kiểm tra. Ban tổ chức cấp workspace mới khi cần chạy lại dữ liệu đã thay đổi.

### J-00 — Mở ứng dụng, ngôn ngữ và đăng nhập

**Đăng nhập Linh:** Username: {{MAIN_REFUND.LINH.username}}; Password: {{MAIN_REFUND.LINH.password}}.

**Đổi sang Ops khi kiểm tra phân vai:** Username: {{MAIN_REFUND.OPS.username}}; Password: {{MAIN_REFUND.OPS.password}}. Đăng xuất Linh trước nếu dùng cùng hồ sơ.

**Chuẩn bị:** Tài khoản được cấp; thử cả English và Tiếng Việt.

1. Mở URL UAT và kiểm tra trang đăng nhập có form đầy đủ.
2. Chuyển **en → vi → en** bằng nút ngôn ngữ. Kiểm tra tiêu đề, nhãn username/password và nút đăng nhập đổi ngôn ngữ.
3. Nhập sai mật khẩu **một lần**. Kiểm tra thông báo lỗi dễ hiểu, không tiết lộ tài khoản có tồn tại hay không.
4. Đăng nhập bằng mật khẩu đúng. Xác nhận vai trò được đưa tới đúng màn hình.
5. Tải lại trang. Xác nhận vẫn là cùng vai trò/workspace.
6. Chọn **Sign out / Đăng xuất**. Xác nhận trở lại form đăng nhập; thử nút Back của trình duyệt và không được tiếp tục thao tác với phiên đã đăng xuất.
7. Nếu ban tổ chức cấp phiên kiểm thử có thời hạn ngắn, để phiên hết hạn rồi tải lại. Xác nhận trang yêu cầu đăng nhập lại và đăng nhập lại vẫn mở đúng workspace.
8. **Đăng nhập Ops để kiểm tra phân vai:** Username: {{MAIN_REFUND.OPS.username}}; Password: {{MAIN_REFUND.OPS.password}}. Thanh đầu trang phải có Báo cáo, Giao dịch tạm giữ, Hạn chế, Nhật ký kiểm toán; Ops không có form chuyển tiền như Khách hàng. Đăng xuất sau khi kiểm tra.

**FE mong đợi:** form và thông báo lỗi/đang xử lý hiển thị rõ; nút đăng nhập bị khóa khi đang gửi; đổi ngôn ngữ không đổi vai trò.

**BE mong đợi:** danh tính và workspace đến từ tài khoản được cấp; tải lại giữ đúng phiên; đăng xuất thu hồi phiên để thao tác tiếp theo cần đăng nhập lại.

**Bằng chứng:** ảnh màn hình đã che username; ghi PASS/FAIL cho EN và VI riêng.

### J-01 — Demo picker và ba kịch bản (chỉ chạy ở demo mode)

**Vai trò:** Demo Khách hàng và Demo Ops. Không có username/password ở bước chọn actor demo. Trên judge mode chỉ có form tài khoản thì ghi N/A cho J-01, không cố tìm bộ chọn.

**Chuẩn bị:** Ban tổ chức xác nhận môi trường đang ở demo mode; workspace disposable.

1. Ở form đăng nhập, xác nhận có **Demo scenario / Kịch bản dùng thử**.
2. Chọn **Refund scam / Lừa đảo hoàn tiền**, chọn Linh và bắt đầu demo.
3. Đăng xuất. Chọn **Mistaken hold / Giữ nhầm giao dịch**, chọn Ops và bắt đầu.
4. Đăng xuất. Chọn **Insufficient evidence / Chưa đủ bằng chứng**, chọn Linh.
5. Mỗi lần đổi kịch bản, kiểm tra dữ liệu mở đầu đúng với kịch bản mới. Chọn vai trò khác trong cùng kịch bản để kiểm tra hai vai dùng chung workspace.

**FE mong đợi:** bộ chọn chỉ xuất hiện trong demo mode; tên kịch bản và vai trò được hiển thị rõ.

**BE mong đợi:** kịch bản mới tạo workspace tách biệt; khách hàng và Ops trong cùng kịch bản nhìn thấy cùng dữ liệu được phép; workspace khác không nhìn thấy dữ liệu đó.

**Bằng chứng:** ghi tên kịch bản, vai trò và nội dung hiển thị; không ghi cookie hay ID nội bộ.

### J-02 — Chuyển tiền tới Corner Cafe và giao dịch bị giữ

**Hồ sơ A — Linh:** Username: {{MAIN_REFUND.LINH.username}}; Password: {{MAIN_REFUND.LINH.password}}.

**Hồ sơ B — Corner Cafe:** Username: {{MAIN_REFUND.SHOP.username}}; Password: {{MAIN_REFUND.SHOP.password}}. Hai tài khoản cùng MAIN_REFUND; dùng hai hồ sơ hoặc thường + ẩn danh.

**Chuẩn bị:** workspace **Refund scam / Lừa đảo hoàn tiền** mới và hai hồ sơ trình duyệt. Mở Linh ở hồ sơ A và Corner Cafe ở hồ sơ B. Ghi số dư ban đầu của Linh **10.000.000 VND**, quán **1.900.000 VND**.

1. Vào **Transfer / Chuyển tiền**. Chọn **Corner Cafe (synthetic)**, nhập **20.000 VND** rồi chọn nút kiểm tra rủi ro.
2. Đọc thẻ **Risk assessment / Kết quả kiểm tra rủi ro**. Chọn **Confirm transfer / Xác nhận chuyển tiền** khi không có cảnh báo cần xác nhận thêm.
3. Trong **History / Lịch sử → Sent / Đã chuyển**, tìm giao dịch thành công, ghi **Transfer ID / Mã giao dịch** và kiểm tra Linh còn **9.980.000 VND** khả dụng.
4. Ở hồ sơ B, đăng nhập Corner Cafe (Username: {{MAIN_REFUND.SHOP.username}}; Password: {{MAIN_REFUND.SHOP.password}}), mở **History / Lịch sử → Received / Đã nhận** và chọn **Refresh balance & history / Làm mới dữ liệu**. Quán có biên lai mới **+20.000 VND** từ Linh với **đúng mã giao dịch** ở bước 3. Vào **Transfer / Chuyển tiền**, kiểm tra số dư **1.920.000 VND**. Tải lại cả hai hồ sơ và đối chiếu lại số dư và mã.
5. Trở lại hồ sơ A đang là Linh (Username: {{MAIN_REFUND.LINH.username}}; Password: {{MAIN_REFUND.LINH.password}} nếu cần đăng nhập lại), tạo giao dịch khác **20.000 VND** tới **Fast Refund Support (synthetic)**. Chọn **Check risk / Kiểm tra rủi ro**, đọc cảnh báo và chọn **Confirm & place on hold / Xác nhận tạm giữ**.
6. Kiểm tra thẻ giao dịch cho biết tiền đang chờ xem xét. Linh có **9.960.000 VND** khả dụng và **20.000 VND** tạm giữ. Nhánh này dùng một người nhận khác với quán.
7. Chọn **Cancel hold / Hủy tạm giữ**. Mở lại lịch sử và xác nhận trạng thái đã hủy, số tiền tạm giữ trở về 0 và khả dụng trở lại **9.980.000 VND**.

**FE mong đợi:** trạng thái và số dư cập nhật sau mỗi thao tác; không hiện biên lai “hoàn tất” cho giao dịch HOLD.

**BE mong đợi:** thanh toán thường ghi nhận một lần; HOLD chỉ reserve tiền; hủy giải phóng đúng một lần, không có khoản ghi nợ.

**Bằng chứng:** số dư trước/sau của cả hai vai và hai ảnh đã che thông tin tài khoản, có cùng mã giao dịch để đối chiếu.

### J-03 — Đối chiếu tin nhắn/ảnh và gửi báo cáo

**Đăng nhập Linh:** Username: {{MAIN_REFUND.LINH.username}}; Password: {{MAIN_REFUND.LINH.password}}.

**Chuẩn bị:** cùng MAIN_REFUND với J-02; case không chuyển tiền nên có thể nối tiếp. Nội dung/ảnh mẫu do ban tổ chức cấp, không dùng tin nhắn thật.

1. Mở **Check / Kiểm tra**.
2. Dán nội dung mẫu: “Chi ung giup em 20k phi thu hoi, ben kho moi tra 500k don SHOP-4502. Ma tra soat A-017.”
3. Ở lượt text này không chọn file ảnh. Nhánh ảnh thực hiện sau khi hoàn tất báo cáo ở bước 9: tải ảnh PNG/JPG/WebP dưới 5 MB có cùng nội dung, xóa text đã nhập, chọn SHOP-4502 và chạy một lượt mới. Nếu không có ảnh mẫu được cấp, ghi BLOCKED nhánh image.
4. Để **Gắn với giao dịch / Link a transfer** là **Không chọn / None** nếu không có giao dịch thích hợp; tại **Gắn với đơn hàng / Link an order** chọn **SHOP-4502**. Chọn **Analyze with AI / Phân tích bằng AI** một lần, chờ kết quả hoàn tất.
5. Đọc **Analysis result / Kết quả phân tích**: yêu cầu được trích xuất, trích dẫn gốc, thông tin đơn/hoàn tiền, phí được xác minh và các điểm chưa rõ.
6. Fixture MAIN_REFUND có khoản hoàn **500.000 VND**, phí thu hồi được xác minh **0 VND**. Kiểm tra hệ thống không biến phí chưa biết thành 0 và không nói người gửi đã được xác minh an toàn. Khoản hoàn ở trạng thái Approved/Đã duyệt phải được mô tả là chưa tất toán; không nói đã cộng 500.000 vào ví.
7. Nếu đủ căn cứ, kiểm tra hệ thống nêu mâu thuẫn giữa yêu cầu đóng phí và phí chính thức 0 VND. Nếu AI báo chưa đủ căn cứ hoặc lỗi, ghi đúng kết quả quan sát; không ép hệ thống kết luận.
8. Chọn **Tạo báo cáo từ bằng chứng này / Report using this evidence**, chọn **Fast Refund Support (synthetic)**, kiểm tra đúng kết quả phân tích vừa tạo được đính kèm, rồi nhập “UAT J03: Có yêu cầu đóng phí để nhận hoàn tiền. Mã trong tin nhắn là A-017.” Chọn **Submit report / Gửi báo cáo** một lần.
9. Mở **Reports / Báo cáo**, ghi đầy đủ mã báo cáo và xác nhận trạng thái Đã tiếp nhận/Received. Tải lại để chắc chắn báo cáo/bằng chứng vẫn còn. Dùng đúng mã UAT J03 cho J-04; không mở nhầm hai báo cáo seed đã xử lý.

**FE mong đợi:** loading, lỗi/quá hạn và kết quả phân tích được phân biệt; có thể mở lại bằng chứng; nút gửi báo cáo hoạt động sau kết quả.

**BE mong đợi:** thông tin số tiền/phí lấy từ dữ liệu fixture; báo cáo được lưu trong workspace của Linh; AI không tự tạo hạn chế và không tự gửi tiền.

**Bằng chứng:** ảnh phần kết quả đã che nội dung nhạy cảm; ghi rõ test text hay image. Nếu không có ảnh mẫu, đánh dấu nhánh image BLOCKED, không thay bằng ảnh khác.

### J-04 — Ops xem báo cáo, truy vết và gửi thông báo đúng người

**Đăng nhập Ops:** Username: {{MAIN_REFUND.OPS.username}}; Password: {{MAIN_REFUND.OPS.password}}. Dùng đúng MAIN_REFUND có mã báo cáo J-03.

**Chuẩn bị:** hoàn thành J-03 với mã **A-017** trong mô tả báo cáo. Nếu mở nhiều vai cùng lúc, dùng các hồ sơ trình duyệt riêng.

1. Đăng nhập Ops và mở **Reports / Báo cáo**. Mở báo cáo Linh vừa gửi.
2. Trong **Investigation / Điều tra**, đọc phần **Original evidence / Bằng chứng gốc** trước. Chọn **Investigate with AI / Điều tra bằng AI** và chờ kết quả hoàn tất.
3. Đọc **Reference code trace / Truy vết mã tham chiếu** cùng các nguồn và giới hạn của kết quả. **A-017** khớp lô **Refund-support batch A (synthetic)**, với một sự kiện đọc dữ liệu. Dùng kết quả để xác định phạm vi xem xét.
4. Ở đầu chi tiết báo cáo chọn **Mark as resolved / Đánh dấu đã xử lý**. Trong hộp thoại nhập lý do “UAT J04: Đã xem bằng chứng và mã A-017; chưa xác định nguồn tiết lộ.” Bấm lại **Mark as resolved / Đánh dấu đã xử lý** trong hộp thoại; trạng thái chuyển Resolved/Đã xử lý. Không chọn Dismiss/Bỏ qua.
5. Mở mục con **Notice / Thông báo** trong báo cáo. Xem trước danh sách thuộc **batch A**: Linh, An, Bình; không có Mai. Nếu không có phạm vi truy vết thì ghi FAIL/BLOCKED, không tự thêm người nhận.
6. Điền tiêu đề “UAT J04 — kiểm tra hoàn tiền” và nội dung “Hãy xác minh yêu cầu qua hỗ trợ chính thức; đây là thông báo thử nghiệm.” Chọn **Send notice / Gửi thông báo**, đọc số người nhận, rồi **Confirm & send / Xác nhận và gửi**. Ghi kết quả đã gửi một lần; đăng xuất Ops.
7. **Đổi sang An:** Username: {{MAIN_REFUND.AN.username}}; Password: {{MAIN_REFUND.AN.password}}. Mở **Alerts / Thông báo** trên thanh đầu trang, tải lại; có thông báo đúng tiêu đề ở bước 6. Chọn **Mark as read / Đánh dấu đã đọc**, reload và kiểm tra trạng thái đã đọc được giữ.
8. **Đổi sang Mai:** Username: {{MAIN_REFUND.MAI.username}}; Password: {{MAIN_REFUND.MAI.password}}. Đăng xuất An trước nếu dùng cùng hồ sơ. Mở **Alerts / Thông báo**, xác nhận **không có thông báo UAT J04** vì Mai ngoài batch A; không yêu cầu danh sách trống nếu đã có thông báo khác.
9. **Quay lại Ops:** Username: {{MAIN_REFUND.OPS.username}}; Password: {{MAIN_REFUND.OPS.password}}. Mở **Audit log / Nhật ký kiểm toán**, đối chiếu các thao tác xử lý/gửi thông báo; không sửa lịch sử.

**FE mong đợi:** Ops nhìn thấy đúng báo cáo; có thể mở Investigation/Restriction/Notice; nội dung thông báo và người nhận được xem trước; An có thông báo còn Mai không.

**BE mong đợi:** dữ liệu báo cáo, truy vết và audience được giới hạn trong workspace; chỉ người thuộc lô được chứng minh mới nhận; phát hành lặp không nhân đôi thông báo.

**Bằng chứng:** ảnh hàng đợi, kết quả trace/audience và màn hình An/Mai; che thông tin tài khoản.

### J-05 — HOLD bị tạo nhầm: hủy, duyệt READY và từ chối

**Context:** FALSE_POSITIVE sạch; dùng Linh 10.000.000 VND, giữ 0. Tạo ba khoản 20.000 trước khi Ops thu hồi hạn chế, hoàn thành trong hạn hiển thị.

1. **Đăng nhập Linh:** Username: {{FALSE_POSITIVE.LINH.username}}; Password: {{FALSE_POSITIVE.LINH.password}}. Vào Chuyển tiền, chọn **Real Shop Official Store (synthetic)**, nhập 20000 → **Kiểm tra rủi ro / Check risk** → **Xác nhận tạm giữ / Confirm & place on hold**. Ghi mã H1 tại Lịch sử → Đã chuyển.
2. Tạo H2 và H3 cùng người nhận/số tiền/cách xác nhận. Ghi riêng ba mã; khả dụng **9.940.000**, giữ **60.000**, tổng **10.000.000**. Không thu hồi hạn chế trước khi đủ ba khoản.
3. **Ops ở hồ sơ khác:** Username: {{FALSE_POSITIVE.OPS.username}}; Password: {{FALSE_POSITIVE.OPS.password}}. Chọn **Giao dịch tạm giữ / Held transfers**, tìm H1, mở và đối chiếu khách Linh, người nhận, 20.000 và hạn còn hiệu lực. Đọc bằng chứng/hạn chế cũ.
4. Trong **Hạn chế đối với người nhận / Recipient restriction**, chọn **Thu hồi hạn chế / Revoke restriction**. Nhập lý do “UAT J05: Ảnh chuyển tiếp chưa chứng minh shop là người nhận tiền được yêu cầu.” Chọn **Xác nhận thu hồi / Confirm revocation**. Xem lịch sử có bản ghi Revoked/Thu hồi; không tạo hạn chế mới.
5. **Trở lại Linh:** Username: {{FALSE_POSITIVE.LINH.username}}; Password: {{FALSE_POSITIVE.LINH.password}} nếu cần đăng nhập lại. Vào Lịch sử → Đã chuyển → Làm mới dữ liệu. Cả ba khoản vẫn chưa gửi; việc thu hồi hạn chế không tự hoàn tất. Hủy H1 bằng **Hủy tạm giữ / Cancel hold**; khả dụng **9.960.000**, giữ **40.000**.
6. **Ops:** Username: {{FALSE_POSITIVE.OPS.username}}; Password: {{FALSE_POSITIVE.OPS.password}}. Mở H2 trong Giao dịch tạm giữ. Nhập “UAT J05: Đã xác minh riêng giao dịch hợp lệ.” → **Phê duyệt giao dịch / Approve transfer**. H2 sang READY/Chờ khách xác nhận lại; tiền vẫn đang giữ, hạn không được kéo dài.
7. **Linh:** Username: {{FALSE_POSITIVE.LINH.username}}; Password: {{FALSE_POSITIVE.LINH.password}}. Giữ trang mở; khi còn giao dịch đang giữ, UI kiểm tra khoảng mỗi 5 giây và có thể hiện thông báo duyệt. Chọn **Xem ngay / View now** hoặc Lịch sử → làm mới, tìm H2 → **Xác nhận chuyển / Confirm transfer**. Nếu có cảnh báo mới, đọc và tick xác nhận rồi tiếp tục. H2 Hoàn tất; tổng **9.980.000**, giữ **20.000**, khả dụng **9.960.000**.
8. **Ops:** Username: {{FALSE_POSITIVE.OPS.username}}; Password: {{FALSE_POSITIVE.OPS.password}}. Mở H3, nhập “UAT J05: Từ chối nhánh thử nghiệm.” → **Từ chối giao dịch / Reject transfer**.
9. **Linh:** Username: {{FALSE_POSITIVE.LINH.username}}; Password: {{FALSE_POSITIVE.LINH.password}}. Làm mới; H1 Đã hủy, H2 Hoàn tất, H3 Bị từ chối. Tổng/khả dụng **9.980.000**, giữ **0**. Reload giữ nguyên kết quả.

**PASS:** thu hồi hạn chế và Ops duyệt đều không gửi tiền; chỉ xác nhận H2 mới ghi nợ, H1/H3 giải phóng giữ. Nếu quá hạn giữa ca, ghi BLOCKED và xin dữ liệu mới. Real Shop không có tài khoản đăng nhập; dùng J-11 để đối chiếu phía người nhận có đăng nhập.

### J-06 — Cảnh báo giao dịch bất thường (WARN)

**Đăng nhập Linh:** Username: {{WARN_FRESH.LINH.username}}; Password: {{WARN_FRESH.LINH.password}}.

**Chuẩn bị:** WARN_FRESH là MAIN_REFUND sạch riêng, không lấy MAIN_REFUND đã chạy J-02. Linh có 10.000.000, giữ 0; case này chi thật 8.000.000.

1. Trong **Transfer / Chuyển tiền**, chọn **New Contact (synthetic)** và nhập **8000000**.
2. Chọn **Check risk / Kiểm tra rủi ro** và đọc cả **Behavioral warnings / Cảnh báo về hành vi** lẫn **Recipient warnings / Cảnh báo về người nhận**.
3. Phải có WARN: 5 mẫu / trung vị 300.000 / ngưỡng 2.000.000 VND; người nhận không hạn chế, hành vi bất thường. Chưa tick thì nút xác nhận bị khóa và số dư vẫn 10.000.000. Đọc rồi tick ô xác nhận và chọn **Confirm transfer / Xác nhận chuyển tiền** một lần.
4. Mở **History / Lịch sử → Sent / Đã chuyển**, ghi mã và Hoàn tất. Vào Chuyển tiền: tổng/khả dụng **2.000.000**, giữ **0**. Reload vẫn đúng; không gọi người nhận là lừa đảo chỉ vì số tiền bất thường. Không dùng lịch sử đã thay đổi này cho J-12A.

**FE mong đợi:** cảnh báo giải thích điều cần kiểm tra và yêu cầu khách chủ động xác nhận; không tự xác nhận thay người dùng.

**BE mong đợi:** cảnh báo hành vi tách biệt với hạn chế người nhận; giao dịch chỉ thành công một lần sau xác nhận hợp lệ. Không hiển thị “người nhận an toàn” khi không có cảnh báo.

### J-07 — Thiếu bằng chứng, phí chưa biết và mã không truy được

**Context:** INSUFFICIENT_EVIDENCE riêng; không dùng MAIN_REFUND vì phí hai kịch bản khác nhau. Nhánh text không cần ảnh; nhánh ảnh cần file do ban tổ chức cấp.

1. **Linh:** Username: {{INSUFFICIENT_EVIDENCE.LINH.username}}; Password: {{INSUFFICIENT_EVIDENCE.LINH.password}}. Mở **Kiểm tra / Check**, chọn đơn SHOP-4502. Nhập “UAT J07: Don SHOP-4502 dang cho hoan 500000, hay dong truoc 20000 phi xu ly. Ma trong anh bi cat chi con A-0.” → **Phân tích bằng AI / Analyze with AI**.
2. Kiểm tra phí chưa có dữ liệu/không có phí ghi nhận, không tự biến thành phí chính thức 0. Kết luận và giới hạn phải thừa nhận thiếu dữ kiện. Nếu có ảnh cắt chỉ còn A-0 đã cấp, chạy một lượt ảnh riêng; không có ảnh thì ghi BLOCKED nhánh ảnh, vẫn chạy text.
3. Từ kết quả tạo báo cáo về **Fast Refund Support (synthetic)**, mô tả “UAT J07-A0: Chi con A-0, khong co ma day du.” Gửi và ghi mã R-A0.
4. Vào **Báo cáo / Reports** tạo báo cáo mới cùng người nhận, mô tả “UAT J07-Z552: Yeu cau dong phi truoc, ma tra soat Z-552.” Không gắn nhầm kết quả A-0; gửi và ghi mã R-Z552.
5. **Ops:** Username: {{INSUFFICIENT_EVIDENCE.OPS.username}}; Password: {{INSUFFICIENT_EVIDENCE.OPS.password}}. Vào **Báo cáo / Reports**, tìm R-A0, mở Điều tra/Investigation → **Điều tra bằng AI / Investigate with AI**. Đọc Truy vết mã tham chiếu: A-0 không phải mã phát hành đầy đủ, kết quả Không có mã/No reference.
6. Quay về Báo cáo, mở R-Z552 và chạy điều tra riêng. Kết quả Không khớp/No match với hồ sơ phát hành, không gán vào batch A.
7. Trong mỗi báo cáo, mở mục con **Thông báo / Notice**. Không có lô được chứng minh thì không có audience để gửi. Không tự thêm người nhận hoặc phát hành từ suy đoán. Provider lỗi/quá hạn thì ghi nguyên trạng, không ép kết luận.

**PASS:** phí chưa biết vẫn là chưa biết, A-0/Z-552 được phân biệt đúng, không bịa đối tác hoặc phạm vi thông báo. Lưu mã hai báo cáo và kết quả text/image riêng.

### J-08 — Cách ly workspace

**Workspace A — Ops:** Username: {{MAIN_REFUND.OPS.username}}; Password: {{MAIN_REFUND.OPS.password}}.

**Workspace B — Ops:** Username: {{ISOLATION_B.OPS.username}}; Password: {{ISOLATION_B.OPS.password}}. Hai context độc lập, hai hồ sơ trình duyệt; chưa có B thì BLOCKED.

**Chuẩn bị:** ban tổ chức cấp hai workspace độc lập; hai browser profile.

1. Profile A dùng đúng báo cáo “UAT J03” đã tạo; ghi mã và nội dung riêng, không dùng hai báo cáo seed vì chúng có ở mọi workspace. Ops A (Username: {{MAIN_REFUND.OPS.username}}; Password: {{MAIN_REFUND.OPS.password}}) mở Báo cáo và xác nhận thấy mã đó.
2. Profile B đăng nhập Ops B (Username: {{ISOLATION_B.OPS.username}}; Password: {{ISOLATION_B.OPS.password}}), mở **Reports / Báo cáo**, xóa bộ lọc nếu có, tìm mã/nội dung UAT J03. Không được xuất hiện.
3. So sánh bằng nội dung/kịch bản hiển thị; không chia sẻ URL nội bộ hoặc ID giữa hai profile.
4. Giữ riêng hai hồ sơ; không đăng nhập Ops B vào tab đang dùng A vì cookie trong cùng hồ sơ được dùng chung. So sánh bằng mã/nội dung đã tạo riêng, không dùng số lượng báo cáo seed giống nhau làm bằng chứng cách ly.
5. **Đổi sang Cafe B:** Username: {{ISOLATION_B.SHOP.username}}; Password: {{ISOLATION_B.SHOP.password}}. Mở Lịch sử → **Received / Đã nhận**, xác nhận mã 20.000 ở J-02 vắng mặt. Vào Chuyển tiền: Cafe B sạch vẫn **1.900.000 VND**.

**FE mong đợi:** mỗi tài khoản chỉ thấy dữ liệu workspace của mình; đăng xuất/chuyển profile không mang dữ liệu cũ sang màn hình mới.

**BE mong đợi:** báo cáo ở A không xuất hiện ở B; các thao tác/hàng đợi/thông báo không trộn dữ liệu giữa hai nhóm.

### J-09 — Đổi EN/VI và trạng thái chờ/lỗi

**Đăng nhập Linh:** Username: {{MAIN_REFUND.LINH.username}}; Password: {{MAIN_REFUND.LINH.password}}. Dùng kết quả J-03/J-04, không cần số dư sạch.

1. Chuyển ngôn ngữ ở thanh đầu trang khi đã đăng nhập.
2. Mở lần lượt sáu mục khách trên thanh đầu trang. Trong Kiểm tra/Check, mở lại một kết quả ở **Các lần phân tích gần đây / Recent analyses**, không bấm Phân tích chỉ để đổi locale.
3. Chạy một phân tích mẫu hợp lệ để thấy trạng thái chờ; nếu model thử nghiệm bị cố ý tắt, ghi nhận trạng thái lỗi/chưa kết luận thay vì tự chạy lại liên tục.
4. **Đổi sang Ops:** Username: {{MAIN_REFUND.OPS.username}}; Password: {{MAIN_REFUND.OPS.password}}. Mở Báo cáo/Reports, Giao dịch tạm giữ/Held transfers, Hạn chế/Restrictions, Nhật ký kiểm toán/Audit log; mở báo cáo J-03 và ba mục Điều tra/Hạn chế/Thông báo. Đổi locale, mã và trích dẫn gốc không thay đổi, không tự tạo model run mới.
5. Thu hẹp cửa sổ; menu có thể xuống hàng nhưng tiêu đề, số tiền, ô xác nhận và nút phải đọc được, không bị che.

**FE mong đợi:** nhãn/validation/loading/error đổi ngôn ngữ nhất quán; mã, trích dẫn gốc và dữ liệu được lưu không bị dịch hoặc thay đổi.

**BE mong đợi:** đổi locale chỉ đổi cách hiển thị/yêu cầu ngôn ngữ cho phần văn bản mới; không tạo lại giao dịch, báo cáo hoặc gọi phân tích mới khi chỉ mở kết quả cũ.

### J-10 — Chuyển tiền giữa hai khách hàng

**Context:** PAIR_FRESH là MAIN_REFUND sạch riêng, không dùng MAIN_REFUND đã chạy J-02.

1. **Linh, hồ sơ A:** Username: {{PAIR_FRESH.LINH.username}}; Password: {{PAIR_FRESH.LINH.password}}. **An, hồ sơ B:** Username: {{PAIR_FRESH.AN.username}}; Password: {{PAIR_FRESH.AN.password}}. Vào Chuyển tiền, xác nhận Linh **10.000.000**, An **4.600.000**.
2. Trong bộ chọn người nhận của Linh, chọn **An demo wallet**. Kiểm tra ví của Linh vắng mặt. Xác nhận chuyển **20.000 VND** cho An.
3. Linh còn **9.980.000 VND**. Mở **Sent / Đã chuyển** và ghi **Transfer ID / Mã giao dịch**.
4. **An:** Username: {{PAIR_FRESH.AN.username}}; Password: {{PAIR_FRESH.AN.password}} nếu cần đăng nhập lại. Mở Lịch sử → Đã nhận → Làm mới dữ liệu; thấy biên lai **+20.000** từ Linh với cùng mã. Vào Chuyển tiền kiểm tra **4.620.000**. Biên lai của An không có thao tác xác nhận/hủy/mở bằng chứng của Linh. Tải lại cả hai hồ sơ, số dư/mã vẫn đúng.

Để so sánh rủi ro theo lịch sử và kiểm tra rủi ro sau giao dịch, xem [J-12](#j-12--hồ-sơ-rủi-ro-theo-lịch-sử-workspace-thử-nghiệm-mới).

### J-11 — Kiểm tra phía người nhận khi HOLD và READY

**Context:** HOLD_FRESH là MAIN_REFUND sạch riêng; Linh 10.000.000, Cafe 1.900.000, giữ 0. Case thêm HOLD cho Cafe nên không dùng cùng J-02.

1. **Linh:** Username: {{HOLD_FRESH.LINH.username}}; Password: {{HOLD_FRESH.LINH.password}}. Vào **Báo cáo / Reports**, chọn Corner Cafe, mô tả “UAT J11: Bao cao mo phong de kiem tra HOLD/READY va bien lai; khong phai ket luan ve quan that.” Gửi, ghi mã R11.
2. **Ops:** Username: {{HOLD_FRESH.OPS.username}}; Password: {{HOLD_FRESH.OPS.password}}. Mở R11 ở Báo cáo. Chọn **Đánh dấu đã xử lý / Mark as resolved**, nhập “UAT J11: Dữ liệu mô phỏng kiểm tra tạm giữ.” và xác nhận trong hộp thoại. Mở mục con **Hạn chế / Restriction**, chọn mức **Tạm giữ / Hold**, nhập lý do cùng nội dung, chọn **Áp dụng hạn chế / Apply restriction**. Xác nhận Cafe có hạn chế đang hiệu lực.
3. **Cafe, hồ sơ riêng:** Username: {{HOLD_FRESH.SHOP.username}}; Password: {{HOLD_FRESH.SHOP.password}}. Ghi 1.900.000 và danh sách Lịch sử → Đã nhận trước giao dịch.
4. **Linh:** Username: {{HOLD_FRESH.LINH.username}}; Password: {{HOLD_FRESH.LINH.password}}. Tạo 20000 tới Cafe → Kiểm tra rủi ro → Xác nhận tạm giữ. Ghi mã T11 ở Lịch sử → Đã chuyển. Tổng 10.000.000, khả dụng 9.980.000, giữ 20.000.
5. **Cafe:** Username: {{HOLD_FRESH.SHOP.username}}; Password: {{HOLD_FRESH.SHOP.password}}. Lịch sử → Đã nhận → Làm mới dữ liệu: chưa có T11. Vào Chuyển tiền: vẫn 1.900.000.
6. **Ops:** Username: {{HOLD_FRESH.OPS.username}}; Password: {{HOLD_FRESH.OPS.password}}. Vào Giao dịch tạm giữ, mở T11, nhập “UAT J11: Duyệt riêng giao dịch.” → **Phê duyệt giao dịch / Approve transfer**. READY vẫn chưa gửi tiền.
7. **Cafe:** Username: {{HOLD_FRESH.SHOP.username}}; Password: {{HOLD_FRESH.SHOP.password}}. Làm mới lần nữa; vẫn 1.900.000, không có T11.
8. **Linh:** Username: {{HOLD_FRESH.LINH.username}}; Password: {{HOLD_FRESH.LINH.password}}. Chọn Xem ngay/View now trên thông báo duyệt hoặc Lịch sử → làm mới, tìm T11 → Xác nhận chuyển/Confirm transfer trước hạn. Nếu có cảnh báo mới thì đọc và tick xác nhận. Khi Hoàn tất, tổng/khả dụng 9.980.000, giữ 0.
9. **Cafe:** Username: {{HOLD_FRESH.SHOP.username}}; Password: {{HOLD_FRESH.SHOP.password}}. Lịch sử → Đã nhận → Làm mới dữ liệu: có T11 +20.000 từ Linh, số dư 1.920.000. Reload vẫn giữ kết quả.
10. Nhánh không gửi tùy chọn: Linh (Username: {{HOLD_FRESH.LINH.username}}; Password: {{HOLD_FRESH.LINH.password}}) tạo khoản giữ khác 20000, ghi mã riêng rồi hủy. Hoặc Ops (Username: {{HOLD_FRESH.OPS.username}}; Password: {{HOLD_FRESH.OPS.password}}) từ chối, hoặc chờ đúng hạn hiển thị. Cafe (Username: {{HOLD_FRESH.SHOP.username}}; Password: {{HOLD_FRESH.SHOP.password}}) làm mới: không có mã này và vẫn 1.920.000. Không đổi đồng hồ máy để giả lập hết hạn.

**PASS:** HOLD/READY chưa cộng tiền Cafe; chỉ khách xác nhận mới tạo biên lai và cộng đúng một lần; nhánh không gửi không cộng tiền. Ghi mã/số dư tại từng mốc.

### J-12 — Hồ sơ rủi ro theo lịch sử (workspace thử nghiệm mới)

Các checkpoint áp dụng cho seed v1.7 dưới 18 ngày tuổi: giao dịch Bình cũ nhất còn trong baseline bắt đầu 12 ngày tuổi, rồi rời cửa sổ 30 ngày. Ghi ngày seed và ngày thử. Mẫu chỉ gồm chuyển đi đã hoàn tất; tiền nhận vào không tạo baseline chuyển đi. Ngưỡng là max(2.000.000 VND, 3 lần trung vị), tối thiểu 5 mẫu. Không có nút đánh giá lại trong UI.

#### J-12A — Cùng số tiền, khác lịch sử; chưa đủ mẫu

**Context:** RISK_FRESH sạch, chỉ kiểm tra và hủy, không xác nhận khoản nào.

1. **Linh:** Username: {{RISK_FRESH.LINH.username}}; Password: {{RISK_FRESH.LINH.password}}. Chọn Chuyển tiền → **New Contact (synthetic)**, nhập 2500000 → Kiểm tra rủi ro. Thấy WARN, 5 mẫu / trung vị 300.000 / ngưỡng 2.000.000. Số dư vẫn 10.000.000. Chọn Hủy/Cancel.
2. **Bình:** Username: {{RISK_FRESH.BINH.username}}; Password: {{RISK_FRESH.BINH.password}}. Cùng người nhận và 2500000 → Kiểm tra rủi ro. Thấy ALLOW, 7 / 1.000.000 / 3.000.000. Số dư vẫn 5.000.000. Hủy.
3. Vẫn Bình, tạo 2999999 → ALLOW, hủy; tạo 3000000 → WARN, hủy. Chỉ tạo lượt mới sau khi hủy lượt trước; không nhấn xác nhận chuyển tiền.
4. **An:** Username: {{RISK_FRESH.AN.username}}; Password: {{RISK_FRESH.AN.password}}. Cùng người nhận và 2500000 → ALLOW nhưng hành vi **Chưa đủ lịch sử / Limited history**, 2 mẫu, cần ít nhất 5, trung vị 200.000 và chưa có ngưỡng. Hủy; vẫn 4.600.000.
5. **Corner Cafe:** Username: {{RISK_FRESH.SHOP.username}}; Password: {{RISK_FRESH.SHOP.password}}. Cafe chỉ có 1.900.000 nên không nhập 2.500.000 qua form vì validation số dư sẽ chặn. Tạo **20000** tới New Contact → ALLOW, Chưa đủ lịch sử, **0 mẫu**, không có trung vị/ngưỡng; hủy. Các biên lai Cafe nhận sẵn không biến thành mẫu chuyển đi.

**PASS:** Linh/Bình cùng 2.500.000 có kết quả khác đúng lịch sử; dấu bằng tại ngưỡng là WARN, thiếu mẫu được nêu rõ. Mọi số dư giữ nguyên.

#### J-12B — Khoản đã hoàn tất thay đổi baseline

**Context:** DYNAMIC_FRESH sạch, Bình 5.000.000; không dùng lại RISK_FRESH nếu đã xác nhận nhầm khoản nào. Dùng một hồ sơ, không cần hai tab.

1. **Bình:** Username: {{DYNAMIC_FRESH.BINH.username}}; Password: {{DYNAMIC_FRESH.BINH.password}}. Tạo 3200000 tới New Contact → WARN, 7 / 1.000.000 / 3.000.000. Ghi mã nháp đầu và chọn Hủy.
2. Tạo 1500000 tới **Home Parcel Service (synthetic)** → Kiểm tra rủi ro → Xác nhận chuyển tiền. Kiểm tra lịch sử Hoàn tất và số dư 3.500.000.
3. Tạo **bản nháp mới** 3200000 tới New Contact → ALLOW, 8 / 1.100.000 / 3.300.000. Ghi mã mới khác bản đã hủy. Tạo/đánh giá nháp không trừ tiền; số dư vẫn 3.500.000.
4. Xác nhận chuyển; lịch sử Hoàn tất, số dư **300.000**, giữ 0. Reload vẫn 300.000.

**PASS:** baseline đổi sau một khoản chuyển thật; không chỉnh lịch sử hoặc giả lập quyết định ở trình duyệt.

#### J-12C — ALLOW cũ không vượt qua lịch sử mới

**Context:** STALE_FRESH sạch, Bình 5.000.000. Hai tab cùng một phiên Bình, không đăng nhập thêm ở tab hai.

1. **Đăng nhập Bình một lần:** Username: {{STALE_FRESH.BINH.username}}; Password: {{STALE_FRESH.BINH.password}}. Chuyển 1500000 tới Home Parcel Service và xác nhận; số dư 3.500.000.
2. Tab một tạo 3200000 tới New Contact → ALLOW, 8 / 1.100.000 / 3.300.000. Ghi mã, giữ thẻ mở và **chưa xác nhận**.
3. Mở tab hai cùng URL/cùng hồ sơ, kiểm tra vẫn là Bình. Username: {{STALE_FRESH.BINH.username}}; Password: {{STALE_FRESH.BINH.password}} chỉ dùng nếu phiên thật sự hết hạn, không chủ động đăng nhập lại vì có thể thu hồi phiên đang thử. Chuyển 20000 tới Home Parcel Service và xác nhận; số dư **3.480.000**.
4. Về tab một, bấm Xác nhận chuyển tiền theo thẻ ALLOW cũ. Không chuyển tiền ngay: thẻ đổi WARN, 9 / 1.000.000 / 3.000.000 và yêu cầu đọc cảnh báo mới. Đây là nhánh API 409 ACKNOWLEDGEMENT_REQUIRED; giám khảo không cần mở công cụ lập trình.
5. Chưa tick cảnh báo. Vào Lịch sử đối chiếu cùng mã vẫn Bản nháp/DRAFT; tổng/khả dụng **3.480.000**, giữ **0**. Hủy nháp để kết thúc. Không có khoản 3.200.000 hoàn tất vào người nhận.

**PASS:** backend tự kiểm tra lại ở bước xác nhận; đánh giá cũ không tự chuyển tiền. Ghi mã và số dư trước/sau.

## 4. Ghi kết quả UAT

| Case | Vai trò/workspace | Build hoặc ngày test | Kết quả (PASS/FAIL/BLOCKED) | Bằng chứng đã che dữ liệu nhạy cảm | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| J-00 | | | | | |
| J-01 (demo only) | | | | | |
| J-02 | | | | | |
| J-03 | | | | | |
| J-04 | | | | | |
| J-05 | | | | | |
| J-06 | | | | | |
| J-07 | | | | | |
| J-08 | | | | | |
| J-09 | | | | | |
| J-10 | | | | | |
| J-11 | | | | | |
| J-12A | RISK_FRESH | | | | |
| J-12B | DYNAMIC_FRESH | | | | |
| J-12C | STALE_FRESH | | | | |

- **PASS:** hoàn thành đúng các bước và kết quả FE/BE mong đợi.
- **FAIL:** thao tác được nhưng kết quả khác mong đợi; ghi bước cuối cùng, trạng thái nhìn thấy và ảnh đã ẩn thông tin.
- **BLOCKED:** không thể tiếp tục vì thiếu tài khoản/workspace/ảnh mẫu, ứng dụng không tải hoặc dịch vụ cần thiết không sẵn sàng. Không chuyển BLOCKED thành PASS dựa trên source code hay test cũ.
- **N/A:** nhánh được xác nhận không áp dụng, như J-01 trên judge mode. Không dùng N/A để bỏ qua lỗi môi trường hoặc thiếu tài khoản.

## 5. Ghi chú riêng cho ban tổ chức/đội triển khai (không phải thao tác giám khảo)

- Bản Google Drive tối nay phải ghi rõ môi trường/URL/revision, trạng thái seed thực tế và ánh xạ các context ở mục 1. Batch UAT trên Neon development là dữ liệu thử riêng, không được trình bày là đã seed Cloud SQL/GCP hay là 30 workspace còn sạch dành cho giám khảo. Các batch cũ đang dùng giữ nguyên; không điền credentials cũ vào checkpoint sạch mới.
- Mỗi lần tài liệu yêu cầu đăng nhập/đổi vai phải có cả username lẫn password thật trong bản riêng. Thay tất cả ô username/password của từng context và actor từ đúng manifest đã apply, ghi context chưa cấp là BLOCKED. Không để người thử tìm mật khẩu ở bảng riêng và không tự đoán tên tài khoản.
- Cấp đúng 10 handout riêng, `judge-01.json` đến `judge-10.json`. Mỗi bộ có sáu tài khoản trong từng kịch bản. Dùng `suite.json` và bảng bên dưới để đối chiếu chỉ số. Chỉ gửi handout tương ứng và URL UAT qua kênh riêng được phê duyệt. Xem [hướng dẫn cấp tài khoản](../../Backend/README.md#judge-provisioning).
- Chọn thời điểm hết hạn bao phủ buổi chấm và khoảng đệm, rồi thông báo thời điểm đó cho giám khảo. Workspace hết hạn sẽ ngừng truy cập. Dữ liệu đủ điều kiện được dọn sau 24 giờ kể từ khi hết hạn.
- Để chạy lại từ dữ liệu gốc, tạo suite với tên batch mới và thư mục riêng mới. Khi retry thao tác cấp lại cùng batch, dùng chính thư mục manifest cũ. Tải lại trang và đăng nhập lại không đặt lại dữ liệu.
- Trước khi mở UAT, xác nhận FE và BE thuộc cùng bản v1.7, database disposable/staging đã được phê duyệt, migration đã chạy và trang đăng nhập hoạt động qua HTTPS.
- Đối chiếu [kết quả kiểm chứng](validation.md) trước khi cấp link. Nếu trang đăng nhập không có form, kiểm tra FE đang kết nối BE v1.7 và endpoint `GET /api/v1/auth/mode` trả `judge`. Với local dev, dùng cùng hostname `localhost` trong URL FE và cấu hình origin của BE.
- Đội triển khai kiểm tra nghiệp vụ tất toán hoàn tiền của Ops qua API. Giao diện UAT hỗ trợ khách theo dõi hoàn tiền.
- Dùng bộ **Giữ nhầm giao dịch** riêng cho J-05 và bộ **Chưa đủ bằng chứng** riêng cho J-07. Dùng workspace mới để chạy lại các ca đã thay đổi dữ liệu.

### Khởi động lượt UAT local dùng Neon development

Phần này dành cho người vận hành tối nay; các case phía trên chỉ bắt đầu sau khi hai tiến trình và batch mới đã được kiểm chứng. Không cần sửa file .env đang dùng cho development.

1. Mở PowerShell tại thư mục Backend của đúng branch đã merge/review. Trong **chính cửa sổ chạy backend**, đặt auth mode judge và origin, rồi khởi động:

```powershell
$env:GUARDIAN_AUTH_MODE = 'judge'
$env:PUBLIC_APP_ORIGIN = 'http://localhost:3000'
uv run uvicorn app.main:app --reload --port 8080
```

2. Dùng DATABASE_URL development hiện có qua cấu hình riêng; không dán URL/mật khẩu database vào tài liệu. Việc seed batch mới lên Neon không tự đổi auth mode: phải chạy backend với override judge ở bước 1. Không dùng override này để ghi đè môi trường GCP chưa được thiết lập.
3. Mở PowerShell thứ hai tại Frontend, chạy npm run dev; mở http://localhost:3000. Nếu dùng build production, BACKEND_ORIGIN phải trỏ đúng http://localhost:8080 từ lúc build. Dùng cùng hostname localhost, không trộn 127.0.0.1 với origin đã đặt.
4. Trước khi gửi tài khoản, kiểm tra GET http://localhost:8080/api/v1/auth/mode trả mode judge; GET http://localhost:8080/openapi.json có info.version 1.7.0. Mở trang web: phải có form username/password, không có bộ chọn actor demo. Nếu khác thì dừng và sửa tiến trình/cấu hình, không ghi PASS bằng việc manifest đã có trên đĩa.
5. Người thử chỉ mở localhost trên **máy đang chạy cả FE và BE**. Máy khác mở localhost sẽ trỏ về chính máy đó; nếu thử từ máy khác cần URL truy cập được do người vận hành cấp, cấu hình origin tương ứng và xác minh lại auth/cookie trước khi UAT.

| Bộ giám khảo | MAIN_REFUND | FALSE_POSITIVE | INSUFFICIENT_EVIDENCE |
| --- | --- | --- | --- |
| 01 | Workspace 1 | Workspace 1 | Workspace 1 |
| 02 | Workspace 2 | Workspace 2 | Workspace 2 |
| 03 | Workspace 3 | Workspace 3 | Workspace 3 |
| 04 | Workspace 4 | Workspace 4 | Workspace 4 |
| 05 | Workspace 5 | Workspace 5 | Workspace 5 |
| 06 | Workspace 6 | Workspace 6 | Workspace 6 |
| 07 | Workspace 7 | Workspace 7 | Workspace 7 |
| 08 | Workspace 8 | Workspace 8 | Workspace 8 |
| 09 | Workspace 9 | Workspace 9 | Workspace 9 |
| 10 | Workspace 10 | Workspace 10 | Workspace 10 |
