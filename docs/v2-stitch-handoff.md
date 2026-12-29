# Mạch Nội Dung · Thiết kế lại V2

[Project Stitch riêng tư](https://stitch.withgoogle.com/projects/8843937009140540171) · [Bộ màn hình và storyboard](../.stitch/index.html) · [Hệ thống thị giác](../.stitch/DESIGN.md). Phương án A đã được duyệt và áp dụng vào V2. Tên, bài đăng và số liệu trong Stitch là minh họa.

## Điều hướng đang triển khai

Dashboard báo cáo có ba mục Khám phá, Bài cần xử lý và Nguồn theo dõi. Công cụ giả lập phát bài từ Drive mở trực tiếp tại `/simulation`. Các frame và phương án bên dưới lưu cấu trúc tại thời điểm thiết kế, khi công cụ này mang tên Phòng thử.

## Hai cấu trúc đã cân nhắc

| Phương án | Sitemap và điều hướng | Xu hướng creator | Rà soát bài | Giả lập Drive |
| --- | --- | --- | --- | --- |
| **A · Danh bạ và không gian tác vụ** | `/` Khám phá → Hồ sơ; Bài cần xử lý → Rà soát, Đang xử lý, Hàng đợi, Kết quả; Nguồn theo dõi → Cấu hình, Lượt thu; Phòng thử → Tạo phiên, Theo dõi phiên. Bốn lối vào cấp cao. | Khám phá → mở hồ sơ → chọn tháng/chủ đề. Bài nguồn xuất hiện cạnh biểu đồ. | Bài cần xử lý → chọn dòng, mở chi tiết cạnh danh sách. | Phòng thử → Phiên mới → chọn Drive và creator, xác nhận phát → Theo dõi phiên. |
| **B · Trung tâm công việc** | `/` Hàng việc cá nhân → mục cần chú ý và tác vụ gần đây; Kho nội dung → tìm và lọc → Hồ sơ creator; Quản lý thu → Nguồn, Lịch sử lượt, Thử nghiệm → Phiên. Lối tắt ở trang đầu dựa trên tác vụ gần đây. | Hàng việc → Kho nội dung → lọc theo creator → mở hồ sơ → chọn tháng/chủ đề. | Hàng việc → bấm trực tiếp một mục gần đây → trang chi tiết; mở danh sách hàng việc để duyệt toàn bộ. | Hàng việc → Quản lý thu → Thử nghiệm → Phiên mới → cấu hình và phát. |

**Chọn A.** Trên đường đi mặc định, A bớt hai điểm chuyển cho người tìm xu hướng và hai điểm chuyển cho người mở phiên thử, trong khi B mở nhanh hơn một bài đã hiện sẵn trên trang đầu. A giữ rà soát một chạm từ điều hướng và tìm được mọi bài trong cùng một danh sách. Người xem hồ sơ có thể bắt đầu tại danh bạ; người vận hành có lối trực tiếp từ mọi trang đến rà soát, nguồn và phòng thử. B phù hợp hơn nếu một người dành phần lớn thời gian giải quyết các mục mới nhất trong hàng việc.

```text
Khám phá                     Bài cần xử lý            Nguồn theo dõi             Phòng thử
  └─ Hồ sơ creator            ├─ Rà soát               ├─ Theo dõi nguồn mới      ├─ Tạo phiên
     ├─ Xu hướng + bài nguồn   │  └─ Chi tiết bài       ├─ Cấu hình nguồn          │  ├─ Lượt Drive + creator
     ├─ Cây và danh sách bài   │     └─ Gán theo cây    └─ Lượt thu và lỗi         │  └─ Policy + khởi chạy
     └─ Phạm vi phiên dữ liệu  ├─ Đang xử lý                                       └─ Theo dõi phiên
                               ├─ Hàng đợi
                               └─ Kết quả
```

Desktop dùng điều hướng cấp cao có nhãn. Mobile dùng bốn mục Khám phá, Xử lý, Nguồn và Phòng thử. Trạng thái chi tiết bám theo định danh bài và lượt xử lý để hỗ trợ liên kết trực tiếp và nút Quay lại. Tại mobile, chi tiết là một màn hình con toàn chiều ngang, giữ bộ lọc và vị trí danh sách khi quay lại.

So với bản hiện tại, điểm vào chuyển từ tình trạng hệ thống sang tìm creator. Công việc toàn hệ thống và quản lý lịch nguồn có hai đích riêng từ điều hướng chính. Hồ sơ đặt biến động theo tháng và bài nguồn trong cùng vùng xem. Chi tiết rà soát trên desktop giữ dòng đã chọn cạnh bằng chứng và ô gán nhãn. Phòng thử có điểm vào ngay từ điều hướng và hai màn hình cho tạo phiên, theo dõi phiên.

## Đối chiếu chức năng

| Vị trí cũ | Vị trí sau thiết kế | Hành vi và lý do |
| --- | --- | --- |
| Tổng quan hệ thống | Bài cần xử lý | Bỏ trang Tổng quan riêng. Tóm tắt toàn hệ thống nằm cùng danh sách Đang xử lý, Hàng đợi và Kết quả. Tách tải/lỗi tải bằng trạng thái từng vùng. |
| Creator theo dõi và màn hình hồ sơ | Khám phá → Hồ sơ creator | Danh bạ thay trang mặc định. Hồ sơ đặt biểu đồ cạnh bài nguồn theo tháng, có cây chủ đề, lọc, phiên dữ liệu, kết quả hiện hành và liên kết ra bài gốc. |
| Vận hành → Bài cần kiểm tra | Bài cần xử lý → Rà soát | Tạo lối vào cấp cao cho việc hằng ngày. Chi tiết mở cạnh danh sách trên desktop. Giữ xem đúng bài/lượt, phân loại lại từng bài, phân loại lại toàn bộ và gán nhiều nhánh theo cấp. |
| Vận hành → Nguồn và lịch sử | Nguồn theo dõi | Tách hành vi quản lý lịch thu khỏi hàng đợi phân loại. Giữ thêm, cấu hình lịch/số bài/model, tạm ngừng, xóa theo dõi, lượt gần nhất, lỗi và hồ sơ lịch sử. |
| `/streaming` | Bài cần xử lý, mục Chỉ số streaming | Gộp trạng thái pipeline, backlog, độ trễ và profile theo ngày vào khu vận hành. Chỉ số kỹ thuật mở theo nhu cầu. |
| `/simulation` | Phòng thử | Tách tạo phiên khỏi theo dõi phiên. Chọn lượt Drive trước, chọn creator theo nền tảng và ID trước khi áp giới hạn, có nhịp phát, chế độ liên tục, policy và lịch sử phiên. Tạm dừng, tiếp tục hoặc dừng gửi thêm. |
| Chi tiết bài từ hồ sơ hoặc lịch sử | Chi tiết bài theo ngữ cảnh | Dùng cùng bố cục tiêu đề, phiên, nhãn và bằng chứng. Chỉ hiện thao tác hợp điều kiện từ API của từng ngữ cảnh. |

Form đăng ký nguồn giữ các tùy chọn tìm tài khoản liên quan, STT, OCR và dự phòng mô hình. Khung nguồn hiện hữu có thể đổi mô hình, tạm ngừng và xóa bằng API hiện có. Nếu duyệt cho sửa chu kỳ, số bài mỗi lượt hoặc policy media trong khung này, cần bổ sung API cập nhật cấu hình. Hiện PATCH nguồn chỉ nhận `enabled`, còn POST cùng URL đang hoạt động trả cấu hình cũ. Giai đoạn dùng API hiện có hiển thị lịch và policy media của nguồn đã đăng ký dưới dạng chỉ đọc.

## Chỉ dẫn thị giác và dữ liệu

- Dấu hiệu nhận diện là sợi biểu đồ chạy qua các mốc thời gian, gắn tháng đang chọn với tiêu đề bài nguồn. Hồ sơ dùng bố cục bài phân tích có chú giải. Rà soát dùng danh sách và chi tiết cạnh nhau. Nguồn dùng bảng hồ sơ, Phòng thử dùng bước theo tiến trình. Dùng một bộ icon nét mảnh và nhãn chữ cho hành động.
- Định hướng triển khai dùng nền giấy sáng `#F7F5EF`, chữ `#192822`, xanh thông `#174B3D` cho hành động chính, xanh dương `#285C85` cho chuỗi phụ, nâu cam `#9A4C22` cho cần rà soát, đỏ đậm `#A12A3D` cho lỗi. Dùng Be Vietnam Pro cho giao diện tiếng Việt và chữ số tabular cho chỉ số. Lưới desktop 12 cột, khoảng trống theo bước 4/8/16/24/32, góc 8 px. Dùng nét/điểm và nhãn để phân biệt chuỗi bên cạnh màu. Kiểm tra WCAG AA khi triển khai.
- Tỷ trọng từng nhóm là số bài gốc có nhãn nhóm chia cho số bài đã phân loại trong tháng, theo ngày đăng giờ Việt Nam và phân vùng taxonomy/model. Một bài có thể góp cho nhiều nhóm và chỉ đếm một lần trong mỗi nhóm. Do đó biểu đồ đường độc lập, không dùng chồng đến 100%. Tháng không có mẫu số hiện điểm khuyết. Chênh lệch là điểm phần trăm so với tháng liền trước có dữ liệu. Ẩm thực và đồ uống tháng 12 minh họa 12/30 = 40%, tháng 11 là 30%.
- Cần rà soát là trạng thái kết quả phân loại. Bài lỗi là lỗi xử lý. Đã xử lý xong có thể trả Cần rà soát, Thiếu thông tin hoặc Ngoài cây. Hàng đợi có thể gồm bài chưa vào Spark và công việc xếp hàng theo cách đếm API. Giữ nguyên tên và nguồn của số liệu. Chờ ghi kết quả hiển thị riêng trong chi tiết công việc. Phiên Drive phân biệt số bài phát vào pipeline và số bài đã xử lý.
- Khi triển khai, lấy danh sách mô hình từ API classifier và tên topic outbox từ API streaming. Một vài nhãn và điểm số trên frame minh họa là dữ liệu mẫu. Bộ chọn nguồn hiện có hai backend `trained` và `ollama`. Hồ sơ dùng tên checkpoint từ phiên bản kết quả và bảng bài không cần cột độ tin cậy.
- Desktop cho phép danh sách dày vừa phải và cột hành động ổn định. Ở 390 px, mỗi mục là một hàng hai tầng, cột phụ nằm trong chi tiết. Biểu đồ giữ trục 0–100%, mốc ngắn T9–T12 và có bảng tỷ trọng bằng chữ. Vùng chạm tối thiểu 44 px, không yêu cầu rê chuột để thấy giá trị hay hành động. Khi zoom 200%, hàng có thể xuống dòng.
- Trạng thái tải lần đầu dùng skeleton đúng kích thước và nhãn tải. Làm mới giữ dữ liệu đang xem và đánh dấu thời điểm cập nhật. Rỗng cho biết do bộ lọc hay nguồn chưa có dữ liệu. Lỗi hiển thị cạnh vùng chịu ảnh hưởng với nút Thử lại. Gán nhãn thành công xác nhận ngay tại chi tiết. Phiên thử có trạng thái Drive không khả dụng và lượt có danh sách creator rỗng riêng.

## Storyboard chuyển động

| Frame đầu | Frame chuyển | Frame kết thúc |
| --- | --- | --- |
| **R1** Dòng Ba món cơm nhà với nấm nhận focus trong Rà soát. | **R2** Dòng giữ dấu chọn, vùng chi tiết nhận tiêu đề và khung tải đúng kích thước. | **R3** Hiện bằng chứng và form gán. Đóng chi tiết trả focus về dòng và giữ khoảng cách của dòng đến mép vùng cuộn. |
| **H1** Tháng 11 đang chọn, 30%, bài nguồn tháng 11. | **H2** Chỉ dấu dịch sang tháng 12, trục và các vùng dữ liệu giữ nguyên kích thước. | **H3** Hiện 40%, 12/30 và danh sách bài tháng 12. Nhãn thay đổi một lần khi dữ liệu mới đã sẵn sàng. |
| **Q1** Một bài ở Đang xử lý, bước Phân loại, còn 19 bài chờ. | **Q2** Lần làm mới cập nhật bước và thông báo số mục đã đổi. | **Q3** Bài xuất hiện trong Kết quả theo lọc hiện hành. Danh sách đang xem giữ điểm neo, tab không tự đổi. |
| **G1** Form có người gán và đường dẫn hợp lệ. | **G2** Nút Đang lưu giữ chiều rộng, hạn chế gửi trùng. | **G3** 201 hiện Gán thủ công và link lịch sử AI. **G4** Lỗi có thể thử lại giữ nội dung nhập. 409 giải thích dữ liệu đã đổi và cho tải lại, 422 đưa focus đến lỗi nhập đầu tiên. |
| **P1** Form Drive hoàn tất hoặc phiên đang phát. | **P2** Đang khởi chạy hoặc Đang gửi yêu cầu tạm dừng, các số cũ giữ nguyên. | **P3** Trạng thái do API xác nhận, giữ điều khiển tại chỗ. **P4** Lỗi tải Drive cho tải lại, không xóa các lựa chọn còn hợp lệ. |

## Bảng đặc tả chuyển động

Dùng `enter` = `cubic-bezier(.2,.8,.2,1)`, `exit` = `cubic-bezier(.4,0,1,1)`, cập nhật màu và độ mờ dùng `ease-out`. Thời lượng chuẩn 120/160/200/240 ms. Focus và thông báo trợ năng chạy theo thay đổi trạng thái, độc lập với thời lượng hình ảnh.

| Thành phần và kích hoạt | Trước → sau, mục đích | Thuộc tính, thời gian | Thao tác liên tiếp, focus và cuộn | Reduced motion |
| --- | --- | --- | --- | --- |
| Inspector rà soát · chọn dòng hoặc đóng | Danh sách → hàng được đánh dấu và chi tiết tương ứng, giúp thấy bài nào đang mở | Vùng chi tiết dẫn vào từ `translateX(12px)` và `opacity .6 → 1`, 200 ms enter. Đóng 160 ms exit. Mobile 8 px theo chiều dọc. | Khóa tải theo job ID, bỏ phản hồi cũ khi chọn dòng khác. Desktop giữ điểm neo trước khi chia cột, focus tiêu đề chi tiết; Esc/Quay lại đưa focus về dòng. Mobile lưu khóa dòng, offset, lọc và trang. Nếu dòng đã rời bộ lọc, focus dòng kế hoặc heading. | Đổi tức thời, giữ focus/điểm neo. |
| Biểu đồ hồ sơ · đổi tháng/chủ đề/bộ lọc | Giá trị và bài nguồn cũ → mới, giúp liên hệ điểm chọn với dẫn chứng | Chỉ dấu tháng `translateX` 200 ms enter. Dữ liệu mới đổi độ mờ trong 160 ms, đường chỉ nội suy khi các điểm có cùng ý nghĩa và cùng miền trục. | Lựa chọn cuối thắng; đổi bộ lọc hủy request trước hoặc bỏ phản hồi đến muộn. Giữ trục, chiều cao và focus trên điều khiển. Không tự cuộn. `aria-live` chỉ đọc tóm tắt kết quả đã ổn định. | Không dịch/chuyển hình, cập nhật một lần với trục giữ nguyên. |
| Hàng đợi · polling phát hiện job đổi | Nội dung cập nhật trong tab hiện tại, giúp nhận biết bài vừa chuyển trạng thái | Nền dòng thay đổi rồi trở về bằng 240 ms ease-out. Giữ dòng theo job ID và không chạy hiệu ứng dịch vị trí toàn bảng. | Gộp thay đổi cùng lần poll. Neo theo ID hàng đầu nhìn thấy và khoảng lệch đến mép vùng cuộn; giữ hàng có focus tới khi thao tác kết thúc hoặc chuyển focus có thông báo. Không tự đổi tab. | Cập nhật tĩnh, dùng nhãn chữ hoặc thông báo tổng hợp. |
| Gán nhãn và phân loại lại · gửi yêu cầu | Sẵn sàng → đang gửi → đã lưu, đã xếp hàng hoặc có lỗi. Phân biệt hoàn thành với tiếp nhận | Chỉ chuyển opacity của chữ/trạng thái trong 120 ms. Nút giữ chiều rộng, lỗi dùng viền và nội dung, không rung. | Chặn gửi trùng khi pending. Với phân loại lại cả lô, hiện số đã xếp/số bỏ qua sau phản hồi từng đợt; API nhận tối đa 20 job ID/đợt. 409 làm mới dữ liệu cũ, không tự gửi lại. Thông báo cùng vị trí thao tác. | Trạng thái tức thời, chỉ báo tĩnh Đang lưu hoặc Đang gửi. |
| Phòng thử · chạy/tạm dừng/tiếp tục/dừng và poll | Yêu cầu đang xử lý → phiên xác nhận, giúp phân biệt đã phát và đã phân loại | Thanh tiến độ xác định thay đổi `scaleX` trong 200 ms enter; chế độ liên tục dùng số đếm, không mô phỏng % hoàn thành. Nút đổi opacity 120 ms. | Khóa yêu cầu điều khiển song trùng của cùng phiên. Poll không dời nút, giữ focus ở thao tác hoặc đưa sang nút Tiếp tục khi chức năng đổi. Khi dừng gửi thêm, tiếp tục hiển thị tiến độ các job đã bàn giao. | Thanh đổi tức thời và nhãn đọc số; không có hiệu ứng chạy nền. |

## Điều kiện kiểm tra khi triển khai

Trong lượt thiết kế, các bản xuất HTML tĩnh của hồ sơ, rà soát và theo dõi phiên đã được mở ở 1440 px. Các bản mobile của hồ sơ, danh sách rà soát, chi tiết bài, nguồn theo dõi và tạo phiên đã được mở ở 390 px. Các mẫu kiểm tra đều không tràn ngang ở cấp trang. Thử nghiệm này chỉ kiểm tra bố cục mẫu, còn các thao tác API, quản lý focus và chuyển động sẽ được kiểm tra khi triển khai.

- Điều hướng bàn phím qua bốn mục, bảng và biểu đồ. Chọn/xóa nhánh sâu đến cấp 4, đổi cấp cha xóa lựa chọn con, kiểm tra nhãn thủ công đã lưu và lịch sử AI.
- Kiểm tra 1440 px, 390 px và zoom 200%. Thử mở/đóng một bài sau khi cuộn, đổi bộ lọc nhiều lần, polling lúc đang đọc và các lỗi 409/422/503. Kiểm tra trình đọc màn hình và `prefers-reduced-motion`.
- Hành vi và API tham chiếu từ [V2 pipeline](19-v2-pipeline.md), [streaming](23-streaming-handoff.md), [lịch thu](28-airflow-collection-scheduling.md) và [predictor](30-trained-classifier.md). Giao diện dùng các phân vùng và kết quả hiện hành của V2.

### Điểm nối API hiện có

| Khu vực | API và lưu ý |
| --- | --- |
| Khám phá và hồ sơ | `/v2/pipeline/people`, `/people/{person_key}/profile`, `/people/{person_key}/contents/{content_key}` và API profile theo phiên. Lấy lựa chọn tháng, chủ đề và bài nguồn từ cùng tập bản ghi theo phân vùng. |
| Bài cần xử lý | `/v2/pipeline/dashboard/status`, `/dashboard/attention-posts`, `/jobs/{job_id}`, cùng `/streaming/metrics` và `/streaming/profile`. Mỗi chi tiết bám đúng job và phiên đã chọn. |
| Thao tác rà soát | Xếp hàng một bài qua `/dashboard/attention-posts/{job_id}/reprocess`. Lấy tập ứng viên hiện hành rồi chia lô qua `/reprocess-candidates` và `/reprocess-batch` dưới đường dẫn `/dashboard/attention-posts`. Lấy cây và checksum từ `/dashboard/manual-taxonomy` khi mở form, gửi tên và node ID qua `/dashboard/attention-posts/{job_id}/manual-label`. |
| Nguồn | `/v2/pipeline/automation/watches`, PATCH trạng thái bật/tắt, `/automation/watches/{watch_id}/classifier`, `/automation/tasks` và tiến độ từng task. Xóa theo dõi dùng DELETE của nguồn và giữ lịch sử. |
| Phòng thử | `/v2/pipeline/drive-runs`, `/drive-run-creators`, `/simulations`, `/simulations/history` và thao tác `pause`, `resume`, `stop` theo ID phiên. Dành số bài tối đa cho lượt hữu hạn, cộng dồn số đã gửi vào pipeline riêng với kết quả xử lý. |
