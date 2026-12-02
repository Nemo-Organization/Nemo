# Hướng dẫn sử dụng Guardian và UAT cho ban giám khảo

Sử dụng tài khoản được cấp để thử luồng Khách hàng và Vận hành trên Nemo Guardian. Mọi bước dành cho giám khảo đều thực hiện trên web. Tải lại trang để kiểm tra số dư, trạng thái giao dịch, báo cáo và thông báo đã được lưu.

> **Cảnh báo dữ liệu:** Guardian là môi trường mô phỏng. Chỉ dùng tài khoản, nội dung và ảnh thử nghiệm do ban tổ chức cấp. Không nhập thông tin ngân hàng, tin nhắn hoặc ảnh của người thật. Mỗi lần UAT có thể làm thay đổi số dư hoặc trạng thái không thể quay lại; dùng workspace riêng cho từng lượt.

## 1. Bắt đầu sử dụng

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
2. Trong môi trường chấm, nhập **Username / Tên người dùng** và **Password / Mật khẩu** do ban tổ chức cấp, rồi chọn **Sign in / Đăng nhập**.
3. Khách hàng được chuyển đến khu vực **Transfer / Chuyển tiền**; Ops được chuyển đến **Operator / Vận hành**. Nếu trang quay lại đăng nhập hoặc báo phiên hết hạn, đăng nhập lại bằng tài khoản được cấp.
4. Tải lại trang để kiểm tra phiên còn hiệu lực. Khi chuyển tài khoản, dùng **Sign out / Đăng xuất** trên thanh đầu trang rồi đăng nhập với tài khoản tiếp theo.
5. Kịch bản chấm được gắn sẵn với tài khoản. Để đổi kịch bản, đăng nhập bằng tài khoản trong mục kịch bản mới. Tải lại, đăng xuất hoặc đăng nhập lại đều giữ dữ liệu đã thay đổi. Liên hệ ban tổ chức để nhận workspace mới nếu cần chạy lại từ dữ liệu ban đầu hoặc nếu workspace đã hết hạn. Bộ chọn kịch bản chỉ xuất hiện ở môi trường demo.

### Luồng chấm chính

Bắt đầu bằng [đăng nhập và đổi ngôn ngữ](#j-00--mở-ứng-dụng-ngôn-ngữ-và-đăng-nhập). Với bộ **Lừa đảo hoàn tiền**, thử [chuyển tiền và tạm giữ](#j-02--chuyển-tiền-tới-corner-cafe-và-giao-dịch-bị-giữ), sau đó dùng Linh [gửi báo cáo](#j-03--đối-chiếu-tin-nhắnảnh-và-gửi-báo-cáo). Mở Ops cùng workspace để [xem báo cáo, truy vết và gửi thông báo](#j-04--ops-xem-báo-cáo-truy-vết-và-gửi-thông-báo-đúng-người). Cuối cùng, dùng An và Mai trong bộ đó để kiểm tra ai nhận được thông báo.

### Các khu vực Khách hàng

| Tên trên giao diện EN | Tên trên giao diện VI | Dùng để |
| --- | --- | --- |
| Transfer | Giao dịch | Tạo giao dịch, xem đánh giá rủi ro và xác nhận/hủy |
| Check suspicious message | Kiểm tra tin nhắn đáng ngờ | Dán nội dung hoặc tải ảnh để đối chiếu |
| Refunds | Hoàn tiền | Xem đơn, phí và trạng thái hoàn tiền |
| Recent transfers | Giao dịch gần đây | **Sent / Đã gửi** hiển thị giao dịch đi và thao tác tiếp theo. **Received / Đã nhận** hiển thị giao dịch đã hoàn tất vào tài khoản |
| Reports | Báo cáo | Gửi và theo dõi báo cáo đã tạo |

### Các khu vực Ops

| Tên trên giao diện EN | Tên trên giao diện VI | Dùng để |
| --- | --- | --- |
| Report queue | Hàng đợi báo cáo | Mở báo cáo khách gửi |
| Hold queue | Hàng đợi giao dịch bị giữ | Xem giao dịch cần Ops xem xét |
| Investigation | Điều tra | Xem bằng chứng, chạy điều tra hỗ trợ và đọc truy vết |
| Decision | Quyết định | Xem/tạo/thu hồi quyết định hạn chế người nhận |
| Notice | Thông báo | Xem trước người nhận trước khi phát hành cảnh báo |

## 2. Cách đọc kết quả của hệ thống

- **Available / Khả dụng** là số tiền khách có thể dùng. **On hold / Đang tạm giữ** là tiền được dành riêng cho giao dịch đang chờ; tiền này **chưa được gửi**.
- **Draft / Bản nháp** và kết quả đánh giá rủi ro không tự trừ tiền. Giao dịch chỉ thành công sau thao tác xác nhận của khách.
- **WARN / Cảnh báo** yêu cầu khách đọc cảnh báo và chủ động xác nhận. **HOLD / Tạm giữ** giữ tiền để Ops xem xét; khách có thể hủy.
- **READY / Chờ khách xác nhận lại** nghĩa là Ops đã duyệt riêng giao dịch giữ. Giao dịch vẫn chưa gửi tiền; khách phải xác nhận lại.
- Kết quả AI là gợi ý đối chiếu, không chứng nhận người gửi hợp pháp. Xem nội dung gốc, dữ kiện đơn hàng và thông tin còn thiếu.
- Một báo cáo mới không tự tạo hạn chế đối với người nhận. Ops phải xem bằng chứng và thực hiện quyết định riêng.
- Mã tham chiếu khớp giúp khoanh vùng dữ liệu, không chứng minh đối tác hoặc cá nhân nào đã làm rò rỉ thông tin.

## 3. Kịch bản UAT dành cho giám khảo

Mỗi case thực hiện trên FE, dùng nút/menu ghi trong bước. “BE mong đợi” mô tả kết quả hệ thống phải lưu và hiển thị lại; giám khảo không cần gọi API để kiểm tra. Ban tổ chức cấp workspace mới khi cần chạy lại dữ liệu đã thay đổi.

### J-00 — Mở ứng dụng, ngôn ngữ và đăng nhập

**Vai trò:** Linh hoặc Ops.

**Chuẩn bị:** Tài khoản được cấp; thử cả English và Tiếng Việt.

1. Mở URL UAT và kiểm tra trang đăng nhập có form đầy đủ.
2. Chuyển **en → vi → en** bằng nút ngôn ngữ. Kiểm tra tiêu đề, nhãn username/password và nút đăng nhập đổi ngôn ngữ.
3. Nhập sai mật khẩu **một lần**. Kiểm tra thông báo lỗi dễ hiểu, không tiết lộ tài khoản có tồn tại hay không.
4. Đăng nhập bằng mật khẩu đúng. Xác nhận vai trò được đưa tới đúng màn hình.
5. Tải lại trang. Xác nhận vẫn là cùng vai trò/workspace.
6. Chọn **Sign out / Đăng xuất**. Xác nhận trở lại form đăng nhập; thử nút Back của trình duyệt và không được tiếp tục thao tác với phiên đã đăng xuất.
7. Nếu ban tổ chức cấp phiên kiểm thử có thời hạn ngắn, để phiên hết hạn rồi tải lại. Xác nhận trang yêu cầu đăng nhập lại và đăng nhập lại vẫn mở đúng workspace.

**FE mong đợi:** form và thông báo lỗi/đang xử lý hiển thị rõ; nút đăng nhập bị khóa khi đang gửi; đổi ngôn ngữ không đổi vai trò.

**BE mong đợi:** danh tính và workspace đến từ tài khoản được cấp; tải lại giữ đúng phiên; đăng xuất thu hồi phiên để thao tác tiếp theo cần đăng nhập lại.

**Bằng chứng:** ảnh màn hình đã che username; ghi PASS/FAIL cho EN và VI riêng.

### J-01 — Demo picker và ba kịch bản (chỉ chạy ở demo mode)

**Vai trò:** Demo Khách hàng và Demo Ops.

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

**Vai trò:** Linh và Corner Cafe trong cùng workspace.

**Chuẩn bị:** workspace **Refund scam / Lừa đảo hoàn tiền** mới và hai hồ sơ trình duyệt. Mở Linh ở hồ sơ A và Corner Cafe ở hồ sơ B. Ghi số dư ban đầu của Linh **10.000.000 VND**, quán **1.900.000 VND**.

1. Vào **Transfer / Giao dịch**. Chọn **Corner Cafe (synthetic)**, nhập **20.000 VND** rồi chọn nút kiểm tra rủi ro.
2. Đọc thẻ **Risk assessment / Đánh giá rủi ro**. Chọn **Confirm transfer / Xác nhận chuyển** khi không có cảnh báo cần xác nhận thêm.
3. Trong **Recent transfers / Giao dịch gần đây → Sent / Đã gửi**, tìm giao dịch thành công, ghi **Transfer ID / Mã giao dịch** và kiểm tra Linh còn **9.980.000 VND** khả dụng.
4. Ở hồ sơ B, mở **Recent transfers / Giao dịch gần đây → Received / Đã nhận** và chọn **Refresh balance and history / Làm mới số dư và lịch sử**. Quán có **1.920.000 VND** và một biên lai mới **20.000 VND** từ Linh với **đúng mã giao dịch** ở bước 3. Tải lại cả hai hồ sơ và đối chiếu lại số dư và mã.
5. Ở hồ sơ A, tạo giao dịch khác **20.000 VND** tới **Fast Refund Support (synthetic)**. Kiểm tra rủi ro, đọc cảnh báo và xác nhận tạm giữ.
6. Kiểm tra thẻ giao dịch cho biết tiền đang chờ xem xét. Linh có **9.960.000 VND** khả dụng và **20.000 VND** tạm giữ. Nhánh này dùng một người nhận khác với quán.
7. Chọn **Cancel hold / Hủy lệnh tạm giữ**. Mở lại lịch sử và xác nhận trạng thái đã hủy, số tiền tạm giữ trở về 0 và khả dụng trở lại **9.980.000 VND**.

**FE mong đợi:** trạng thái và số dư cập nhật sau mỗi thao tác; không hiện biên lai “hoàn tất” cho giao dịch HOLD.

**BE mong đợi:** thanh toán thường ghi nhận một lần; HOLD chỉ reserve tiền; hủy giải phóng đúng một lần, không có khoản ghi nợ.

**Bằng chứng:** số dư trước/sau của cả hai vai và hai ảnh đã che thông tin tài khoản, có cùng mã giao dịch để đối chiếu.

### J-03 — Đối chiếu tin nhắn/ảnh và gửi báo cáo

**Vai trò:** Linh.

**Chuẩn bị:** workspace MAIN_REFUND mới; nội dung hoặc ảnh mẫu do ban tổ chức cấp. Không dùng tin nhắn thật.

1. Mở **Check suspicious message / Kiểm tra tin nhắn đáng ngờ**.
2. Dán nội dung mẫu: “Chi ung giup em 20k phi thu hoi, ben kho moi tra 500k don SHOP-4502. Ma tra soat A-017.”
3. Nếu có ảnh mẫu, chạy thêm một lượt bằng cách tải ảnh PNG/JPG/WebP dưới 5 MB có cùng nội dung. Không dùng cả ảnh và tin nhắn thật của cá nhân.
4. Chọn giao dịch liên quan nếu có và chọn đơn **SHOP-4502**. Chọn **Analyze with AI / Phân tích bằng AI**.
5. Đọc **Analysis result / Kết quả phân tích**: yêu cầu được trích xuất, trích dẫn gốc, thông tin đơn/hoàn tiền, phí được xác minh và các điểm chưa rõ.
6. Fixture MAIN_REFUND có khoản hoàn **500.000 VND**, phí thu hồi được xác minh **0 VND**. Kiểm tra hệ thống không biến phí chưa biết thành 0 và không nói người gửi đã được xác minh an toàn.
7. Nếu đủ căn cứ, kiểm tra hệ thống nêu mâu thuẫn giữa yêu cầu đóng phí và phí chính thức 0 VND. Nếu AI báo chưa đủ căn cứ hoặc lỗi, ghi đúng kết quả quan sát; không ép hệ thống kết luận.
8. Chọn tạo báo cáo từ bằng chứng, chọn **Fast Refund Support (synthetic)** rồi nhập mô tả mẫu “Có yêu cầu đóng phí để nhận hoàn tiền. Mã trong tin nhắn là A-017.” Sau đó chọn **Submit report / Gửi báo cáo**.
9. Mở **Reports / Báo cáo** và xác nhận báo cáo xuất hiện với trạng thái đã tiếp nhận.

**FE mong đợi:** loading, lỗi/quá hạn và kết quả phân tích được phân biệt; có thể mở lại bằng chứng; nút gửi báo cáo hoạt động sau kết quả.

**BE mong đợi:** thông tin số tiền/phí lấy từ dữ liệu fixture; báo cáo được lưu trong workspace của Linh; AI không tự tạo hạn chế và không tự gửi tiền.

**Bằng chứng:** ảnh phần kết quả đã che nội dung nhạy cảm; ghi rõ test text hay image. Nếu không có ảnh mẫu, đánh dấu nhánh image BLOCKED, không thay bằng ảnh khác.

### J-04 — Ops xem báo cáo, truy vết và gửi thông báo đúng người

**Vai trò:** Ops, sau đó An và Mai cùng workspace với Linh.

**Chuẩn bị:** hoàn thành J-03 với mã **A-017** trong mô tả báo cáo. Nếu mở nhiều vai cùng lúc, dùng các hồ sơ trình duyệt riêng.

1. Đăng nhập Ops và mở **Report queue / Hàng đợi báo cáo**. Mở báo cáo Linh vừa gửi.
2. Trong **Investigation / Điều tra**, đọc phần **Source evidence / Bằng chứng gốc** trước. Chọn **Investigate with AI / Điều tra bằng AI** và chờ kết quả hoàn tất.
3. Đọc **Reference trace / Truy vết mã** cùng các nguồn và giới hạn của kết quả. **A-017** khớp lô **Refund-support batch A (synthetic)**, với một sự kiện đọc dữ liệu. Dùng kết quả để xác định phạm vi xem xét.
4. Chọn **Resolve / Đánh dấu đã xử lý** và nhập lý do. Báo cáo phải ở trạng thái đã xử lý thì mới phát hành được thông báo.
5. Mở **Notice / Thông báo**. Xem trước danh sách người nhận trước khi phát hành.
6. Phát hành thông báo phòng ngừa một lần. Đăng xuất Ops.
7. Đăng nhập **An** trong cùng workspace. Mở cảnh báo/thông báo và xác nhận An nhận được thông báo.
8. Đăng nhập **Mai** trong cùng workspace. Mở cùng khu vực và xác nhận Mai không nhận thông báo vì nằm ngoài phạm vi lô dữ liệu.

**FE mong đợi:** Ops nhìn thấy đúng báo cáo; có thể mở Investigation/Decision/Notice; nội dung thông báo và người nhận được xem trước; An có thông báo còn Mai không.

**BE mong đợi:** dữ liệu báo cáo, truy vết và audience được giới hạn trong workspace; chỉ người thuộc lô được chứng minh mới nhận; phát hành lặp không nhân đôi thông báo.

**Bằng chứng:** ảnh hàng đợi, kết quả trace/audience và màn hình An/Mai; che thông tin tài khoản.

### J-05 — HOLD bị tạo nhầm: hủy hoặc đưa sang READY

**Vai trò:** Khách hàng và Ops.

**Chuẩn bị:** workspace **Mistaken hold / Giữ nhầm giao dịch** riêng; dùng hai giao dịch hoặc hai workspace sạch.

1. Khách hàng tạo hai giao dịch tới **Real Shop Official Store (synthetic)** và xác nhận giữ cả hai trước khi Ops thu hồi hạn chế. Tạo giao dịch giữ thứ ba ngay lúc này nếu chạy nhánh từ chối. Xác nhận tiền ở trạng thái chờ xem xét.
2. Ops vào **Hold queue / Hàng đợi giao dịch bị giữ**, mở giao dịch. Đọc bằng chứng và lịch sử hạn chế trước khi quyết định.
3. Trong **Decision / Quyết định**, thu hồi hạn chế nhầm với lý do rõ ràng. Trở lại tài khoản khách và tải lại giao dịch.
4. Xác nhận việc thu hồi hạn chế **không tự gửi tiền**.
5. **Nhánh hủy:** khách chọn **Cancel hold / Hủy lệnh tạm giữ**; xác nhận số dư khả dụng được trả lại.
6. **Nhánh duyệt:** trên giao dịch giữ thứ hai, Ops nhập lý do rồi chọn **Approve transfer / Duyệt giao dịch**.
7. Khách tải lại **Recent transfers / Giao dịch gần đây**, tìm giao dịch đang chờ xác nhận lại, đọc ghi chú Ops rồi chọn **Confirm transfer / Xác nhận chuyển** hoặc hủy.
8. Nếu có thêm một giao dịch đang giữ, Ops nhập lý do rồi chọn **Reject transfer / Từ chối giao dịch**. Khách kiểm tra trạng thái đã từ chối và số tiền trở về số dư khả dụng.

**FE mong đợi:** Ops thấy đúng khách/người nhận/số tiền/hạn xử lý; READY hiển thị “chờ khách xác nhận lại”; khách có quyền xác nhận hoặc hủy.

**BE mong đợi:** thu hồi hạn chế không tự hoàn tất giao dịch; Ops duyệt chỉ đổi trạng thái sang READY, giữ nguyên khoản tiền và hạn ban đầu; chỉ lần xác nhận mới của khách mới ghi nợ. Nếu phát sinh hạn chế mới, hệ thống phải giữ lại để xem xét.

**Bằng chứng:** status HOLD → READY → SUCCEEDED (nếu xác nhận), hoặc CANCELED; số dư/tiền giữ trước và sau.

**Đối chiếu phía người nhận:** chạy [J-11](#j-11--kiểm-tra-phía-người-nhận-khi-hold-và-ready) để kiểm tra số dư và lịch sử của một tài khoản người nhận đăng nhập được.

### J-06 — Cảnh báo giao dịch bất thường (WARN)

**Vai trò:** Linh.

**Chuẩn bị:** workspace MAIN_REFUND sạch có lịch sử giao dịch đủ; người nhận mới không có hạn chế; số dư khả dụng đủ.

1. Trong **Transfer / Giao dịch**, tạo giao dịch **8.000.000 VND** tới người nhận mới, không bị hạn chế.
2. Chọn **Assess risk / Kiểm tra rủi ro** và đọc cả **Behavioral warnings / Cảnh báo về hành vi** lẫn **Recipient warnings / Cảnh báo về người nhận**.
3. Nếu có WARN, đọc nội dung; đánh dấu ô xác nhận đã đọc cảnh báo rồi mới chọn **Confirm transfer / Xác nhận chuyển**.
4. Mở lịch sử và kiểm tra trạng thái; không gọi người nhận là lừa đảo chỉ vì số tiền bất thường.

**FE mong đợi:** cảnh báo giải thích điều cần kiểm tra và yêu cầu khách chủ động xác nhận; không tự xác nhận thay người dùng.

**BE mong đợi:** cảnh báo hành vi tách biệt với hạn chế người nhận; giao dịch chỉ thành công một lần sau xác nhận hợp lệ. Không hiển thị “người nhận an toàn” khi không có cảnh báo.

### J-07 — Thiếu bằng chứng, phí chưa biết và mã không truy được

**Vai trò:** Linh và Ops.

**Chuẩn bị:** workspace **Insufficient evidence / Chưa đủ bằng chứng** riêng; dùng ảnh mẫu/case card do ban tổ chức cấp.

1. Linh chọn đơn **SHOP-4502**, nơi phí trả hàng không được xác minh; gửi nội dung mẫu yêu cầu đóng phí và chạy phân tích.
2. Kiểm tra giao diện ghi phí “chưa có dữ liệu/không ghi nhận”, không ghi là 0.
3. Chạy case ảnh bị cắt chỉ còn mã **A-0**; tạo báo cáo.
4. Ops mở báo cáo, xem kết quả truy vết. Chạy tiếp case mã **Z-552** trong workspace/case được cấp.
5. Kiểm tra phần Notice không suy ra người nhận hoặc đối tác khi không có lô phù hợp.

**FE mong đợi:** kết quả “chưa đủ cơ sở” hiển thị khác với “nhất quán”; khách vẫn có thể hủy/gửi báo cáo.

**BE mong đợi:** phí NULL được giữ là chưa biết; A-0 cho kết quả không có mã tham chiếu, Z-552 không khớp dữ liệu phát hành; không tạo audience thông báo từ suy đoán.

### J-08 — Cách ly workspace

**Vai trò:** hai nhóm tài khoản, mỗi nhóm có Linh và Ops.

**Chuẩn bị:** ban tổ chức cấp hai workspace độc lập; hai browser profile.

1. Trong profile A, Linh tạo một báo cáo thử nghiệm. Đăng nhập Ops của workspace A và xác nhận báo cáo xuất hiện trong hàng đợi.
2. Trong profile B, đăng nhập Ops của workspace B và mở cùng **Report queue / Hàng đợi báo cáo**.
3. So sánh bằng nội dung/kịch bản hiển thị; không chia sẻ URL nội bộ hoặc ID giữa hai profile.
4. Lặp lại với lịch sử giao dịch và thông báo của An/Mai nếu thời gian cho phép.
5. Sau J-02, đăng nhập Corner Cafe của bộ khác hoặc của một mục kịch bản khác. Mở **Received / Đã nhận** và xác nhận giao dịch 20.000 VND ở J-02 vắng mặt. Nếu workspace đối chiếu còn mới, số dư quán vẫn là **1.900.000 VND**.

**FE mong đợi:** mỗi tài khoản chỉ thấy dữ liệu workspace của mình; đăng xuất/chuyển profile không mang dữ liệu cũ sang màn hình mới.

**BE mong đợi:** báo cáo ở A không xuất hiện ở B; các thao tác/hàng đợi/thông báo không trộn dữ liệu giữa hai nhóm.

### J-09 — Đổi EN/VI và trạng thái chờ/lỗi

**Vai trò:** Linh và Ops.

1. Chuyển ngôn ngữ ở thanh đầu trang khi đã đăng nhập.
2. Mở lần lượt trang Transfer, Check suspicious message, Reports, Report queue, Hold queue và Notice.
3. Chạy một phân tích mẫu hợp lệ để thấy trạng thái chờ; nếu model thử nghiệm bị cố ý tắt, ghi nhận trạng thái lỗi/chưa kết luận thay vì tự chạy lại liên tục.
4. Mở lại một kết quả/báo cáo cũ sau khi đổi ngôn ngữ.

**FE mong đợi:** nhãn/validation/loading/error đổi ngôn ngữ nhất quán; mã, trích dẫn gốc và dữ liệu được lưu không bị dịch hoặc thay đổi.

**BE mong đợi:** đổi locale chỉ đổi cách hiển thị/yêu cầu ngôn ngữ cho phần văn bản mới; không tạo lại giao dịch, báo cáo hoặc gọi phân tích mới khi chỉ mở kết quả cũ.

### J-10 — Chuyển tiền giữa hai khách hàng

**Vai trò:** Linh và An trong cùng workspace. Dùng một lượt mới để đối chiếu đúng số dư bên dưới.

1. Đăng nhập Linh và An ở hai hồ sơ. Xác nhận Linh có **10.000.000 VND**, An có **4.600.000 VND**.
2. Trong bộ chọn người nhận của Linh, chọn **An demo wallet**. Kiểm tra ví của Linh vắng mặt. Xác nhận chuyển **20.000 VND** cho An.
3. Linh còn **9.980.000 VND**. Mở **Sent / Đã gửi** và ghi **Transfer ID / Mã giao dịch**.
4. An làm mới số dư và lịch sử. Kiểm tra **4.620.000 VND** và biên lai **20.000 VND** từ Linh trong **Received / Đã nhận** với cùng mã giao dịch. Biên lai của An chỉ để xem, không có thao tác xác nhận, hủy hoặc mở bằng chứng của Linh.

Để so sánh rủi ro theo lịch sử và kiểm tra rủi ro sau giao dịch, xem [J-12](#j-12--hồ-sơ-rủi-ro-theo-lịch-sử-workspace-thử-nghiệm-mới).

### J-11 — Kiểm tra phía người nhận khi HOLD và READY

**Vai trò:** Linh, Corner Cafe và Ops. Dùng workspace kiểm thử mới vì ca này thêm hạn chế cho quán.

1. Linh gửi một báo cáo thử nghiệm về Corner Cafe. Ops xử lý báo cáo, đánh dấu đã giải quyết và dùng nó làm bằng chứng để tạo hạn chế **HOLD** cho quán. Ghi số dư ban đầu của Linh **10.000.000 VND** và Corner Cafe **1.900.000 VND**.
2. Linh tạo giao dịch **20.000 VND** cho quán và xác nhận để tạm giữ. Ghi mã giao dịch bên **Sent / Đã gửi**. Linh có **9.980.000 VND** khả dụng và **20.000 VND** đang giữ. Corner Cafe làm mới và xác nhận vẫn có **1.900.000 VND**, chưa có mã này bên **Received / Đã nhận**.
3. Ops duyệt giao dịch sang **READY**. Linh kiểm tra trạng thái chờ xác nhận lại và tiền vẫn đang giữ. Corner Cafe làm mới và đối chiếu lại số dư **1.900.000 VND**, chưa có biên lai mang mã này.
4. Linh xác nhận lại trong thời hạn hiển thị. Tiền đang giữ về 0 và khả dụng vẫn là **9.980.000 VND**. Corner Cafe làm mới, thấy **1.920.000 VND** và đúng mã giao dịch dưới **Received / Đã nhận**.
5. Với một giao dịch giữ khác, thử hủy, Ops từ chối hoặc chờ quá thời hạn đang hiển thị. Sau khi làm mới, tiền đang giữ của Linh trở về 0, số dư quán giữ nguyên và mã giao dịch đó vắng mặt bên **Received / Đã nhận**.

### J-12 — Hồ sơ rủi ro theo lịch sử (workspace thử nghiệm mới)

Dùng workspace MAIN_REFUND mới và người nhận không bị hạn chế **New Contact (synthetic)**; không dùng 30 workspace dành cho giám khảo để thử giao dịch. Ghi thời điểm tạo workspace và thời điểm đánh giá. Các mốc dưới đây áp dụng trước khi lịch sử 12 ngày tuổi của Bình vượt cửa sổ 30 ngày, tức dưới 18 ngày sau khi tạo; tạo batch mới cho lần thử muộn hơn. Quy tắc dùng thời gian tạo của giao dịch đã hoàn tất, tối thiểu 5 mẫu và ngưỡng lớn hơn giữa 2.000.000 VND và 3 lần trung vị.

| Vai trò / trạng thái | Số tiền | Mẫu / trung vị / ngưỡng (VND) | Kết quả | Số dư trước → sau đánh giá |
| --- | ---: | --- | --- | --- |
| Linh, mới | 2.500.000 | 5 / 300.000 / 2.000.000 | WARN | 10.000.000 → 10.000.000 |
| Bình, mới | 2.500.000 | 7 / 1.000.000 / 3.000.000 | ALLOW | 5.000.000 → 5.000.000 |
| Bình, mới | 2.999.999 / 3.000.000 | 7 / 1.000.000 / 3.000.000 | ALLOW / WARN | 5.000.000 → 5.000.000 |
| An, mới | 2.500.000 | 2 / 200.000 / chưa đủ mẫu | ALLOW, thiếu lịch sử | 4.600.000 → 4.600.000 |
| Corner Cafe, mới | 2.500.000 | 0 / không có / chưa đủ mẫu | ALLOW, thiếu lịch sử | 1.900.000 → 1.900.000 |

Để kiểm tra ảnh hưởng của lịch sử mới, đăng nhập Bình trên workspace thử nghiệm mới. Tạo bản nháp 3.200.000 VND tới New Contact và thấy WARN (7 / 1.000.000 / 3.000.000), rồi **Hủy** bản nháp. Chuyển thực sự 1.500.000 VND tới Home Parcel Service; số dư Bình 5.000.000 → 3.500.000. Tạo bản nháp mới 3.200.000 VND tới New Contact: kết quả ALLOW với 8 mẫu / trung vị 1.100.000 / ngưỡng 3.300.000. Đây là mã giao dịch mới; tạo và kiểm tra bản nháp không ghi tiền. Xác nhận bản nháp thì số dư 3.500.000 → 300.000. Giao diện không có nút đánh giá lại; backend luôn tự kiểm tra dữ liệu hiện tại khi xác nhận chuyển.

Dùng workspace thử nghiệm mới khác để kiểm tra ALLOW cũ. Đăng nhập Bình một lần, mở hai tab trong cùng phiên trình duyệt. Chuyển 1.500.000 VND tới Home Parcel Service, rồi ở tab một tạo bản nháp 3.200.000 VND tới New Contact (ALLOW, 8 / 1.100.000 / 3.300.000). Ở tab hai chuyển tiếp 20.000 VND tới Home Parcel Service: số dư 3.500.000 → 3.480.000. Trở lại tab một và xác nhận bản nháp theo đánh giá cũ: API trả 409 `ACKNOWLEDGEMENT_REQUIRED`, giao diện hiển thị WARN mới (9 / 1.000.000 / 3.000.000) và yêu cầu đọc lại cảnh báo; bản nháp vẫn DRAFT, không giữ hoặc chuyển tiền, số dư vẫn 3.480.000. Ghi mã bản nháp, đánh giá và số bút toán trước/sau để đối chiếu.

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
| J-12 | | | | | |

- **PASS:** hoàn thành đúng các bước và kết quả FE/BE mong đợi.
- **FAIL:** thao tác được nhưng kết quả khác mong đợi; ghi bước cuối cùng, trạng thái nhìn thấy và ảnh đã ẩn thông tin.
- **BLOCKED:** không thể tiếp tục vì thiếu tài khoản/workspace/ảnh mẫu, ứng dụng không tải hoặc dịch vụ cần thiết không sẵn sàng. Không chuyển BLOCKED thành PASS dựa trên source code hay test cũ.

## 5. Ghi chú riêng cho ban tổ chức/đội triển khai (không phải thao tác giám khảo)

- Cấp đúng 10 handout riêng, `judge-01.json` đến `judge-10.json`. Mỗi bộ có sáu tài khoản trong từng kịch bản. Dùng `suite.json` và bảng bên dưới để đối chiếu chỉ số. Chỉ gửi handout tương ứng và URL UAT qua kênh riêng được phê duyệt. Xem [hướng dẫn cấp tài khoản](../../Backend/README.md#judge-provisioning).
- Chọn thời điểm hết hạn bao phủ buổi chấm và khoảng đệm, rồi thông báo thời điểm đó cho giám khảo. Workspace hết hạn sẽ ngừng truy cập. Dữ liệu đủ điều kiện được dọn sau 24 giờ kể từ khi hết hạn.
- Để chạy lại từ dữ liệu gốc, tạo suite với tên batch mới và thư mục riêng mới. Khi retry thao tác cấp lại cùng batch, dùng chính thư mục manifest cũ. Tải lại trang và đăng nhập lại không đặt lại dữ liệu.
- Trước khi mở UAT, xác nhận FE và BE thuộc cùng bản v1.7, database disposable/staging đã được phê duyệt, migration đã chạy và trang đăng nhập hoạt động qua HTTPS.
- Đối chiếu [kết quả kiểm chứng](validation.md) trước khi cấp link. Nếu trang đăng nhập không có form, kiểm tra FE đang kết nối BE v1.7 và endpoint `GET /api/v1/auth/mode` trả `judge`. Với local dev, dùng cùng hostname `localhost` trong URL FE và cấu hình origin của BE.
- Đội triển khai kiểm tra nghiệp vụ tất toán hoàn tiền của Ops qua API. Giao diện UAT hỗ trợ khách theo dõi hoàn tiền.
- Dùng bộ **Giữ nhầm giao dịch** riêng cho J-05 và bộ **Chưa đủ bằng chứng** riêng cho J-07. Dùng workspace mới để chạy lại các ca đã thay đổi dữ liệu.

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
