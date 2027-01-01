# Ngữ cảnh và tiến độ dự án cho phiên làm việc mới

**Cập nhật: 01/01/2027, giờ Việt Nam.** Đây là bản bàn giao tổng hợp cho chat mới/AI agent. Đọc cùng [AGENTS.md](../AGENTS.md) và đối chiếu code, artifact hiện tại.

### Biểu đồ tròn phân bố chủ đề — 01/01/2027

- Tab Tổng quan hiển thị biểu đồ tròn theo lượt gán chủ đề cấp 1, gồm tối đa ba chủ đề phổ biến nhất và lát gộp các chủ đề còn lại nếu có. Mỗi bài đóng góp một lượt cho mỗi chủ đề được gán. Biểu đồ đường theo tháng và so sánh tăng giảm tiếp tục tính theo tỷ trọng trên bài có nhãn.
- Đã build image và triển khai lại riêng API. Kiểm thử DOM đạt, gồm dữ liệu đa nhãn và lát gộp. Kiểm chứng với API thật xác nhận cả biểu đồ tròn và biểu đồ tháng xuất hiện trong hồ sơ Đỗ Kim Phúc và Vật Vờ Studio.

### Tỷ trọng và thay đổi chủ đề trong hồ sơ — 01/01/2027

- Hiện trực tiếp các thanh tỷ trọng chủ đề nổi bật trong tab Tổng quan. So sánh hai kỳ 30 ngày hiển thị cả các chủ đề tăng và giảm, theo điểm phần trăm. Biểu đồ theo tháng hiện chênh lệch cạnh tỷ trọng tháng đang chọn khi cả hai tháng liền kề có bài đã phân loại.
- Đã khôi phục Docker Desktop và triển khai lại riêng API với image mới. Kiểm thử DOM đạt. Đối chiếu HTML đã triển khai với API thật xác nhận Đỗ Kim Phúc có 5 tháng, Vật Vờ Studio có 3 tháng và cả hai có mục tăng lẫn giảm. Duy Luân Dễ Thương chưa có bài đã phân loại để tính tỷ trọng lúc kiểm tra.

### Làm mới ảnh đại diện — 01/01/2027

- Hai URL ảnh TikTok của Đỗ Kim Phúc và Vật Vờ Studio đã hết hạn, nên dashboard hiện chữ viết tắt. Đã lấy lại hồ sơ công khai, xác minh ID nguồn và lưu snapshot bằng luồng lưu hồ sơ hiện có. API danh bạ trả lại tên và URL ảnh mới, cả hai URL trả HTTP 200 JPEG. Link mới có hạn đến 16:00 ngày 03/01/2027, giờ Việt Nam.

### Khởi động hệ thống — 01/01/2027

- Đã khởi động Docker Desktop và chạy `scripts/start.ps1`. Launcher xác nhận PhoBERT nạp đúng checkpoint cấu hình, Compose hoàn tất `--wait` và ba container khởi tạo thoát mã 0.
- Dashboard, trang giả lập, pipeline health và AI readiness trả HTTP 200. Airflow báo metadatabase, scheduler, triggerer và DAG processor healthy. API chạy với `COMMENTS_ENABLED=0`, hai service bình luận vẫn dừng. Phép kiểm tra xác nhận trạng thái khởi động và readiness.

### Trang giả lập streaming — 30/12/2026

- Thêm hướng dẫn dừng phiên hiện tại trước khi tạo phiên mới. API cục bộ đã phục vụ giao diện cập nhật, kiểm tra DOM đạt. Phiên liên tục hiện có đã gửi 100 bài và đang chờ dữ liệu Drive.

### Nguồn theo dõi — 30/12/2026

- Bổ sung tên công khai và ảnh đại diện Vật Vờ Studio từ hồ sơ TikTok `@vatvostudio` sau khi đối chiếu ID tác giả với bài đã lưu. API danh bạ trả tên và ảnh, CDN trả JPEG HTTP 200.
- Thêm nút Xóa theo dõi bên dưới từng tài khoản trong danh sách nguồn. Nút dùng chung xác nhận và API với khung chi tiết. Kiểm tra DOM đạt và đã xác nhận giao diện trên API cục bộ.

### Chuyển hồ sơ creator — 30/12/2026

- Khi chọn hồ sơ khác, hiển thị tên và ảnh từ danh bạ trong thời gian tải. Ẩn biểu đồ và bài của hồ sơ trước cho đến khi dữ liệu mới sẵn sàng. Kiểm tra DOM với API phản hồi chậm, đối chiếu kết quả API cho Đỗ Kim Phúc và Vật Vờ Studio, rồi triển khai lại API cục bộ.

### Khôi phục PhoBERT cục bộ — 30/12/2026

- Sáu bài đầu hoàn tất của phiên Vật Vờ Studio chuyển sang Qwen với lý do `trained_classifier_unavailable` và được đánh dấu cần rà soát. Khởi động lại predictor PhoBERT 016 bằng launcher có sẵn. `/ready` trả HTTP 200 từ container AI và launcher xác nhận digest checkpoint. Dùng `scripts/start.ps1` để khởi động cả predictor Windows và Compose.

### Giao diện V2 Mạch Nội Dung — 29/12/2026

- Thu gọn form thêm nguồn theo dõi. Hiện ô nhập link và nút bắt đầu, gập cấu hình mô hình, lịch thu và tùy chọn xử lý vào Cài đặt nâng cao. Giữ giá trị mặc định và hợp đồng API. Kiểm tra DOM đạt và đã triển khai riêng API.
- Bỏ bộ lọc nền tảng khỏi Khám phá. Danh bạ hiển thị creator từ mọi nền tảng và vẫn hỗ trợ tìm kiếm, phân trang. Đã kiểm tra DOM và dashboard trên API cục bộ.
- Bỏ nhãn nền tảng dưới tên creator trên thẻ nổi bật và đầu hồ sơ. Thẻ nổi bật hiển thị số bài. Đã kiểm tra DOM và triển khai riêng API.
- Lịch sử xử lý dùng nút Trang trước và Trang sau, mỗi trang tối đa 5 lượt. Đã triển khai riêng API và kiểm tra chuyển trang trên trình duyệt ở 1440 px và 390 px.
- Căn lại ảnh, tên creator, nút lọc và bảng trong khung Lịch sử xử lý theo cùng khoảng cách tới mép khung. Đã triển khai riêng API và đo vị trí trên trình duyệt ở 1440 px và 390 px.
- Thu gọn Lịch sử xử lý thành thanh chọn phạm vi và bảng, dùng tiêu đề hoặc nội dung bài của đúng lượt. Nút phân loại lại theo phiên chỉ hiện khi chọn phiên. Đã triển khai riêng API, kiểm tra DOM, 20 test PostgreSQL trong schema riêng và trình duyệt ở 1440 px, 390 px. Kiểm tra live chỉ đọc.
- Biểu đồ tỷ trọng chỉ vẽ chuỗi của chủ đề đang chọn. Bỏ chuỗi so sánh tự chọn, giữ vạch dọc đánh dấu tháng đang mở và bài nguồn của tháng đó.
- Đưa biểu đồ tỷ trọng và bài nguồn theo tháng vào vùng chung phía trên thanh tab hồ sơ. Khi chuyển giữa Tổng quan, Bài đăng và Cây chủ đề, nội dung đổi bên dưới thanh tab và lựa chọn tháng trên biểu đồ được giữ.
- Bỏ ô chọn phiên bản khỏi đầu hồ sơ. Biểu đồ và cây ưu tiên nhóm kết quả của mô hình đã train trong phạm vi bộ lọc. Khi không có nhóm đã train, dùng nhóm có nhiều bài nhất trong phạm vi. Danh sách bài tiếp tục hiển thị kết quả theo bộ lọc hiện hành.
- Theo yêu cầu người dùng, điều hướng dùng để trình bày đồ án chỉ gồm Khám phá, Bài cần xử lý và Nguồn theo dõi. Công cụ giả lập streaming mở trực tiếp tại `/simulation`, với liên kết về dashboard. Trang Chỉ số streaming vẫn nằm trong luồng theo dõi xử lý.
- Tinh chỉnh độ dễ đọc trên dữ liệu thật. Khi danh bạ chỉ có một creator, trang đầu hiển thị một hồ sơ với xu hướng và bài nguồn gần đây thay cho hàng hồ sơ lặp. Tăng cỡ chữ ở bảng và điều khiển, giảm chiều rộng khu nội dung, sửa lớp ảnh đại diện dự phòng và làm rõ trạng thái điều hướng mobile. Các tỷ trọng vẫn lấy từ cùng phân vùng taxonomy/model của hồ sơ.
- Sau phản hồi về độ giống Stitch, dựng lại các vùng hiển thị theo bộ frame đã duyệt. Thêm hồ sơ nổi bật và dải xu hướng trên danh bạ, biểu đồ hai chuỗi cùng bảng bài nguồn, bố cục bảng và khung rà soát, sổ nguồn với khung cấu hình/thêm nguồn, và bố cục Phòng thử có tóm tắt cùng mốc thời gian đã ghi nhận. Đối chiếu ảnh trình duyệt và ảnh Stitch ở desktop và mobile. Dữ liệu ví dụ của Stitch chỉ dùng để so bố cục.
- Áp dụng phương án Stitch đã duyệt. Trang mặc định mở Khám phá creator. Hồ sơ hiển thị biểu đồ tỷ trọng theo tháng cạnh bài nguồn, với bộ lọc nền tảng ở danh bạ. Bài cần xử lý có bốn tab và khung rà soát mở cạnh bảng trên desktop, toàn chiều rộng trên mobile. Nguồn theo dõi và Phòng thử có lối vào riêng. Phòng thử tách tạo phiên và theo dõi phiên, hiển thị lịch sử đã lưu. Trang Chỉ số streaming truy cập từ khu Bài cần xử lý.
- Gán nhãn theo cây, phân loại lại từng bài hoặc toàn bộ, theo dõi nguồn và điều khiển phiên vẫn dùng hợp đồng V2. URL rà soát lưu cả bài, job và phiên. Chu kỳ và giới hạn của nguồn hiện có hiển thị theo cấu hình đã lưu. Cách tính hồ sơ và phạm vi bình luận giữ theo quyết định hiện hành.
- Đã build image ứng dụng và triển khai riêng API. Bộ DOM dùng dữ liệu mô phỏng đạt, cùng 61 test trong schema PostgreSQL riêng. Kiểm tra trình duyệt chỉ đọc ở 1440 px và 390 px qua danh bạ, hồ sơ, rà soát, hàng đợi, nguồn, Phòng thử và Chỉ số streaming. Không tạo lượt Drive hay thay đổi dữ liệu thật trong lúc kiểm tra. [Thiết kế đã áp dụng và bảng đối chiếu](v2-stitch-handoff.md)

### Ảnh đại diện và tên công khai của creator — 29/12/2026

- Thẻ creator và đầu hồ sơ hiển thị ảnh đại diện cùng tên công khai từ hồ sơ nguồn. Chỉ dùng URL ảnh HTTPS của CDN nền tảng; ảnh thiếu hoặc lỗi dùng chữ viết tắt. Lần thu hồ sơ nguồn tiếp theo sẽ cập nhật metadata ảnh.
- Đã làm mới hồ sơ công khai của Đỗ Kim Phúc theo đúng ID tác giả TikTok trong dữ liệu hiện có. Đã build lại image và tạo lại API. Dashboard HTTP 200, API danh sách và hồ sơ trả cùng tên UTF-8/URL ảnh, CDN trả JPEG HTTP 200. Kiểm tra DOM và 38 test PostgreSQL đạt.

### Phân loại lại toàn bộ bài cần kiểm tra — 29/12/2026

- Bảng Bài cần kiểm tra có nút Phân loại lại tất cả. Dashboard đếm bài lỗi và cần rà soát trên toàn hệ thống trước khi xác nhận, xếp hàng theo từng đợt với cấu hình cũ của từng bài và bỏ qua kết quả đã đổi trạng thái.
- Đã build lại image và tạo lại API. Kiểm tra DOM với 21 bài và 7 test PostgreSQL đạt. Kiểm tra live chỉ đọc xác nhận 12 ứng viên, khớp Tổng quan, và tuyến xếp hàng đã được đăng ký.

### Chọn chủ đề lần lượt theo cấp — 29/12/2026

- Biểu mẫu gán thủ công chọn chủ đề cấp 1 trước, rồi chỉ hiện các con của chủ đề vừa chọn. Có thể dừng ở cấp phù hợp và thêm nhiều nhánh. Đổi cấp cha xóa lựa chọn ở các cấp con bên dưới.
- Đã build lại image và tạo lại API. Kiểm tra DOM đạt cho chọn đến cấp 4, đổi nhánh và lưu nhiều nhãn. Dashboard live trả HTTP 200 và tải được cây draft-0.2.

### Gán chủ đề thủ công cho bài cần kiểm tra — 29/12/2026

- Trong chi tiết bài lỗi hoặc cần rà soát, người dùng nhập tên tự khai báo và chọn chủ đề trong cây đang hoạt động. Lưu tên người gán, thời điểm, revision và lượt AI trước đó. Kết quả thủ công trở thành kết quả hiện hành với phiên bản riêng Gán thủ công. Giữ lịch sử tự động và bảo toàn nhãn thủ công khi worker phân loại lại do model hoặc cây đổi.
- Đã build lại image và tạo lại API cùng worker V2. Kiểm tra DOM và 20 test PostgreSQL trong schema riêng đạt. Kiểm tra live xác nhận dashboard, tuyến lưu nhãn và cây đang hoạt động draft-0.2. Kiểm tra live chỉ đọc dữ liệu.

### Thao tác từng bài cần kiểm tra — 29/12/2026

- Thêm Xem chi tiết và Phân loại lại trên từng dòng. Sau khi xác nhận, chỉ xếp hàng bài đã chọn với policy của lượt cũ. API kiểm tra kết quả hiện hành trong transaction để chặn yêu cầu lặp hoặc lượt đã bị thay thế.
- Đã build lại image và tạo lại API. Kiểm tra DOM, 18 test PostgreSQL trong schema riêng và kiểm tra chỉ đọc dashboard/OpenAPI live đều đạt. Chưa xếp hàng lại bài thật trong lúc kiểm tra.

### Mở chi tiết các bài cần kiểm tra — 29/12/2026

- Liên kết ở Cần lưu ý mở thẳng bảng Bài cần kiểm tra trong Vận hành. Bảng liệt kê bài lỗi hoặc cần rà soát theo kết quả hiện hành trên toàn hệ thống và mở đúng phiên khi chọn bài.
- Đã build lại image và tạo lại API. Kiểm tra DOM và 4 test PostgreSQL đạt. API live trả 2 bài lỗi và 11 bài cần rà soát, trùng số Tổng quan. Đã mở một kết quả trong danh sách qua đúng phiên và xác nhận API healthy.

### Ẩn creator đã xóa theo dõi — 29/12/2026

- Danh sách Creator theo dõi lọc hồ sơ của tài khoản đã xóa nguồn. Hồ sơ và bài đã lưu vẫn đọc được qua liên kết trực tiếp. Nếu hồ sơ gộp còn tài khoản hiển thị, thẻ hồ sơ vẫn xuất hiện.
- Đã build lại và tạo lại riêng API. Kiểm tra live xác nhận một hồ sơ đã xóa theo dõi biến mất khỏi danh sách, còn API hồ sơ lịch sử trả thành công. Bộ kiểm tra DOM và 38 test PostgreSQL trong schema riêng đạt.

### Xóa theo dõi creator — 29/12/2026

- Mục Vận hành có nút **Xóa theo dõi** cho từng tài khoản. API đánh dấu nguồn đã gỡ, dừng lịch và hủy lượt thu đang chờ hoặc đang chạy. Bài, hồ sơ và lịch sử được giữ. Đăng ký lại cùng URL khôi phục nguồn; tự phát hiện không khôi phục nguồn đã gỡ.
- Đã chạy migration 015, cập nhật và khởi động lại API/collector local. Bộ kiểm tra DOM và 28 test PostgreSQL trong schema riêng đạt. Dashboard, danh sách nguồn và pipeline health trả HTTP 200; OpenAPI có tuyến DELETE. Kiểm tra trên stack thật chỉ đọc dữ liệu.
- Đã build image ứng dụng bằng Dockerfile của repo và tạo lại riêng API từ image mới. Container API và collector healthy. Dashboard, danh sách nguồn, pipeline health trả HTTP 200. Đã xác nhận dashboard có thao tác xóa theo dõi và OpenAPI có tuyến DELETE sau khi tạo lại container.

### Gỡ Nhập Drive khỏi dashboard — 29/12/2026

- Dashboard bỏ nút, hộp thoại và lối tắt nhập Drive. Trang /simulation tiếp tục phát lại bài từ Drive. Nhập trực tiếp vẫn có qua API, DAG và CLI.
- Bộ kiểm tra DOM đạt. Đã cập nhật HTML trong container API đang chạy và kiểm tra dashboard, trang giả lập, pipeline health đều trả HTTP 200. Thay đổi đã được đóng gói trong image API mới và xác nhận lại sau khi tạo container.

### Hiện ảnh bài đang xử lý và chờ — 27/12/2026

- Preview dùng được ảnh Drive pending nếu file theo checksum đã có trong cache cục bộ. Endpoint kiểm tra checksum trước khi trả JPEG. Chỉ dùng cache có sẵn, giữ trạng thái media và provenance.
- Đã triển khai riêng API. 14 test preview đạt. API live trả JPEG hợp lệ cho 1 bài đang xử lý và 19 bài trong hàng đợi được trả về trong lần kiểm tra.

### Thiết kế lại bảng Hoạt động xử lý — 27/12/2026

- Gộp hai danh sách Tổng quan vào một bảng với ba tab **Đang xử lý**, **Hàng đợi** và **Kết quả mới**, 4 bài/trang. Giữ số bài chờ toàn hệ thống, trạng thái từng bước của bài đang chạy và liên kết bài gốc. API thêm `recent_results` cho bài hoàn tất/lỗi, tách khỏi nhóm job đang chạy/chờ.
- Đã triển khai, 3 test PostgreSQL trong schema riêng và bộ kiểm tra DOM đạt. Kiểm tra ở 1440 px và 390 px với hàng đợi thử 54 bài, phản hồi API live có 6 kết quả gần đây.

### Khôi phục dashboard khi API tải hồ sơ quá lâu — 27/12/2026

- Log API ghi nhận lỗi DNS tạm thời khi kết nối PostgreSQL trong lúc giả lập đang chạy. Thêm một lần thử lại chỉ với lỗi phân giải tên tạm thời. Dashboard tải lịch sử job riêng khi mở lịch sử ở Vận hành, giữ hồ sơ đã hiển thị khi lỗi và xóa cảnh báo hồ sơ khi lần tải sau thành công.
- Đã triển khai lại API, kiểm tra DOM và retry DNS bằng mock. Sau deploy đo ba lượt health và hồ sơ TikTok đều HTTP 200, khoảng 2,1 giây từ host khi giả lập còn chạy và có 41 job chờ, 1 job running ở mốc cuối.

### Mở nhánh phân loại của từng bài — 27/12/2026

- Nhãn trong **Chủ đề / Kết quả** mở trực tiếp chi tiết phân tích và hiển thị đầy đủ đường dẫn cấp cha → cấp con đã lưu. Nếu danh sách dùng kết quả lịch sử, mở đúng job từ bài đang hiển thị. Đã triển khai, kiểm tra DOM với đường dẫn nhiều cấp và lượt lịch sử, kiểm tra bấm nhãn trên dữ liệu live.

### Giới hạn chiều cao hai danh sách Tổng quan — 27/12/2026

- Khung **Bài đang được xử lý** và **Tiến độ gần đây** cuộn riêng và giữ vị trí cuộn khi dữ liệu làm mới. Đã triển khai và kiểm tra trình duyệt 1366 px và 390 px với phản hồi thử 20 bài đang xử lý và 6 mục gần đây. Giới hạn số bài của API giữ nguyên.

### Kiểm tra Groq STT — 27/12/2026

- Worker V2 đọc được cấu hình STT người dùng vừa điền. Một request thật qua đường tách âm thanh của worker gửi mẫu tiếng Anh tổng hợp ngắn tới Groq `whisper-large-v3-turbo`; kết quả trả đúng câu thử, `cached=false`, `database_persisted=false`. Mẫu dùng thiết lập ngôn ngữ riêng cho phép thử. Chưa đánh giá STT tiếng Việt trên video thật.
- Trang `/simulation` tích sẵn STT cho lượt mới theo yêu cầu người dùng. Đã xác nhận HTML live và kiểm tra form gửi đúng policy khi giữ hoặc bỏ chọn.

### Khôi phục kết nối Google Drive — 27/12/2026

- Crawler và Docker cùng trỏ tới thư mục hiện có nhưng Google trả `invalid_grant`. Người dùng đã xác nhận lại OAuth. Đã xác minh tài khoản đọc được thư mục cũ trước khi cập nhật token cục bộ của crawler và Docker.
- API `/v2/pipeline/drive-runs` trả HTTP 200 với 7 lượt. Lượt `tiktok-3-12-5-18` trả 9 creator qua API danh sách creator, và container simulator đọc được cả 7 lượt. Kiểm tra chỉ đọc metadata, chưa khởi tạo lượt phát bài.
- Trong 7 lượt đang thấy, 4 lượt có creator hợp lệ, 3 lượt trả danh sách rỗng. Trang `/simulation` đã hiển thị trạng thái tải, rỗng hoặc lỗi ngay cạnh ô Creator. Kiểm tra trực tiếp lượt `13-47-1-12` báo rỗng và lượt `tiktok-3-12-5-18` chọn được creator.

### Tách công cụ kiểm thử streaming khỏi dashboard — 27/12/2026

- Chuyển form phát lại Drive, chọn creator và điều khiển phiên sang trang `/simulation`. Dashboard chính đã bỏ các điều khiển và không gọi API trạng thái giả lập. Cả hai trang dùng cùng API và pipeline V2 hiện có.
- API đã phục vụ trang riêng. Kiểm tra DOM cho chọn creator, cấu hình model, retry Drive, tạm dừng/tiếp tục/dừng đạt. Kiểm tra trực tiếp ở 1366 px và 390 px xác nhận dashboard không gửi request giả lập và trang riêng chọn PhoBERT theo mặc định local.

### Giả lập streaming Drive theo creator — 27/12/2026

- Dashboard tải danh sách creator từ metadata của lượt Drive đang chọn. Phiên giả lập có thể lọc chính xác theo nền tảng và ID creator trước khi áp giới hạn số bài. Bộ lọc được giữ khi chế độ liên tục kiểm tra dữ liệu mới trong cùng lượt Drive. Migration `014` giữ tương thích với phiên cũ.
- Kiểm thử schema PostgreSQL riêng xác nhận outbox chỉ nhận bài đúng creator qua nhiều lần quét; 16 test đạt và bộ kiểm tra DOM đạt. Đối chiếu thêm bản sao cục bộ của lượt Drive có 9 creator: chọn một tài khoản, 8/8 bài được chuẩn bị đều khớp. Không tạo lượt giả lập trên dashboard live trong lúc kiểm tra. API và simulator đã được cập nhật; Drive live trả lỗi refresh token nên chưa chạy thử qua tài khoản Drive thật. [Vận hành giả lập](23-streaming-handoff.md)
- Google từ chối làm mới đăng nhập với `invalid_grant`, API danh sách Drive trả HTTP 503. Đã triển khai thông báo cạnh ô chọn và nút tải lại danh sách, kiểm tra trực tiếp cả hai trong trình duyệt. Cần cấp lại quyền Drive để khôi phục danh sách thật.

### Đặt lại dữ liệu dashboard V2 — 27/12/2026

- Theo yêu cầu người dùng, xóa 15 bản ghi bài theo phiên (11 bài gốc), 30 job, lịch sử cào/nhập/giả lập và số liệu hồ sơ hiện hành. Đã xóa một hồ sơ creator cache còn hiện sau khi dọn bài. Giữ nguồn TikTok đã đăng ký, lịch chạy và backend PhoBERT 016. Raw, file minh chứng, model, dữ liệu V1, audit danh tính, volume và checkpoint Spark giữ nguyên.
- Đối chiếu Kafka với offset đã commit của Spark và worker trước khi đặt lại PostgreSQL. Sau khi khởi động lại dịch vụ, dashboard API báo 0 bài, 0 hồ sơ và 1 nguồn bật. Collector và scheduler online. Lượt kế tiếp của nguồn vẫn theo lịch đã lưu.
- Đã cập nhật giao diện để khi hồ sơ creator trong URL trả HTTP 404, dashboard bỏ lựa chọn đã cũ và giữ trang đang mở. Đã kiểm tra liên kết hồ sơ cũ trên cả Tổng quan và Creator theo dõi với dữ liệu live đã dọn.

### Tỷ trọng chủ đề theo tháng trên dashboard — 27/12/2026

- Thêm biểu đồ trong **Creator theo dõi → Tổng quan**. Chọn chủ đề cấp 1 để xem tỷ trọng trên bài có nhãn từng tháng đăng (UTC+7), số bài và chênh lệch so với tháng liền trước nếu cả hai tháng có nhãn. Bấm tháng để mở liên kết các bài đóng góp. Dữ liệu cùng phiên bản model/taxonomy và bộ lọc ngày của hồ sơ, cập nhật theo nhịp dashboard.
- Đã triển khai giao diện trên API hiện hành và kiểm tra trực tiếp ở 1366 px và 390 px. Kiểm thử DOM dùng nhiều tháng, ngày sát ranh giới UTC+7, bài nhiều nhánh, tháng thiếu nhãn và đổi chủ đề. Hồ sơ TikTok dùng để kiểm tra live chỉ có bài tháng 12/2026. Biểu đồ 5 tài khoản × 50 bài trong hồ sơ nộp vẫn là minh chứng nhiều tháng. [Vận hành dashboard](26-dashboard-workspaces.md)

### Dọn dung lượng C: và D: — 27/12/2026

- Dọn 81 mục cache build có thể tạo lại của project. Cache Docker giảm từ 16,19 GB còn 3,846 GB. Sau TRIM và lần thu gọn DiskPart được người dùng cho phép, file `D:\Docker_Data\DockerDesktopWSL\disk\docker_data.vhdx` giảm từ 43,38 xuống 31,63 GiB. Giữ các image đang dùng, volume và checkpoint streaming.
- Trên D: gỡ bản tải Ollama `qwen3-vl:2b` không dùng, thu hồi 1,76 GiB. Giữ `qwen3-vl:2b-instruct` và `llama3.2:3b` đang cấu hình. Theo xác nhận riêng của người dùng, xóa đúng một MP4 7,25 GiB trong thư mục staging của lượt crawler `13-47-1-12` đã hủy. Giữ metadata và lịch sử, không thay đổi Drive. Hai kết nối Drive báo lỗi refresh token khi kiểm tra bản sao của video.
- Trên C: nén NTFS 10 object của các lượt đã hoàn tất, giảm tổng dung lượng cấp phát 2.306.554.746 byte (~2,15 GiB). SHA-256 của các object mới nén khớp trước và sau. Cả 12 snapshot resume của 010–015 được giữ ở đúng đường dẫn và đã nén, trong đó sáu bản đã được nén từ trước. Sau đợt dọn, C: còn khoảng 16,7 GiB và D: khoảng 22,7 GiB.
- Đã khởi động lại stack bằng `scripts/start.ps1`. Health của pipeline và Airflow đạt, dashboard vẫn chọn backend trained, PhoBERT 016 báo sẵn sàng, lượt thử trước đó vẫn lưu ở PostgreSQL và bình luận vẫn tắt.

### PhoBERT 016 triển khai cục bộ — 27/12/2026

- Nạp checkpoint Colab 016 vào predictor phân cấp chạy CPU trên Windows tại `127.0.0.1:8003`. Dùng lại VnCoreNLP, chunking, pooling và các ngưỡng đã lưu. Digest artifact `dbd08c80f3b32adc8f9ebea57acc512b2a575a01807e8354449c2fc07a47e30e`. Cây `draft-0.2` được kiểm tra theo checksum. `scripts/start.ps1` khởi động predictor theo cấu hình `.local/phobert-predictor.json`.
- Dashboard chọn sẵn model đã train qua `V2_DEFAULT_CLASSIFIER=trained`. Nguồn TikTok đang bật đã chuyển các lượt tiếp theo sang trained, có fallback Ollama. Đầu vào API cũ không gửi policy backend tiếp tục theo mặc định cũ. Không phân loại lại hàng loạt.
- Job tổng hợp `phobert-016-deployment-smoke-20261227` đi qua Kafka/Spark/worker và hoàn tất ở PostgreSQL, ghi `backend=trained`, `fallback=false`, hai đường dẫn Làm đẹp. Kiểm tra predictor với checksum cây sai trả 409. Có 30 test adapter đạt và script kiểm tra dashboard đạt. Đây là kiểm chứng tích hợp. Điểm dev của 016 vẫn dựa trên nhãn AI.
- Lượt triển khai dùng image cục bộ đóng gói mã nguồn hiện tại trên lớp phụ thuộc Docker sẵn có. Build đầy đủ dừng ở bước tạo wheel PySpark. Airflow báo healthy và bình luận vẫn tắt. [Vận hành predictor](30-trained-classifier.md)

### Khởi động hệ thống — 27/12/2026

- Khởi động Docker Desktop rồi chạy `scripts/start.ps1` với cấu hình hiện có. Compose hoàn tất `--wait`, toàn bộ dịch vụ dài hạn V2 và Airflow healthy, ba container khởi tạo thoát mã 0.
- Dashboard, pipeline health, AI readiness và Airflow health trả HTTP 200. Airflow báo metadatabase, scheduler, triggerer và DAG processor healthy. API báo bình luận tắt, hai container bình luận vẫn dừng và hai DAG bình luận vẫn pause.
- Kiểm tra lần này xác nhận khởi động và readiness. Benchmark và đánh giá chất lượng phân loại vẫn theo kế hoạch ở mục bàn giao góp ý giảng viên.

### Bàn giao góp ý giảng viên SE363 và gán nhãn người — 26/12/2026

- Snapshot xuất có 11.665 bài/video đã cào. PhoBERT 017 đạt 64,56% dev micro-F1 trên 8.176/142/141 mẫu train/dev/test. Lượt 018 đã hoàn tất trên 9.650/142/141 mẫu, đạt 66,90% và xác nhận cleanup Colab. Trong ba lượt 016–018, 016 vẫn cao nhất với 67,38%. Các điểm dev dùng nhãn AI, cả ba checkpoint chưa triển khai. Có baseline TF-IDF/SVM và demo Kafka/Spark hoàn tất 3 bài.
- Ưu tiên kiểm chứng nhãn nguồn. Hai mẫu Excel trong `outputs/se363-iaa/` có guideline cho 8 nhóm cấp 1, 25 bài thử và 300 bài chính thức. Đã nhận hai phiếu điền đủ v1.0, nhưng nhãn, ngày và mọi ghi chú trùng nhau ở cả hai vòng. Kappa giữa hai file là 1,000. Cần xác minh hai bản gốc được điền độc lập trước khi dùng làm minh chứng hoặc đối chiếu với đề xuất AI. Báo cáo kiểm tra cục bộ nằm ở `outputs/se363-iaa-ket-qua/`.
- Hai bản Excel cục bộ trong `outputs/se363-iaa-mo-phong/` do cùng AI tạo để kiểm thử, với phiếu B điều chỉnh một số ca ranh giới từ phiếu A. Minh chứng nộp giảng viên cần hai phiếu do hai người thực sự gán độc lập, ghi đúng người gán và tính kappa trước khi phân xử.
- Bộ 300 có 219 bài khớp tập train 017. Cần khóa tập test nhãn người riêng, loại bài và bản gần trùng đã dùng để train/tune trước khi so sánh SVM, PhoBERT và Qwen3-VL. Việc còn lại gồm thống kê theo nhãn, benchmark pipeline, biểu đồ hồ sơ theo tháng và hoàn thiện slide/hồ sơ nộp. [Năm hạng mục, artifact và bước bàn giao](49-se363-review-followup.md)

### Campaign 018 tận dụng bài đã cào — 25/12/2026

- Người dùng yêu cầu train tiếp từ phần 4.496 bài đã cào chưa có trong dataset 017.
  Đã đối chiếu theo content key. Có 2.007 bài có chữ chưa gửi gán nhãn, 265 đề
  xuất classified có thể đưa qua bộ lọc, 622 bài đã có đề xuất trong seed, 1.526
  bài đã có reservation trước đó và 76 bản ghi bị quarantine khi đọc nguồn.
- Supervisor đã khởi động campaign `kol-continuous-20261225-018` từ dataset 017.
  Chế độ `--saved-requests` đọc danh sách request đã khóa và tái sử dụng đề xuất
  đã lưu. Nó đi qua gán nhãn, lọc trùng, kiểm tra split frozen rồi train PhoBERT
  trên Colab. Supervisor kết thúc sau lượt xử lý dữ liệu đã lưu. Chi tiết chọn
  mẫu trong `round-01/saved-input-selection.json` của 018.
- Đã xác minh ưu đãi Beeknoee 100% trước khi chạy, quota ngày trước lượt là 0,
  cap campaign là 1.800 HTTP và batch tối đa 10 bài. 40 test liên quan và Ruff đạt.
- 21:16 lượt 018 còn 1.222 bài chờ. Code batch giảm kích thước sau phản hồi lỗi
  và từng giữ ở 1 dù các lượt sau thành công. Bản sửa nạp kích thước gần nhất từ
  tiến độ và tăng gấp đôi sau 3 batch đầy đủ thành công, tối đa 10. Khi ưu đãi
  kết thúc, giữ các request chưa gửi và trả nhãn đã commit để pipeline có thể
  tạo dataset và train nếu đủ mẫu. 50 test liên quan đạt.
- Đã dừng ở ranh giới batch và xác minh journal có 436 HTTP đã ghi nhận,
  không có item chưa commit. Khởi động lại đúng 018 với code mới, log đã vào
  lại stage labeling. Giữ nguyên danh sách request, cap API và deadline.
- Sau khi resume, tiến độ thực tế đã tăng từ 1 lên 2 bài/request sau chuỗi
  batch đạt điều kiện. Đã reserve 441 HTTP tại mốc kiểm, còn 1.216 bài theo
  snapshot batch gần nhất. Chưa xác nhận giữ ổn định 10 bài/request.
- 22:10 lượt đã trở lại 10 bài/request. Batch 507 dừng lượt do lỗi kết nối
  `beeknoee_connection_failed_no_retry`, journal lưu 1.289 proposal và 46 lỗi.
  Sau khi xác minh ưu đãi 100% và usage, khôi phục đúng 018 từ bài chưa gửi,
  audit `recovery-audits/teacher-transport-recovery-1798211902.json`. Bản sửa
  giữ batch đã lỗi, tiếp tục batch mới sau lỗi kết nối lẻ và dừng nếu 3 lỗi kết
  nối liên tiếp. Đã ghi thành công batch 508 với 5 bài sau resume. Khởi động
  lại watcher PID23224 vì tiến trình theo dõi cũ đã dừng. 51 test đạt.
- 23:03 người dùng yêu cầu dừng gán nhãn và tiếp tục train từ kết quả đã có.
  Dừng sau batch đang chạy, journal `quick_check=ok`, 561 HTTP, 1.687 proposal,
  98 lỗi và 222 bài chưa gửi. Thêm marker `round-01/stop-labeling.request` để
  chuyển tiếp bằng proposal đã lưu và giữ hàng chờ. Khởi động lại 018 sau audit
  `recovery-audits/finish-labeling-1798214718.json`. Probe Colab kết nối tốt,
  T4 đủ điều kiện, chưa cấp runtime tại mốc đó. 52 test liên quan đạt.
- 23:44 đã kiểm tra dataset 018 có 9.650 train, 142 dev và 141 test, tăng 1.474
  mẫu train so với 017. Run `1e0b800f2db545f1` đã tải đủ bundle, Tesla T4 đang
  báo phase training, chưa ghi điểm dev cuối tại mốc kiểm tra.
- Mốc cuối của run lúc 00:44:43 ngày 26/12 ghi `finished` và
  `cleanup_confirmed=true`. Đối chiếu `round-01/training/run.json`,
  `round-01/dataset/manifest.json` và `best-candidate.json`: 66,90% dev
  micro-F1 trên nhãn AI, checkpoint ghi `deployed=false`.

### Khôi phục 017 sau khi đổi tài khoản Colab — 24/12/2026, 15:41

- Người dùng cấp quyền Service Usage Consumer trên `crawl-data-se363`. Probe
  ban đầu trả `USER_PROJECT_DENIED`, sau khi quyền có hiệu lực trả HTTP 200,
  T4 Standard eligible, danh sách runtime rỗng trong kết nối hiện tại.
- Run mới `7710d8f34098453b` dùng lại bundle và dataset 8176/142/141, một lượt
  cấp T4, 4 epoch tối đa 3 giờ, deadline campaign giữ đến 19:58:01.
  Journal 017 quick_check đạt và giữ 20 HTTP. Audit tại
  `recovery-audits/colab-identity-recovery-20261224-154052/resume.json` trong 017.
  Giữ run cũ và log trong `round-01/training-before-identity-recovery-20261224-154052`.
- 15:42 Colab cấp Tesla T4, controller xác minh 134217728/413975948 byte upload.
  Supervisor `campaign_running`, tổng ngày 1819 HTTP, chưa có epoch.

### Lượt phục hồi GPU mới cho 017 — 24/12/2026, 12:59

- Người dùng xác nhận mở lượt phục hồi. Chuẩn bị run `3606d0b47e76417e`, một lượt
  cấp T4, tối đa 3 giờ training tính từ lúc controller chạy. Giữ deadline
  campaign 19:58:01. Kiểm tra SHA-256 của bundle, seed và SQLite trước khi resume.
- Lưu run cũ ở `round-01/training-before-quota-recovery-20261224-125904` sau khi
  probe xác nhận không còn runtime. Audit tại
  `recovery-audits/authorized-quota-recovery-20261224-125904/resume.json` của 017.
  Supervisor đã khởi động cùng campaign. Dataset 8176/142/141 và journal 017
  20 HTTP được tái sử dụng.
- 13:00 Colab từ chối lượt cấp T4 duy nhất của run mới với
  `QUOTA_EXCEEDED_USAGE_TIME`. Campaign về `needs_attention`, chưa có GPU,
  upload hoặc epoch. Tổng HTTP gán nhãn ngày vẫn 1819. Không cấp thêm lượt thử.
- Kiểm tra incident `7cf179fe27c3d512` lúc 13:01–13:02. Run
  `3606d0b47e76417e` đã dùng 1/1 lượt cấp runtime, upload 0 byte và chưa
  xác nhận cleanup. Host recovery thoát mã 1, không có probe cho incident này.
  Journal SQLite `quick_check=ok`, 20 batch cho 102 bài và cap campaign 20 HTTP.
  Supervisor còn hoạt động ở `needs_attention`, tiến trình campaign đã thoát.
  Giữ nguyên deadline và ngân sách. Audit
  `recovery-audits/colab-quota-blocked-7cf179fe27c3d512.json` trong 017.

### Khôi phục controller Colab của 017 — 24/12/2026, 12:39

- Run `04f2fe9c47ff4757` dừng ở `resuming_controller` với `controller_error`.
  Kiểm tra từ host trả HTTP 404 cho runtime cũ, danh sách runtime rỗng và T4
  standard đủ điều kiện. Mã HTTP của lỗi ban đầu chưa được ghi. Sửa `Colab.exists`
  để lưu mã HTTP an toàn khi truy vấn trạng thái thất bại. 55 test controller và
  watcher đạt, Ruff đạt.
- Xác minh bundle SHA-256, dataset giữ toàn bộ mẫu seed và journal SQLite hợp lệ.
  Resume cùng campaign/run với attempt còn lại, deadline cũ và cap gán nhãn 20.
  Audit `recovery-audits/runtime-status-recovery-1798090754/resume.json` trong 017.
  Lượt gán nhãn bổ sung đã gửi riêng 18 HTTP cho 98 bài, lưu 88 proposal và 10 lỗi
  output thiếu trong `manual-deepseek-017-20261224-121827-de37f`. Dataset đóng gói
  của run 017 vẫn dùng nhãn đã chốt trước đó.
- 12:40 đã vượt qua bước khởi động controller nhưng Colab từ chối cấp T4 ở
  attempt 2/2 với `QUOTA_EXCEEDED_USAGE_TIME`. Supervisor trở về `needs_attention`,
  chưa có GPU, upload hoặc epoch. Tổng HTTP gán nhãn trong ngày là 1819, gồm 18
  của lượt bổ sung và 1 request thử. Chưa tăng thêm ngân sách GPU.
- Kiểm tra incident `00b1ae71667e4c66` lúc 12:42 xác nhận run đã dùng 2/2
  lượt cấp runtime, chưa upload byte nào và chưa xác nhận cleanup. Host recovery
  thoát mã 1, không có probe cho incident này. Journal 017 có 20 batch và
  `quick_check=ok`. Giữ 017 ở `needs_attention` vì đã hết lượt cấp runtime.
  Audit `recovery-audits/colab-quota-blocked-00b1ae71667e4c66.json` trong 017.

### Campaign 017 tiếp tục từ raw đã lưu — 24/12/2026, 11:16

- Incident `8001ca3780186dd3` ghi `RuntimeError` lúc 11:11:46 ở stage
  `crawling`. Nguồn `creator-07` dừng giữa chừng, hai PID crawler đã thoát,
  97 bản ghi đã lưu đọc được qua adapter V2. Log campaign chỉ ghi loại lỗi.
  Nhánh timeout của subprocess phù hợp dấu vết, chưa xác minh được thông báo
  ngoại lệ cụ thể. Chưa có run Colab cho 017 hay probe host của incident này.
- Journal `quick_check=ok`, trước resume có 0 reservation và 0 HTTP; quota
  ngày 1780/1800, cap 017 là 20, deadline 19:58:01. Hash manifest, labels và
  baseline metrics của seed 016 khớp identity 017. Run 016 đã xác nhận cleanup.
- Resume một lần qua supervisor sau khi supervisor cũ thoát. 017 đã đi qua
  8 nguồn raw hiện có, tái sử dụng đủ 97 bản ghi của `creator-07`, và bắt đầu
  `crawl-08` trong cùng round, đã ghi 7 bản ghi raw mới tại mốc kiểm.
  Audit `recovery-audits/crawl-interrupted-8001ca3780186dd3.json`.
  41 test liên quan đạt. Mốc này mới xác nhận tiến triển crawler, chưa xác nhận
  gán nhãn, cấp GPU hoặc training.

### Phục hồi 017 bằng nén checkpoint lossless — 24/12/2026, 09:01

- Agent watcher đã chẩn đoán lỗi dung lượng lúc 08:00 và blocked, không tự
  giảm ngưỡng 12 GiB hoặc xóa dữ liệu. 08:55 C: còn 9,02 GiB, D: 6,16 GiB.
  Thử `compact.exe /C` trên một object SHA256 của 010 finished: hash sau nén
  khớp nguyên vẹn, giảm 236689753 byte allocated. Không đổi đường dẫn/hardlink.
- Thêm `kol.training_storage`: preflight campaign dưới 12 GiB tự nén NTFS
  object lớn của run finished/cleanup_confirmed, kiểm SHA trước/sau, audit,
  tối đa 3 file song song, dừng khi đủ 13 GiB hoặc hết file/deadline/stop.
  Nếu vẫn dưới 12 GiB báo `CampaignDiskSpaceError`; dashboard hiện stage/lỗi.
  43 targeted tests đạt, Ruff đạt; dashboard restart/HTTP 200.
- Resume đúng 017 với audit `lossless-storage-recovery-1798077638.json` giữ
  identity/cap20/deadline19:58:01, journal 0, không tạo campaign/Colab mới.
  09:01 stage `reclaiming_storage`, audit `storage-compression-1798077644.json`,
  đang nén 3 object, chưa đạt ngưỡng và chưa bắt đầu cào/gán nhãn/train.
- Nén song song trên máy này quá chậm (3 object đầu ~6 phút, timeout nhưng
  hash sau nén vẫn khớp, giảm ~0,60 GiB). Đổi code cho các lượt sau sang nén
  tuần tự và phân biệt nén một phần đã kiểm hash. 09:14 đã chuyển 9 thư mục
  bundle của các round finished sang `D:\Data\kol-phobert-bundle-archive`,
  kiểm SHA của từng ZIP và export, tạo junction NTFS giữ nguyên đường dẫn C:
  cũ, chỉ dọn bản trùng sau khi kiểm cả đích và junction. Audit
  `bundle-archive-resume-1798078191.json`; thử tạo junction đầu đã rollback
  nguồn và tái sử dụng bản copy đã kiểm, audit `bundle-archive-*.json`.
  Ổ C: đã 13,3 GiB, D: 2,76 GiB; campaign còn chờ nhóm nén đang chạy kết thúc
  và tự kiểm lại dung lượng. Không chuyển/xóa checkpoint, dataset hoặc journal.
- **09:18:46 đã tự vượt guard dung lượng:** audit compression status
  `space_available`, 6 object đã kiểm hash, C: 13,75 GiB; 017 chuyển sang
  `selecting_creators`, supervisor campaign_running, watcher không incident.
  Quota ngày 1780/1800 và cap 017 là 20 giữ nguyên tại mốc kiểm. Code nén
  tuần tự cho lượt tiếp theo đã chạy lại 43 tests đạt và Ruff đạt; process
  017 hiện hành đã dùng bản song song, không cần restart thêm.

### Campaign 017 bị chặn bởi dung lượng ổ C: — 24/12/2026, 08:00

- Incident watcher `85b23157887e85b5`: campaign `kol-continuous-20261224-017`
  ở `needs_attention/RuntimeError` từ 07:58:02. Journal quick_check OK, 0
  reservation/0 HTTP, round-01 trống, chưa có run Colab. Log chỉ ghi loại lỗi.
  Đối chiếu thứ tự thực thi trong `autotrain.campaign` và dung lượng thực tế
  9,01 GiB xác định guard tối thiểu 12 GiB trước selecting_creators là nguyên
  nhân phù hợp với toàn bộ bằng chứng. Thiếu khoảng 2,99 GiB.
- Supervisor PID34564 và watcher PID30976 còn sống, child PID9032 đã thoát,
  không có stop.request ở ba cấp. Host recovery exit 1, không có host-colab-probe.json.
  Run trước `7133ef275cff4536` (016) finished, cleanup_confirmed=true.
  Hash manifest, combined-labels và baseline metrics của seed 016 khớp identity 017.
  Quota HTTP ngày 1780/1800, cap 017 vẫn 20; deadline campaign 19:58:01.
- Audit `recovery-audits/disk-space-blocked-85b23157887e85b5.json` trong 017.
  Giữ nguyên guard, dữ liệu, checkpoint, state và ngân sách. Chưa resume vì
  cần bổ sung dung lượng ổ C: đạt ngưỡng 12 GiB trong deadline hiện hành.

### Campaign 015 phục hồi đã train xong, chuyển sang 016 — 24/12/2026, 00:05

- Run `82eb46d75c8e4eea` finished lúc 23:56:24 ngày 23/12, 4 epoch, best epoch3,
  cleanup_confirmed=true, checkpoint tồn tại. Dataset 6703/142/141, chưa đo test.
  Broad dev micro .653543/macro .428116; so best012 .650350/.445229, micro tăng
  nhưng macro giảm nên supervisor giữ best012. So 014 (.666667/.430801), cả hai
  điểm broad giảm; không tuyên bố 015 là model tốt nhất.
- Child dev micro .454308/precision .664122/recall .345238, gate đạt; 227/263
  child head (61 cấp2,153 cấp3,13 cấp4). 014 có .458427/.528497/.404762 và 226
  head; 015 tăng precision, giảm recall/micro. All-node dev micro .533752.
  Registry phobert-latest trỏ 015, seed_round cũng đã cập nhật 015; best pointer
  vẫn 012. Điểm dựa vào nhãn AI, chưa benchmark nhãn người và chưa deploy.
- Supervisor tự bắt đầu `kol-continuous-20261224-016`, đang crawling lúc 00:05,
  quota ngày mới 0/1800 tại mốc kiểm. Watcher heartbeat mới, không incident.

### Watcher phục vụ cả lượt phục hồi mới — 23/12/2026, 23:09

- Watcher cũ còn heartbeat nhưng giới hạn 3 sự cố cùng loại/campaign đã chạm
  ngưỡng từ 3 lỗi RuntimeError của run cũ. Sửa giới hạn theo đúng training run
  khi đối chiếu được heartbeat lỗi controller; record legacy được tính theo
  thời điểm tạo run. Giữ tất cả attempts/history, dedup sự cố và giới hạn 3
  lần cho cùng loại lỗi trong một run; lỗi ngoài training vẫn theo campaign.
  52 targeted tests đạt, Ruff check/format đạt. Không thay ngân sách GPU/API.
- Restart riêng watcher PID30976, heartbeat mới, không có incident/agent đang
  chạy. Campaign 015 run `82eb46d75c8e4eea` giữ nguyên, Tesla T4, upload đủ
  410588768 byte, remote phase `training`/controller `monitoring` lúc 23:09,
  chưa có epoch đã đồng bộ. Không restart supervisor hoặc controller. Chưa
  xảy ra lỗi thật mới để kiểm toàn bộ cơ chế tự sửa của lần train này.

### Mở lượt phục hồi GPU 015 theo yêu cầu — 23/12/2026, 23:00

- Người dùng đã xác nhận mở lượt phục hồi mới sau khi được giải thích dữ liệu,
  nhãn/checkpoint được giữ. Probe host HTTP 200, T4 standard eligible, không có
  runtime hiện hữu; ổ C: còn 12,96 GiB. Bundle SHA256 khớp, assert_locked toàn bộ
  seed 014 đạt, journal quick_check ok, 381 reservation/250 HTTP. Cả 3 lần cấp
  cũ đã xác minh lỗi `QUOTA_EXCEEDED_USAGE_TIME`, không có epoch/upload.
- Chuẩn bị run mới `82eb46d75c8e4eea` từ đúng bundle cũ: 4 epoch, tối đa 1 T4,
  deadline training 3 giờ tính khi controller chạy. Lưu run cũ và events tại
  `round-01/training-before-quota-recovery-20261223-225950` với cleanup xác minh
  runtime vắng mặt. Không reset hoặc xóa lịch sử 3 lần cấp cũ.
- Audit `recovery-audits/quota-recovery-20261223-225950/authorization.json`
  ghi old/new run, probe và phần credit 2,96 giờ trong thời gian thực tế bị chặn
  từ 16:10 đến 23:00. Deadline campaign mới 02:15:09 ngày 24/12, đủ 3 giờ train
  và 15 phút chuẩn bị. Giữ created_at, identity, api_cap250, dataset, bundle,
  seed và best checkpoint. Supervisor đã restart, 23:00 đang sử dụng lại raw cũ,
  labeling đọc/lọc local, budget_exhausted=true, HTTP vẫn 250. Run mới prepared
  0/1, chưa có GPU hoặc epoch mới.
- **23:02:48 phục hồi đã cấp GPU thành công:** controller run mới 1/1, xác nhận
  Tesla T4, đang uploading_bundle, 67108864/410588768 byte đã verify; deadline
  training 02:01:49 ngày 24/12. Dashboard HTTP 200 và dataset 6703/142/141,
  journal quick_check ok, 381 reservation/250 HTTP giữ nguyên. Chưa có epoch
  mới; tiếp tục chạy nền, kiểm upload/job/epoch thực tế trước khi báo hoàn tất.

### Campaign 015 hết lượt cấp GPU bổ sung — 23/12/2026, 16:13

- Sự cố watcher `9d9b3ae79a641f7f` trùng heartbeat campaign. Run
  `1ca135bc3faf422f` đã dùng 3/3 attempt, lần thứ ba bị Colab từ chối lúc
  16:10:44 với `runtime_creation_rejected`, RPC 9 (`FAILED_PRECONDITION`).
  Chưa có lý do chi tiết được xác nhận, chưa cấp GPU, upload hay epoch mới.
  Probe host lúc 16:11 trả HTTP 200, T4 standard eligible, không có runtime;
  host recovery exit 1. Eligible không bảo đảm cấp phát thành công.
- Supervisor PID34120 và watcher PID31784 còn sống, child campaign/controller
  đã thoát, không có stop.request ở ba cấp. Giữ `needs_attention` vì đã hết
  ngân sách runtime. Deadline training 16:55:42, campaign 23:17:29 giữ nguyên.
- Bundle SHA256 khớp, journal read-only quick_check ok, 381 reservation /
  353 proposal / 28 lỗi / 0 chưa commit, 250 HTTP batch, quota ngày 1800/1800.
  Cả hai dataset có 6703/142/141 row, đủ seed 014 và frozen dev/test giống từng
  dòng. Ổ C: còn 14,86 GiB. Kiểm thử guard tạo runtime/recovery: 20 passed,
  31 deselected. Audit tại `recovery-audits/runtime-budget-exhausted-9d9b3ae79a641f7f.json`
  của campaign 015. Chưa có bằng chứng sửa được lỗi cấp phát bằng code local.
  Cần quyết định ngân sách mới từ người dùng nếu muốn cấp runtime khác.

### Thử thêm một lượt cấp GPU theo yêu cầu người dùng — 23/12/2026, 16:10

- Người dùng yêu cầu xử lý tiếp sau khi được thông báo đã hết 2/2 lượt cấp GPU.
  Chọn đúng một lượt T4 bổ sung trong deadline training cũ 16:55:42, không đổi
  quota teacher hoặc thời gian campaign. Probe host xác nhận HTTP 200, T4
  eligible, không có runtime; còn 14,87 GiB ổ C:. Bundle SHA256 khớp, journal
  quick_check ok, 381 reservation/250 HTTP, không có stop/request hoặc child cũ.
- Audit `recovery-audits/additional-runtime-1798016988/authorization.json` tại
  015 ghi rõ max_runtimes 2→3; giữ run `1ca135bc3faf422f` và hai attempt cũ.
  Host recovery thành công, audit `local-colab-resume-1798016997.json`, supervisor
  chạy lại đúng 015 lúc 16:09:57. 16:10 đang đọc/lọc dữ liệu cũ, journal 250 HTTP,
  chưa thử attempt thứ ba hoặc có GPU/epoch mới.
- Controller bổ sung chẩn đoán mã số RPC operation (1–16) khi Colab từ chối,
  không ghi message/body provider; dashboard hiển thị mã và lý do chuẩn nếu có.
  Giữ mã `runtime_creation_rejected` và hỗ trợ watcher với lớp lỗi mới.
  65 targeted tests passed, Ruff check/format đạt; dashboard đã restart.
  Chỉ thêm đúng một attempt đã được yêu cầu, không tự tăng thêm nếu provider
  tiếp tục từ chối. Chưa chứng minh có thể cấp GPU.
- 16:11 attempt3/3 bị Colab từ chối, mã RPC 9 (FAILED_PRECONDITION). Đã gọi
  GET /v1/operations bằng OAuth hiện có, HTTP 200, đối chiếu chính xác runtime
  của cả 3 attempt: đều `QUOTA_EXCEEDED_USAGE_TIME`, không có RetryInfo hoặc
  thời điểm cấp lại. Audit `provider-quota-confirmed-1798017175.json`, chỉ lưu
  mã/reason allowlist và định danh operation; không log raw body. Sửa controller
  lưu reason này khi lỗi, watcher chặn retry cấp runtime nếu đã biết hết quota
  thời gian, dashboard báo nguyên nhân cụ thể. 65 targeted tests và Ruff đạt;
  dashboard API thực tế trả 200, needs_attention, reason đã xác minh. Chưa có
  GPU/upload/epoch mới; không có cách sửa code để cấp lại hạn mức phía Colab.
  Giữ dataset/run/deadline, không cấp attempt thứ tư hoặc đổi backend.

### Sửa dashboard mất kết nối khi chưa cấp GPU — 23/12/2026, 15:58

- Trang 8767 trả 200 nhưng `/api/status` trả 500 do đọc `.get("gpu")` trên
  `hardware=null` trong run 015. Sửa nhánh round và bootstrap, giải thích lỗi
  `runtime_creation_rejected` cùng số lượt cấp đã dùng. 14 dashboard tests đạt
  (HTTP và renderer), Ruff đạt; restart riêng dashboard, API thật trả 200 với
  381 reservation, 353 proposal, 28 lỗi, 250 HTTP. Campaign khi đó vẫn dừng.

### Campaign 015 hết ngân sách runtime — 23/12/2026, 15:58

- Sự cố watcher `1557cca19ca44c57` vẫn trùng heartbeat campaign hiện tại.
  Probe host lúc 15:56 trả HTTP 200, T4 standard eligible, danh sách runtime rỗng;
  host recovery exit 1. Log run `1ca135bc3faf422f` xác nhận lần tạo thứ 2/2
  bị Colab từ chối (`runtime_creation_rejected`), chưa upload hay có epoch mới.
  Controller không lưu chi tiết lỗi operation nên chưa xác định được lý do từ chối.
- Supervisor PID3476 còn heartbeat ở needs_attention, watcher PID31784 còn sống,
  PID campaign/controller đã thoát; không có stop.request ở ba cấp lúc kiểm.
  Guard hiện hành chặn tạo runtime thứ ba. Deadline training 16:55:42 và campaign
  23:17:29 vẫn được giữ. Giữ needs_attention, chưa resume vì đã hết attempt.
- Kiểm tra SHA256 bundle khớp, SQLite read-only quick_check ok, 381 reservation /
  353 proposal / 28 lỗi / 0 chưa commit, 250 HTTP batch, quota ngày 1800/1800.
  Cả dataset broad và hierarchy có 6703/142/141, đủ row seed 014 và frozen dev/test
  giống từng dòng. Kiểm guard liên quan: 18 passed, 32 deselected.
- Audit `recovery-audits/runtime-budget-exhausted-20261223-155849.json` tại 015.
  Phiên này chỉ ghi audit và context. Muốn thử cấp runtime khác cần quyết định
  ngân sách mới từ người dùng; chưa có bằng chứng cần sửa code để xử lý rejection.

### Watchdog tự khôi phục lỗi tạo runtime 015 — 23/12/2026, 15:53

- Watcher đã gọi Codex cho sự cố `e23395095df33c11` lúc 13:56, nhưng agent
  sandbox không probe được OAuth/DPAPI. Host recovery cũ chỉ nhận SSLError
  ở upload nên trả exit 1 trước khi probe lỗi creating_runtime. Dedup giữ
  marker blocked ngay cả khi agent exit 0.
- Probe host trực tiếp trả HTTP 200, T4 standard eligible, không có runtime.
  Bổ sung recovery cho RuntimeError ở creating_runtime (gồm mã controller_error
  cũ và các mã creation mới), chỉ khi chưa chuẩn bị/upload, có probe xác nhận
  runtime cũ vắng mặt, T4 eligible, còn attempt và deadline. Sự cố cũ đã bị
  bỏ qua trước probe được kiểm lại đúng một lần; giữ stop và guard hiện có.
  50 targeted tests passed; Ruff check/format đạt.
- Restart watcher PID31784; chính watcher probe thành công lúc 15:53:15,
  tạo audit `recovery-audits/local-colab-resume-1798016005.json` và restart
  supervisor lúc 15:53:28, marker resuming/host exit 0. Campaign 015 đang
  chạy lại, dùng 12 nguồn raw đã lưu và 250 HTTP journal cũ; labeling đọc/lọc
  local với budget_exhausted=true. Giữ run `1ca135bc3faf422f`, bundle, quota,
  deadline training 16:55:42 và phần runtime còn lại (1/2 đã ghi). Tại mốc
  15:54 chưa cấp GPU hoặc có epoch mới.
- 15:55:47 controller đã gọi tạo runtime lần thứ 2/2, nhưng operation Colab
  trả lỗi `runtime_creation_rejected` lúc 15:55:53, hardware=null/upload=0,
  không có epoch mới. Probe sau lỗi vẫn HTTP 200, T4 eligible, không có runtime
  hiện hữu. Điều kiện eligible không bảo đảm cấp phát runtime thành công.
  Journal quick_check ok, 381 reservation và 250 HTTP giữ nguyên. Cơ chế watcher
  đã thực sự chạy lại đúng campaign/run; provider từ chối cả phần attempt còn lại.
  Campaign quay về needs_attention, không còn attempt trong run này; chưa biết
  lý do rejection chi tiết từ operation. Chưa cấp thêm budget hoặc resume lần nữa.

### Campaign 015 lỗi tạo runtime Colab — 23/12/2026, 14:00

- 014 đã finished; 015 thu được 1621 bài mới, 329 nhãn mới sử dụng được.
  Dataset 6703/142/141, đối chiếu đủ 6657 row seed 014 giữ nguyên,
  frozen dev/test giống từng dòng. Journal quick_check ok, 381 reservation /
  353 proposal / 28 lỗi / 0 chưa commit, 250 HTTP batch; quota ngày 1800/1800.
- Run `1ca135bc3faf422f` báo `RuntimeError/controller_error` ở `creating_runtime`
  lúc 13:55:49, attempt 1/2, hardware chưa xác minh, chưa upload/epoch mới.
  Bundle 410588768 byte khớp SHA256. Deadline training 16:55:42, campaign
  23:17:29 cùng ngày; C: còn khoảng 14,26 GiB. Supervisor PID36124 giữ
  heartbeat, campaign/controller cũ đã thoát, không thấy stop.request ba cấp.
- Host recovery exit 1, chưa có `host-colab-probe.json` cho sự cố
  `e23395095df33c11`. Probe trong sandbox trả RuntimeError, yêu cầu probe host
  ngoài sandbox bị hệ thống từ chối (`approval request failed`). Chưa xác minh
  runtime còn tồn tại, T4 đủ điều kiện hay nguyên nhân cụ thể của lỗi cấp phát.
  Controller trước đây gộp cả ba lỗi tạo runtime thành controller_error; đã thêm
  mã chẩn đoán allowlist cho không đủ điều kiện, operation không hợp lệ và
  tạo runtime bị từ chối. 45 targeted tests đạt, Ruff check/format đạt.
- Giữ needs_attention, chưa resume, không đổi quota/deadline hoặc attempt.
  Audit `recovery-audits/runtime-creation-blocked-20261223-135959.json` tại 015.
  Cần probe host xác minh trạng thái runtime/GPU trước khi quyết định khôi phục.
  Bản sửa chỉ cải thiện chẩn đoán lần chạy sau, chưa chứng minh đã sửa được lỗi 015.

### Watchdog tự khôi phục014 sau khi nạp lại code — 23/12/2026, 10:25

- Agent tự động trước đó đã sửa guard serial nhưng watcher cũ còn giữ module
  trong RAM, dedup sự cố đã blocked; phiên agent sandbox không probe được DPAPI.
  Sửa watcher gọi host recovery trong subprocess mới, dùng đúng event từ state;
  sau agent exit mà sự cố còn tồn tại, gọi lại host đúng1 lần với code mới.
  Một sự cố blocked cũ cũng được kiểm lại đúng1 lần, có marker host_retry_at.
- Controller tải tuần tự retry tối đa3 lần/chunk idempotent, làm mới proxy khi
  lỗi tạm thời/TLS chung, tiếp tục kiểm HTTPS và checksum, dừng lỗi chứng chỉ.
  Probe-upload chọn chunk tiếp theo từ verified offset, không chỉ chunk đầu.
  Cho phép resume cùng runtime khi probe xác minh thành công; nếu runtime cũ
  vắng mặt, dùng phần thay thế còn lại kể cả upload dở. Không đổi deadline/quota.
- Đã restart watcher và quan sát **chính watcher** retry sự cố014 lúc10:20:39,
  host probe mới xác nhận runtime cũ vắng mặt, đã ghi
  `recovery-audits/local-colab-resume-1797996058.json` và tự restart supervisor.
  Launcher cũ còn giữ pipe của process nền nên host helper chưa thoát dù
  supervisor đã running. Sửa subprocess host/launcher dùng DEVNULL; dừng đúng
  watcher/helper cũ, giữ supervisor/campaign, ghi `watcher-recovery-verification.json`
  trong thư mục sự cố22eb19d8f2eb3da9 và bật watcher PID11168. Marker resuming.
- 014 chạy lại cùng run, attempt2/2, Tesla T4, deadline13:00:58 giữ nguyên;
  10:25 đã verify67108864/409951911 byte trên runtime thay thế, 10:29:55
  upload đủ409951911 byte, remote job đã launch/monitoring, không báo lỗi;
  API used1550, journal1800/1713/87 giữ nguyên. Watchdog heartbeat mới,
  không incident. Chưa có epoch014.67 targeted tests, toàn suite455 passed/
  62 skipped; kiểm thêm watcher10 tests đạt sau sửa guard cuối, Ruff đạt.

### Watcher phát hiện lỗi tải bundle của 014 — 23/12/2026, 10:10

- 013 đã finished, supervisor chuyển sang 014. Campaign 014 có 1800 bài mới,
  1439 nhãn mới sử dụng được; dataset 6374/142/141. Đối chiếu đủ 5242 row của
  seed 013 giống từng dòng, frozen dev/test giữ nguyên. Journal quick_check ok,
  1800 reservation / 1713 proposal / 87 lỗi / 0 chưa commit; 1550 HTTP/ngày.
- Run `5e15d4fe4c9c4174`, Tesla T4, attempt 1/2, bundle SHA256 khớp.
  Controller đã xác minh 268435456/409951911 byte, trong đó 128MiB sau khi
  fallback tuần tự, rồi dừng lúc 10:05:13 với SSLError/tls_error tại uploading_bundle.
  Chưa có epoch mới. Host probe 10:06 xác nhận HTTP200 và runtime đó còn tồn tại.
- Sửa guard của watcher để cho phép đúng một lần probe upload có checksum khi
  serial fallback đã có tiến triển xác minh dở dang, vẫn yêu cầu đúng runtime/run,
  proof mới, ngân sách còn lại và kiểm lại stop/incident sau probe. Trường hợp
  không có tiến triển hoặc đã phục hồi một lần vẫn bị chặn. 50 targeted tests
  passed/3 skipped/1 deselected, Ruff check/format đạt. Test DPAPI riêng thất bại
  trong sandbox; probe thật cũng thất bại ở `colab_control.protect`.
- Yêu cầu chạy probe bằng host ngoài sandbox bị hệ thống từ chối (approval request
  failed). Chưa rõ subtype TLS cụ thể, chưa có proof tải thử xác minh mới.
  Giữ needs_attention, chưa resume hoặc restart watcher/supervisor. Audit
  `recovery-audits/serial-upload-blocked-20261223-100959.json` tại 014.
  Deadline train 13:00:58, campaign 14:12:31 ngày 23/12; C: còn 20,4GiB.
  Supervisor PID24132 còn heartbeat; campaign/controller cũ đã thoát, không thấy
  stop.request tại ba cấp. Bản sửa đã kiểm cục bộ, chưa chạy trên host watcher
  hiện hành. Cần proof upload đã xác minh từ host có quyền OAuth hiện có để
  resume cùng run trong deadline còn lại, không tăng quota/budget.

### Khôi phục013 và sửa giới hạn Watchdog — 23/12/2026, 01:34

- Watchdog cũ đã phát hiện lỗi013, gọi Codex lúc22:45, nhưng phiên sandbox
  bị chặn Windows DPAPI khi probe OAuth; agent exit0 mà campaign vẫn lỗi,
  marker cũ ghi finished. Người dùng phát hiện lỗi chưa sửa và yêu cầu xử lý.
- Host `colab-control.ps1 -Command probe` trả HTTP200, T4 eligible, runtime
  cũ vắng mặt. Người dùng giao chọn phương án khôi phục: cấp đúng1 runtime
  thay thế, lượt khôi phục mới3h vì deadline cũ còn khoảng20 phút (012 mất42
  phút); giữ dataset, bundle SHA, campaign và journal208/182/26/143 HTTP.
  Audit `tls-recovery-new-budget-20261223-012753.json`; old run đã ghi cleanup
  observed_absent và lưu `round-01/training-before-tls-recovery-20261223-012753`.
  Run mới `50c665fa75184d44` max_runtimes1, không gọi lại teacher.
- Runtime thay thế Tesla T4 đạt nhưng song song PUT vẫn SSLError/tls_error
  trước khi có upload progress. Host probe PUT nhỏ và 4MiB thật tuần tự trên
  chính runtime này thành công, checksum remote khớp phần đầu bundle; lưu
  `training/serial-upload-verification.json`. Audit `serial-upload-rejoin-20261223-013207.json`
  rồi resume cùng run/runtime/deadline mới, `upload_parallelism=1`.
- Controller hỗ trợ fallback PUT tuần tự khi TLS chung gặp ở nhóm song song,
  vẫn kiểm kết nối TLS và checksum mỗi nhóm; lỗi chứng chỉ dừng. CLI mới
  `probe-upload` kiểm đúng runtime/bundle hiện hành, truyền và xác minh một
  chunk. Watchdog chạy probe qua controller host có quyền DPAPI đã có, chỉ
  resume trong ngân sách còn lại nếu probe xác minh runtime vắng/được thay
  hoặc chunk tuần tự thành công trên runtime còn sống. Không chạy lệnh tùy ý
  ngoài sandbox. Exit0 mà vẫn needs_attention được đánh dấu blocked và
  dashboard báo rõ.58 targeted tests, toàn suite446 passed/62 skipped, Ruff đạt. Chưa kiểm toàn bộ nhánh tự
  phục hồi mới bằng lỗi thật tiếp theo; hiện host đã xử lý trực tiếp sự cố013.
- Supervisor PID24132, watcher mới PID8028, dashboard hoạt động.01:34 upload
  tuần tự113→180MB/406MB, lúc01:36 đã314MB/406MB đã xác minh.01:38 upload
  đủ406028787 byte, remote đã qua verifying_bundle sang installing_dependencies;
  controller đang backoff Colab60s theo limit, API running/training_colab,
  chưa có epoch mới. Watcher heartbeat mới. Kiểm thêm host serial-probe rejoin
  giả lập giữ runtime/deadline đạt (4 watcher tests).

### Watcher phát hiện lỗi upload Colab của 013 — 22/12/2026, 22:48

- 013 có 1303 bài mới, đã build dataset và bundle. Campaign báo RuntimeError
  lúc22:44:59; `round-01/training/run.json` xác định SSLError / tls_error tại
  uploading_bundle, uploaded_bytes=0, đã cấp Tesla T4, chưa có epoch mới.
- Journal quick_check ok, 208 reservation / 182 proposal / 26 lỗi / 0 chưa
  commit, 143 HTTP batch; quota ngày1800/1800. Bundle SHA256 khớp run.json,
  C: còn23,7GiB. Supervisor PID34432 còn sống ở needs_attention; PID campaign
  và controller đã kết thúc. Không thấy stop.request tại ba cấp lúc kiểm tra.
- Kiểm GET runtime/proxy bằng phiên OAuth hiện có bị chặn ở Windows DPAPI
  trong sandbox; yêu cầu chạy ngoài sandbox bị từ chối (approval request failed).
  Chưa xác định được subtype TLS, runtime còn sống hay cleanup đã hoàn tất.
  Theo policy TLS chưa rõ, giữ needs_attention và không retry mù.
- Audit `recovery-audits/tls-upload-blocked-20261222-224830.json` tại013.
  Chưa resume; cần kiểm được runtime/proxy với quyền phiên OAuth hiện có,
  kiểm stop và deadline trước khi phục hồi đúng lượt. Deadline train01:44:12,
  campaign07:45:41 ngày23/12, attempt1/2; không cấp thêm budget, không sửa
  code/credential/state hoặc gọi API gán nhãn. Chưa xác nhận tiến triển train.

### Giám sát và gọi Codex tự phục hồi lỗi training — 22/12/2026, 16:48

- Người dùng yêu cầu agent tự kiểm tra và sửa khi có lỗi, không chờ chat.
  Automation theo giờ lần đầu không truy cập được máy Windows/ổ D:, đã pause.
  Thay bằng watcher local `kol.training_recovery_watch`, launcher
  `scripts/training-recovery-watch.ps1 -Action start|status|stop`.
- Watcher kiểm tra state/heartbeat mỗi30s; một lỗi phải tồn tại ở hai lần kiểm
  liên tiếp mới gọi Codex CLI chạy non-interactive trong workspace-write,
  quyền ghi bổ sung thư mục kol-phobert. Đọc AGENTS/context, sửa trong phạm vi
  đã ủy quyền, giữ nguyên quota, checkpoint, journal và tôn trọng stop.request.
  Một agent mỗi lần, một lần cho cùng sự cố, tối đa3 sự cố cùng loại/campaign.
  Lưu kết quả/audit local dưới `%LOCALAPPDATA%/kol-phobert/continual/recovery-watch/`.
- Đã chạy watcher PID11276; heartbeat mới, không có incident tại mốc kiểm.
  CLI mới đi kèm extension VS Code đăng nhập ChatGPT, kiểm shell đọc AGENTS
  và ghi/đọc file xác minh trong training root bằng workspace-write thành công.
  Hai unit tests trigger/respect stop/dedup đạt, Ruff đạt. Chưa gặp lỗi thật
  mới sau bật watcher để kiểm chứng toàn bộ vòng tự sửa. Khi máy tắt, watcher
  dừng cùng tiến trình; lần sau bật lại launcher nếu cần tiếp tục giám sát.

### Khôi phục012 sau OperationalError ở journal gán nhãn — 22/12/2026, 16:41

- 011 finished4 epoch, best epoch3, cleanup_confirmed=true; dataset4150/142/141.
  Broad dev micro.625000/macro.373194, thấp hơn010 nên giữ best010; child
  micro.426799/precision.569536/recall.341270, gate đạt,205/263 head đã học.
  Seed dataset đã cập nhật011, registry PhoBERT mới; chưa test độc lập/deploy.
- 012 cào1050 bài, gán nhãn dừng14:59:21, journal373 reservation/341 proposal/
  31 lỗi/1 chưa lưu kết quả,347 HTTP. Batch cuối đã lưu usage nhưng item chưa
  commit; integrity_check/quick_check ok, C: còn khoảng31,9GB. Log cũ chỉ ghi
  OperationalError, chưa xác định chắc lỗi SQLite cụ thể; khóa đọc/ghi là
  khả năng phù hợp với hiện trạng journal mode DELETE.
- Chuyển writer sang WAL, synchronous FULL, busy timeout30s; đóng connection
  đọc của dashboard/supervisor sau truy vấn. Lưu usage, proposal và lỗi của
  từng batch cùng transaction; lỗi ghi local không được xử lý như lỗi teacher.
  Ghi phân loại lỗi SQLite an toàn vào state và giải thích trên dashboard.
  Regression giữ read snapshot đồng thời với commit batch đạt;61 targeted,
  toàn suite441 passed/62 skipped, Ruff đạt.
- Dừng supervisor/dashboard trước khôi phục. Audit `recovery-audits/sqlite-wal-20261222-164001.json`
  tại012, kèm backup journal kiểm hash. Giữ nguyên raw/requests/341 proposal,
  reservation347 HTTP, api_cap1086, identity, deadline00:10:50 ngày23/12.
  Đánh dấu đúng1 reservation đã có usage nhưng không có kết quả lưu là
  annotation_result_uncommitted; không gọi lại hoặc tạo nhãn giả.
- Resume đúng012, supervisor PID34432 tại mốc kiểm, dashboard running/labeling
  không lỗi,393 reservation/351 proposal/32 lỗi/349 HTTP,10 proposal mới đã
  commit trong khi dashboard đọc; batch tiếp theo đang gửi. Chưa có GPU012.

### Khôi phục011 sau khi hết deadline do tạm dừng qua đêm — 22/12/2026, 11:30

- 011 dừng chính xác11:00:56, sau deadline11:00:52, báo RuntimeError chung.
  Journal quick_check ok,994 reservation/960 proposal/34 lỗi/702 HTTP,97 bài
  chưa gửi. Các batch cuối thành công; lỗi phát sinh tại kiểm tra deadline,
  không phải Colab hoặc API mất kết nối. Chưa có training011.
- Theo yêu cầu sửa và chạy tiếp, ghi audit
  `recovery-audits/paused-time-credit-20261222-112928.json`: credit đúng khoảng
  supervisor stopped 21/12 23:20:56 đến recovery 22/12 06:25:01 (7h04m05s).
  Deadline của011 thành18:04:57; created_at, identity, api_cap1651, raw,
  requests và journal giữ nguyên. Không cấp thêm quota hoặc gọi lại bài cũ.
- `campaign_deadline` tính thời gian tạm dừng đã audit; khi hết hạn, báo
  CampaignDeadlineExceeded và dashboard hiển thị lý do cụ thể.52 targeted
  tests đạt, Ruff đạt. Không tự reset deadline cho campaign khác.
- Đã dừng supervisor cũ và chạy lại đúng011 (PID6360 tại mốc kiểm), restart
  dashboard.11:30 API running/labeling, không error,1024 reservation,980 proposal,
 34 lỗi,705 HTTP;20 proposal mới từ2 batch10 thành công, batch tiếp theo đang gửi.
  Chưa bắt đầu dataset/training; bộ điều phối tiếp tục tự động.

### Tiếp tục học PhoBERT theo yêu cầu — 22/12/2026, 06:25

- Đã sửa `target_child_queries` đọc checksum taxonomy của báo cáo phân cấp. Với
  PhoBERT cũ chưa ghi checksum, chỉ dùng run.json của controller đã finished khi
  hierarchy khớp báo cáo và hash metrics khớp inventory đã commit; taxonomy sai
  vẫn bị chặn. PhoBERT mới xuất checksum từ cây thực tế vào metrics/config,
  đối chiếu manifest broad. Không sửa artifact010 hoặc identity011.
- Kiểm ranking thực tế từ dataset010: đủ16 nhóm, cả16 có gợi ý nhãn con thiếu
  mẫu. Main suite438 passed/62 skipped; numeric child tests2 passed, Ruff đạt.
- Đã lưu recovery audit `recovery-audits/taxonomy-metadata-20261222-062501.json`
  tại campaign011 trước khi đổi cycle sang stopped để launcher resume. Journal
  011 có0 reservation, api_cap1651, identity và deadline12h cũ giữ nguyên.
- Supervisor chạy nền lại (PID33396 tại mốc kiểm), dashboard8767 HTTP200.
  011 đã vượt selecting_creators, chọn12 creator, chuyển crawling và bắt đầu
  crawler00; lúc06:27 dashboard báo13 raw và file checkpoint đã lưu14 bài TikTok.
  Heartbeat mới, không có error_type. Chưa có epoch mới hoặc GPU của011. Tiếp tục tự động
  qua gán nhãn, dataset tích lũy, train PhoBERT Colab theo policy hiện hành.
  Model best vẫn010, comment vẫn tắt.

### Tạm dừng theo yêu cầu người dùng — tối 21/12/2026

- Đã chạy stop; supervisor stopped/stopped, không còn process supervisor,
  campaign, controller hoặc crawler. Dashboard local còn chạy để xem kết quả.
  Colab API xác nhận cả hai runtime của010 vắng mặt; cleanup_confirmed=true.
- 010 **finished** sau4 epoch, best epoch3; broad dev micro-F1 .628378 tăng từ
  .604982, macro .385857; child micro-F1 .354756, precision .503650, recall
  .273810, gate đạt,192/263 child nodes đã học. Dataset3312/142/141; chưa test
  độc lập hoặc deploy. Kiểm toàn bộ20 file inventory/4314476236 byte, hash/size
  đúng. Best và seed pointer đã cập nhật010, journal997/970/27/149 HTTP.
- 011 dừng trước crawl tại selecting_creators/ValueError. Tái hiện read-only
  `target_child_queries` báo `Source targeting taxonomy differs from hierarchy model`:
  metrics mới thiếu taxonomy_checksum, trong khi run.json.dataset có checksum
  đúng. Sửa hợp đồng metadata và kiểm guard trước khi resume011; supervisor
  đang stopped, cycle011 needs_attention. Không tự bật lại trong phiên này.
- Bàn giao, đường dẫn và cách tiếp tục: [docs45](45-training-pause-handoff.md).

### Khởi động lại tối ưu PhoBERT trên runtime còn sống — 21/12/2026, 22:32

- Restore chính xác epoch2 vẫn bị gián đoạn khi truyền resume-0.pt (~1,6GB),
  dù đã sửa HTTP429 và giảm lệnh MCP. Epoch1/2 dev micro-F1 .571429/.595745 đều
  thấp hơn epoch0 .604982. Quyết định vận hành: chạy lại tối ưu từ bundle gốc
  đã có trên cùng T4 để không mất thêm thời gian tải optimizer. Đây là restart
  optimization từ epoch0, không phải resume epoch2; dataset và phương pháp
  PhoBERT phân cấp giữ nguyên, chưa có kết quả chất lượng mới.
- Remote đã kiểm SHA bundle/worker, xác nhận chưa có launch marker, giữ thư mục
  persist dở ở persist-before-fresh-optimization và tạo persist trống. Local
  checkpoint epoch2, inventory/log cũ giữ tại
  round-01/training-before-fresh-optimization-20261221-223159; audit
  recovery-audits/fresh-optimization-*.json. Không cấp VM mới, deadline3h giữ
  nguyên, không gọi lại teacher/crawl. Controller và supervisor đã khởi động;
  log training-fresh-optimization.out.log. Kiểm live xác nhận worker training,
  epoch1/4 đã xử lý336/3312 mẫu, GPU Tesla T4 utilization96%, VRAM3151MiB;
  training/live-training-verification.json. Chưa hoàn thành epoch hoặc có điểm
  dev mới. Tiếp tục theo dõi sync checkpoint, deadline và kết quả nhãn con.

### Khôi phục checkpoint và giới hạn tần suất Colab (lịch sử) — 21/12/2026

- Lượt7ef6b98671df4373 attempt2 dừng ở540064969/2155714743 byte, RuntimeError
  cũ không có HTTP status. API kiểm tra runtime vẫn sống; bundle và ba file
  best-epoch-00 đã tồn tại. Nối lại xác minh được thêm history.json, sau đó
  gặp ConnectionError và MCP HTTP429. Đây là bằng chứng giới hạn tần suất hiện
  tại, không đủ kết luận lỗi RuntimeError trước đó có cùng nguyên nhân.
- Controller mới ghi mã HTTP theo API/MCP/proxy, retry lỗi tạm thời có giới hạn;
  HTTP429 của MCP chờ ít nhất60s hoặc theo Retry-After, giữ executionId. Upload
  tối đa4 PUT độc lập đồng thời (session riêng), mỗi phần retry mạng có giới hạn;
  kiểm checksum nhóm16 phần (64MiB) và toàn file sau ghép; đối chiếu một lượt các
  file restore đã đủ hash để bỏ qua, giảm lệnh MCP và tránh tải lại file lớn.
  Không bỏ xác minh TLS.43 targeted tests đạt, Ruff đạt.
- Đã dừng controller local cũ khi đang backoff và giữ runtime, khởi động lại
  cùng run/output, không cấp VM mới hoặc gia hạn deadline3h. Audit trong
  recovery-audits/parallel-restore-* và rate-limit-*. Log hiện hành
  round-01/training-rate-limit-recovery.out.log; supervisor rejoin qua marker.
  Checkpoint, dataset3312/142/141, journal và quota gán nhãn giữ nguyên.
  Cần xác nhận restore đủ và log resume epoch2 trước khi báo train thực sự.

### SSL khi restore và kiểm tra truyền file dài (lịch sử) — 21/12/2026, 21:22

- Lượt7ef6b98671df4373 attempt1 đã upload đủ402744917 byte nhưng dừng với
  SSLError sau khi restore457179136/2155714743 byte (~21%). API kiểm tra sau đó
  trả runtime không còn. Không có chi tiết SSL cũ nên chưa phân biệt được EOF,
  lỗi chứng chỉ hay nguyên nhân VM biến mất; không quy lỗi cho mạng người dùng.
  Thử CPU16MiB trước đó chưa đủ chứng minh phục hồi file nhiều GB ổn định.
- Bổ sung mã chẩn đoán allowlist tls_eof/tls_certificate/tls_error, failed_phase;
  retry EOF có giới hạn nhưng giữ xác minh chứng chỉ và dừng với TLS chưa rõ.
  Upload kiểm checksum nhóm4 phần (16MiB) bằng kernel trong lúc truyền, rồi vẫn
  kiểm hash toàn file khi ghép; chưa có bằng chứng điều này ngăn VM bị thu hồi.
  Token proxy làm mới theo expireTime trước2 phút hoặc cache20 phút.
- Phần expireTime mới từng gây ValueError sau4MiB: Colab trả timestamp9 chữ số
  thập phân, Python3.10 chỉ nhận tới6. Đã sửa parser/truncate tới microsecond,
  thêm regression0/3/6/9 chữ số; nối lại đúng attempt2 còn sống, không tạo VM mới.
 41 targeted tests controller/dashboard đạt; Ruff đạt.
- Theo yêu cầu sửa tiếp của người dùng, thêm đúng1 VM thay thế (max_runtimes1→2)
  có recovery-audits/tls-transfer-*.json; giữ nguyên started_at/deadline3h của
  lượt7ef6b98671df4373, bundle/epochs/dataset/journal/quota. Không tăng tiếp tự động.
  Controller nền training-verified-transfer.out.log, có marker cho campaign rejoin.
  Tại mốc kiểm: Tesla T4, uploading_bundle, chưa restore xong hoặc chạy epoch mới.
- Kiểm live sau sửa: đã upload67108864/402744917 byte; kiểm độc lập4 phần đầu
  trên T4 khớp16MiB của bundle thật (training/live-upload-verification.json).
  Dashboard API running/training_colab, không error. Đây vẫn chỉ xác nhận
  upload đang tiến triển, chưa chứng minh vượt mốc lỗi restore21% trước đó.
- Dashboard giải thích SSL/tiến độ restore và lỗi controller theo bước, không chỉ
  hiển thị RuntimeError cha. Checkpoint epoch2 vẫn nguyên ở local. Chưa khẳng định
  đã giải quyết triệt để: phải xác nhận log resume và epoch mới cùng sync checkpoint.

### Sửa transport và khởi động lượt khôi phục mới (lịch sử) — 21/12/2026, 20:38

- Controller thêm retry có giới hạn cho API idempotent, làm mới connectionInfo khi
  truyền file lỗi mạng, và tối đa6 lần nối lại cùng stage/runtime. Giữ checksum,
  phần file đã đúng, launch marker, deadline và giới hạn runtime; không retry mù
  lệnh execute, không bỏ kiểm TLS hay retry lỗi quyền/quota.
- Kiểm chứng Colab CPU thật: truyền16MiB, cố ý ngắt sau8MiB, tạo lại client rồi
  truyền tiếp/download; checksum khớp và cleanup_confirmed=true. Đây là kiểm tra
  transport, không phải kết quả training. Toàn suite424 passed/62 skipped;
  controller targeted23 passed sau bổ sung --max-runtimes; Ruff đạt.
- Lượt cũ đã hết budget được giữ nguyên trong
  round-01/training-before-transport-v3-20261221-203344. Lượt khôi phục mới
  7ef6b98671df4373 dùng cùng bundle/epochs4/dataset và checkpoint epoch2;
  giới hạn riêng1 runtime/3h, có recovery-source.json và recovery-audits.
  Không reset quota gán nhãn hoặc lịch sử lượt cũ; không gán nhãn lại997 input.
- Đã khởi động controller nền có training.process.json và supervisor rejoin.
  API/hardware xác nhận Tesla T4; trạng thái thực tế tại mốc kiểm: uploading_bundle,
  4194304/402744917 byte, chưa load checkpoint hoặc chạy epoch mới. Sau đó cần
  restore2155714743 byte và xác nhận log “Resumed after completed epoch 2”.
  Dashboard8767 đã restart để đọc code mới; không coi hết banner là đã train.
- Model chưa có kết quả mới, chưa triển khai. Giữ máy thức/mạng để controller
  chuyển file và đồng bộ checkpoint; mất mạng lâu vẫn có thể vượt budget Colab.

### Trạng thái sau reconnect: lại mất kết nối (lịch sử trước bản sửa) — 21/12/2026

- Sửa bổ sung frontend: API error_note đã có nhưng training.js vẫn dùng
  error_type, nên banner còn RuntimeError. Đã đổi renderer ưu tiên error_note,
  sửa các nhãn tiếng Việt lỗi encoding và thêm Node DOM regression dùng chính
  training.js: thông báo cụ thể, fallback khi chưa rõ lỗi, hết banner khi resume.
 11 dashboard tests đạt; kiểm bytes JS qua HTTP khớp file và render payload API
  live đúng lỗi upload Colab61%. Đây chỉ là sửa hiển thị, không phục hồi train.

- Dashboard đã đối chiếu RuntimeError của campaign với ConnectTimeout của
  controller cùng round/thời điểm, hiển thị lỗi upload Colab~61% thay vì chỉ
  RuntimeError.11 dashboard tests đạt; không xóa lỗi hoặc tự restart job hết budget.

- Controller010 bị ConnectTimeout khi upload247463936/402744917 byte (~61,4%).
  Process controller đã thoát; supervisor đang needs_attention, không có epoch
  mới sau lần reconnect. Remote_phase=training trong run.json là giá trị còn
  từ attempt1, không dùng nó để kết luận attempt2 đã train.
- Đã kiểm API: runtime attempt2 không còn, cleanup_confirmed=true với lý do
  observed_absent. Lượt đã hết deadline3h và dùng2/2 runtime; không tự reset
  started_at/attempts. Không có GPU đang chạy của lượt này tại mốc kiểm.
- Checkpoint epoch2 vẫn đầy đủ ở local, journal997/970/27 và dataset3312/142/141
  giữ nguyên. Cần sửa độ bền truyền file trước khi khôi phục tiếp; không báo
  “đang train” khi controller needs_attention/không có runtime.

### Khôi phục Colab010 sau chuyển mạng — 21/12/2026

- 010 đã chạy tới epoch2 trên T4 rồi controller gặp ConnectionError khi người
  dùng đổi mạng. API hiện xác nhận runtime60615cff50c44f87 không còn. Chưa xác
  định lý do runtime biến mất; không khẳng định việc đổi mạng tự xóa VM.
- Inventory đã commit đủ checkpoint resume epoch2: resume-0.pt/sha đúng,
  encoder/head best và run-config/history/status. Đã kiểm hash mọi object cần
  restore. Chỉ upload current resume slot và mọi best artifact, giữ slot dự
  phòng local:2.155.714.743 byte thay vì3.771.363.664 byte. Không xóa slot cũ.
- Đã reconnect cùng controller/output/bundle/epochs/deadline3h, cấp runtime
  thay thế lần2/2; Tesla T4/CUDA đã xác nhận, đang upload bundle402744917 byte
  rồi restore checkpoint. **Chưa xác nhận worker đã load epoch2**; cần xem log
  “Resumed after completed epoch 2” sau upload/restore. Không reset started_at,
  số attempts, quota, dataset3312/142/141 hoặc journal997/970/27/149 HTTP.
- Controller khởi chạy riêng có training.process.json để campaign rejoin, không
  spawn job trùng. Log reconnect ở round-01/training-network-recovery.out.log và
  .err.log; trạng thái chính vẫn training/run.json. Supervisor đã resume010;
  có thể đọc/lọc label local trong lúc controller đang upload, không infer lại.
- Dashboard thêm phase restoring_checkpoint và tiến độ restored_bytes/
  restore_bytes.29 targeted tests đạt (current slot selection giữ bản dự phòng,
  reject pointer hash sai, sync/path/UI); Ruff/JS đạt. Đây là khôi phục vận hành,
  chưa có kết quả model010. Xem docs35 để giữ giới hạn thay runtime và cleanup.

### Sửa dataset replay bị loại mẫu cũ — 21/12/2026,16:29

- 010 đã gán nhãn997 input:970 proposal/27 lỗi,149 HTTP. Dataset cũ tạo3311
  train/142 dev/141 test nhưng thiếu1 mẫu train của seed009, nên assert_locked
  chặn đúng. Nguyên nhân: recompute duplicate groups với nhãn xung đột loại luôn
  nhóm có mẫu cũ. Dev/test không bị đổi; không bỏ guard hoặc sửa nhãn để qua.
- `training_data.build` continuation mới giữ nguyên toàn bộ frozen rows, chỉ
  append train mới; duplicate/conflict/bridge mới bị quarantine có
  continuation-exclusions.jsonl. Canonical source/annotation cũ thực sự đổi vẫn
  bị từ chối. `assert_locked` tăng kiểm tra mọi field của mẫu cũ, không chỉ3 field.
- Đã rebuild và xác minh dataset thật **3312 train/142 dev/141 test**, toàn bộ
  2917 frozen rows seed009 khớp đầy đủ. Projection hierarchy cùng combined-labels
  kiểm tra đạt.15 bài xung đột với frozen bị loại riêng, không đổi raw/proposal.
  Dataset lỗi lưu dataset-before-replay-v2-20261221-162935 trong round010;
  recovery-audits/dataset-replay-v2-*.json ghi trước/sau. Identity/created_at/
  api_cap1107 và997 reservation giữ nguyên, không gán nhãn lại27 bài lỗi.
- Đã chạy lại supervisor đúng010. Khi resume, bước labeling có thể đọc/lọc lại
  proposal local dù không phát inference mới; đã kiểm journal vẫn997/970/27 và
  daily_api_used149. Sau đó chuẩn bị bundle/train PhoBERT Colab trên dataset mới.
  Bootstrap repair-v2 không chạy lại; giới hạn chất lượng nhãn con vẫn còn.
  Kiểm live sau resume: stage training_colab, đang tách từ/chuẩn bị bundle mới,
  chưa bắt đầu epoch hoặc có F1 của010; error_type rỗng.
- 418 main passed/62 skipped,37 targeted đạt; test conflict mới không làm rơi
  mẫu train cũ, bridge mới không trộn train/test, thay source thật vẫn bị chặn.
  Ruff đạt. Xem [dataset continuation](48-frozen-dataset-continuation.md).

### Khôi phục sau gián đoạn API gán nhãn — 21/12/2026

- Sau lần resume DNS,010 đã có532 proposal/549 bài reserve,17 lỗi. Batch cuối
 2 bài bị beeknoee_connection_failed_no_retry khiến RuntimeError/needs_attention;
  đây là lỗi mới khi gọi Bee, không phải banner cũ hoặc bằng chứng lỗi Colab.
- Đã kiểm Bee HTTP200, authenticated free-offer/usage đạt. Stop/resume cùng010
  có recovery-audits/teacher-network-*.json; giữ549 reservation cũ (không retry
  bài lỗi/không rõ kết quả),api_cap1107,identity/raw/bootstrap. Đã kiểm chạy tiếp:
  labeling/running,542 proposal/569 reserved/17 lỗi tại mốc kiểm,10 bài in-flight.
- Dashboard thêm error_note giải thích lỗi kết nối Bee mới nhất nếu cùng thời
  điểm thất bại, không lấy lỗi cũ cho lần khác; thông báo xóa khi state chạy lại.
  Live API error_type/error_note=null.10 dashboard tests đạt, Ruff/JS đạt.
  Không chạy lại toàn suite cho thay đổi UI nhỏ; lỗi auth/quota vẫn cần kiểm tra,
  không tự reset journal hoặc tạo campaign khác để né lỗi.

### Khôi phục010 sau mất mạng — 21/12/2026, 13:39

- Người dùng xác nhận từng tắt mạng; crawler11 ghi DNS getaddrinfo failed tới
  YouTube, campaign010 needs_attention. Kiểm tra lại DNS và HTTPS YouTube/Bee
  đều hoạt động, HTTP200. Dừng supervisor hợp tác rồi resume đúng010 có audit
  recovery-audits/network-20261221-133941.json; không đổi DNS/cấu hình hệ thống.
- Xác minh12 raw file/999 dòng giữ nguyên SHA, identity/created_at/api_cap1107
  và reservation cũ giữ nguyên. Bootstrap repair-v2 đã finished/cleanup, không
  train lại bootstrap. Supervisor running/campaign_running,010 **labeling**,
  requests997 bài sau preparation; batch đầu reserve10 bài/1 HTTP, chưa có
  proposal tại mốc kiểm. Không gọi đó là10 bài đã gán nhãn thành công.
- Sau gán nhãn/build dataset sẽ train PhoBERT Colab theo cấu hình hiện hành.
  Đây là khôi phục vận hành, không sửa code hoặc chạy lại suite. Hạn chế chất
  lượng nhãn con của repair-v2 bên dưới vẫn giữ, chưa có model mới của010.

### Sửa đồng bộ và nhãn con, chạy lượt repair-v2 — 21/12/2026

- **Kết quả kiểm chứng thật mới nhất:** repair-v2 đã finished, checkpoint đủ,
  cleanup_confirmed=true, không sync_retry. Supervisor đã resume010/crawling.
  Broad dev micro0.604982/macro0.348230 giữ nguyên. Child raw_best_candidate
  micro0.356394/precision0.377778/recall0.337302, có170 head; gate precision0.5
  vẫn fail nên điểm đầu ra sau guard vẫn0/dừng cha. Chưa giải quyết được chất
  lượng nhãn con đủ dùng, không tuyên bố bản sửa đạt chuẩn hoặc deploy. Registry
  hierarchy/phobert-latest.json trỏ metrics repair-v2; model vẫn là ứng viên.
  Phần bên dưới mô tả các bước đã thực hiện, không phải GPU vẫn đang train.

- Lượt bootstrap đầu đã train3 epoch rồi early stop, best vẫn epoch0/broad dev
  micro0.604982. Có170 child head/93 chưa đủ; history từng ghi F1 child~0.312,
  nhưng không đạt precision0.5 nên final threshold1.0 trả về cha, child F1=0.
  Không phải bằng chứng không hề học. Controller đồng bộ lỗi3 lần, runtime sau
  đó xác nhận API404/không tồn tại. Chưa xác định nguyên nhân runtime biến mất.
- Đã phục hồi đủ12 file predictor/report vào recovered/phobert-bootstrap-v1-20261221,
  đối chiếu object hashes, encoder/head/child config hashes, tokenizer/base-config
  và normalization arrays khớpV2. recovery.json ghi predictor_complete=true,
  optimizer_resume_complete=false, child gate=false, không deploy. Inventory cũ
  chưa commit không có nghĩa mọi file predictor đều thiếu. Không bịa status finished.
- Sync mới tải từ remote hard-link snapshot cố định, giữ tối đa3 snapshot trong
  runtime sở hữu; tránh slot resume bị thay khi đang download. Atomic state write
  retry ngắn khi Windows reader lock; dọn object không tham chiếu bị khóa được
  hoãn, không bỏ checkpoint tốt. Không xóa raw/volume/credential/checkpoint cũ.
- Child head v2: chuẩn hóa bằng train-only mean/std riêng và lưu trong model,
  BCE cân bằng theo node, tối đa300 epoch với tối thiểu50 trước early stop30
  theo dev loss. Vẫn giữ precision gate0.5; report raw_best_candidate và
  child_quality_gate_passed riêng, không ép hiển thị chất lượng cao khi gate fail.
- Đang chạy **continual/main/phobert-bootstrap-repair-v2/training/**, đọc đường
  dẫn từ state.phobert_bootstrap.directory; đường phobert-bootstrap/training là
  lượt lỗi cũ. Broad frozen=true: giữ encoder/head16 nhãn PhoBERT V2 tốt nhất,
  chỉ trích features trên GPU và train lại child heads. Không dùng SVC, không
  lặp3 epoch broad vừa không tăng điểm, không dùng test. Đã cấp Tesla T4/CUDA,
  đã upload xong bundle401723521 byte và worker đang trích features (đã quan sát
  1100/2776 train+dev, không có test). Chưa có F1 của bản sửa.
  Sau bootstrap thành công mới resume010 bằng dữ liệu cũ.
- Kiểm412 main passed/62 skipped;2 numeric child-head tests đạt, trong đó dữ
  liệu phân tách được phải đạt F1>=0.95 và reload khớp. Tests tái hiện thay file
  checkpoint khi sync, snapshot vẫn giữ đúng bytes cũ; retry Windows lock đạt.
  Dashboard đọc directory repair-v2, hiển thị chế độ giữ encoder và tách raw F1
  với gate. Chi tiết [khắc phục](47-phobert-repair.md); không khẳng định quality GPU mới.
  Đã kiểm transfer thật qua Colab proxy: freeze snapshot, thay live file bằng
  atomic replace, tải lại snapshot vẫn đúng bytes/hash cũ. Báo cáo validation
  riêng tại validation/colab-snapshot-repair-v2/report.json, không trộn vào dataset.

### Đã sửa kết nối và khởi chạy PhoBERT Colab — 21/12/2026

- Không phải hết cách sửa: nhận định trước rằng cần sửa chính sách Windows là
  quá sớm. Đã đổi transport OAuth user sang requests-oauthlib2.0.0, dùng token
  DPAPI hiện có và HTTPS endpoint Google cố định; không cần service-account
  signing backend. Giữ Windows Smart App Control và TLS verification nguyên vẹn,
  không thay/cài lại cryptography để né chặn, không sửa credential/scope thủ công.
- Probe subscription/runtimes/runtimespecs đều HTTP200, T4 eligible. Đã chạy
  supervisor trở lại: stage training_colab_bootstrap; Colab xác nhận **Tesla T4,
  torch2.14.1+cu130, CUDA available**. Controller đang uploading_bundle tại mốc
  kiểm tra, chưa epoch/kết quả F1 mới. Lượt seed2634/142/141 trước, rồi resume010.
  Không tắt máy khi runtime đang hoạt động mà chưa dừng/kiểm cleanup.
- Dashboard đọc tiến độ bootstrap riêng (GPU/upload/controller), không trộn với
  round010 hoặc điểm SVC. API lọc runtime token/path. Xem docs46 cho giới hạn.
  Kiểm gần nhất408 main passed/62 skipped;3 OAuth transport tests chạy riêng ở
  control venv đạt (refresh/DPAPI store/scope/endpoint/TLS). Dashboard bootstrap
  privacy test và các test liên quan đạt; Ruff/JS đạt. Chưa có điểm GPU mới.
- `login` mới vẫn dùng Google SDK cũ, chưa kiểm lại trên máy đang chặn DLL;
  token hiện có được refresh bằng OAuth transport mới và đã probe thành công.
  Nếu refresh bị thu hồi, dừng và xử lý login, không bỏ kiểm quyền để tiếp tục.

### Chuyển model chính sang PhoBERT theo yêu cầu — 21/12/2026, khoảng11:20

- Chẩn đoán tiếp theo theo yêu cầu fix: máy cá nhân/quyền admin; Smart App
  Control đang bật(state1). _rust.pyd NotSigned, khớp RECORD; pip check không lỗi,
  Google auth vẫn bị Windows chặn. Chưa fix, không tự thay chính sách bảo vệ.
  Report local application-control-diagnostic.json trong .local/colab-control;
  xem docs46 cho chi tiết và giới hạn ngoại lệ theo FAQ Microsoft.

- Đã thực hiện action `scripts/continual-training.py switch-phobert` khi dừng,
  lưu before-phobert-switch.json ở continual/main và campaign010. Giữ raw,
  journal/profile cào/quota/split/checkpoint; SVC giữ trong svc_baseline.
- Policy mới phobert-colab-dev-only/gpu_enabled=true là cấu hình Colab T4,
  **không xác nhận GPU đang chạy**. Supervisor stopped/blocked_colab_environment;
  không còn process công việc. Google auth import thất bại vì Windows Application
  Control chặn DLL cryptography.hazmat.bindings._rust. Không sửa/bỏ qua chính sách
  hệ điều hành, không tự fallback CPU/SVC hoặc nâng gói.
- Đã chuẩn bị/kiểm bundle bootstrap401722800 byte,2917 bài=2634/142/141 từ009,
  tách từ VnCoreNLP, canonical detail projection/checksum. Controller plan
  prepared/4 epoch/max3 giờ; chưa cấp GPU hoặc có điểm PhoBERT mới. Artifact:
  `%LOCALAPPDATA%/kol-phobert/continual/main/phobert-bootstrap/`.
- Colab train16 nhóm lớn, chọn encoder bằng dev; module mới phobert_hierarchy
  train linear child heads trên pooled features của đúng encoder PhoBERT đó,
  encoder frozen ở bước child. Mask unknown/image-only, tối thiểu5 pos/5 neg và
  ancestor reachable. Không dùng SVC hoặc đọc test để đánh giá lượt tự động.
  Chưa chạy GPU thật nên không tuyên bố PhoBERT đã học154 child như SVC cũ.
- Khi quyền chạy thư viện được xử lý, run sẽ train bootstrap seed009 trước rồi
  resume010 (891 raw/9 file khi kiểm). Baseline mỗi cycle được pin, identity010
  chuyển có audit. SVC registry giữ nguyên; PhoBERT dùng phobert-latest.json riêng.
  Dashboard đã restart, ghi model/nơi train, không lấy154 child SVC cho PhoBERT.
  Xem [chuyển PhoBERT](46-phobert-switch.md). Kiểm gần nhất408 main passed/
  59 skipped,2 numeric child-head tests riêng đạt, Colab hierarchy E2E giả lập
  đạt; Ruff/JS/controller plan/bundle checksum đạt. Không đổi runtime sản phẩm.

### Tạm dừng theo yêu cầu để tắt máy — 21/12/2026, 00:16–00:17

- **Không tự khởi động lại.** Người dùng yêu cầu dừng và tiếp tục ở phiên sau.
  Đã gọi launcher stop, xác nhận supervisor và cycle010 đều `stopped`, không còn
  process supervisor/campaign/crawler/hierarchical-training/lexical-training.
  Campaign010 ghi `needs_attention/RuntimeError` do lệnh dừng ở stage crawling;
  supervisor giữ cycle stopped để resume, không xóa hoặc reset journal.
- Lượt001–009 đã kết thúc.010 dùng incremental-v1/continue_known,12 creator,
  tối đa150 bài mới/creator/lần,1800 bài/lượt; tổng creator không bị chặn ở150.
  010 đã lưu555 raw: creator00=149,01=2,02=122,03=149,04=23,05=110;
  chưa xử lý creator06–11. Một số nguồn có trạng thái partial_or_blocked;
  không suy đủ150 hay thành công hoàn toàn. Chưa có lời gọi gán nhãn của010.
- Dataset tích lũy mới nhất ở autolearn/kol-continuous-20261220-009/round-01/dataset:
  **2634 train/142 dev/141 test**.009 có249 bài reserve,229 proposal,20 lỗi.
  Tổng2688 dòng raw trong các campaign autolearn (không phải unique toàn cục,
  không bao gồm toàn bộ seed ngoài; không đồng nhất với mẫu train).
  Journal009/010 `PRAGMA quick_check=ok` khi đọc chỉ kiểm tra.
- Best broad và best hierarchy vẫn ở007; hierarchy154 child đã học/109 chưa đủ.
  Chưa triển khai, chưa benchmark nhãn người. Các snapshot “đang chạy” bên dưới
  là lịch sử. Trạng thái hiện tại và lệnh resume: [bàn giao tạm dừng](45-training-pause-handoff.md).
  Chỉ cập nhật tài liệu và kiểm tra runtime/artifact, không chạy lại suite;
  lần kiểm code gần nhất406 passed/57 skipped.

### Tự chọn creator → cào → gán nhãn → dataset → train theo vòng — 20/12/2026

- **Yêu cầu mới hơn: tiếp tục vượt150 bài/creator.** Profile mới thêm
  `continue_known=true`: mỗi lần chọn lấy tối đa150 bài **mới**, không giới hạn
  tổng tích lũy theo creator. Creator cũ25 bài và creator đã150/300 vẫn eligible;
  history bỏ trùng, feed hết bài chờ24h. Cùng độ ưu tiên thì xét lần thử cũ trước.
  Giữ12 creator/1800 bài mỗi lượt,1800 HTTP/ngày và không đổi lượt đã chốt.
  Identity incremental-v1 riêng để không thay ngữ nghĩa campaign đang dở.
  Mục tiêu tổng150 ở đoạn bên dưới là phiên bản trước, không phải policy profile mới.
  Kiểm chứng406 main passed/57 skipped, Ruff đạt; plan incremental-v1 có150
  bài/lần, không còn creator_depth_target,0 API. Restart hợp tác và resume009;
  lượt mới nhận continue_known, không đổi profile/reservation của009.

- **Cập nhật độ sâu theo yêu cầu >100 bài/creator:** policy hiện hành là mục tiêu
  **150 bài riêng biệt/creator**, tối đa12 creator và1800 bài/lượt, batch tối đa10;
  giữ1800 HTTP/ngày,24 lượt/ngày và interval0. Backfill creator cũ chưa đủ150,
  trừ số bài raw đã có, truyền history để bỏ trùng. Creator đã hết bài ở mức này
  chờ24 giờ trước khi thử lại; không bảo đảm nguồn nào cũng đủ150 bài công khai.
  Chỉ thu metadata/text, không tải video dài. Xem [độ sâu crawler](44-deeper-creator-crawl.md).
  Đã restart supervisor:009 đang labeling với profile cũ25 bài/creator;
  lượt mới nhận150 và backfill_known. Không đổi identity/reservation của lượt cũ.
  Bài chưa reserve khi hết quota được giữ pending để lượt sau tiếp tục; không gọi
  lại bài đã reserve. Dashboard thêm raw lượt này/giới hạn và số bài đã có trước.
  Kiểm chứng:405 main passed/57 skipped; Ruff và JS syntax đạt. Đây là thay đổi
  cấu hình/code đã chạy, chưa phải bằng chứng đã cào đủ150 hoặc tăng chất lượng AI.

- **Trạng thái kiểm tra mới nhất:** supervisor đang chạy008/crawling, heartbeat
  mới,614 HTTP hôm nay,không error_type.006 và007 đã tự chạy hierarchy sidecar
  thành công, không còn chỉ là model train tay. Registry best hiện trỏ
  autolearn/kol-continuous-20261220-007/round-01/hierarchy/best-model:
  **154 child đã học/109 chưa đủ**, broad dev micro0.685714/macro0.438100,
  child micro0.466368/precision0.536082/recall0.412698/macroall2630.078639.
  Dataset mới2236/142/141, test không đánh giá lại. Điểm vẫn nhãn AI/không có
  benchmark người/creator holdout; dev142 được dùng qua nhiều lượt.
  Vấn đề hiệu năng quan sát: backoff batch giảm10→5→2→1 nhưng chưa ramp-up;
  lượt005 dùng186 batch cho214 bài (1,15 bài/HTTP),006 83/237(2,86),
  007 58/244(4,21). Có incomplete_output/invalid_batch; chưa sửa trong lượt review.
  Cần ưu tiên benchmark độc lập, rà nhãn và batch diagnostics/recovery trước khi
  khẳng định chất lượng. Các checkpoint122/H2 bên dưới là lịch sử.

- **Đã train nhãn con theo yêu cầu mới nhất:** thêm `kol.hierarchy_data`,
  `kol.hierarchical_training`, entry `scripts/hierarchical-training.py`. Draft0.2
  vẫn280node (root1/broad16/child263), chưa duyệt, không sửa mirrors. Projection
  giữ canonicaltext/nhãn/split; mask descendants của nhãn cha chưa chi tiết và
  bằng chứng chỉ từ ảnh, không tạo false negatives/human GT. Conditional child
  heads cần5pos/5neg và ancestor reachable, fallback cha khi không đủ điểm.
  Train thật H1=105child; H2 dùng seed004 có1683/142/141 và **122child**
  (52cấp2/64cấp3/6cấp4),còn141chưa đủ điều kiện. Dev child micro0.453515,
  precision0.529101,recall0.396825,macroall263=0.068224. Broad micro0.661972/
  macro0.436652 giữ router. Nhãn AI/quality còn thấp, test KHÔNG đánh giá.
  Best registry riêng `%LOCALAPPDATA%/kol-phobert/hierarchy/best.json` →
  improvements/hierarchical-v2-20261220/best-model (~12,2MB), không deploy.
  Reload khớp devmetrics, path/schema và keys split đạt. Dashboard8767 có panel.
  Campaign seeded lexical mới mặc định hierarchy_training=conditional-v1,
  sau broad train chạy sidecar; source query ưu tiên child ít mẫu từ train_counts.
  Identity cũ giữ nguyên;005 đang crawling không có flag (đã chạy trước tích hợp),
  cycle mới sau đó tự nhận. Plan mới/E2E đã kiểm; không tăng quota/API/GPU.
  Xem [docs43](43-hierarchical-topic-training.md).402 main passed/57 skipped,
  4 numeric E2E riêng đạt; Ruff/JS và live API/UI coverage/timing đạt.

- **Tăng throughput theo yêu cầu mới nhất:** thêm `kol.beeknoee_batch` và
  `kol.annotation_budget`; policy mới12creator×25bài=300/lượt, batch tối đa10,
  1800 HTTP/ngày,24 lượt/ngày,không nghỉ cố định. Catalog authenticated50RPM/
  2000RPD/discount100%; vẫn guard miễn phí/cost và không paid fallback.
  Cycle mới lưu profile, cycle cũ002 giữ6×10/batch1/api_cap22 để resume không
  đổi identity. Supervisor đã khởi chạy lại PID33056 (chỉ lịch sử);002 đã
  finished và003 đang selecting_creators, profile12×25/max_posts300/batch10,
  api_cap300(là cap HTTP worst-case khi phải giảm batch),global1800/ngày.
  Tổng203 HTTP hôm nay gồm3 HTTP pilot. Dashboard đã phân biệt
  số bài với HTTP requests, policy/batch mới hiện trên8767.
  Journal thêm batches/batch_items, giữ calls làm item ledger, reservation trước
  HTTP, không retry item đã reserve. Daily count đếm legacy singles+batches,
  không đếm10 item thành10 calls. Pilot10:1HTTP/10proposal/27,8s; pilot5×2:
  2HTTP/5proposal/5incomplete/106,5s. Pilot là đánh giá-only,không nhập train.
  7/10 broad label sets của pilot10 khớp teacher cũ; chưa có GT để kết luận
  chất lượng. Max output hiện16384 mọi batch; payload user64KiB,không truncate.
  395 main passed/56 skipped,40 targeted passed; xem [docs42](42-batched-annotation.md).

- **Policy mới nhất theo yêu cầu: chạy liền lượt**, `interval_seconds=0`,
  migration600/3600→0 có policy_history audit. Giữ200 API/ngày,4 lượt/ngày và
  mọi seed/best/cycle/reservation. Không bỏ delay giữa request hoặc guard miễn phí.
  Lượt001 đã finished,178 calls hôm nay; khởi động lại supervisor hợp tác khi
  đang chờ để tiếp tục ngay lượt002 đa nền tảng với22 request còn lại.
  Đã khởi chạy lại PID8264 (chỉ lịch sử), kiểm live: running/campaign_running,
  active `kol-continuous-20261220-002`, selecting_creators, platforms4,cap22.
  Dashboard hiển thị “Liền lượt / Không nghỉ cố định”.15 targeted tests cho
  migration/timing/dashboard đạt. Các interval10/60 bên dưới là lịch sử.

- **Lượt continuous001 đã train xong, cải thiện nhẹ:** dataset1272/142/141,
  dev micro0.635220/macro0.426172 (trước0.633803/0.418436), test không đánh giá
  lại.39 mẫu train mới,60 calls/50 proposal/10 lỗi của lượt; tổng178/200 hôm nay.
  Tổng khoảng23 phút: cào6,4phút,gán nhãn15,7phút,train4giây. Interval giảm60→10
  phút với policy_history audit, giữ budget/seed/best/cycles. Stop hợp tác khi
  đang chờ rồi khởi chạy lại supervisor PID27768 (chỉ lịch sử, kiểm process thật).
  State running/waiting_interval, next15:15:37 ngày20/12; lượt002 sẽ đa nền tảng
  và cap22 request còn lại. Dashboard thêm thời gian stage và ETA gán nhãn.
  385 main passed/56 skipped,14 targeted passed cho migration/timing/dashboard;
  chưa biết chất lượng
  độc lập của model mới. Các mốc labeling/interval60 bên dưới là lịch sử.

- **Mở rộng nguồn theo yêu cầu mới nhất:** thêm `kol.source_pool` và registry
  `config/autotrain-social-creators.json`; campaign lexical mới tự chọn nguồn
  YouTube/TikTok/Facebook/Instagram, ưu tiên phủ nền tảng. Pool từ TikTok sources
  đã cấu hình+có bài thật, link xã hội trong mô tả raw YouTube và registry có
  evidence. Preflight14 TikTok/6 Facebook, IG cooldown; chọn1TT+1FB+4YT.
  Probe thật trên máy: TikTok1 bài completed, Facebook1 bài completed,
  Instagram0/BadResponseException. Root `%LOCALAPPDATA%/kol-phobert/platform-probes/20261220/`.
  Metadata-only, không API teacher, không sửa tool/credential. Bài probe chưa vào
  train. IG tạm cooldown24h; không tự đăng nhập. Dashboard8767 có bảng platform/
  source result/probe riêng.383 main tests passed/56 skipped, Ruff/JS đạt.
  Lượt `kol-continuous-20261220-001` giữ identity YouTube và đang labeling;
  lượt mới kế tiếp của supervisor nhận đa nền tảng, không reset quota. Xem
  [docs41](41-multiplatform-training-sources.md).

- **Mới nhất: bộ điều phối liên tục đang chạy theo yêu cầu người dùng.** Thêm
  `kol.continual_training`, `scripts/continual-training.ps1/.py`; launcher run
  -Detached khởi chạy PID15016 (luôn kiểm process thật). State tại
  `%LOCALAPPDATA%/kol-phobert/continual/main/state.json`. Active campaign
  `kol-continuous-20261220-001`, đang cào từ6 creator mới, có raw thật; chưa có
  model mới từ lượt này. Seed dataset vòng2 và best lexical0.633803/0.418436 dev.
  User giao agent chọn tiêu chí: tăng micro và macro không giảm, cần đánh giá
  độc lập trước khi chốt; không hứa tối ưu toàn cục.200 API reservations/ngày VN
  (tính journal cũ),60 bài/lượt, tối đa4 lượt/ngày, cách60 phút sau hoàn tất.
  Hết budget chờ ngày mới; không dừng supervisor khi một lượt không tăng điểm.
  Dataset tích lũy, giữ split/nhãn cũ; train lexical CPU --dev-only, GPU tắt,
  không tự deploy hoặc đọc test mỗi lượt. Ưu đãi hết25/12 thì chặn API; không
  paid fallback. Lỗi cần kiểm tra giữ needs_attention, không reset campaign/quota.
  Dashboard8767 đã theo active campaign và hiển thị panel supervisor/budget/best.
  374 main passed/56 skipped,27 targeted/2 numeric E2E đạt; xem
  [docs40](40-continuous-learning.md).
  Chưa cấu hình tự khởi động sau reboot; máy phải bật và có mạng.

- **Ứng viên cải thiện mới đã train xong:** theo yêu cầu tiếp tục, thêm
  `kol.lexical_training`, TF-IDF word/char+LinearSVC trên dataset vòng2,6 cấu hình
  chọn bằng dev. Best word_char-C0.25: dev micro0.633803/macro0.418436,
  test micro0.549451/macro0.416625, tăng so với V2(0.604982/0.513889 micro).
  Đây là bộ phân loại riêng, không phải PhoBERT fine-tune tốt hơn. Nhãn AI/test
  đã xem nhiều lần, chưa có đánh giá người/creator holdout; chưa triển khai.
  Artifact `%LOCALAPPDATA%/kol-phobert/improvements/lexical-v1-20261220/`, model
  khoảng2,48MB; nạp lại khớp metrics, dev-review72 bài. Không gọi API/GPU mới.
  Dashboard8767 đã cập nhật bảng thí nghiệm bổ sung và đang chạy; lượt train CPU
  này hoàn tất, chưa ghép vào campaign.366 main passed/56 skipped,1 numeric E2E
  riêng đạt. Xem [docs39](39-lexical-topic-model.md).

- **Mới nhất: vòng2 đã hoàn tất, dashboard đang phục vụ.** Campaign
  `kol-autolearn-20261220` finished/no_dev_improvement. Tổng118 raw,
  118 reservations/113 proposals/5 errors; vòng2 có60 raw,51 proposal đủ điều kiện
  trước gộp, dataset cuối1233/142/141. Train3 epoch, best0, dev0.604982/test0.513889;
  chưa tăng V2. Artifact tải đủ, cleanup_confirmed=true cả hai vòng; lỗi sync_retry
  trước đó đã phục hồi. Không còn job training của campaign.
  Thêm dashboard chỉ đọc độc lập ở http://127.0.0.1:8767, server đang chạy nền,
  tự làm mới5 giây. Launcher `scripts/training-dashboard.ps1 -Open`; xem
  [docs38](38-training-dashboard.md).3 test dashboard/18 targeted với autotrain đạt,
  Ruff/JS syntax/PS parse đạt; HTTP thật200 và render/tab/chart kiểm bằng DOM stub.
  Không đổi model phục vụ. Các dòng đang chạy bên dưới là lịch sử.

- **Đang chạy tiếp theo yêu cầu mới nhất:** đã sửa policy dừng sớm và khởi chạy
  `scripts/autotrain.ps1 -Action run -Detached -ResumeNoGain`, campaign cũ
  `kol-autolearn-20261220`. Đã sửa thêm lỗi Windows đọc JSON tiếng Việt không chỉ
  rõ UTF-8, test hồi quy với locale cp1252 đạt. PID24532 đã kết thúc ở lỗi đó;
  process chạy lại PID12884 (luôn kiểm process thật, không kill theo PID lịch sử),
  state=running/stage=crawling/round2. Đã chọn6 creator, không trùng vòng1,
  có raw content.jsonl mới trên C; không gọi lại discovery đã lưu.
  Giữ vòng1/ledger/split/budget200 API, tối đa60 metadata mới ở vòng2, GPU tối đa
  3 giờ khi đủ nhãn. Không tải video hoặc đổi model phục vụ. Policy mới cho phép
  2 vòng liên tiếp không tăng dev; resume cũ có policy_history audit, không tăng
  số vòng hoặc reset ngân sách12 giờ. Launcher đã tránh nhầm PID tái sử dụng.
  362 full-suite tests passed/55 skipped,17 targeted passed; Ruff/format và
  PS parse đạt. Chưa có kết quả training vòng2;
  các đoạn finished bên dưới mô tả trạng thái trước lần tiếp tục này.

- **Đã thử cải thiện sau no-gain:** người dùng yêu cầu tiếp tục. Thêm
  `kol.phobert_refit`, giữ encoder V2, so sánh6 head regularized bằng dev,
  ngưỡng từng nhãn học train-OOF; test chỉ đánh giá sau lựa chọn. Dataset mở rộng
  1190/142/141 giữ nguyên. Lượt riêng `phobert-refit-v1-20261220` đã finished,
  giữ baseline V2; artifact local dưới `%LOCALAPPDATA%/kol-phobert/automated-runs/`,
  cleanup_confirmed=true. Không còn GPU của lượt này.
  Thử thêm `kol.phobert_blend` trên CPU,24 tổ hợp head/blend, một ngưỡng scalar
  chọn bằng dev. Ứng viên `logistic-C0.001-fraction0.5`: dev micro0.608108,
  macro0.378449; test micro0.498403/macro0.352658, thấp hơn V2 test0.513889.
  Artifact riêng `%LOCALAPPDATA%/kol-phobert/improvements/blend-v1-20261220/`.
  **Chưa có bằng chứng model tốt hơn trên test; chưa thay V2 hoặc triển khai.**
  Không gọi thêm teacher/crawl trong hai thí nghiệm này. Main suite356 pass/55 skip,
  numeric/E2E riêng5 pass. Xem [docs37](37-phobert-head-refit.md); chưa ghép vào campaign.

- **Đã hoàn tất campaign** `kol-autolearn-20261220`, `state=finished`,
  `stop_reason=no_dev_improvement`. Vòng1: thu58 bài từ6 creator, 57 proposal
  (56 classified/1 needs_review), 1 lỗi `beeknoee_incomplete_output`; thêm53 mẫu
  sau lọc/dedup, dataset **1190/142/141**. Train3 epoch, không epoch nào vượt
  epoch0; best dev micro-F1 **0.604982**, test **0.513889**, không cải thiện V2.
  Không chạy vòng2 theo chính sách dừng, không triển khai model mới. Checkpoint,
  metrics/history đã nhận về `round-01/training/artifacts/best-epoch-00`,
  controller state=finished/cleanup_confirmed=true. Runtime GPU đã giải phóng.
  Process campaign đã kết thúc; PID21916 sau đó bị Windows tái sử dụng cho
  RuntimeBroker, **không kill hoặc coi process đó là campaign**. Các mốc running
  bên dưới là lịch sử thiết lập; đọc campaign.json cho kết quả cuối.

- Người dùng đã xác nhận muốn tự động hóa **toàn bộ** vòng phát triển model, gồm
  tự chọn creator và cào mới, độc lập Airflow. Thêm `kol.autotrain`, entry/launcher
  `scripts/autotrain.py`/`scripts/autotrain.ps1`, adapter process ngoài
  `scripts/autotrain-source.py`, query pool `config/autotrain-topics.json` và
  [docs 36](36-autonomous-learning.md). Không đổi model phục vụ hoặc bật comments.
- **Lịch sử khởi chạy campaign**, `kol-autolearn-20261220`, PID lúc đó **21916**
  (29076/18496 cũng là lịch sử; campaign hiện đã kết thúc). Root
  `C:/Users/nguye/AppData/Local/kol-phobert/autolearn/kol-autolearn-20261220/`.
  Tự phân tích support train, tìm nguồn bằng public YouTube search, chọn 6 creator
  có channel/video evidence, thu **58 bài mới** từ 6 nguồn. Stage lúc đó `labeling`;
  journal đã có proposal thật của DeepSeek, text-only, có classified/needs_review.
  Đọc `scripts/autotrain.ps1 -Action status` để xem số mới, không suy toàn vòng xong.
- Giới hạn mặc định: 2 vòng × tối đa 6 creator × 10 bài (tối đa120 thực tế, trần200),
  200 Bee reservations toàn campaign, một lần HTTP/content/revision/input;
  Colab8 epoch/3 giờ/vòng, dừng khi dev không tăng, giữ ứng viên riêng chưa deploy.
  Crawl tuần tự metadata-only, không tải video/STT/OCR hoặc dùng profile name để
  gán nhãn. Pool chưa xác minh độc lập từng kênh là KOL/KOC/chất lượng cao.
- Catalog Bee đã kiểm authenticated: model chính xác, discount.percent=100,
  50RPM/2000RPD. Code kiểm ưu đãi trước từng call, usage sau call; hết ưu đãi/quota/
  phát hiện phí thì dừng, không chuyển trả phí. Không auto-topup hoặc gửi key lên
  Colab. Campaign dùng env Beeknoee local hiện có theo ủy quyền.
- Đã phát hiện/sửa lỗi view video: xóa media bằng model_copy làm request persisted
  không hợp lệ. Nay giữ video reference nguồn, bỏ ảnh/extractions, revalidate trước
  HTTP. **19 proposal campaign** đã sửa contract offline chỉ sau khi chứng minh
  payload thực gửi teacher giống hệt; lưu bản trước ở teacher.sqlite3.contract_repairs,
  không đổi nhãn/quote, không HTTP lặp. Alias legacy reservation giữ để resume không
  gọi lại bài cũ. Raw và original_request nguyên vẹn; input_version repair có audit.
- Preflight trên nhãn mới thật: 18 classified proposals trước dedup nhóm, dataset
  mới thử có **1153/142/141 train/dev/test**; giữ nguyên toàn bộ mẫu/split/nhãn cũ,
  `validate_continuation` với checkpoint V2 đạt. Preflight riêng, không là model mới.
- Builder hỗ trợ dataset/archive riêng, không ghi đè ZIP/notebook cũ; trainer ghi
  đúng training/evaluation keys của dataset mở rộng. Source tool ngoài chỉ đọc/
  gọi CLI bằng venv của nó, không sửa source/config/credential tool.
- **355 pytest passed,54 skipped**, Ruff/format liên quan đạt. Có test E2E giả lập
  đầy đủ chọn/cào/teacher/build/train/dev-selection và test sửa contract video không
  gọi API. Metrics campaign và thí nghiệm cải thiện đã có ở đầu mục.
  Không coi AI labels là GT.

### Controller training tự động trên Colab — 20/12/2026

- Theo yêu cầu người dùng, thêm `kol.colab_training`, worker credential-free
  `kol.colab_remote_job`, entry `scripts/colab-training.py`, launcher
  `scripts/train-colab.ps1`; hướng dẫn [docs 35](35-automated-training.md).
  Tách hoàn toàn khỏi Airflow/runtime sản phẩm; không tự triển khai model mới.
- **Lượt baseline GPU đã hoàn tất**, RunName `phobert-auto-v1-20261220`, root
  `C:/Users/nguye/AppData/Local/kol-phobert/automated-runs/phobert-auto-v1-20261220/`.
  PID 27088/9988/21284 là lịch sử đã dừng; `run.json` state=finished,
  cleanup_confirmed=true. Runtime riêng `runtimes/kol-train-4795f61aed784939`
  đã giải phóng; hardware trước đó xác nhận
  **Tesla T4, torch 2.14.1+cu130**. Bundle 396.174.925 byte đã gửi đủ, kiểm SHA đúng.
  Chạy 3 epoch rồi early stop, best epoch0: dev micro-F1 **0.604982**, test
  **0.513889**, bằng V2 đầu vào; full encoder lượt này **không cải thiện** theo dev.
  Checkpoint best-epoch-00/artifacts đã tải/kiểm hash, không đổi model mặc định.
- Lượt đầu dùng bundle 19/12 (1.420 mẫu, split/16 nhãn/cây cố định), warm-start V2;
  full encoder, tối đa 8 epoch/6 giờ, early stop3 theo dev như trainer có sẵn.
  Có giới hạn hai runtime/lượt, thay thế tối đa một lần khi runtime mất; epoch
  đang dở chạy lại từ snapshot hoàn chỉnh đã nhận về máy.
- File upload chia phần độc lập có SHA, retry mạng và resume phần đã đúng.
  Đã xử lý thực tế proxy `.r.colab.dev` và SSLError giữa upload (~63MB); tải tiếp
  trên cùng runtime, không tắt kiểm tra TLS hoặc tạo runtime vòng lặp.
  Download hỗ trợ Range, SHA/size và commit pointer sau snapshot/weights. Kho local
  content-addressed giữ inventory trước, hard link tránh nhân đôi file lớn.
- Test truyền artifact thật `colab-transfer-20261220` đã finished/cleanup_confirmed
  (CPU synthetic, không phải PhoBERT). Bundle thật đã kiểm từng file và allowlist.
  Full suite gần nhất **345 passed,54 skipped**; targeted automation/control/smoke/
  checkpoint **28 passed**, Ruff/format liên quan, PS parse và diff check đạt.
  Test PostgreSQL vẫn skip; không khởi động/thay đổi stack để chạy training.
- Token chỉ nằm local DPAPI; không gửi credential Drive/Colab/Beeknoee lên GPU,
  không mount Drive, bật billing, gọi Bee mới hoặc sửa notebook/checkpoint cũ.
  Controller chạy độc lập chat, cần máy bật/mạng để sync và cleanup; worker có
  timeout nhưng nếu host mất hẳn thì không bảo đảm VM tự giải phóng. Khi lỗi
  quá retry ghi needs_attention và giữ runtime/artifact, xem docs 35 trước resume.
- Lệnh status/stop/run ở docs 35. Chỉ xóa runtime do lượt này sở hữu sau tải đủ
  artifact hoặc stop/timeout có xác nhận; không đụng notebook/runtime khác.
  Chưa tự cào/gán nhãn mới, lên lịch train định kỳ hoặc tự sửa code. Đó là bước
  tiếp theo sau xác định nguồn/budget và dataset mới; không mặc định được phép
  chạy crawl/API hàng loạt từ yêu cầu thiết lập training này.

### Thử kết nối Colab qua REST API — 20/12/2026

- **Thử chạy code thật đã đạt:** `kol.colab_smoke` tạo CPU/standard runtime riêng
  qua REST, mở session/chạy phép tính qua Hosted MCP. Kết quả tổng bình phương
  0–9 = **285**, Python **3.13.18/Linux**. Runtime đã xóa, GET xác nhận 404.
  Evidence `.local/colab-control/cpu-smoke-c4bc6177bf3248eb.json`, state passed.
  Lượt đầu lỗi parser do execute_code trả SSE; đã thêm parser/regression và chạy
  lại đạt; cả hai runtime thử đều đã giải phóng. **16 tests liên quan passed**,
  Ruff/format đạt. Launcher thêm `-Command smoke` (có tạo/xóa CPU runtime thật).
  Không GPU, Drive mount, dữ liệu training, billing hoặc notebook cũ bị tác động.
  Chưa kiểm chứng GPU training/nhận checkpoint hoặc điều phối train chạy nền.

- **Mới nhất:** người dùng cung cấp project `crawl-data-se363`; probe với
  `-QuotaProject crawl-data-se363` trả HTTP 200 cả ba endpoint, `state=connected`.
  Không runtime đang chạy qua API; T4/standard eligible=true, không bảo đảm cấp GPU.
  Lưu quota project ở `.local/colab-control/config.json`, launcher tự nạp khi bỏ
  tham số. Chưa cấp phát runtime/GPU, chạy code hoặc training; không bật billing.
- Lịch sử trước có project: người dùng đăng nhập lại thành công, `login-status.json=authorized`,
  token DPAPI đã lưu/nạp được. Probe thật subscription/runtimes/runtimespecs đều
  HTTP 403 `SERVICE_DISABLED`; metadata chỉ đọc xác định
  `colaboratory.googleapis.com`, consumer project SDK mặc định `764086051850`.
  Chưa có quota project người dùng. Cần project có quyền và Colab API được bật,
  sau đó probe `-QuotaProject PROJECT_ID`; không yêu cầu OAuth lại hoặc tự bật API
  trên project SDK dùng chung. Chưa cấp phát GPU hoặc chạy training.

- Theo yêu cầu người dùng, thêm `kol/colab_control.py`, launcher
  `scripts/colab-control.ps1`, requirements và [docs 34](34-colab-control.md).
  Công cụ training riêng, không ghép vào Airflow/runtime hệ thống.
- Môi trường `%LOCALAPPDATA%/kol-colab-control/venv`; OAuth client công khai từ
  googlecolab/google-colab-cli revision `8ba63ff1702dc15a7ac47bf68d187ca826f1d9b7`.
  Nguồn/hash ở `.local/colab-control/client-source.json`. Token Colab riêng, mã hóa
  Windows DPAPI, không đọc/đổi token Drive hoặc sửa cấu hình IDE/MCP.
- Bốn test local đạt; chỉ hỗ trợ OAuth và GET subscription/runtimes/runtimespecs,
  báo cáo bỏ connection tokens/body lỗi. **Chờ người dùng xác thực OAuth**, chưa
  có bằng chứng authenticated probe thành công. Form local port 8766 hết hạn 15 phút.
- Tổng kiểm tra liên quan **7 passed**, Ruff/format và PowerShell parse đạt.
  Khởi chạy helper OAuth nền bị automatic approval chặn (`blocked by policy`);
  helper chưa chạy. Người dùng cần tự chạy `scripts/colab-control.ps1 -Command login`
  rồi mở form local. Không thử cơ chế khác để vượt quyết định chặn.
- Chưa tạo runtime/GPU, chạy code/training, tự giám sát nền hoặc chuyển model vào
  ứng dụng. Cần probe thật rồi mới kiểm chứng bước thực thi riêng. Không tác động
  notebook/Colab runtime hiện có, Docker, bình luận hoặc checkpoint cũ.
- Người dùng sau đó đã lấy mã Google nhưng POST form local lỗi chung; chưa có
  token lưu. Bản đầu nuốt chi tiết lỗi nên chưa xác định nguyên nhân thật. Đã thêm
  chẩn đoán stage/reason an toàn ở `login-status.json` và form, chuẩn hóa granted
  scopes dạng chuỗi/list; **12 tests liên quan passed**, Ruff/format đạt. Cần user
  chạy login lại, lấy mã mới; không tái sử dụng mã trong ảnh/chat. Chưa xác nhận
  sửa được kết nối tài khoản thực tế.

### Chuẩn bị training GPU trên Colab — 19/12/2026

- **Trạng thái Colab mới nhất đã quan sát:** output notebook trên Drive ghi
  `GPU: Tesla T4`, `PyTorch: 2.14.1+cu130`, `Mounted at /content/drive`.
  Người dùng đã chạy các bước đầu; không còn chờ thao tác chọn GPU/mount như mốc
  trước. Chưa quan sát được epoch/metrics hoàn tất, nên chưa công bố điểm V3 GPU.
  Drive app-scope chưa liệt kê được thư mục runs; không lấy việc không thấy folder
  làm bằng chứng notebook chưa train. Theo dõi output notebook/metrics thực tế.
- **22:00 upload đã hoàn tất và xác minh:** ZIP Drive ID
  `1zl3ctaV1ANAes8CHbuoirr4DZNhJnszt`, size 396.174.925 bytes, MD5 phía Drive
  khớp file local; folder/notebook/ZIP không có permission anyone/public.
  `.local/colab-drive-20261219.json` có đủ file IDs/URL/hashes.
  Người dùng đã báo chọn GPU; lúc đó yêu cầu bấm Run all/mount Drive. Output mới
  nhất đã xác nhận GPU/mount ở trên; chưa có bằng chứng training GPU hoàn tất.
  Upload lần đầu chunk8MiB chậm, đã dừng worker, chuyển 1MiB/timeout60s; lượt mới
  hoàn tất thành công, notebook giữ nguyên cùng file ID.
- Người dùng yêu cầu train trên Colab. Đã tạo notebook `notebooks/phobert_colab.ipynb`,
  GPU trainer `kol/phobert_colab.py`, exporter `scripts/build-colab-bundle.py`.
  Bundle allowlist gồm model local đã kiểm hash + V2 delta/head/norm + 1420 mẫu
  có segmented_text + 4 file code. Không credential/raw media. Full encoder GPU,
  AMP/checkpointing, 8 epoch/early-stop3, dev chọn weights/ngưỡng, test cuối lượt.
- Notebook Drive thật: https://colab.research.google.com/drive/1dzzGqf7gTeeWtkImg8U8sBO2sQaIP1dv ;
  folder riêng MyDrive/kol-phobert-colab, ID `1RflV6zO6ESTdJiOaVD03DShGCmtzVFFq`.
  Archive 396.174.925 bytes, SHA256
  `3746686b701804e44d6ff61466006e5660a8a8011509a05a87b384c922126168`, tại
  `C:/Users/nguye/AppData/Local/kol-phobert/colab/kol-phobert-colab-20261219.zip`.
  Upload archive đã xong; script `.local/upload-colab-training.py`, kết quả
  `.local/colab-drive-20261219.json`. Không khẳng định GPU đã train.
- Drive SDK auth hiện hành dùng config host `.local/drive-auth/google-drive-host.json`
  (map token local đúng đường dẫn; config container cũ giữ nguyên). Quota còn
  khoảng 80GB tại lần kiểm tra trước upload. Tạo folder/file riêng, không public/share.
  Notebook upload trước archive; uploader cuối đã nhận diện hash tránh trùng.
- Windows Computer Use trả **not approved to use Google Chrome**; không thử
  điều khiển Chrome qua cơ chế khác. Người dùng tự thao tác Colab, đã quan sát
  GPU/mount thành công. Không hỏi key/password qua chat; chưa có metrics GPU hoàn tất.
- Persistence: hai resume snapshots luân phiên, optimizer/scaler/RNG, resume ở
  epoch boundary; best epoch folders tách riêng, file/pointer ghi qua temp/hash.
  Lượt GPU output MyDrive/kol-phobert-colab/runs/phobert-full-v3-20261219.
  Kiểm chứng local **320 pytest passed, 54 skipped**, CPU smoke tokenizer/pooling/
  bridge/checkpoint và 14 file checksum/syntax notebook đạt. Xem [docs 33](33-colab-training.md).

### Thiết lập train PhoBERT và tiếp tục khi có dữ liệu mới — 19/12/2026

- **Lượt train sâu thêm hoàn tất 21:27:** output
  `C:/Users/nguye/AppData/Local/kol-phobert/checkpoints/phobert-broad-v2-tail2-20261219/`,
  status finished, chạy 4 epoch/early stop, best epoch1. Đã nạp lại delta hai block
  và head/norm, test metrics tái tính khớp; query weights block10/11 khác base
  (max abs 0.000848/0.000938), 14.188.048 tham số được train. V1 nguyên vẹn.
  Dev micro-F1 **0.60498**, test **0.51389** (V1 0.45018), macro16 **0.36598**,
  exact match **0.41844**, abstain **0.19149**. Vẫn là đánh giá theo nhãn AI,
  test nhỏ, chưa predictor HTTP/chưa đổi model mặc định. Report/pointer V2 tại
  dataset `training-metrics-v2-tail2.json`/`checkpoint-reference-v2-tail2.json`.
  Kiểm chứng code: **317 pytest passed, 54 skipped**, Ruff/format và PS parse đạt.
  Đã khởi động lại đúng annotation-ai/ollama-v2 sau training; không bật service khác.
- **Thiết lập lượt train sâu thêm (đã hoàn tất ở trên):** người dùng yêu cầu train nhiều hơn. Thêm
  `kol/phobert_finetune.py`: giữ 10 block đầu, cache hidden FP16, train block 10/11
  và head bằng AdamW (1e-5 encoder/1e-4 head), gradient accumulation 8, clip 1,
  tối đa 8 epoch/early stop 3 epoch không tăng dev micro-F1 (dev loss tie-break).
  Không dùng test để chọn weights/ngưỡng; baseline epoch0 cũng được giữ làm ứng viên.
  Output mới `C:/Users/nguye/AppData/Local/kol-phobert/checkpoints/phobert-broad-v2-tail2-20261219/`,
  parent là checkpoint v1 local r2; chưa khẳng định hoàn tất khi status chưa finished.
  Đã tạm dừng annotation-ai và ollama-v2 đang rảnh để giải phóng RAM, sau đó
  khởi động lại đúng hai service đó. Không xóa volume/model/state, comments tắt.
  Launcher thêm -FineTuneEncoder/-MaxEpochs; tự nhận checkpoint có encoder adapted
  khi train tiếp. Nhánh head-only từ chối checkpoint partial để tránh bỏ delta encoder.
- **Hoàn tất 20:36, cập nhật hiện hành:** người dùng tải đủ 4 file chính chủ vào
  `C:/Users/nguye/AppData/Local/kol-phobert/base-model/`, đã kiểm size/hash đúng
  revision. Đã train thật **frozen PhoBERT + linear multilabel head, 16 nhóm lớn**,
  150 epoch; không fine-tune encoder/nhánh con. Checkpoint thành công:
  `C:/Users/nguye/AppData/Local/kol-phobert/checkpoints/phobert-broad-v1-local-20261219-r2/`.
  status finished; nạp lại safetensors + normalization và tái tính test metrics khớp.
  Head SHA256 `20362176890563fed50ac3dc0aff2f7c3913d18c73087001baf2e543d44a1ddc`.
- Kết quả: dev micro-F1 **0.58687**, test micro-F1 **0.45018**, macro-F1 đủ 16 nhãn
  **0.31899**, exact match **0.37589**, abstain **0.31915**; threshold 0.775 chọn
  trên dev. Đây là đồng thuận với nhãn AI, test chỉ 141 bài và thiếu health/pets,
  chất lượng còn hạn chế, **chưa thay model chính/chưa predictor HTTP**.
  Bản metrics và pointer checkpoint tại dataset `training-metrics.json` và
  `checkpoint-reference.json`. Các mốc blocked/encoding bên dưới là lịch sử.
- **Cập nhật sau khi người dùng tải model:** đủ 4 file local, size/checksum khớp
  revision chính chủ. Đã nạp PhoBERT thật bằng local_files_only. Lượt đầu phát hiện
  tokenizer trả tensor 1D; đã thêm batch dimension trước encoder. Lượt hiện hành
  chạy `scripts/train-phobert.ps1 -BaseDirectory .../base-model -Output
  .../checkpoints/phobert-broad-v1-local-20261219-r2`, đang encoding 1420 mẫu;
  không diễn giải checkpoint đã xong trước status finished. Cache feature giữ ở C.
  Kiểm chứng mới: 316 pytest passed, 54 skipped; Ruff/format module liên quan đạt.
- **Cập nhật:** người dùng chạy `hf.exe auth login` bị Windows Application Control
  chặn launcher. Không đổi chính sách hoặc thử chạy launcher bị chặn qua cách khác.
  Đã thêm luồng model local `--base-dir` / launcher `-BaseDirectory`, kiểm size/hash
  4 file chính chủ đúng revision, local_files_only. Tạo thư mục
  `C:/Users/nguye/AppData/Local/kol-phobert/base-model/` rỗng chờ người dùng tải
  config.json, vocab.txt, bpe.codes, pytorch_model.bin bằng trình duyệt đã được cấp
  quyền HF. Không yêu cầu token chat. 6 tests training data đạt, Ruff/PS parse đạt.
- Người dùng yêu cầu giúp train và hỏi train tiếp sau khi cào mới. Đã tạo code
  `kol/training_data.py`, `kol/phobert_train.py`, launcher `scripts/train-phobert.ps1`,
  requirements riêng, hướng dẫn [docs 32](32-phobert-training.md). Không bật trained
  trong ứng dụng, không đổi mặc định Ollama hoặc bật bình luận.
- Máy Intel Iris Xe, 16GB RAM, chưa thấy NVIDIA. Chọn baseline CPU: encoder PhoBERT
  frozen + linear multilabel head, **16 nhóm lớn**, chưa học nhánh con/chưa fine-tune
  toàn encoder. Phần training tùy chọn không thêm dependency vào runtime mặc định.
- Dataset `data/training/phobert-broad-v1-20261219/`: 1420 mẫu (1137/142/141
  train/dev/test), từ 1647 classified, bỏ 218 nhãn chỉ dùng ảnh, 7 bản sao và 2
  caption xung đột. Chia thời gian trên nhóm caption trùng/gần trùng; không phải
  creator holdout. Nhãn AI weak supervision, chưa human ground truth; mixed images
  vẫn có khả năng thông tin không suy được chỉ từ chữ. Health chỉ 4 train; test
  thiếu health/nature_pets. Không coi metrics sau này là độ chính xác thật.
- Venv/encoder cache/checkpoint tại `C:/Users/nguye/AppData/Local/kol-phobert/`,
  giữ ổ D. Đã cài PyTorch CPU 2.10.0, Transformers 4.57.6 và dependencies riêng.
  PyVi bị Windows Application Control chặn DLL; không thay chính sách. Chuyển
  VnCoreNLP Java wseg chính chủ có checksum, đã tách từ 1420 mẫu thật.
- **Chưa train được checkpoint:** HF `vinai/phobert-base` và base-v2 hiện gated=auto;
  tải config model chính chủ HTTP 401. Đã hỏi người dùng hoàn tất yêu cầu truy cập
  model và chạy `& "$env:LOCALAPPDATA\kol-phobert\venv\Scripts\hf.exe" auth login`,
  không gửi token qua chat. Chờ báo đã đăng nhập để chạy `scripts/train-phobert.ps1`.
  Hai output trước trong checkpoints `phobert-broad-v1-20261219{,-r2}` chỉ status
  blocked, không weights; không diễn giải là train xong. Không dùng mirror vượt gate.
- Train tiếp dùng dataset version mới `--previous` + checkpoint `-ContinueFrom`,
  replay dữ liệu cũ, khóa evaluation, check tree/label/policy tương thích, không ghi
  đè checkpoint cũ. Tự đánh giá chỉ theo nhãn AI; không tự triển khai model.
- Kiểm chứng **315 pytest passed, 54 skipped**, Ruff lint/format liên quan,
  PowerShell launcher parse và diff check đạt. Smoke trong venv training thật với
  encoder/features giả đã train/lưu safetensors rồi nạp train tiếp thành công;
  artifact `synthetic-training-smoke-wdf80zk4` chỉ synthetic, không phải PhoBERT.

### Phân tích lại 106 bài needs_review theo yêu cầu — 19/12/2026

- **Hoàn tất 19:26:** 106/106 lượt đánh giá, 0 lỗi, nâng **44** bài thành
  classified; 25 candidate vẫn needs_review, 37 candidate thiếu thông tin nên
  giữ nhãn canonical cũ. Bộ chính hiện **1647 classified, 62 needs_review,
  70 insufficient_information, 6 out_of_taxonomy**, tổng 1785/0 lỗi.
  Đối chiếu backup: 1741 proposal còn lại nguyên vẹn, 106 revisions được archive,
  labels/proposals giống nhau và không trùng content; hai lock đã được gỡ.
  Container review exited thành công. 10 usage mới nhất costVND=0, ví vẫn 22.000đ.
- Đợt chính đã hoàn tất 19:08: **1785 kết quả/0 lỗi**, 1603 classified,
  106 needs_review, 70 insufficient_information, 6 out_of_taxonomy. Quality pass
  trước đó xét 181 bài, nâng 142 bài thành classified.
- Người dùng yêu cầu gán nhãn các bài chưa chốt: mở **một lượt đánh giá mới có
  ủy quyền**, cap 106 Bee calls, tách journal/output khỏi đợt chính. Không xóa
  reservation/circuit của đợt cũ để gọi lặp. Container
  `kol-annotation-unresolved-review-20261219`, module `kol.annotation_review`,
  output `data/annotations/drive-unresolved-review-20261219/`.
- Prompt đánh giá độc lập có version/fingerprint riêng; ưu tiên chủ đề chính/cha
  có căn cứ, giữ schema/evidence guard, cho phép abstain. Dùng đúng text/ảnh đã
  chuẩn bị, không tải video hoặc bịa STT/OCR. Mỗi target tối đa một call/lượt,
  8 worker/45 RPM. Snapshot toàn proposal đích `targets.jsonl`; backup journal
  chính `source-before-review.sqlite3` nằm trong output mới.
- Khi lượt mới kết thúc, merge chỉ candidate classified vào proposal needs_review
  còn nguyên snapshot; archive cả trước/candidate trong proposal_revisions với
  reason `explicit-unresolved-review-v1`. Không sửa bài đã classified, không cộng
  nhãn hai lần; xuất lại labels/manifest chính. Kiểm tra prompt version/guard,
  merge idempotent và giữ bài tốt: tests/test_annotation_parallel.py.
- Kiểm chứng lượt bổ sung: **310 pytest passed, 54 skipped**, Ruff lint/format
  liên quan và git diff --check đạt. Chưa dùng kết quả để khẳng định độ chính xác.

### Tăng tốc theo khuyến mãi Beeknoee — 19/12/2026

- **Cập nhật 18:26:** theo yêu cầu người dùng mở lại Bee sau lỗi
  `beeknoee_stream_limit`, đã dừng container promo/watcher cũ, backup
  `state.before-beeknoee-reopen-20261219.sqlite3`, lưu `beeknoee_manual_reopen`
  trong journal rồi xóa duy nhất circuit reason đó. Container hiện hành chuyển
  sang **`kol-annotation-drive-bee-resume-20261219`**, watcher PID 31280 cùng cấu hình.
  Đã có kết quả Bee mới: snapshot 18:26:31 đạt 1489 proposal, 775 Bee reservations,
  disabled_reason=null; 1226 classified. Không chỉ mở circuit mà đã gọi lại thật.
  Lỗi stream quá thời gian/kích thước và response quá lớn nay chỉ fallback bài
  đó, không ngắt provider toàn queue; vẫn giữ giới hạn 240s/4MB, không nhận JSON
  bị cắt và không retry reservation cũ. Quota/auth/kết nối vẫn ngắt như trước.
  Kiểm chứng sửa lỗi: 45 tests liên quan passed, Ruff đạt, thêm hai regression
  cases chứng minh bài sau vẫn gọi Bee và không lặp request bài lỗi.
- Người dùng đã nạp 20.000đ, yêu cầu tận dụng khuyến mãi model chính xác
  `bee-tok/deepseek-v4.1-flash-1214`. Management API xác nhận 50 RPM / 2000 RPD;
  usage đã kiểm tra costVND=0, ví tổng 22.000đ (20.000 thật + 2.000 bonus).
  Không tự dùng model trả phí khác; hạn khuyến mãi theo ảnh người dùng hết 25/12
  giờ Việt Nam, pool tự dừng API này từ 26/12 và chuyển fallback.
- Container rollout trước **`kol-annotation-drive-promo-20261219`**, watcher host PID
  10588, output cũ `data/annotations/drive-all-fast-auto-20261219/`.
  Các container gán nhãn cũ đã dừng. Cờ vận hành mới: `--beeknoee-workers 8
  --beeknoee-rpm 45 --beeknoee-quality-pass`; watcher truyền lại khi recovery.
  Pool chỉ song song HTTP, SQLite và chuẩn bị media trên thread chính. Pacing
  giãn thời điểm gửi và tính cả reservation phút gần nhất sau restart.
- Cap toàn dataset vẫn **1785 Beeknoee attempts**, mỗi content/revision tối đa
  một reservation, thấp hơn 2000/ngày; không retry bài đã gửi Bee. Ưu tiên phần
  chưa có proposal, sau đó xét bài cũ chưa classified và chưa từng thử Bee.
  Quality pass chỉ thay canonical khi candidate classified và qua guard; lưu
  cả trước/sau trong SQLite `proposal_revisions`, không cộng hai bản vào labels.
  Không thay bài đã classified, không tuyên bố nhãn AI là human ground truth.
- Đã backup `state.before-promotion-20261219.sqlite3`, audit
  `before-promotion.json`: 776 proposal, 567 classified, 60 Bee reservations.
  Snapshot rollout 17:15:51: 792/1785 proposal, 583 classified, 185 needs_review,
  24 insufficient_information, 32 lỗi chờ fallback; Bee 77 attempts, chưa disabled.
  Đối chiếu 567 proposal classified trước nâng cấp giữ nguyên từng byte. Usage mới
  vẫn costVND=0, ví 22.000đ. Nhịp quan sát khoảng 12 requests/phút do chuẩn bị
  media; 45 RPM là trần admission, không phải tốc độ thực tế được bảo đảm.
  Các mốc container/kết quả bên dưới là lịch sử trước tăng tốc.
- Kiểm chứng: **306 pytest passed, 54 skipped**, Ruff liên quan đạt, hai script
  PowerShell parse hợp lệ, hai mock disk guard đạt. Không thay cấu hình STT/OCR,
  không tải full video, không bật bình luận. Chất lượng nhãn chưa benchmark.

### Beeknoee đã chạy thật với DeepSeek do người dùng chọn — 19/12/2026

- Người dùng yêu cầu thêm nền tảng Beeknoee, sau đó chọn tường minh model
  **bee-tok/deepseek-v4.1-flash-1214**. Đã tạo `.env.beeknoee.example` / file local
  `.env.beeknoee` (gitignore); người dùng tự điền và lưu key, không gửi qua chat.
  Đã kiểm model list có auth: HTTP 200, ID đúng và supports_vision=true. Không
  sửa key hoặc cấu hình hệ thống/IDE. `.env.beeknoee` chỉ mount read-only vào worker.
- Dùng **Chat Completions JSON/vision** `/v1/chat/completions`, không dùng endpoint
  multipart trích hóa đơn trong ví dụ người dùng. Adapter mới
  `kol/beeknoee_annotation.py`, helper guard chung `annotation_provider.checked_annotation`;
  Claude giữ nguyên version/fingerprint. Chỉ topic bài/video; không mở tác vụ invoice,
  bình luận, audio/video native hoặc keyframe. No-STT/no-OCR hiện hành giữ nguyên.
- Một API call/bài, stream SSE hoặc JSON hoàn chỉnh. Đòi finish_reason=stop, SSE
  cần [DONE], bỏ thinking/reasoning text, không parse JSON bị cắt. Lưu requested
  model và reported model (gateway trả deepseek-v4.1-flash-1214), kiểm phiên bản
  basename, identity/cây/nguồn/quote/modalities. Ảnh nguồn kiểm hash trước chuẩn hóa.
- Chuỗi hiện hành **Beeknoee → Claude → Groq → local**; các circuit Claude/Groq
  429 cũ giữ nguyên. Cap Beeknoee **1785 HTTP attempts**, riêng với Claude 1785 và
  Groq 3570; chỉ gọi cho bài chưa có proposal, không retry request đã reserve.
  `beeknoee_extension` public config/cap/activation và stage `label` trong
  secondary_attempts audit riêng, base fingerprint cũ không đổi. Lỗi/quota/cooldown
  Beeknoee chuyển provider như các adapter khác, không auto-topup.
- Đã dừng watcher và container Groq cũ bằng SIGINT, backup SQLite đầy đủ tại
  `state.before-beeknoee-20261219.sqlite3`, audit `before-beeknoee.json` trong output.
  Đối chiếu **717 proposal cũ hoàn toàn giữ nguyên**. Chỉ resume phần chưa xong.
- **Container hiện hành `kol-annotation-drive-beeknoee-20261219`**, output vẫn
  `data/annotations/drive-all-fast-auto-20261219/`. Watcher đã restart với tên này,
  `-BeeknoeeEnvFile` và cap 1785; Groq env/cap, raw-input snapshots, recovery 2 lượt,
  guard disk 2 GiB/2,5 GiB giữ nguyên. Những container gán nhãn cũ đều đã dừng;
  không khởi động lại song song hoặc resume mà thiếu cấu hình extension đã ghim.
- Đã quan sát **10 kết quả Beeknoee thật**: 5 classified, 4 insufficient_information,
  1 needs_review, counter 10, không disabled; đã có classified dùng image. Snapshot
  16:58:53 UTC+7: **727/1785 kết quả**, 541 classified, 180 needs_review, 6 thiếu
  thông tin; 32 lỗi cũ chờ retry. Không lấy valid schema hoặc API success để khẳng
  định chất lượng nhãn; model vẫn được từ chối khi thiếu căn cứ.
- Kiểm chứng: **297 pytest passed, 54 skipped**, gồm test Beeknoee SSE/JSON,
  cutoff/no retry/no redirect, key/model/host guard, evidence, quota fallback,
  extension/giữ nhãn cũ. Hướng dẫn cập nhật ở [docs 31](31-dataset-annotation.md).

### Đã thêm Groq giữa Claude và local cho gán nhãn dataset — 19/12/2026

- Người dùng yêu cầu dùng API Groq có sẵn, hết quota thì dùng local tiếp. Đã đọc
  whitelist Groq từ `.env.comments`, kiểm tra model list HTTP 200; chọn model có
  ảnh **qwen/qwen3.8-27b**, không dùng model comment gpt-oss-20b để nhận ảnh giả.
  Không sửa/in key và không bật lại bình luận. Các service/lịch khác giữ nguyên.
- Code `kol/groq_annotation.py`: route/refine tối đa 2 calls/bài, JSON/instruct,
  kiểm nguồn/quote/subtree/modalities như V2; giữ snapshot cây. Giới hạn 3 ảnh,
  8192 byte text, vượt thì local chứ không cắt hoặc bỏ nguồn. Không STT/OCR mới.
  Từng stage reserve vào bảng mới `secondary_attempts` của journal SQLite trước
  HTTP, không retry request đã gửi và không dùng JSON bị cắt để lấy nhãn.
- `--groq-env-file`, `--max-groq-requests` bổ sung như extension riêng được audit:
  base fingerprint/job cũ giữ nguyên; `groq_extension` ghim model/prompt/config/cap.
  Cap Groq hiện hành **3570 HTTP attempts** toàn đợt, tối đa 2/bài hợp lệ; chỉ thử
  các bài chưa có proposal. Counter Claude vẫn 479 và reason api_http_429 giữ nguyên.
  Đã backup `state.before-groq-20261219.sqlite3`, `before-groq.json` trong output,
  đối chiếu **602 proposal trước rollout hoàn toàn giữ nguyên**.
- Runtime **hiện hành** là `kol-annotation-drive-groq-20261219` (container fast cũ
  đã dừng SIGINT an toàn), output vẫn `data/annotations/drive-all-fast-auto-20261219/`.
  Watcher host đã restart với container mới, Groq env read-only và cap 3570; guard
  disk 2 GiB/2,5 GiB, snapshot input, automatic/no-STT/no-OCR và recovery vẫn giữ.
  Bài lỗi cũ xếp sau bài chưa xử lý trong automatic, không chặn tiến độ đầu queue.
- Groq ban đầu 429; một probe xác thực rất nhỏ thành công (31 tokens do provider
  báo), không kết luận key hết quota. Đã lưu audit recheck trong journal; không
  lặp stage của bài đã thử. Client dùng remaining/reset token để giãn nhịp call mới,
  429 ngắn <=120s cooldown + local cho bài hiện tại; quota dài/không reset, auth/
  kết nối lỗi thì ngừng Groq cho phần còn lại. Request-too-large chỉ fallback
  riêng bài đó, không giả thành hết quota cho mọi bài. Error diagnostic chỉ giữ
  mã và số giới hạn, không body/provider secrets. Quota thực là của tài khoản dùng
  chung key, không lấy cap comment làm budget dataset và không tự mua quota.
- Đã quan sát **2 bài Groq classified thật, dùng image+text, đủ 2 stages**; snapshot
  14:30:16 UTC+7: **604/1785 proposal, 501 classified, 101 needs_review, 2 thiếu
  thông tin**, 14 lỗi cũ còn chờ. Groq reserved 5 stage attempts (gồm một 429 ban
  đầu), không disabled; tiến trình tiếp tục. Không coi output qua guard là nhãn
  chuẩn. Mốc cũ về chỉ Claude/local và container fast bên dưới là lịch sử.
- Hướng dẫn/tests: [docs 31](31-dataset-annotation.md), tests/test_groq_annotation.py.
  Full suite cuối **283 passed, 54 skipped**; Ruff/format Python liên quan, parse
  hai PowerShell scripts, Compose tools, hai mock disk guard và diff check đạt.
  Snapshot 14:33:41 UTC+7: **607/1785 kết quả**, 503 classified, 102 needs_review,
  2 insufficient_information; 14 lỗi cũ chờ retry. Groq reserved 9 stage attempts,
  không disabled/cooldown; container mới và watcher đều processing/running.

### Đang gán nhãn tự động toàn bộ dữ liệu Drive — 19/12/2026

- Người dùng yêu cầu tự chọn cách chạy và gán nhãn toàn bộ, **không chờ họ duyệt**.
  Thêm `--automatic` / launcher `-Automatic`: kết quả giữ nguồn AI (`llm_proposal`),
  `label_acceptance=automatic`, `review_status=not_requested`; không human-approved
  hoặc ground truth. Model vẫn được abstain/needs_review, không ép nhãn thiếu căn cứ.
  Có `--all-drive-runs`, launcher `-AllDriveRuns`, `-Detached`; limit có thể 10000.
- Đã mở Docker theo ủy quyền và khởi động **chỉ postgres, ollama-v2, annotation-ai**,
  rồi container gán nhãn nền. `annotation-ai` thuộc profile tools, dùng source mount
  read-only và factory `kol.ollama_service:create_app --factory`, không public port,
  taxonomy evolution tắt. AI V2 chính, Kafka/Spark/collector/Airflow, retention và
  bình luận trước đó đang dừng vẫn giữ dừng. Không tải model mới hoặc xóa dữ liệu.
- Drive ban đầu invalid_grant; người dùng đăng nhập lại tool và xác nhận đã xong.
  Đã dùng prepare_docker cập nhật bản token Docker, kiểm đọc Drive thành công.
  7 snapshot metadata live có **1.834 records / 1.819 bài nguồn duy nhất**;
  **1.785 TikTok hợp lệ, 34 Facebook không hợp lệ metadata**. Không sửa raw để ép qua
  validator. Số 35 quarantine ở cache cũ bên dưới không phải số live mới nhất.
- Ba bài local-ready chạy thử thực tế đã **3 classified, 0 lỗi**, đều qua Claude;
  artifact `data/annotations/auto-local-ready-20261219/`. Có OCR lỗi được ghi thật,
  không sinh transcript; chưa đánh giá chất lượng nhãn. Đợt thử toàn bộ với OCR local
  `kol-annotation-drive-all-20261219` đã dừng bằng SIGINT sau khi xác định OCR chậm/
  output lỗi; giữ journal/nhãn/trạng thái cũ và toàn bộ snapshot trong
  `data/annotations/drive-all-auto-20261219/`, không dùng nó làm tiến độ hiện hành.
- **Đợt hiện hành:** container `kol-annotation-drive-fast-20261219`, output
  `data/annotations/drive-all-fast-auto-20261219/`; nhận nguyên 7 raw snapshot ở
  `drive-all-auto-20261219/imports/*/source-content.jsonl`. Ưu tiên Claude đọc trực
  tiếp caption + ảnh/thumbnail, fallback Qwen/Llama khi quota/cấu hình/kết nối lỗi;
  không retry API. API cap **1.785 attempts toàn đợt**, tối đa một lần/bài, theo yêu
  cầu xử lý toàn bộ thay mức thử mặc định 10. Output sai/bị cắt chỉ fallback cho
  bài đó, không tắt API cho các bài kế tiếp; quota/auth/kết nối tắt bền vững. Parser
  nhận wrapper JSON markdown nhưng vẫn validate toàn bộ nội dung/nguồn/cây.
- Chọn `--no-ocr --no-stt` cho đợt hiện hành để tránh chi phí thời gian OCR local
  lặp, vì Claude/Qwen đã đọc ảnh trực tiếp; STT key hiện chưa cấu hình. Prepare-only
  bỏ tải video khi STT tắt, giữ nguyên URI/trạng thái/provenance; vẫn tải thumbnail
  và kiểm checksum. Không suy đã đọc lời nói/video đầy đủ. Không tăng concurrency
  Ollama hoặc tạo nhánh taxonomy. Mỗi kết quả ghi đúng modality/model/fallback.
- Tiến độ quan sát **10:36:56 UTC+7: 20/1.785 kết quả, 19 classified, 1 needs_review,
  0 lỗi xử lý**, review_status=not_requested; container đang running. Đây là
  snapshot tiến độ, **không phải toàn bộ đã gán xong** hoặc nghiệm thu nhãn. Tiến độ
  mới đọc manifest.json; labels.jsonl/proposals.jsonl cập nhật sau từng bài. Journal
  SQLite bảo vệ checkpoint và reservation API; closing chat không dừng container,
  nhưng máy/Docker phải tiếp tục hoạt động.
- Đã chạy host watcher ẩn `scripts/watch-annotation-run.ps1`, chờ container chính
  kết thúc rồi tự resume tối đa 2 lượt khi còn lỗi, giữ nguyên fingerprint/cap và
  không gọi lại HTTP đã reserve. Không xóa lock nếu còn tồn tại. Status ở
  `.local/annotation-recovery-20261219.json`; log cùng prefix .out.log/.err.log.
  Đây không phải service Windows startup. Full suite sau thay đổi **267 passed,
  54 skipped**; Ruff Python sửa/thêm, PowerShell parse (launcher/watcher), Compose
  tools và diff check đạt. Các test mock không đo chất lượng nhãn.
- **11:00 UTC+7, bảo vệ dung lượng theo câu hỏi người dùng:** đợt hiện hành chỉ
  tải metadata và ảnh/thumbnail, không tải video do STT tắt. Quan sát lúc đầu kiểm
  tra: data/raw/drive khoảng 95,4 MB (gồm cache có sẵn), output khoảng 2,3 MB,
  D: còn 6,85 GB. Watcher mới kiểm tra ổ chứa repo mỗi 15 giây, tự pause container
  gán nhãn dưới 2 GiB và chỉ unpause lại khi đạt 2,5 GiB nếu chính nó đã pause.
  Các recovery containers cũng được bảo vệ; không xóa dữ liệu. Đây không phải
  filesystem hard quota cho tiến trình khác. Đã restart riêng watcher, không ngắt
  job gán nhãn. Hai tình huống mock low-space/hysteresis và user-paused đạt tại
  `.local/check-annotation-disk-guard.ps1`, không thao tác Docker trong test.
  Runtime status xác nhận guard processing/free_bytes và job running; tại 11:00:49
  có 170 kết quả, 165 classified, 4 needs_review, 1 insufficient_information, 0 lỗi.
- Cần tiếp tục: theo dõi quota/progress và lỗi local, xử lý retry có giới hạn khi cần;
  34 metadata quarantine vẫn riêng, không bịa creator/timestamp. Khi resume phải dùng
  đúng raw-input paths, provider/policy/cap và output hiện hành; không dùng launcher
  all-drive-runs mặc định để resume run đã tạo bằng raw-input, vì fingerprint khác.
  Kiểm chứng code mới nhất và hướng dẫn: [docs 31](31-dataset-annotation.md).

### Thiết lập gán nhãn dataset Drive — 19/12/2026

- Theo yêu cầu người dùng, thêm `kol.dataset_annotation`, `kol.annotation_provider`,
  launcher `scripts/annotate-drive.ps1` và service một lần `dataset-annotator` thuộc
  profile tools. Dùng `Pipeline.run(..., prepare_only=True)` để tái sử dụng tải/checksum,
  audio/STT/OCR trước gán nhãn; API Claude ưu tiên, Qwen/Llama qua AI service V2 dự phòng.
  Hướng dẫn chi tiết: [docs 31](31-dataset-annotation.md).
- Default launcher chọn `tiktok-3-12-5-18`, 10 bài mới/invocation, cap Claude 10 attempts
  toàn output kể cả resume. HTTP 402/429 chuyển local bền vững; 429 chưa chứng minh
  hết tiền. Không retry API tự động. Lỗi auth/mạng/output sai dừng lô, giữ lỗi an toàn.
  Reservation SQLite commit trước HTTP; sau gián đoạn không gọi lại API đã thử mà
  chưa lưu proposal. Checkpoint preparation và proposal giữ để chạy tiếp/chống trùng.
- Cây dataset cố định `draft-0.2`, kiểm checksum với service. Thêm capability cách ly
  và query `observe_taxonomy=false` ở `/v2/analyze-content`; mặc định endpoint cũ
  giữ hành vi observe hiện có. Dataset không gửi evidence vào registry tự mở rộng,
  không ghi job/nhãn vào Kafka/PostgreSQL/profile. Container giữ shared media lock
  trong batch. Bình luận tiếp tục tạm ngưng; không sửa credential hoặc tool ngoài.
- Nhãn có `label_origin=llm_proposal`, `review_status=pending`, model thực dùng,
  evidence, request sau chuẩn bị, nguồn thiếu và fallback. Chưa có màn hình duyệt,
  split train/dev/test hoặc ground truth. Không coi Claude/local có chất lượng ngang
  nhau; taxonomy vẫn chưa được duyệt. STT vẫn cần key/provider riêng, không suy có
  transcript từ việc job hoặc proposal hoàn tất.
- Kiểm chứng: full **262 pytest passed, 54 skipped**; nhóm annotation/V2/Ollama/trained
  **90 passed** trước chỉnh dedupe revision và shared lock; full suite sau các chỉnh
  đó đạt như trên. Ruff các Python sửa/thêm đạt, PowerShell parse và Compose tools
  config đạt; diff check đạt. Test model/API là mock, không nghiệm thu chất lượng.
- Dry-run offline trên cache của **7 run**: **1.785 bài hợp lệ sau loại trùng,
  35 bản ghi quarantine**, next batch 10, API attempts=0; chỉ xác nhận có cấu hình
  Claude bằng boolean, không kiểm key/quota thật. Plan/quarantine local tại
  `data/annotations/setup-20261219/`; không gọi Drive/OCR/STT/model, tải media hoặc
  tạo proposal trong lượt này. Raw/source timestamp/checksum không bị sửa.
- **Chưa triển khai/chạy gán nhãn thật**: Docker engine pipe không tồn tại khi kiểm
  tra, config CLI có cảnh báo không đọc được file Docker user trong sandbox. Cần
  Docker hoạt động, build/recreate `ai-v2` với capability mới, kiểm tra Drive/STT,
  rồi chạy launcher `-Execute` cho lô nhỏ trước khi mở rộng. CLI từ chối service cũ
  chưa có capability cách ly. Không tự khởi động lại stack hoặc tiêu quota trong
  lượt thiết lập này. Snapshot Drive live và khả năng đọc media chưa được kiểm lại.

### Chọn model hiện tại hoặc model train — 19/12/2026

- Người dùng yêu cầu giữ kiến trúc/model hiện tại làm mặc định, thêm lựa chọn model train để thử và quay lại linh hoạt. Người dùng xác nhận **chưa có checkpoint đã train**. Chưa huấn luyện hoặc tải model mới, chưa có predictor thật.
- Đã thêm adapter HTTP `kol/trained_classifier.py`, định tuyến ở `/v2/analyze-content`, policy `classifier_backend=ollama|trained`, `trained_fallback=true|false`. Nhánh trained chỉ nhận chữ nguồn/OCR/transcript; không trực tiếp nhìn ảnh. Chặn identity/cây/checksum/nhãn/nguồn không hợp lệ; fallback khi được cho phép, giữ nguyên kết quả `needs_review` hợp lệ. Không sinh trích dẫn giả hoặc dùng kết quả trained để tự mở rộng cây.
- Giao diện có lựa chọn ở nhập Drive, giả lập, đăng ký nguồn và phân loại lại; nguồn đã có đổi qua phần mở rộng trong bảng. Lựa chọn lưu theo job hoặc nguồn, job đã tạo giữ policy riêng. Chi tiết bài ghi model thực dùng và thông báo dự phòng. `TRAINED_CLASSIFIER_URL` để trống thì hiển thị chưa cấu hình. API registry chỉ báo cấu hình, không xác nhận checkpoint đã nạp.
- Không migration; dùng JSON policy hiện có, giữ fingerprint job mặc định cũ. Profile vẫn chia theo model/taxonomy và chỉ lấy kết quả hiện hành. Vòng tự phân loại lại do release Ollama đổi bỏ qua job chọn trained; muốn thử checkpoint/cây mới dùng phân loại lại thủ công. Bình luận vẫn tạm ngưng.
- Kiểm chứng local: **247 pytest passed, 54 skipped**, trong đó 30 test trained adapter/routing/fallback/contracts. Hai bộ DOM dashboard/comments đạt; Chromium mock ở 390px/1440px kiểm tra dialog, trạng thái chưa cấu hình/đã cấu hình, lựa chọn model và payload giả lập đạt; đã xem ảnh `.local/trained-ui-configured-390.png` và bản desktop. Ruff các Python sửa/thêm và Compose config đạt. Ruff toàn repo còn lỗi import cũ ở `dags/kol_replay_pipeline.py` và format cũ ở `kol/comment_collector.py`, không sửa ngoài phạm vi.
- **Chưa triển khai lên stack thật**: Docker daemon không hoạt động khi kiểm tra; test PostgreSQL/dịch vụ thật được skip. Không gọi API model/crawler/STT thật hoặc tiêu quota. Các test mock không chứng minh chất lượng model. Hướng dẫn và hợp đồng predictor: [docs 30](30-trained-classifier.md). Sơ đồ có nhánh tùy chọn trong `reports/diagrams/kien-truc-he-thong.md`.
- Bước tiếp theo: chuẩn bị dữ liệu được người duyệt xác nhận, train checkpoint theo cây cố định; dựng predictor tương thích rồi điền URL, cập nhật image và kiểm tra tích hợp thật trước khi dùng cho dữ liệu chính.

### Đồng bộ giao diện các trang — 18/12/2026

- Tổng quan ưu tiên tiến độ và bài gần đây; nguồn/giả lập thu gọn. Vận hành ưu tiên nguồn theo dõi, lịch sử và phân loại lại mở riêng. Dialog và form dùng cùng hệ màu/spacing với Creator.
- Streaming và Prototype V1 có khung điều hướng đồng bộ. Streaming hỗ trợ run_id trong URL, trạng thái tiếng Việt, empty state và giữ các bảng số liệu trong vùng cuộn.
- Style dùng chung static/ui.css, route GET /assets/ui.css; đã thêm CSS vào package-data để image cài đặt có đủ asset.
- Hai bộ DOM đạt; kiểm tra Streaming với mock xác nhận query filter, safe text/empty/error đạt. Chromium read-only tại 390px/1440px kiểm tra Tổng quan/Creator/Vận hành/Streaming/legacy, mở nguồn giả lập và dialog Nhập Drive/Theo dõi creator, không có lỗi JS hoặc tràn trang. Đã xem ảnh chụp các trang. Không trigger thu/model hoặc bật comment trong lượt này.

### Tóm tắt hồ sơ nội dung creator — 18/12/2026

- Bố cục Creator được sắp xếp lại: rail danh sách compact bên trái, hồ sơ bên phải, ba tab Tổng quan/Bài đăng/Cây chủ đề. Chọn creator về Tổng quan; bấm nhánh hoặc nhóm nổi bật chuyển sang Bài đăng. Nút bộ lọc thời gian ở đầu, scope/version/charts/identity mở theo nhu cầu.
- Đã build và triển khai API. Hai bộ DOM đạt, bổ sung regression tab và phím mũi tên. Chromium 390px/1440px đọc hồ sơ thật, chuyển tab, mở dialog phân tích, lọc chủ đề và kiểm tra chiều ngang đạt; đã xem ảnh desktop/mobile ở .local/creators-1440.png và creators-390.png.

- Đầu hồ sơ có Tổng quan nội dung creator, ba nhóm chủ đề cấp 1 nổi bật, số bài/tỷ lệ trên classified và bài minh họa. Bấm nhóm lọc danh sách nguồn; summary vẫn theo phạm vi chưa lọc nhánh. Dedupe mỗi content/node, tách taxonomy/model theo phiên bản đang chọn.
- So sánh hai giai đoạn 30 ngày theo ngày đăng mới nhất trong phạm vi xem (UTC+7); thay đổi tỷ trọng bằng điểm %, kèm tử/mẫu số từng kỳ. Kỳ thiếu bài classified báo chưa đủ dữ liệu. Không có thêm model call.
- Đã triển khai API image chứa frontend. DOM regression kiểm tra đa nhãn/dedupe/model partition/30 ngày và empty state đạt; hai bộ DOM đạt. Chromium 390px/1440px đọc hồ sơ Duy Luân thật, lọc chủ đề và kiểm tra tổng hợp giữ nguyên; hồ sơ @vinhthichanngon hiện 3 needs_review hiển thị thiếu nhãn đúng.

### Replay streaming dữ liệu Drive — 18/12/2026

- Chế độ mới mặc định continuous=true: gửi bài/revision chưa ghi nhận trong lượt Drive đã chọn, đọc đợt tối đa 1000 rồi tiếp tục phần còn lại; hết bài thì waiting và kiểm tra metadata mỗi 60 giây. Checksum không đổi tránh tải lại content.jsonl. Tạm dừng/tiếp tục giữ vị trí trong cùng phiên; dừng kết thúc phiên. Phiên hữu hạn cũ giữ nguyên. Migration 013 đã áp dụng live.
- Đã triển khai API và simulator mới. Ba test PostgreSQL kiểm tra pacing/concurrency/stop, liên tục/wait/pause/resume/append đạt; 30 test pipeline/TikTok đạt; hai DOM đạt.
- Chromium thật chọn run tiktok-3-12-5-18, continuous, interval 3600: chuẩn bị 900 bài hợp lệ, gửi 1 rồi pause, xác nhận sent giữ nguyên, resume gửi bài thứ 2 và stop. Phiên stream-3a0859c9a8634dc79fa2668b9da1dd42 hiện stopped, sent=2; phần chưa gửi giữ lại trong lịch sử. Form 390px/1440px đạt. Không bật bình luận.

- Có điều khiển giả lập trên Tổng quan: chọn nguồn thực hoặc replay Drive, chọn run, limit 1–1000, nhịp 1–3600 giây, OCR/STT, bắt đầu/dừng. Service stream-simulator riêng lưu tiến độ PostgreSQL; raw outbox và cursor commit nguyên tử. Migration 012 đã áp dụng live, giữ nguyên từ đây.
- Đã build/recreate API, thêm service simulator. Hai test PostgreSQL schema tạm kiểm tra concurrent send/pacing/stop và prepare/finish đạt; DOM dashboard kiểm tra mocked start/stop đạt, DOM bình luận đạt.
- Chromium thật xác nhận chọn Drive tiktok-3-12-5-18, limit 2, interval 60; phiên stream-ee7bb2ba8f2f46ffa162ece766715e85 đã gửi 1 bài rồi dừng theo thao tác thử. PostgreSQL/API ghi 1 bài running, bài thứ hai chưa phát. Form 390px/1440px vừa màn hình. Phiên thử giữ trạng thái stopped; job đã gửi tiếp tục xử lý.
- Mặc định 10 bài, 30 giây, OCR bật/STT tắt. Không tự chạy khi mở trang; chỉ một phiên đang phát, hết dữ liệu/limit thì kết thúc phát. Nguồn thực vẫn theo lịch; đổi lựa chọn chế độ chỉ đổi form, nút Dừng mới dừng phát. Xem docs 23.

- Dashboard thêm khung Bài đang được xử lý từ active_items (tối đa 20 content, ưu tiên running), tiêu đề/ảnh/link bài, trạng thái và tuổi job, cập nhật mỗi 5 giây ở Tổng quan. Có hiệu ứng nhẹ và reduced motion; thông báo khi quan sát bài hoàn tất/lỗi. Running bao gồm chuẩn bị media và inference.
- Đã build và triển khai API. PostgreSQL dashboard 3 passed, DOM dashboard/comment đạt; Chromium ở 390px/1440px kiểm tra thẻ running, chuyển completed và reduced motion bằng response mô phỏng. API thật có active_items nhưng hàng đợi đang trống khi kiểm tra, chưa quan sát lượt AI mới trên giao diện này.

- Sửa tên hiển thị creator nhập Drive: khi chưa có profile display_name, dùng @handle từ URL bài TikTok đã lưu (ví dụ @vinhthichanngon). creator_id gốc, account key và quan hệ dữ liệu giữ nguyên. Danh sách person và hồ sơ account áp dụng fallback; tên hồ sơ nguồn vẫn ưu tiên. PostgreSQL creator/automation 37 passed, DOM dashboard đạt.

- Theo yêu cầu người dùng, đọc metadata từ Drive run tiktok-3-12-5-18 bằng drive_import, limit 3; accepted 3, quarantine 0. Không sửa dữ liệu nguồn.
- Phiên drive-stream-demo-20261218 phát 3 PreparationRequest thật qua kol.streaming_replay, cách 30 giây, mode=replay; OCR bật, STT tắt. Kafka → Spark → worker → AI → result → Spark → canonical đã hoàn tất 3/3; 1 classified, 2 needs_review, backlog cuối bằng 0.
- Nhịp phát 30 giây là mô phỏng dữ liệu đến; model CPU xử lý chậm hơn. Timestamp nguồn giữ nguyên. Đây là CLI replay V2, không trigger DAG nhập Drive hoặc V1.
- Artifact local data/experiments/drive-stream-demo-20261218.json lưu status và metrics. Metadata, provenance, quarantine và replay-report.json nằm ở data/raw/drive-stream-demo-20261218/. Comments vẫn tắt.

### Khởi động stack sau khi tạm ngưng bình luận — 17/12/2026

- Chạy scripts/start.ps1 theo yêu cầu người dùng; Compose --wait hoàn tất, các dịch vụ dài hạn running/healthy và các bước init hoàn tất.
- Dashboard, pipeline health, AI readiness và Airflow health trả HTTP 200. API xác nhận comments enabled=false; hai container bình luận vẫn dừng.
- Lịch và hàng đợi bài/video đã có có thể tiếp tục. Không chủ động tạo lượt cào/import/phân tích thử.

### Tạm ngưng bình luận theo yêu cầu người dùng — 17/12/2026

- Đặt local COMMENTS_ENABLED=0; đã pause kol_comments_schedule/kol_comments_run và dừng comment-collector/comment-worker. Code, bảng dữ liệu, job và credential giữ để nâng cấp sau.
- Hai service thuộc profile Compose comments. Dashboard dùng cờ server để ẩn điều hướng bình luận, nút trong danh sách bài và nội dung bình luận trong chi tiết; bookmark comments về Tổng quan khi tính năng tắt.
- Bật lại chỉ khi người dùng yêu cầu; hướng dẫn ở docs 29.
- Kiểm chứng sau triển khai: API báo enabled=false; hai DAG pause=true; hai worker bình luận dừng, pipeline bài/video vẫn running. Hai bộ DOM đạt, kiểm tra HTML flag bật/tắt đạt. Chromium đọc trang thật xác nhận bookmark về Tổng quan, danh sách chỉ có Phân tích và chi tiết bài không gọi API bình luận.

### Bình luận trong dashboard — 17/12/2026

- Chi tiết bài hiện có phần Bình luận của bài viết này, truy vấn API theo content_key. Nút Bình luận nằm cạnh Phân tích trong danh sách bài. Màn hình tổng hợp nhóm phản hồi dưới tiêu đề/link bài nguồn.
- Đã triển khai API, 22 kiểm tra bình luận PostgreSQL đạt và regression lọc content_key đạt riêng. Hai bộ DOM đạt. Chromium 390px/1440px xác nhận mở bình luận từ danh sách bài và nhóm theo bài ở màn tổng hợp.

- Bố cục tiếp theo ưu tiên đọc phản hồi: ba chỉ số theo creator, chọn bài để lọc thẻ bình luận, xem thêm từng 10 kết quả. Mỗi thẻ có trạng thái tiếng Việt, sắc thái/đối tượng/khía cạnh và trích dẫn; model ở phần mở rộng. Tiến độ theo bài và bảng tổng hợp vẫn truy cập qua mục mở rộng.
- Đã build/triển khai API, hai bộ DOM đạt. Chromium đọc dữ liệu thật tại 390px/1440px kiểm tra lọc bài, giới hạn thẻ ban đầu, lỗi JavaScript và chiều ngang; đạt. Đã xem ảnh chụp desktop.

- Mục Bình luận dùng cùng sidebar và khung dashboard tại `/#comments`. Link cũ `/comments?creator=…` chuyển hướng và giữ bộ lọc. Frontend bình luận hiện nằm trong `static/v2.html`.
- Đã triển khai API; hai bộ DOM dashboard/comment và kiểm tra redirect có bộ lọc đạt. Chromium thật ở 390px và 1440px xác nhận chuyển mục trong cùng document, quay lại và truy cập link cũ.

### Bình luận 100 mẫu, Claude → Groq → local — 17/12/2026

- Kiểm tra tiếp theo: worker đã nhận Groq key. Endpoint danh sách model trả HTTP 200; `llama-3.3-70b-versatile` trả 404 và vắng trong danh sách tài khoản. Đã đặt `COMMENT_GROQ_MODEL=openai/gpt-oss-20b` trong cấu hình local. Sau đó PostgreSQL ghi nhận ít nhất 3 lô Groq completed, mỗi lô 5 bình luận qua validator. Giới hạn vẫn là 10 lượt Groq/ngày.

- Đã áp dụng migration 011 và triển khai API, collector bình luận, worker. Mẫu mới tối đa 100 bình luận cấp đầu/bài/lượt, đọc nhiều trang, loại trùng ID. Mẫu cũ giữ giới hạn cũ. Xem docs 29 về cap và thứ tự chuyển provider.
- Runtime xác nhận cap Claude 10/10, Groq chưa có key, Ollama llama3.2:3b đã hoàn tất một lô thật. Bảy lô local đầu bị validator chặn do ref/trạng thái; đã sửa schema local và xếp lại bảy lô, giữ lịch sử. Chưa đối soát toàn bộ lô xếp lại hoặc xác nhận mẫu thật đủ 100. Chưa gọi Groq thật.
- Kiểm tra PostgreSQL schema tạm và adapter bình luận: 22 passed. Full suite 217 passed, 50 skipped trước tinh chỉnh schema Ollama; test adapter Groq/local đạt sau tinh chỉnh. DOM bình luận và Compose đạt. Groq key nhập tại dòng GROQ_API_KEY trong .env.comments.

### Giao diện dashboard và bình luận — 17/12/2026

- Tổng quan gom bốn chỉ số và thu gọn lịch/tiến độ từng bước. Trang bình luận ưu tiên bộ lọc creator, số liệu mẫu và bảng phản ứng; có thể mở trích dẫn, tiến độ thu và ngân sách API.
- Đã build và triển khai API. Hai bộ DOM `scripts/check_dashboard.cjs`, `scripts/check_comments.cjs` đạt. Chromium kiểm tra Tổng quan, Creator, Vận hành và Bình luận ở 390px/1440px, mở phần chi tiết và kiểm tra chiều rộng trang. Lượt này chỉ đổi giao diện.

### Khởi động lại Docker theo yêu cầu — 17/12/2026

- Chạy `scripts/start.ps1` thành công khoảng 10:25–10:26 giờ Việt Nam; giữ cấu hình,
  dữ liệu và model hiện có, không yêu cầu build lại hoặc xóa volume/checkpoint.
- Compose `--wait` hoàn tất: các dịch vụ dài hạn running, dịch vụ có healthcheck
  healthy; `setup`, `models-v2`, `airflow-init` hoàn tất thành công.
- Dashboard `/`, API `/v2/pipeline/health`, AI `/ready` trả HTTP 200. Airflow
  `/api/v2/monitor/health` trả HTTP 200, metadatabase/scheduler/triggerer/dag_processor healthy.
- Lịch và hàng đợi cũ có thể tiếp tục; không chủ động trigger crawl/import/reprocess
  hoặc gọi model/API thử. Chưa đối soát bài/nhãn/quota sau khởi động; không chạy tests
  vì không sửa code ứng dụng.

### Mở rộng comment qua gateway Claude, đã chạy mẫu thật — 16/12/2026

- Người dùng yêu cầu triển khai nhánh comment để không quá tải model local, và
  đã chọn rõ **gateway Claude của tool, tối đa 20 comment/bài/lượt, 10 request/ngày**.
  Đây là phạm vi bổ sung của người dùng, chưa được giảng viên duyệt; AI local vẫn
  chỉ phân loại bài/video. AGENTS.md và PROJECT_OVERVIEW_FOR_AI.md đã cập nhật.
- Có `comment_source`, `comment_collector`, `comment_model`, `comment_store`,
  `comment_worker`, `comments_api`; service `comment-collector` và `comment-worker`.
  Queue PostgreSQL riêng, không đưa comment vào topic/checkpoint/profile bài V1/V2.
  Model local, raw/media bài, taxonomy và retention không thay đổi.
- Nguồn đầu tiên TikTok: browser bình thường mở comment và đọc response đúng video,
  tối đa 20 top-level comment/trang đầu theo thứ tự nền tảng. Không replies, không
  giả newest/random/toàn bộ; giữ ID/text/timestamp nguồn nếu có/observed/revision,
  không lưu author username/avatar/profile ID. Chưa nhận diện comment của creator.
  Nguồn bị chặn báo failed riêng, không giả thành mẫu rỗng hoặc giải CAPTCHA.
- Gateway Messages-compatible `claude-sonnet-4-6`, batch tối đa 5 comment, một lần
  xử lý target/aspect/sentiment và quote. Context là excerpt text bài hiện có,
  không gọi local AI, không gửi native ID/URL/storage/author metadata. Guard schema,
  ref đủ/không trùng và quote span có thật; output là llm_proposal/pending review.
  Không có intent/emotion/ranking hoặc nghiệm thu ABSA quality trong lần này.
- `.env.comments` riêng đã chuẩn bị từ credential local tool được người dùng cho
  phép tái sử dụng, chỉ mount read-only vào external worker; không in key, không
  thay credential nguồn hoặc cấu hình IDE/tool khác. COMMENTS_ENABLED=1 local,
  mẫu mặc định 0; prepare_docker tạo file key trống khi thiếu. Không đưa key vào
  image/Git. Requested/reported model lưu riêng, không xác minh backend gateway.
- Cap **10 HTTP attempts/ngày UTC+7**, reservation commit trước HTTP, tính cả lỗi/
  timeout; không auto-retry hoặc fallback local. Cache theo input/context/provider/
  prompt/schema; crash sau reservation không tự gọi lại request có thể đã tính phí.
  Budget_wait chờ ngày sau nếu mẫu còn hiện hành. Nút **Thử lại API** tạo job mới
  cho batch lỗi hiện hành, giữ lịch sử và vẫn chịu cap; không tự phục hồi DAG đã
  failed (có thể retry/clear sensor để đọc lại tiến độ mà không gọi model).
- Airflow có `kol_comments_schedule` mỗi 5 phút, dispatch tối đa 1 bài từ watch
  enabled đến hạn; cooldown 6 giờ/bài, độc lập lịch tìm bài mới. `kol_comments_run`
  sensor reschedule chờ source/API, timeout 12 giờ không hủy queue. Hai DAG đã
  unpause. Lịch collector bài cũ 6 giờ/10 bài giữ nguyên.
- **010_comment_intelligence.sql ĐÃ ÁP DỤNG LIVE**, tracking 001–010; giữ nguyên
  migration 010 từ đây. Build app chuẩn thành công, recreate API/comment-worker;
  browser comment worker dùng image collector hiện có + source mount read-only.
  Image rollback `kol-intelligence:before-comments-20261216` giữ bản trước mở rộng.
- Pilot: một video thu đúng **2 comment thật**, gọi API **1 request**, completed.
  Sau bật lịch, đã quan sát mapped trigger và worker thật xử lý các mẫu khác.
  Snapshot **17:48 ngày 16/12 (UTC+7)**: **36 comment** từ các mẫu đã thu, **18
  analyzed,16 insufficient_information,2 needs_review**, toàn bộ 36 đã có kết quả;
  **10 attempts = 9 completed + 1 failed lịch sử**, gateway báo trên lượt thành
  công tổng 12.159 input/1.677 output tokens (không đại diện chi phí mọi lỗi).
- Một batch ban đầu `provider_unexpected_content` bị từ chối và giữ lỗi gốc. Đã
  thêm parser policy `final-text-ignore-thinking-v2` để chỉ lấy JSON text cuối,
  bỏ thinking/redacted_thinking, không lưu reasoning; vẫn chặn tool-use/truncation.
  Explicit retry tạo job mới đã completed ở request thứ 8; không sửa job lỗi thành
  thành công giả. Không có raw response lỗi nên không khẳng định nguyên nhân cũ
  chính xác là thinking. Các kết quả trước/sau parser có fingerprint riêng.
- Dashboard `/comments`, link **Thảo luận từ comment** ở sidebar. Có chọn creator/
  person, quota/worker, sample/coverage, đối tượng–khía cạnh–sắc thái, số comment/số
  bài và quote; progress phân biệt đã thu/chờ API/budget/lỗi, có retry có chủ đích.
  Chỉ mẫu mới nhất cùng revision bài đóng góp; mẫu mới pending/failed không lấy
  kết quả cũ che thiếu. Profile nội dung live vẫn **7 bài gốc**, không cộng comment.
- Kiểm chứng: full **214 passed,49 skipped**; DB liên quan **69 passed,1 Linux
  skipped** trong schema tạm; riêng comment **18 passed** với PostgreSQL. HTTP
  mock kiểm tra không retry/không redirect/quote/schema; DB kiểm tra quota đồng
  thời/crash/cache/revision/explicit retry và giữ profile bài. DOM comment và regression dashboard
  đạt; live DOM read-only hiển thị 7 bài/36 evidence ở snapshot. HTTP `/comments`
  và `/` khớp source; các service dài hạn running, có healthcheck healthy; Airflow
  import errors rỗng. Targeted Ruff/format/diff/Compose đạt; lỗi Ruff legacy có
  sẵn ghi ở mục trước không được sửa ngoài phạm vi.
- Artifact read-only: `data/experiments/comment-intelligence-runtime-20261216.json`,
  helper `.local/comment_runtime_evidence.py`, `.local/comment_live_dom.cjs`.
  Mẫu browser thử ở `data/raw/comment-source-sample-20261216.json` chỉ dùng audit,
  runtime collections/items giữ các quan sát thật riêng. Không sửa tool ngoài repo
  hoặc snapshot tool; đã đọc docs tool trước khi tích hợp adapter main.
- Còn lại: cap đã đủ 10 hôm nay nên mẫu tiếp theo chờ quota; không tự tăng cap.
  Cần đánh giá nhãn người duyệt, aspect normalization/codebook và coverage nguồn,
  nhận diện creator comment/replies nếu được yêu cầu, đo chi phí/latency; chưa có
  benchmark chất lượng. Xem [docs 29](29-comment-intelligence.md).

### Airflow sở hữu lịch thu thập creator — 16/12/2026

- Theo yêu cầu người dùng, lịch creator chuyển từ vòng lặp collector sang DAG
  `kol_collection_schedule` (mỗi phút kiểm tra nguồn đến hạn). Chu kỳ thực vẫn ở
  watch: nguồn hiện có **6 giờ/10 bài**, next_run_at giữ nguyên
  **16:05:52 ngày 16/12, UTC+7**. Collector chỉ claim/chạy task; không fallback
  lên lịch độc lập khi Airflow lỗi. Không đổi lịch thành cào mỗi phút.
- `dags/kol_collection_workflow.py` có thêm `kol_collection_run`: sensor chờ cào,
  rồi receipt normalization/desired jobs hoàn tất canonical/profile. Sensor
  reschedule trả slot Celery; partial/quarantine/job lỗi báo failed, needs_review
  vẫn là hoàn tất xử lý hợp lệ. Timeout 12 giờ không hủy job thật. Xem
  [docs 28](28-airflow-collection-scheduling.md) về retry/pause/giới hạn.
- API dispatch có batch bất biến theo Airflow run ID, khóa chống trùng và trigger
  run ID xác định; nhận tiếp task active chưa có batch khi cutover. API progress
  read-only và scheduler heartbeat (quá 3 phút chưa cập nhật báo offline). Dashboard
  ghi Airflow ở giờ đến hạn và cảnh báo thiếu heartbeat. Pause hủy task queued;
  resume task cancelled tạo lượt mới, giữ terminal/history cũ thay vì sửa lại.
- **009_airflow_collection.sql ĐÃ ÁP DỤNG LIVE**, tracking 001–009; từ đây giữ
  nguyên 009 như các migration trước. Standard `docker compose build api` đã
  thành công. Dừng collector trước cutover, recreate API và khởi động collector
  dùng source mount mới; hai DAG collection đã unpause. Không build lại Airflow
  hoặc thay model/taxonomy/retention/checkpoint/volume. Image rollback giữ ở
  `kol-intelligence:before-airflow-schedule-20261216`.
- Kiểm chứng runtime: nhiều scheduled dispatch chạy **success qua Celery**, chưa
  có nguồn đến hạn; heartbeat Airflow online=true. Trigger riêng workflow theo dõi
  collection thật đã completed `133a301161dc445ebd4a178b4fa4aedc`: hai sensor
  **success**, xác nhận 1 bài accepted/completed. Đây là kiểm tra đọc kết quả có
  sẵn, không cào/model/STT/import/reprocess mới. Chưa quan sát mapped trigger của
  lượt cào mới đến hạn qua cơ chế Airflow; chờ lịch thường, không ép next_run_at.
- Các service dài hạn running, service có healthcheck healthy; Airflow không có
  import errors. HTML HTTP khớp source. Collection live vẫn **3 completed,
  4 partial**, không thêm task cào khi kiểm tra. Artifact read-only:
  `data/experiments/airflow-collection-runtime-20261216.json`; helper
  `.local/airflow_collection_evidence.py`.
- Kiểm chứng code: bộ PostgreSQL liên quan **47 passed,1 Linux skipped** trong
  schema tạm; sau thêm concurrency/pause-queued/heartbeat thì riêng automation
  **24 passed**. Full unit **202 passed,43 skipped**. DOM dashboard đạt, gồm
  cảnh báo Airflow mất heartbeat và phục hồi; Ruff lint/format các file đổi và
  diff đạt. Full Ruff còn lỗi I001 có sẵn ở `dags/kol_replay_pipeline.py`, không
  sửa file legacy ngoài phạm vi. Không suy chất lượng nhãn từ các test này.

### Khởi động lại hệ thống theo yêu cầu — 16/12/2026

- Đã chạy `scripts/start.ps1` thành công khoảng 10:06 giờ Việt Nam, giữ cấu hình
  local, model và dữ liệu hiện có; không build lại image hoặc xóa volume/checkpoint.
- Compose hoàn tất chờ dịch vụ: các container dài hạn running, dịch vụ có
  healthcheck healthy; `setup`, `models-v2`, `airflow-init` hoàn tất thành công.
- Dashboard `/`, API `/v2/pipeline/health`, AI `/ready` trả HTTP 200. Airflow
  `/api/v2/monitor/health` xác nhận metadatabase, scheduler, triggerer và
  dag_processor healthy sau khi khởi động xong. Collector available/online true.
- Collector/worker/Spark đã bật lại, lịch nguồn và hàng đợi cũ có thể tiếp tục.
  Không trigger thêm import/DAG, crawl hoặc inference thử; chưa đối soát tiến độ
  bài/nhãn sau khởi động. Không chạy tests vì không sửa code ứng dụng.

### Hiện hành: phân loại hai bước có bằng chứng, đã chạy lại 7 bài — 15/12/2026

- Người dùng yêu cầu sửa việc model gán quá nhiều nhánh không liên quan, chấp nhận
  nhãn cha/review khi chưa đủ bằng chứng. `ollama_service` dùng prompt
  **ollama-topics-content-v4**, policy **hierarchical-source-evidence-v2**: route
  16 nhóm cấp 1, refine chỉ trong subtree đã chọn, tối đa 2 model calls/chunk.
  Node ID có nghĩa thay mã nX; ModelDecision thêm citations node/source_id/quote.
- `kol.topic_evidence`: kiểm tra source/modality có trong input, quote text/OCR/
  transcript là span có thật sau NFC/whitespace; visual là mô tả model đề xuất,
  không tuyên bố đã kiểm chứng ngữ nghĩa. Thiếu/sai citation, dùng cùng quote cho
  nhiều terminal độc lập hoặc route >3 nhóm => needs_review, không paths. Giữ
  node cha hợp lệ, chuẩn hóa ancestor/trùng, unknown/root/out-of-subtree/modality
  sai vẫn bị chặn. Ngưỡng 3 là guardrail chưa hiệu chỉnh/giảng viên chưa duyệt.
- `done=true,done_reason=length` từ đúng model được xử lý riêng như abstention do
  hết output budget, **không parse JSON dở dang để lấy nhãn**. Lưu raw fragment/
  metrics/decision_origin=output_budget_guard và guard_issue. Timeout, model sai,
  JSON sai với stop, done=false/reason khác vẫn là lỗi kỹ thuật. V2 thêm việc này
  sau khi rollout policy V1 phát hiện một job laptop HTTP502 do output đúng 512
  tokens. Giữ job lỗi đó trong lịch sử, không sửa thành thành công giả.
- Evidence/guard/stage/metrics/source manifest ở processing_details; chunk fusion
  giữ audit từng chunk. Hash model/release đổi theo prompt/schema/policy. Không
  sửa taxonomy mirrors/runtime approval, raw/media/transcript/source timestamps/
  checksum/revision/input_version; vẫn chỉ phân loại topic, không keyframes.
- Native dashboard hiện mở **Kết quả hiện hành**, các **Lượt cũ** mặc định thu gọn;
  mở citations riêng, phân biệt quote nguồn và mô tả ảnh do model đề xuất. Không
  xóa nhãn/job cũ hoặc dùng chúng như kết quả hiện hành. Đã xem bài Siri thật:
  chỉ một path **technology → technology.ai → technology.ai.assistants**, evidence
  OCR “iOS 27.3 chính thức / Siri AI hỗ trợ tiếng Việt”; trước đó có 12 paths.
- Pilot read-only hai request lưu sẵn, không gọi STT/OCR/crawl hoặc ghi DB result:
  Siri còn 1 path; bài màn hình quá nhiều nhóm => review. Artifact pilot
  `data/experiments/grounded-classifier-pilot-20261215-931e6d66aea24ea99488f64542a45345.json`
  là **policy V1**, không coi là kết quả final V2. Helper `.local/grounded_classifier_pilot.py`
  gọi model local nên không tự chạy lại chỉ để đọc kết quả.
- Đã triển khai AI/API và chạy lại đúng **7 bài của hai run đã có** qua worker →
  Kafka → Spark → canonical. Release final
  `06acd9daabfc931cafcf482f1092ddf04a2b8c48bc334c15f918b08d2dd0921b`;
  plan `.local/grounded-release2-plan.json`, helper queue/monitor release2 trong
  `.local/`. Thay đúng 1 job queued của rollout V1 bằng trạng thái superseded trước
  resume worker, giữ raw/policy/history; không xóa job/checkpoint/volume. Final 7
  desired jobs đều completed, cùng service_release/policy V2: **3 classified,
  4 needs_review**, 0 pending/failed hiện hành, 7 content gốc (không tăng số bài).
  Ba nhãn hiện hành: Siri/AI assistant, smartphone cha, iOS phone; review không
  mang nhãn và không giữ các node sai cũ trong profile hiện hành.
- Worker đã resume, mọi service dài hạn running, healthcheck healthy. HTTP HTML
  khớp bytes source. Model vẫn qwen3-vl:2b-instruct/llama3.2:3b hiện có, không tải
  model/train hoặc dùng annotation API ngoài. STT vẫn không cấu hình, không có
  transcript mới được bịa. Retention delete/3 ngày và lịch watch không đổi.
- Standard Compose build lần cập nhật budget bị timeout khi PyPI tải dependency
  (không đổi pyproject/dependencies). Đã reuse image runtime đầy đủ trước đó,
  `.local/Dockerfile.evidence-budget` copy source vào /app/projects và installed
  package, tag rollback `kol-intelligence:before-evidence-budget-20261215` giữ
  image policy V1. Recreate AI/API bằng image source mới; không sửa cài đặt hệ
  thống hoặc bỏ dependency. Build chuẩn có thể chạy lại khi mạng ổn. Không reset DB.
- Kiểm chứng final: full **200 passed,39 DB skipped**; classifier/taxonomy/pipeline
  targeted **56 passed**; DB regression **23 passed,1 Linux skipped**, sau thêm
  review-replaces-old-labels thì riêng creator suite **13 passed** trong schema
  tạm. Ba DOM checks đạt; Ruff/format/diff đạt. Native Chrome xác nhận current một
  path, quote hiển thị và history cũ đóng. Artifact final:
  `data/experiments/grounded-classifier-release2-20261215.json`. Artifact
  `grounded-classifier-rollout-20261215.json` gồm cả intermediate failed/superseded,
  không dùng số lỗi lịch sử đó thay số lỗi hiện hành.
- Xem [docs 27](27-grounded-topic-classification.md). Quote đúng nguồn không chứng
  minh semantic entailment; visual vẫn có thể đoán sai, review rate tăng. Bảy bài
  này chưa là dataset ground truth hoặc benchmark F1; cần nhãn người duyệt và
  đánh giá coverage/false positives trước khi kết luận chất lượng chung.

### Danh sách bài có ảnh và mở trực tiếp link gốc — 15/12/2026

- Người dùng muốn ảnh trong danh sách và bấm bài mở link bài gốc. Đã sửa cả bảng
  Nội dung nguồn và Tiến độ gần đây: vùng ảnh/tiêu đề là link HTTP(S), mở tab mới
  với noopener/noreferrer. Nút **Phân tích** tách riêng để mở chi tiết nội bộ; nút
  +N chủ đề vẫn mở đầy đủ nhãn. Thiếu link không tạo link giả; ảnh lỗi có placeholder.
- `kol.post_preview` chọn thumbnail ready local của video, hoặc ảnh attachment
  đầu theo position; không sinh keyframe, không cào/tải CDN/Drive, không gọi AI.
  `v2_store.summarize` evidence và dashboard snapshot recent bổ sung thumbnail_url.
  GET `/v2/pipeline/jobs/{job_id}/thumbnail?sha256=...` chỉ đọc asset của job, xác
  minh root/checksum/giới hạn ảnh, decode thành JPEG, nosniff/cache private 5 phút.
  Không cho truyền đường dẫn tùy ý, không expose URI raw hoặc phục vụ SVG nguyên bản.
  Không đổi input_version/profile/source metadata/retention hay số bài.
- Đã build/recreate chỉ API. HTTP HTML khớp source; **7/7 ảnh của 7 bài** trả JPEG
  hợp lệ, recent có 6 thumbnail. Native Chrome đã xem ảnh thật ở Tổng quan và bảng
  bài, AX xác nhận link trỏ đúng TikTok và nút phân tích riêng. Không mở video/
  trigger crawl/reprocess/model/STT để kiểm tra. Service dài hạn running, các
  healthcheck healthy; không migration/schema/taxonomy/model changes.
- Kiểm chứng: **30 unit/media/pipeline passed** (13 test preview trong đó),
  **35 PostgreSQL checks passed** ở schema tạm (dashboard/creator/automation),
  ba DOM checks đạt, gồm thumbnail lazy/fallback, link gốc an toàn, click không mở
  dialog phân tích, nút phân tích và đa nhãn giữ nguyên. Ruff/format/diff đạt.
  Artifact `data/experiments/post-preview-runtime-20261215.json`; helper
  `.local/post_preview_runtime_evidence.py`. Xem thêm [docs 26](26-dashboard-workspaces.md).

### Dashboard chia ba mục, tiến độ chung độc lập với hồ sơ — 15/12/2026

- Theo yêu cầu người dùng làm dashboard dễ theo dõi, `static/v2.html` chuyển từ
  một trang dài sang **Tổng quan / Creator theo dõi / Vận hành**, sidebar/hash URL,
  hỗ trợ back/forward và bookmark #topics/#source/#processing cũ. Tổng quan có
  hoạt động hiện tại, số bài hoàn tất/phân tích/chờ, bài gần đây, cảnh báo riêng,
  lịch thu tiếp theo. Creator có card tiến độ, chọn để cuộn tới hồ sơ, giữ charts/
  tree/bộ lọc/bài gốc. Vận hành chứa lịch nguồn/pause/resume/Drive/jobs/reprocess.
- Phiên nhập/model/taxonomy và chi tiết lượt thu mặc định thu gọn. Bảng bài hiển
  thị ba topic đầu + nút mở toàn bộ trong chi tiết, không sửa output/nhãn. Creator
  trong hồ sơ dùng tên hiển thị thay native ID dài; truy vết gốc vẫn trong chi tiết.
- `kol.dashboard_status.snapshot`, GET `/v2/pipeline/dashboard/status` read-only:
  current dùng cùng CANONICAL của creator_profiles, một content xuyên run một lần,
  không báo lỗi cũ đã được kết quả mới thay thế. Processing gom nonterminal jobs
  theo content_key, ưu tiên running/awaiting_sink/queued; recent tối đa 6 bài hiện
  hành. Bổ sung counts queued/running/awaiting_sink cho account cards và tổng hợp
  ở identity_links.people, không đổi quy tắc canonical/liên kết/profile/version.
- Snapshot/lịch nguồn tải độc lập hồ sơ, tự cập nhật 15 giây; profile chậm không
  chặn tiến độ chung. Mất kết nối snapshot hiển thị chưa đọc được/dữ liệu cũ, không
  giả thành idle/0. Metadata quarantine của lượt gần nhất cảnh báo riêng, không
  cộng thành bài đã phân loại hoặc lỗi job hiện hành. Không suy model quality từ
  completed/classified; nhắc nhãn cần duyệt vẫn được giữ.
- Đã build/recreate **chỉ API** bằng image mới, không migration hoặc đổi model,
  taxonomy, lịch collector, retention, checkpoint/volume. HTTP `/` khớp đúng bytes
  source. Native Chrome đã kiểm tra ba mục, card cuộn tới hồ sơ và tổng quan hiển
  thị thật. Runtime lúc kiểm tra **7 bài gốc/7 completed/0 failed hiện hành, 0 job
  active**, vẫn có 2 job lỗi cũ trong lịch sử. 3 bản ghi quarantine ở lượt thu gần
  nhất vẫn riêng. Không kích crawl/inference/STT/POST live để kiểm tra UI.
- Kiểm chứng DB schema tạm: **34 passed** (dashboard/creator/automation); phần chạy
  không DB **20 passed,14 skipped**. DOM mới `node scripts/check_dashboard.cjs`
  đạt, gồm 3-page routing/global-vs-profile/slow profile/recovered errors/safe text/
  stale+recovery/source errors/details đa nhãn/dialog/menu mobile. Hai DOM regression
  local automation/TikTok trước đây cũng đạt, các mutation chỉ dùng mock.
  Ruff/format/diff đạt; các service running, service có healthcheck healthy.
- Xem [docs 26](26-dashboard-workspaces.md), artifact
  `data/experiments/dashboard-workspaces-runtime-20261215.json`, helper evidence
  `.local/dashboard_workspace_evidence.py`. Browser connector host không sẵn sàng;
  kiểm tra trực quan dùng computer-use/sky native Chrome. Responsive menu được
  kiểm tra bằng DOM mock; không tuyên bố đã đo mọi kích thước màn hình thực.

### Hiện hành: xóa video sau 3 ngày, kể cả phân loại thất bại — 15/12/2026

- Người dùng thay chính sách lưu kho: chấp nhận xóa cả video chưa phân loại được,
  cần thì thu thập lại. Đã đặt `.env` **MEDIA_RETENTION_ACTION=delete**, giữ
  MEDIA_ARCHIVE_ENABLED=1, MEDIA_RETENTION_DAYS=3. Chính sách archive bên dưới là
  lịch sử, không còn là action đang bật. Không chuyển mới sang C: nữa.
- Theo yêu cầu dọn thư mục C: tiếp theo, đã xác minh `C:/Data/KOLMediaArchive`
  rỗng, đổi MEDIA_ARCHIVE_DIR local sang `./data/media-archive` (thư mục tương
  thích rỗng trong project), recreate các service đang mount kho rồi xóa đúng
  thư mục C: bằng thao tác không đệ quy. Kiểm tra Test-Path=false; Docker không
  còn cấu hình tạo lại thư mục C:. API vẫn enabled/delete/3 ngày/purge_enabled.
- `media_archive.candidates(action='delete')` chọn video ready được job tham chiếu,
  tất cả job đã terminal (completed/failed/superseded), không mâu thuẫn checksum,
  hoạt động gần nhất và mtime đủ hạn. Không đòi completed/STT/nhãn đúng. Giữ
  khóa media và kiểm tra backlog như trước; không xóa file đang được xử lý.
- `delete_video` kiểm tra root/tuổi/checksum từng bản D: và C: nếu có, ghi audit
  planned đã commit trước unlink, purged sau khi xóa; retry phục hồi sau crash.
  Không sửa/xóa raw JSON, thumbnail, source timestamp, checksum, transcript/OCR,
  kết quả hoặc profile. Không dọn mồ côi/quarantine/pending không có job tham chiếu.
- **008_media_deletion.sql ĐÃ ÁP DỤNG LIVE**, giữ nguyên 001–008 từ đây.
  SHA-256 `977e3279f888d5ed0cc472b8a9ba1768132d48fffde0aeb03799a949d59009e6`.
  Bảng `v2_media_deletions`: planned/purged, URI/checksum/byte/timestamp. API
  storage/status có action, purge_enabled và deletions. Các aggregate receipt là
  lịch sử xử lý, không phải kiểm kê dung lượng còn hiện hữu trong filesystem.
- Build app/recreate API và service media-archive. Lượt thật checked: **3 ngày,
  action delete, purge_enabled true, files rỗng/0 byte**, chưa video live đủ hạn.
  DB vẫn 1 job completed, 2 failed. Không backdate bài thật để thử. Crawler history
  kiểm tra file thật: khi bài còn trong cửa sổ feed và được collector thu thập lại,
  media thiếu không được skip và sẽ tải lại. Không tự kích cào vì xóa; reprocess
  job cũ không tự tải lại URL. Nguồn bị xóa/chặn hoặc ngoài cửa sổ feed có thể mất
  khả năng lấy lại; người dùng đã chấp nhận xóa khi phân loại thất bại.
- Kiểm chứng: tests media/path/crawler/pipeline/audio/STT **66 passed,12 DB skipped**;
  DB liên quan trong schema riêng **37 passed,1 Linux skipped**, gồm 14 archive/
  deletion tests. Ruff/format/Compose/diff đạt. Smoke container bind D:/C: xóa đúng
  **112 byte synthetic ở hai bản**, dry-run giữ file, audit purged, metadata và
  thumbnail nguyên vẹn, resolver báo thiếu để collector kiểm tra lại; dọn đúng
  fixture/schema riêng. Helper `.local/media_delete_runtime_check.py`. Chưa gọi
  crawl/model/STT thật cho lần thay đổi này. Xem [docs 25](25-media-retention.md).

### Trước đó: lưu video 3 ngày rồi chuyển sang C: — 15/12/2026

- Người dùng đồng ý chính sách archive, sau đó chọn rõ **3 ngày, lưu trữ trên C:**.
  `.env` local đã đặt `MEDIA_ARCHIVE_ENABLED=1`, `MEDIA_RETENTION_DAYS=3`,
  `MEDIA_ARCHIVE_DIR=C:/Data/KOLMediaArchive`. Mẫu/code vẫn mặc định 7 ngày, writer
  tắt nếu chưa bật. Service Compose `media-archive` kiểm tra mỗi giờ; không tự purge
  kho. C: còn ~62,16 GiB, D: ~17,59 GiB sau triển khai. Đây vẫn là dung lượng máy
  local, không phải backup/cloud hay giải pháp đảm bảo D: không bao giờ đầy.
- `kol.media_archive` chỉ chọn video local có kết quả completed, tất cả tham chiếu
  đã kết thúc, checksum nhất quán, hoạt động job gần nhất và mtime đủ hạn. Không
  chuyển ảnh/thumbnail/raw JSON/quarantine/media chưa xử lý. Copier kiểm tra SHA-256,
  receipt copied commit trước khi bỏ nguồn, xác minh nguồn lần nữa; lỗi/thiếu chỗ
  giữ gốc. Chừa 2 GiB ở kho, tối đa 20 candidate/lượt, dừng sau tổng >=2 GiB.
- `kol.media_guard` khóa chia sẻ khi worker/Pipeline/crawler/STT/read_media sử dụng
  file; mover try-lock độc quyền và kiểm tra backlog, bận thì hoãn. Không hỗ trợ
  tool/host ngoài Compose tự truy cập cùng raw mà không có khóa. Tải liên tục có
  thể trì hoãn archive; không tuyên bố đây là cleanup không phụ thuộc backlog.
- `media_io.local_path` tìm archive theo cùng relative path nếu gốc thiếu, giữ
  URI/checksum/provenance/input_version. `crawler_runtime` kiểm tra history/resume
  qua resolver, tránh tải lại vì archive; không sửa external tool hoặc raw. Tool
  bên ngoài chạy trực tiếp/validator filesystem chưa hỗ trợ archive. Đọc lại không
  tự tạo reprocess/job, không tự thay nhãn hoặc tăng số bài/profile.
- **007_media_archive.sql ĐÃ ÁP DỤNG LIVE**, từ đây giữ nguyên như 001–006.
  SHA-256 `921af7c59442b3280f9347a3d68a6bf5b95e8b0c16d8d2dabb6cd309a2410c2f`.
  Bảng receipt `v2_media_archives`, trạng thái lượt kiểm tra `v2_media_archive_checks`.
  Build image app, recreate API/AI/worker/collector, bật mover. Dịch vụ dài hạn running,
  những service có healthcheck healthy. Không đổi model/credential/checkpoint/volume.
  API `GET /v2/pipeline/storage/status` báo enabled/3 ngày, lượt thật checked,
  files rỗng/0 byte: **chưa có video live đủ hạn, chưa chuyển dữ liệu thật**.
  DB vẫn 2 v2_contents (hai run của một bài gốc), 1 job completed + 2 failed;
  watch vẫn 6 giờ/10 bài. Không sửa timestamp live để thử dọn.
- Kiểm chứng: main **178 passed, 30 skipped** (DB cần chạy riêng); archive với DB
  schema tạm **9 passed**. Regression DB liên quan khác 23 passed/1 Linux skipped.
  Ruff, format, Compose config và diff check đạt. Smoke container với đúng bind
  D:→C: chuyển file **synthetic 55 byte**, checksum/read-again/URI không đổi đạt;
  xóa đúng file/schema fixture tạo riêng sau kiểm tra, không đụng bài thật. Artifact
  `data/experiments/media-retention-runtime-20261215.json`; helper local
  `.local/media_archive_runtime_check.py`, `.local/media_archive_evidence.py`.
- Vận hành/giới hạn/rollback: [docs 25](25-media-retention.md). Khi tắt writer vẫn
  giữ mount/resolver để đọc các file đã chuyển. Kho không tự purge; lỗi/mất mount
  không tự tải lại để che lỗi. STT/model quality và nguồn TikTok còn các giới hạn
  bên dưới, archive không khắc phục chất lượng nhãn hoặc nguồn bị chặn.

### Đã sửa nguồn TikTok, có một bài thật qua pipeline/profile — 15/12/2026

- Người dùng yêu cầu sửa nguồn đang partial/0 bài. Probe giới hạn cho thấy trang
  profile/video HTTP client trả challenge, public embed có 10 ID nhưng thiếu ngày
  đăng; player API trả 429. Browser thông thường đọc được JSON chi tiết có createTime
  và tác giả. Đã thêm `kol.tiktok_source`, wrapper `kol.crawler_runtime`, collector
  dùng wrapper này; không sửa tool ngoài hoặc snapshot, không nâng dependency,
  giải challenge, lấy cookie trình duyệt cá nhân hoặc đổi cấu hình hệ thống.
  Xem [docs 24](24-tiktok-public-source.md). Người dùng đã hỏi cách xuất cookie;
  sau khi browser đọc thành công đã báo hiện chưa cần cung cấp cookie.
- TikTok lấy tối đa 10 video trong cửa sổ embed công khai, chưa pagination toàn
  lịch sử. Metadata kiểm tra đúng author/video, chỉ dùng ngày nguồn; thiếu giữ null
  để quarantine, không suy từ ID. Video dùng session/UA/Referer của browser vừa
  đọc metadata, cookie chỉ ở bộ nhớ; stream bytes giới hạn, CDN allowlist,
  checksum sau tải đủ. Resume refresh URI nếu cùng revision, giữ raw cũ.
- Hai lượt smoke một bài, cùng source video `7719273080622763272`, giữ cấu hình
  watch **6 giờ/10 bài**, lịch tiếp theo vẫn 16:01 ngày 15/12 (UTC+7). Lượt đầu
  `e6efcb793e074328a04828565be27358` có metadata/thumbnail nhưng video HTTP 403.
  Sau sửa session tải, task **133a301161dc445ebd4a178b4fa4aedc completed**, accepted=1,
  quarantined=0, video **25.926.257 byte** + thumbnail **67.648 byte**, cả hai ready
  và checksum local khớp. Không cào thêm nhiều content để kiểm tra.
- Phát hiện thêm AI 502: output model chứa cả ancestor và descendant, validator
  báo `Ancestor-only paths are redundant`. Adapter chuẩn hóa tập path trước
  validator, giữ `raw_terminal_nodes` trong processing_details; decision policy
  đổi sang `coded-nodes-flat-schema-path-set-v4`, đổi model_version hash, prompt
  vẫn v3. Không thêm node/ép nhãn, validator ngoài vẫn chặn root/node lạ/path sai,
  trạng thái/modality sai; migration 001–006 và taxonomy mirrors giữ nguyên.
- Reprocess riêng bài trong run `auto-133a301161dc445ebd4a178b4fa4aedc`, job
  **1a1834597a06a6de402bd5e2599ed40b5709b27e105cc6bfde150092f14631e2 completed**,
  analysis classified. Luồng Kafka → Spark → worker/Ollama → Kafka → Spark →
  PostgreSQL → profile đã có bài thật. Person/account profile xác nhận **1 bài**,
  processing completed, mỗi node tối đa 1; giữ hai job lỗi cũ trong lịch sử.
- **Giới hạn AI còn rõ:** STT chưa cấu hình (503/stt_not_configured), không có
  transcript; bài dùng image/OCR/text. Model trả nhiều nhánh khá rộng (cả beauty
  và technology), chưa được người duyệt xác nhận; không coi đây là nhãn đúng,
  ground truth/F1 hoặc đã hiểu toàn bộ video. Sửa path-set chỉ bảo toàn hợp node
  và hợp lệ cấu trúc, không xác nhận ngữ nghĩa.
- Dashboard phân biệt collector online/chờ lịch/đang cào/backpressure; hiện giờ
  chạy kế tiếp, cập nhật lượt gần nhất, số video đọc được/media và lỗi nguồn an
  toàn. Đã build/recreate API + AI; collector dùng source read-only mới. HTTP root
  khớp bytes HTML source, service dài hạn running, healthcheck healthy. Không đổi
  port/model/Kafka topic/checkpoint/volume hoặc credential; D: còn ~17,59 GiB.
- Kiểm chứng: full main **172 passed, 23 DB skipped**; sau thêm 2 regression resume,
  **40 test TikTok/Ollama passed** (16 TikTok, 24 Ollama). DB liên quan **43 passed,
  1 Linux skipped** trong schema tạm riêng; Ruff/format/diff và DOM regression đạt.
  DOM riêng `.local/dashboard-checks/tiktok-watch-smoke.cjs` kiểm tra HTTP429,
  nguồn online khác thành công, giờ lượt kế và số video. Artifact:
  `data/experiments/tiktok-public-source-runtime-20261215.json`; tiện ích live
  `.local/tiktok_live_check.py` (không tự chạy lại; tạo task thật giới hạn 1 bài).
  Override local `.local/docker-compose.collector-image.yaml` bỏ build cho lượt
  test collector ephemeral; Compose mặc định vẫn giữ nguyên.

### Đã dọn dung lượng, phục hồi Docker và triển khai streaming — 15/12/2026

- Người dùng yêu cầu dọn ổ D: để tiếp tục công việc. Dọn pnpm store bằng lệnh
  prune của các bản pnpm đã có (10.33.0/11.18.0), không xóa node_modules/source
  của dự án khác; tạo được khoảng 2,6 GiB trống. Docker khởi động được, TRIM data
  disk thành công; sau khi dừng Docker/WSL, DiskPart compact lần hai thu hồi thêm
  **20.799.553.536 byte (~19,37 GiB)**. File data VHDX giảm từ ~45,8 xuống ~26,4
  GiB ở thời điểm compact; D: trống **~22,03 GiB** trước build. Lần compact trước
  TRIM không thu hồi chỗ. Quyền Administrator được người dùng xác nhận qua UAC.
  Không format/xóa VHDX, volume, model, raw, database hay checkpoint; không đổi
  cấu hình lưu trữ Docker/WSL. Log/result nằm dưới
  `C:/Users/nguye/AppData/Local/Temp/kol-docker-cleanup-after-trim-20261215/`.
- Docker/PostgreSQL đã hoạt động lại; trước và sau triển khai DB live vẫn có
  **0 v2_contents, 0 v2_jobs, 1 v2_watches**. Đã dọn đúng schema test cũ
  `creator_checks_c854518f6a4943859ef0d83545685a76` bị bỏ lại trong sự cố; không
  xóa schema/DB người dùng. Schema test của các lượt mới được dọn tự động.
- Đã build image ứng dụng cuối; kiểm SHA-256 migration 006 trong image khớp source
  `b6bbe8dc02872c773cf0bce8808ec0354fba387eaa92d31cdba97f6e8735cd11`.
  Dừng collector/worker/Spark trước migration. **006_streaming.sql ĐÃ ÁP DỤNG LIVE**,
  tracking 001–006. Từ đây giữ nguyên migration 006 như 001–005. Đã recreate
  API/collector/worker-v2/spark-v2 và thêm outbox-v2 bằng image/config mới; giữ
  model service, volumes và checkpoint. Collector vẫn dùng source mount read-only.
- Các service dài hạn running, service có healthcheck healthy. Dashboard `/`,
  `/streaming`, streaming metrics/profile, AI `/ready` trả HTTP 200; HTML cả hai
  trang khớp bytes source. Collector available/online true, detail ready; Airflow
  metadatabase/scheduler/triggerer/dag_processor healthy. Spark khởi động hai query,
  log kiểm tra không thấy ERROR/Exception; outbox không báo lỗi. Backlog live=0,
  bucket rỗng đúng dữ liệu hiện có, không thêm fixture hoặc gọi model/STT để thử.
- Kiểm chứng lại sau phục hồi: **159 unit passed, 23 DB skipped**; bộ PostgreSQL
  liên quan Windows **43 passed, 1 Linux skipped**, Linux **44 passed**, đều trong
  schema tạm riêng, gồm kiểm tra subprocess cào giả và model giả khi crawler còn
  chạy. Ruff, Compose config, diff check, DOM streaming và regression dashboard
  đạt. Đây không phải bằng chứng thu TikTok thật hoặc chất lượng model.
- Artifact local: `data/experiments/storage-streaming-runtime-20261215.json`
  ghi HTTP, hashes, migration/counts, container và dung lượng. **Sau build và
  triển khai D: còn ~17,62 GiB trống**; Docker build cache mới ~2,156 GB. Không
  prune image/volume để lấy thêm chỗ. Sự cố đầy ổ và trạng thái chưa deploy ở mục
  bên dưới là lịch sử đã được xử lý, không phải blocker hiện tại.
- Còn lại: sửa khả năng đọc feed TikTok/session hợp lệ để có bài thật; demo
  cuốn chiếu trên nguồn thật, benchmark tải/tài nguyên/latency và đánh giá nhãn.
  Không suy hoàn thành end-to-end thật từ healthcheck/test giả lập. Lịch theo dõi
  cũ vẫn giữ; không trigger thêm import/DAG hoặc bulk crawl trong lượt triển khai.

### Streaming từng bài — code đã có, triển khai bị chặn bởi ổ D: đầy — 15/12/2026

- Theo yêu cầu người dùng thực hiện đề xuất streaming, đã thêm bàn giao từng bài
  từ checkpoint nguyên tử ngay khi crawler còn chạy, service `outbox-v2` độc lập,
  backpressure theo backlog/dung lượng trống, metrics và trang `/streaming`,
  profile contribution/bucket cập nhật trong transaction, CLI `kol.streaming_replay`
  có nhịp và dry-run. Xem [docs 23](23-streaming-handoff.md) và tests/test_streaming.py.
  Không sửa tool ngoài repo hoặc snapshot source của nó; không thay topic/checkpoint
  V1/V2, model hoặc taxonomy. Một collector/download worker và một AI worker vẫn giữ.
- Migration mới **006_streaming.sql CHƯA áp dụng live**. Migration backfill trong
  schema test và code refresh giữ policy source hiện hành xuyên run; revision pending
  rút số đếm cũ, late result không phục hồi revision cũ, tách cây/model, mỗi node/bài
  một lần. Thời gian lịch sử chưa đo giữ NULL. API profile/lịch sử cũ vẫn giữ;
  bảng bucket mới được đọc riêng ở streaming/profile và trang streaming.
- Kiểm chứng trước lỗi dung lượng: bộ liên quan PostgreSQL **42 passed, 1 Linux
  skipped** trên Windows; **43 passed** trên Linux, có subprocess cào giả ghi hai
  checkpoint và xử lý bài trước khi subprocess kết thúc. Schema tạm riêng đã được
  dọn cho các lượt thành công. Migration backfill/chạy lại, revision/attribution,
  chống trùng/receipt và lease đều có test. Đây là crawler/AI giả lập, không chứng
  minh feed TikTok hoặc chất lượng model thật. Harness tái sử dụng:
  `scripts/check_streaming.py` (127.0.0.1 thay localhost trên host, schema riêng).
- Full unit trước các chỉnh hẹp cuối: **158 passed, 22 skipped**. Sau thêm test
  publisher lỗi và guard raw shape, bộ unit liên quan **36 passed, 17 skipped**
  (DB tắt). Ruff lint/format và diff check đạt. DOM mock metrics/bucket/bộ lọc,
  text nguồn không an toàn, lỗi HTTP và regression dashboard đạt; harness local
  `.local/streaming-ui-check.cjs`. Replay dry-run 3 fixture đạt, published=0,
  STT/OCR tắt. Không đưa fixture vào DB/topic live hoặc gọi model/STT để thử.
- Build image ứng dụng/collector lần đầu thành công; build ứng dụng cuối bị ngắt
  khi **ổ D: hết dung lượng**. Docker VM ghi EXT4 aborted journal, I/O error và
  remount read-only; một lượt test DB cũ dùng localhost chậm bị mất kết nối và
  cleanup schema thất bại. Schema còn cần kiểm tra/dọn đúng tên đã tạo:
  `creator_checks_c854518f6a4943859ef0d83545685a76`. Không dọn schema khác tùy tiện.
- Đã phục hồi engine tạm bằng restart Docker/WSL (Ubuntu đang stopped); prune
  riêng build cache báo **24.93 GB**, không prune image/volume/raw/model. Dung lượng
  này chưa trả về filesystem Windows; D: còn khoảng **20 MB**. Chuyển hai thư mục
  tạm do lượt đọc PDF tạo (`.local/pdf-reading`, `.local/pdf-review`) sang
  `C:/Users/nguye/AppData/Local/Temp/kol-streaming-pdf-20261215/`, không chuyển PDF
  nguồn. Docker tiếp tục I/O lỗi; **đã dừng Docker Desktop thành công khoảng 11:13**
  để tránh ghi tiếp khi ổ đầy. Các trạng thái healthy bên dưới là trước sự cố.
- **Cần tiếp tục:** người dùng giải phóng ít nhất 5 GB trên D: hoặc chỉ định thư
  mục được phép chuyển sang C:; câu hỏi đã gửi. Sau đó phục hồi Docker, kiểm tra
  DB/data trước khi build, chạy lại DB/Linux checks, build image cuối, áp dụng 006
  và recreate API/collector/worker/Spark + outbox-v2. Giữ volume/checkpoint; chưa
  deploy bản cuối hoặc kiểm tra HTTP /streaming live. Không tự reset/recreate data
  disk/volume hoặc sửa Docker/WSL configuration để vượt lỗi. Nếu I/O vẫn còn sau
  khi có dung lượng, cần chẩn đoán storage trước khi tiếp tục.
- Còn mở về sản phẩm: feed TikTok thật vẫn chưa thu được bài như mốc 14/12; chưa
  benchmark throughput/latency/tài nguyên, chưa Kafka offset lag (metrics mới là
  backlog của raw outbox + jobs), chưa kiểm chứng chất lượng AI hay thực nghiệm
  đa phương thức. Lịch mặc định 6 giờ vẫn giữ, không đổi thành polling liên tục.

### Khởi động lại hệ thống theo yêu cầu — 15/12/2026

- Docker Desktop ban đầu chưa chạy; đã mở ứng dụng và chạy lại `scripts/start.ps1`
  thành công khoảng 10:02 giờ Việt Nam, dùng Compose local hiện có. Các dịch vụ dài
  hạn đều running, các service có healthcheck đều healthy; ba init container
  `setup`, `models-v2`, `airflow-init` hoàn tất.
- Dashboard `/`, API `/v2/pipeline/health` và AI `/ready` trả HTTP 200. Airflow
  `/api/v2/monitor/health` báo metadatabase, scheduler, triggerer và dag_processor
  healthy; collector báo available/online true, detail ready.
- Worker/Spark V2 và collector đã bật lại, lịch nguồn/hàng đợi cũ có thể tiếp tục.
  Không trigger thêm import/DAG hoặc gửi inference thử; chưa đối soát kết quả crawl,
  hàng đợi hay chất lượng nhãn trong lượt khởi động này. Giữ volume/checkpoint và
  cấu hình hiện có; không chạy pytest vì không thay code ứng dụng. Mốc dừng bên
  dưới là lịch sử trước lần khởi động này.

### Dừng hệ thống theo yêu cầu — 14/12/2026

- Đã chạy `docker compose stop` thành công theo yêu cầu người dùng, sau phần
  tự động hóa bên dưới. Kiểm tra container running theo project `kol-intelligence`
  trả rỗng. Giữ nguyên container, volume, raw, database và checkpoint.
- Lịch theo dõi creator đã lưu nhưng không chạy khi stack dừng. Chỉ khởi động
  lại khi người dùng yêu cầu; trạng thái healthy/online bên dưới là trước khi dừng.

### Theo dõi nguồn và nhóm creator tự động — 14/12/2026

- Người dùng đã chọn toàn luồng tự động và cung cấp seed
  `https://www.tiktok.com/@duyluandethuong?lang=en`, mặc định 6 giờ/10 bài,
  STT/OCR bật, tối đa 3 nguồn liên quan có đủ bằng chứng. Đã triển khai
  `kol.automation`, `collector_agent`, `source_profiles`, `identity_links`,
  `automation_api` và dashboard mặc định person; xem [docs 22](22-collection-automation.md).
- Collector Compose dùng snapshot source Python của tool ngoài repo trong
  `.local/crawler-snapshots/`, read-only, manifest checksum; prepare qua
  `scripts/prepare_docker.py --crawler-root` hoặc launcher `-CrawlerRoot`.
  Không sửa tool ngoài, không copy credential. Image riêng ghim dependency,
  Chromium/Node; app source mount read-only. Raw local → outbox/Kafka V2 →
  pipeline cũ, không vòng Drive hoặc đưa vào V1. Migration **005 đã áp dụng live**;
  giữ nguyên migration này và 001–004 khi sửa tiếp.
- Danh tính person dùng reciprocal public-profile links + tên chuẩn hóa bổ trợ,
  khác nền tảng, snapshot hiệu lực 7 ngày. Không nối chỉ vì cùng tên; không
  human approval. Có audit/history và thu hồi khi hết hạn/đổi bằng chứng/handle
  bị ID khác dùng. Tối đa 3 watch con/root, không đệ quy; Facebook identity chưa
  hỗ trợ tin cậy, không theo Linktree. Những đoạn phía dưới ghi chưa có mapping
  là trạng thái lịch sử trước thay đổi này.
- Build/recreate API và collector thành công, heartbeat available/online true;
  Playwright launch và dependency smoke đạt. **46 pytest passed** gồm 6 DB test
  automation, creator và pipeline hiện có trong schema tạm riêng; thêm **14 unit
  passed** sau fallback HTTP→browser và chuẩn hóa tên có dấu. Linux collector
  lifecycle giả lập crawl→outbox→resume không phát trùng đạt; DOM mock đạt đăng
  ký/tạm dừng/person/account/run. Không đưa fixture vào DB live hoặc suy chất
  lượng AI/danh tính thật từ các test này.
- Seed đã đăng ký watch `4dadb49b57174c75ae4ac172b9f7bd81`, bật chu kỳ 6 giờ/10
  bài. Task thật `14856c85b4ed46478f6e3112fc7a25d6` lấy được snapshot **Duy Luân
  Dễ Thương**, secUid, không có social links; raw/profile nằm dưới
  `data/raw/collections/`. Crawl **partial, exit 1, accepted=0/quarantined=0**:
  yt-dlp không đọc được secondary ID từ profile. Preflight bằng secUid trả lỗi
  JSON feed; browser render thông thường không thấy video link. Không có bài
  thật vào pipeline hoặc profile chủ đề mới; chưa chứng minh end-to-end thật.
  Cần sửa khả năng đọc feed TikTok/session hợp lệ; chưa kết luận nguyên nhân
  duy nhất là cookie/CAPTCHA. Lịch vẫn bật, không retry dồn; không lấy credential
  từ browser, không giải challenge. Máy/Docker phải bật để chạy lịch.
- UI hiện cho chọn cấu hình khi tạo, tạm dừng/tiếp tục; chưa có sửa cấu hình watch
  đã tạo. Dừng nguồn không hủy job AI đã enqueue. Hoàn tất collector khác hoàn
  tất phân loại; metadata thiếu bị quarantine, không tự điền tác giả/timestamp.

### Hồ sơ creator xuyên lượt cào/phiên nhập — 14/12/2026

- Theo yêu cầu người dùng triển khai đề xuất tách creator khỏi phiên nhập, có
  `kol.creator_profiles`: danh tính tài khoản `(source, creator_id)` chính xác,
  creator_key v1 độc lập run và link `/?creator=...`. Không suy cùng người từ tên
  hoặc tự gộp khác nền tảng/ID thay đổi. Crawler ưu tiên channel_id, có fallback
  uploader_id nên vẫn phụ thuộc độ ổn định ID nguồn; chưa có alias/person mapping.
- Hồ sơ đọc toàn bộ phiên đã nhập, chọn một nguồn hiện hành/content_key theo
  observed_at rồi desired-job sequence. Chọn trước lọc creator/ngày/version; không
  dùng kết quả revision cũ khi revision mới pending/lỗi. Lịch sử model/cây chỉ lấy
  trên revision hiện hành, tách partition, mỗi content/node một lần. Giữ nguyên
  mọi run/job/raw và profile V1/V2 theo từng run. Không tự gọi lại model/gộp job.
- API mới: danh sách `/v2/pipeline/creators`, profile/jobs/contents dưới creator_key.
  Dashboard mặc định creator xuyên phiên: danh sách có search/phân trang, chọn
  tài khoản, hồ sơ/cây/timeline, coverage, lịch sử có run ID và memberships.
  Import Drive được liên kết khi report chứa job của bài; lượt bị skip trước khi
  tạo job hoặc CLI thiếu report chưa có liên kết source_run đầy đủ. Chuyển
  **Phiên dữ liệu** để xem/phân loại lại một run cụ thể. Xem [docs 21](21-creator-profiles.md).
- Migration mới `004_creator_profiles.sql` chỉ thêm ba index đọc; đã áp dụng trên
  DB live, tracking 001–004. Không sửa migration cũ, volume, checkpoint hoặc cây.
  Đã build image và recreate riêng API; healthy; HTTP dashboard/health/runs/creators
  đạt, key sai trả 404, SHA-256 HTML phục vụ khớp source.
- Kiểm chứng: **27 pytest passed**, gồm 12 ca mới cho creator và 3 test PostgreSQL
  V2 cũ; chạy với RUN_DB_TESTS trong schema tạm riêng, đã dọn sau test, worker live
  không chạm job test. Bao phủ hai phiên trùng bài, revision pending, lịch sử
  model, bài cũ nhập muộn, trùng ID khác nền tảng, sửa attribution và provenance.
  Ruff check/format, JS syntax, ID/reference và diff check đạt. jsdom HTTP mock
  kiểm tra creator mặc định/deep link/chuyển scope và các thao tác dashboard đạt.
- Đã xem Chrome desktop và chuyển hai chế độ bằng native Computer Use; browser
  access host không khả dụng. DB live hiện có **0 v2_contents**, runs/creators đều
  rỗng; chưa đối soát nguyên nhân khác với lịch sử bàn giao. Không nhập fixture vào
  DB live, không gọi Drive/model/STT hoặc trigger DAG. Chưa benchmark profile lớn,
  chưa chứng minh chất lượng nhãn/danh tính người; chưa chạy full suite lần này.
  Harness local: `.local/run_creator_checks.py`,
  `.local/dashboard-checks/creator-smoke.cjs`.

### Thiết kế lại dashboard V2 — 14/12/2026

- Theo yêu cầu người dùng làm lại giao diện, thay `static/v2.html` bằng bố cục nền
  sáng/tím, sidebar, thẻ tiến độ, biểu đồ SVG, cây thu gọn/tìm kiếm, bài nguồn phân
  trang và bảng chi tiết có lịch sử. Nhập Drive, bộ lọc và phân loại lại dùng hộp
  thao tác riêng; giữ API và chính sách đếm/version. Biểu đồ/cây chọn một partition
  riêng, bảng bài nguồn theo bộ lọc hồ sơ; không trộn model/taxonomy trong biểu đồ.
- Đã kiểm tra giao diện thật bằng Chrome desktop và responsive khoảng 405 px,
  mở/đóng bộ lọc và menu di động. Browser access host không khả dụng; dùng native
  Computer Use. Kiểm tra DOM bằng jsdom với HTTP mock đạt: tiến độ, hai version,
  biểu đồ, mở/tìm/lọc cây, phân trang, tìm bài, lịch sử, jobs, bộ lọc, payload POST,
  lỗi, dữ liệu rỗng, chống response cũ và text/URL nguồn không an toàn.
  Harness local `.local/dashboard-checks/redesign-smoke.cjs`; không gửi POST thật.
- JavaScript syntax, ID/reference và diff check đạt. API đang chạy trả `/runs=[]`
  trong lượt kiểm tra; chưa đối soát với dữ liệu lịch sử đã ghi trong bàn giao.
  Không nhập dữ liệu giả vào DB, không gọi inference/STT hoặc trigger DAG để thử UI.
  Xem hướng dẫn thao tác cập nhật trong docs 19. Không thay backend/migration/cây.
- Đã build image ứng dụng và recreate riêng `api` bằng
  `docker compose up -d --no-deps --wait api`; API healthy. HTTP dashboard và các
  endpoint health/runs/taxonomies đều 200; SHA-256 HTML được phục vụ khớp file source
  cuối cùng. Không restart worker/model/Spark/Airflow trong lượt cập nhật UI.

### Khởi động lại stack local — 14/12/2026

- Theo yêu cầu người dùng khởi động hệ thống, đã chạy `scripts/start.ps1` thành công
  khoảng 21:03 giờ Việt Nam. Dùng Compose local mặc định và kho model đã có tại
  `.local/ollama-models`; chưa có URL remote trong cấu hình đã kiểm tra, Tailscale
  chỉ hiển thị máy chính. Trạng thái dừng ngày 12/12 bên dưới là mốc lịch sử.
- Các container dài hạn đều running; mọi service có healthcheck đều healthy, gồm
  Celery worker và scheduler. Ba init container `setup`, `models-v2`, `airflow-init`
  hoàn tất thành công. Dashboard `/`, API `/v2/pipeline/health` và AI `/ready` trả
  HTTP 200; Airflow `/api/v2/monitor/health` báo metadatabase, scheduler, triggerer,
  dag_processor đều healthy. Model text `llama3.2:3b`, vision `qwen3-vl:2b-instruct`.
- Worker/Spark V2 đã bật với transport Kafka, có thể tiếp tục hàng đợi cũ. Không
  trigger thêm import/DAG hoặc gửi inference thử trong lượt khởi động này; chưa
  đối soát tiến độ hàng đợi, chất lượng nhãn hay kết nối Ollama remote. Giữ nguyên
  volume/checkpoint; không chạy lại pytest vì không thay code ứng dụng.

### Chuẩn bị Served AI qua Tailscale — 12/12/2026

- Người dùng đã yêu cầu dừng hệ thống, sau đó thiết lập Ollama trên laptop Windows
  của đồng đội ở mạng khác. **Docker Desktop/stack vẫn đang dừng**; không tự chạy
  lại model local trong khi chờ cấu hình máy đồng đội. Chưa có URL/IP máy AI,
  GPU/VRAM hoặc kết nối remote thật. Đồng đội xác nhận chưa cài Tailscale.
- Đã cài Tailscale Windows **1.106.4** từ gói winget chính thức
  `Tailscale.Tailscale`. Sau khi người dùng xác nhận lượt đăng nhập mới, kiểm tra
  CLI đạt **BackendState=Running**, IPv4 máy chính **100.88.195.102**, health rỗng,
  **0 peer**. Lượt login CLI đầu hết thời gian chờ; lượt `up` mới đã exit 0/Success.
  URL đăng nhập tạm không ghi vào repo. Chưa có peer được kiểm chứng. Không dùng auth key,
  exit node, subnet route, hoặc thay cấu hình DNS (CLI dùng accept-dns/routes=false).
- Có override `docker-compose.remote-ai.yaml`: giữ AI FastAPI/media/taxonomy local,
  chỉ `OLLAMA_BASE_URL` trỏ máy đồng đội; local Ollama/model-init bị loại khỏi stack
  remote bằng profile. Không đổi default local hoặc project/volume/checkpoint.
  `scripts/start.ps1 -RemoteOllamaUrl URL -Build` kiểm tra host rồi container trước
  khi khởi động stack; không tự fallback CPU hoặc tải model remote.
- Module mới `kol.ollama_probe` chỉ đọc version/tags, kiểm tra minimum version và
  model metadata, không inference/pull. Máy đồng đội có gói độc lập
  `scripts/tailscale/README.md`, `serve-ollama.ps1`; server bind IP Tailscale, tùy chọn
  firewall chỉ cho IP máy chính. Gói zip local `.local/tailscale-ai-teammate.zip`
  để người dùng chuyển cho đồng đội, README trong zip đã điền IP máy chính nói trên;
  chưa tự gửi qua dịch vụ nào. Source README dùng IP minh họa để tái sử dụng.
- Kiểm chứng: **33 pytest passed** (probe/Ollama service); Ruff lint/format đạt;
  hai script PowerShell parse hợp lệ, hàm giới hạn IP server qua kiểm tra mẫu.
  Compose config local/remote và remote+legacy/tools đạt **offline**; default có
  Ollama, remote không có local Ollama/model-init, project và volumes giữ nguyên.
  Chưa build/chạy container probe mới, chưa gọi model trên máy đồng đội hoặc đo GPU.
- Bước tiếp: đồng đội cài/share máy AI và tải đúng model, cung cấp IP;
  kiểm tra host/container rồi mới start remote
  và chạy một bài có giới hạn. Xem [hướng dẫn hai máy](20-remote-ai-tailscale.md).

### Sửa phân loại trả needs_review và chẩn đoán STT — 12/12/2026

- Theo yêu cầu kiểm tra/sửa kết quả bài thật, đổi prompt sang
  `ollama-topics-content-v3`: bỏ mâu thuẫn “chỉ dùng text” khi có ảnh; cho dùng node
  cha khi chủ đề rộng rõ ràng; trạng thái draft không phải lý do từ chối phân loại.
  Làm phẳng schema JSON đưa vào model thay cho oneOf lồng toàn bộ schema;
  validator vẫn chặn classified không nhãn, path sai hoặc từ chối có paths.
  Chưa tách ablation từng thay đổi để quy nguyên nhân cho riêng prompt/schema.
- `media_pipeline.py` lưu mã lỗi extraction/HTTP status an toàn, không lưu body lỗi
  provider. Xác nhận key STT local **chưa cấu hình** (chỉ kiểm tra boolean);
  lỗi bài mẫu là HTTP 503 / `stt_not_configured`. Không gọi Groq, không bịa transcript.
- Chạy lại riêng bài `063d3320...` (“Cơm tấm A Hào”) trong phiên `kol-v2`:
  trước `needs_review`, sau `classified` với
  `food → food.dining → food.dining.street_food`, dùng image/ocr/text; khoảng
  **181,8 giây** trên CPU. Job mới
  `bb2c986bbb54bc57c2aa2b4aa59cb44b20315f248de5194d19155c3fd7254de1`.
  Lượt thử dùng worker/sink **database transport** để chỉ xử lý một bài; đã xác nhận
  API profile trả nhãn mới. Đây chưa phải kiểm chứng Kafka mới hay nhãn chuẩn đã duyệt.
  Lịch sử/input version cũ giữ nguyên, không sửa taxonomy/migration/checkpoint.
  Artifact local: `data/experiments/review-fix-20261212.json`;
  tiện ích thử: `.local/review_fix_probe.py` (không tự chạy lại).
- **66 test liên quan passed** (Ollama, V2 pipeline, STT, audio); Ruff lint/format
  các file thay đổi và diff check đạt. Có regression cho STT thiếu key/quota/timeout
  và classified không nhãn. Không chạy DB tests/full stack smoke trong lượt này.
- Docker engine/API đã treo trong lúc chẩn đoán; restart Docker Desktop thông thường
  không hoàn tất nên đã force-stop rồi start, giữ nguyên volume/checkpoint. Chưa xác
  định nguyên nhân Docker treo. Đã build lại image ứng dụng và triển khai AI/worker;
  API/dashboard container được giữ để không thay giao diện đang phục vụ.
- Phiên `kol-v2` đã nhập 30 bài từ `tiktok-3-12-5-18`; hàng đợi chưa xử lý hết.
  Worker tiếp tục Kafka transport và auto reconcile theo release như cấu hình cũ;
  job bị ngắt được phục hồi theo lease. Cần theo dõi tiến độ, các bài needs_review
  còn lại và chất lượng nhãn trên dữ liệu đã duyệt. Khi lọc dashboard theo model
  cũ, đổi sang phiên bản v3 hoặc bỏ lọc để thấy kết quả mới. STT vẫn cần key riêng.

### Refactor cấu trúc và runtime Docker/Celery — 11/12/2026

- Theo yêu cầu người dùng tổ chức giống dự án Airflow mẫu, runtime mặc định hiện chạy
  **hoàn toàn trong Docker** bằng một `docker-compose.yaml`: V2, Ollama, PostgreSQL,
  Kafka/Spark và Airflow **3.1.8 + CeleryExecutor + Redis + worker/triggerer**.
  Hai file Compose cũ đã được thay thế. LocalExecutor và mô tả host runtime bên dưới
  là mốc lịch sử trước refactor, không phải cách khởi động mặc định hiện hành.
- Source chuyển từ `src/kol/` sang `projects/kol_content_intelligence/src/kol/`;
  import/module CLI vẫn là `kol`. Cài lại editable package từ root khi dùng venv cũ.
  DAG chuyển sang `dags/`, Dockerfile sang `base/`, có `config/`, `plugins/`,
  `models/`, `logs/`. Test/pyproject/data vẫn ở root. Launcher host chuyển vào
  `scripts/local/`; `scripts/start.ps1` khởi động Docker.
- Mặc định chỉ chạy V2; V1 vẫn có service `ai`, `worker`, `spark` dưới profile
  `legacy`. Giữ project Compose `kol-intelligence`, tên volume DB/Kafka/archive/
  checkpoint cũ và các migration `001`–`003`; không xóa volume/checkpoint. Airflow
  dùng metadata DB, Redis queue, auth và log volumes riêng.
- `scripts/prepare_docker.py` chuẩn bị `.env`/`.env.stt` nếu thiếu, config/token
  Drive riêng trong `.local/drive-auth/`, map raw root Windows sang mount Linux ở
  `.local/media-paths.json`. Không in credential hoặc sửa file token crawler nguồn.
  `--reuse-local-models` cấu hình mount kho `.local/ollama-models/`, không sao chép
  hay tải lại model đã có. Model mới mặc định lưu trong `models/ollama/` ngoài Git.
- Mapping URI chỉ diễn ra khi đọc filesystem qua `media_io.local_path` và STT;
  giữ nguyên URI/provenance đã lưu, vẫn chặn thoát root và kiểm tra checksum.
  Đã đọc/verify thành công cả **6 media** của batch Drive cũ từ AI container.
- Đã build image ứng dụng và Airflow, `docker compose up -d --no-build --wait`
  hoàn tất; các service có healthcheck healthy, ba init container exit 0.
  Dashboard/API/AI readiness/Airflow HTTP 200; Drive liệt kê được 7 run.
  Spark UI có 2 query RUNNING, giữ query ID/checkpoint trước refactor.
- Đã chạy DAG chỉ đọc `kol_system_check`, run
  `refactor-celery-check-20261211`: **success**, ba task application/AI/Kafka chạy
  thật qua Celery worker. Không trigger import Drive, inference hoặc Groq trong
  phép kiểm tra này. DAG V2 xử lý nội dung vẫn chưa được kiểm chứng bằng lượt import
  thật qua Airflow; không suy từ DAG health rằng workflow đó đã chạy thành công.
- Kiểm chứng code: **129 pytest passed**, gồm 6 PostgreSQL tests, 5 test mapping
  media mới; Ruff lint/format, Compose default và profile legacy/tools đạt.
  Đối soát trước/sau: 6 v2_contents, 10 v2_jobs, 1 v2_current, 1 v2_taxonomies,
  schema migrations vẫn `001`, `002`, `003`. Artifact local:
  `data/experiments/docker-refactor-before-20261211.json` và
  `data/experiments/docker-refactor-runtime-20261211.json`.
- Tool exporter ngoài repo còn hardcode `<project-root>/src/kol`. Sau refactor,
  truyền **`--project-root <main>/projects/kol_content_intelligence`** và
  **`--project-python <main>/.venv/Scripts/python.exe`** khi dùng exporter cũ.
  Đã gọi validator thật của tool theo cách này: 6/6 fixture V2 hợp lệ, không gọi
  mạng hoặc sửa code tool. Cấu hình `SE363_PROJECT_ROOT` cũ dùng trong test tool
  chưa tự thích nghi cấu trúc mới; cần cập nhật tool nếu muốn tiếp tục chỉ truyền
  main root. Drive import của main không phụ thuộc exporter đó.
- Runtime host API/AI/worker/Ollama đã dừng; cổng 8000/8002/8080 hiện do Docker phục vụ.
  Groq key vẫn chưa cấu hình. Chưa có nhãn chuẩn/F1/ablation/benchmark hoặc phê duyệt
  taxonomy; refactor không thay phạm vi AI hay chất lượng model đã kiểm chứng.

### Hoàn thiện chức năng pipeline V2 — 11/12/2026

- Theo yêu cầu người dùng hoàn thành các phần còn thiếu, đã lập trình luồng riêng V2:
  nhập Drive, tải/kiểm tra media, audio segmentation/STT/OCR, Ollama text/vision,
  chunking cấp bài, Kafka/Spark, canonical PostgreSQL, profile/dashboard, reprocess
  tự động và DAG V2. Xem [hướng dẫn vận hành](19-v2-pipeline.md). V1 không bị chuyển
  giao thức, không sửa migration `001`, không xóa volume/checkpoint.
- Module mới: `media_io.py`, `drive_import.py`, `audio.py`, `content_inference.py`,
  `media_pipeline.py`, `v2_events.py`, `v2_store.py`, `v2_worker.py`, `v2_streaming.py`,
  `v2_api.py`, `ollama_prepare.py`; dashboard `static/v2.html`, DAG `kol_v2_pipeline.py`.
  CLI nhập Drive chính thức đã xử lý duration_seconds bằng schema main, giữ raw và
  provenance/audio tracks/warnings; Facebook thiếu creator/time vẫn quarantine.
- STT thêm `extract_audio=true` / `--extract-audio`: FFmpeg PCM 16 kHz mono, đoạn 600 s,
  cache từng đoạn, manifest upload hash riêng SHA video nguồn, giữ revision/media ID.
  Source mặc định tối đa 2 GB và 2 giờ/video; không cắt phần cuối hoặc lấy keyframe.
  Key Groq vẫn **chưa cấu hình**, chưa gọi Groq thật. Worker đọc lại STT config mỗi job.
- AI service hỗ trợ `OLLAMA_VISION_MODEL=qwen3-vl:2b-instruct`, `/v2/ocr` và
  `/v2/analyze-content`; ảnh có kiểm tra bytes/hash/root, EXIF/RGB/JPEG90 tối đa 1024px.
  Chia text UTF-8/nhóm tối đa 8 ảnh, tối đa 64 phần/bài rồi hợp paths bỏ tổ tiên dư thừa.
  Final analysis dùng input_version của toàn bài và lưu provenance từng chunk.
- Prompt `ollama-topics-content-v2`: mã node ngắn có enum, schema phân biệt classified
  với trạng thái từ chối (từ chối phải paths rỗng), sau đó dựng ID/path thật theo cây pin.
  Đã chọn tag **instruct** tường minh: tag `qwen3-vl:2b` đang trỏ bản thinking, các lượt
  đầu hết 512 output tokens trong thinking hoặc vượt context; giữ artifact lỗi, không
  đổi lỗi kỹ thuật thành nhãn. Instruct đã tải và `/ready` nhận đúng digest.
- PostgreSQL thêm migration `002_v2_pipeline`, `003_v2_import_leases`: jobs, current,
  taxonomy snapshots, outbox, imports. Đã áp dụng trên PostgreSQL local. Sửa migrator
  để tự ghi version sau mỗi file; `002` đã chạy thành công trước khi thêm tracking nên
  đã đối soát 6 bảng và ghi tracking tương ứng, không sửa SQL đã áp dụng/xóa dữ liệu.
- Job hash run/content/input/policy; lease/heartbeat và import lease; outbox request/
  result/DLQ. Chỉ desired job được chọn đóng góp profile; chống kết quả cũ ghi đè revision
  mới và chống thay source text/timestamps/media hash. Profile hợp node mỗi bài một lần,
  chia theo taxonomy/model, tỷ lệ theo partition, timeline UTC+7. Lọc version có query
  lịch sử lấy một kết quả hoàn tất mới nhất/content/version/model.
- Topic V2: `content.v2.raw`, `ai.v2.requests`, `ai.v2.results`, `pipeline.v2.dlq`;
  Spark dùng `/data/checkpoints/normalize-v2`, `results-v2`, archive raw riêng. Không
  đưa bytes media vào Kafka. Auto reconcile mỗi 60 s, tối đa 100 bài/phiên/lượt khi
  model digest/prompt hoặc cây đổi; giữ lựa chọn STT/OCR và extraction ready cũ.
- API ứng dụng `/v2/pipeline/*`: Drive/import jobs, submit/status, profile, lịch sử,
  snapshots, reprocess. Root dashboard là V2; `/legacy` giữ UI V1. Có nhập Drive,
  tiến độ từng bài, lọc creator/time/node/phiên bản, timeline và mở nguồn. Browser
  access host không khả dụng; đã kiểm tra HTTP/API và cú pháp JS, chưa xem screenshot UI.
- `scripts/local/start-v2.ps1` chạy API/worker background ẩn với config Drive đã cấp;
  `docker-compose.yaml` cho full Docker (media mount cùng URI, Ollama/model init/AI V2,
  worker/Spark V2). DAG `kol_v2_pipeline` mặc định pause/schedule=None; enqueue import
  và chờ profile theo bài gốc. Đã compile DAG, chưa chạy scheduler/DAG V2 thật.
- Kiểm tra đã quan sát: full **124 pytest passed** khi bật PostgreSQL; sau các thay
  đổi hẹp đã chạy lại các test DB/media liên quan; Ruff check/format và Compose config
  đạt, image ứng dụng build được. CI đã cài extras media/drive. Không suy chất lượng
  AI từ test. Binary/dependency/model chỉ nằm local hoặc image, không đưa vào Git.
- Import CLI thật từ run `tiktok-3-12-5-18`: nhận 3 bài tại
  `data/raw/drive-v2-import-20261211-02/`, chưa submit hoặc tải toàn kho. FFmpeg dry-run
  video thật tạo 257.912 byte audio, không upload; artifact
  `data/experiments/audio-real-dryrun-20261211.json`.
- Luồng thật **Kafka raw → Spark → worker/Ollama vision → Kafka result → Spark →
  PostgreSQL → API/profile** hoàn tất với run `drive-v2-live-5206ced0`, job
  `4c1a6cc3c518b574a9f825cf44c0893c43bab636a567d6969c6f4f721549c615`.
  Một bài, một partition, status `needs_review`, không gán path giả; có used modalities
  image/text. Artifact `data/experiments/v2-kafka-runtime-smoke-20261211.json`.
- OCR trên một thumbnail thật trả HTTP 200, extraction ready, 87 ký tự; cache có
  source checksum/model digest. Artifact `data/experiments/v2-ocr-real-20261211.json`,
  chưa được người duyệt xác nhận. Không có request Groq hoặc transcript thật mới.
- Kiểm tra cuối sau các sửa đổi: **118 pytest passed, 6 PostgreSQL tests skipped**
  khi tắt DB tests để tránh worker đang chạy lấy nhầm job test; bộ full với DB trước
  đó đạt 124 và test DB liên quan đã chạy lại riêng. Ruff/format, JS syntax và Compose đạt.
- Runtime đang bật: PostgreSQL/Kafka/Spark V2 trong Docker, Ollama local 11434,
  AI 8002, API/dashboard 8000, worker host transport Kafka. Không tự restart các
  process host sau reboot. Airflow V2 có code/cấu hình nhưng chưa bật service trong
  lượt này. Groq key thiếu; các giới hạn tài nguyên và cấu hình chi tiết nằm ở docs 19.
- Chưa có dataset nhãn chuẩn, chất lượng/F1/ablation/benchmark hay phê duyệt cây;
  collector vẫn ở tool riêng. Không coi mọi media đã ready hoặc toàn kho đã xử lý.

### Kiểm tra dữ liệu Google Drive và batch V2 thật — 11/12/2026

- Người dùng đã đăng nhập lại bằng `drive-login` sau lỗi OAuth `invalid_grant`.
  Đã xác nhận kết nối hiện hoạt động bằng credential local của crawler, không in token
  hoặc thay quyền chia sẻ. Thư mục `SE363 Crawler` có 7 run, khớp danh sách cache local.
- Cache chứa 1.835 bản ghi / 1.820 bài duy nhất: 1.785 TikTok từ 17 creator và 35
  Facebook; có 15 bản ghi lặp cùng source revision. Facebook đều thiếu creator/ngày đăng,
  chưa hợp lệ với schema main. Đây là số bài nguồn, không phải số media hay nhãn chuẩn.
- Kiểm tra metadata Drive của 7 `content.jsonl`: tất cả khớp checksum trong index upload;
  6 khớp cache, riêng run Facebook cancelled `13-47-1-12` khác cache. Không ghi đè/merge
  run lệch. Lấy mẫu 13 media: checksum Drive khớp raw, không nằm thùng rác. Chưa tải/
  kiểm tra bytes toàn bộ kho; run cancelled có mẫu video khoảng 8,27 GB, không tải.
- Phát hiện lệch schema thật: crawler lưu `media.duration_seconds`, adapter export
  hiện chưa xử lý và main cấm field lạ. Dùng nguyên adapter hiện tại, toàn bộ 1.800
  bản ghi TikTok bị từ chối. Kiểm tra chẩn đoán trong bộ nhớ khi tách field này cho
  thấy 1.785 bài TikTok duy nhất có thể qua validator dạng text-only nếu chưa resolve
  media Drive. Không coi đây là exporter đã được sửa hoặc bundle toàn kho đã tạo.
- Đã tải metadata `content.jsonl` thật của run `tiktok-3-12-5-18`, xác minh bytes khớp
  checksum Drive/index/cache, chọn 3 bài từ 3 creator theo media nhỏ và sẵn sàng,
  không chọn theo nhãn. Tải 3 video + 3 thumbnail, tổng **1.623.939 byte media**;
  checksum/size bytes cả 6 file đúng raw và Drive. Không gọi inference hoặc STT thật.
- Bundle local: `data/normalized/drive-input-check-20261211-b5347a9d/` có
  `multimodal.jsonl`, `prepared.jsonl`, `provenance.jsonl`, `report.json`.
  Raw snapshot/media tại `data/raw/drive-input-check-20261211-b5347a9d/`.
  Cả 3 request qua validator/preparation V2 với `[image,text]`, không có transcript/OCR.
- Policy bridge riêng cho batch: giữ original request và duration trong provenance,
  bỏ duration khỏi request tương thích, chỉ map Drive URI sang file local sau khi
  bytes/checksum đúng. Giữ content/media ID, source revision/timestamps và raw.
  Script kiểm tra/chuẩn bị ở `.local/drive_input_audit.py`, `.local/prepare_drive_batch.py`,
  `.local/verify_drive_batch.py`; đây là tiện ích local, **chưa phải CLI nhập Drive được
  tích hợp/đóng gói**. Chưa sửa code crawler/main để xử lý field này tổng quát.
- Kiểm chứng batch: 3 validator/preparation đạt và 3 STT dry-run đạt với key rỗng,
  không gọi provider/tạo transcript. Dry-run kiểm tra URI/root/extension/size/checksum,
  không đánh giá codec, WER hay chất lượng classifier. Không chạy lại toàn bộ pytest
  hoặc stack vì không thay code sản phẩm. Report có checksum artifact và dry-run checks.
- Theo index upload local có 1.699 file video Drive ready riêng biệt, 1.414 không quá
  24 MB và 285 vượt giới hạn; đây là thống kê size cached, chưa verify toàn bộ remote.
  Còn lại: tích hợp bridge duration/Drive có provenance thành CLI chính thức nếu được
  yêu cầu, xử lý Facebook thiếu metadata, video lớn và STT thật trong phạm vi được phép.

### Taxonomy tự mở rộng — 11/12/2026

- Người dùng yêu cầu **AI tự thêm và kích hoạt nhánh, không duyệt từng lần**. Đây là
  phạm vi bổ sung của người dùng, chưa được giảng viên xác nhận. Không đổi trạng thái
  draft/approval của cây gốc hoặc coi node/nhãn tự sinh là ground truth.
- Có `projects/kol_content_intelligence/src/kol/taxonomy_evolution.py`, SQLite registry riêng tại
  `data/taxonomy-runtime/state.sqlite3` (gitignore/Dockerignore), snapshot bất biến,
  active pointer, proposal/model/prompt provenance và audit. Hai mirror draft giữ nguyên.
- Service V2 `8002 /v2/analyze` tự gom collected `out_of_taxonomy`: mặc định ít nhất
  3 content, 2 tài khoản creator nguồn; loại synthetic, replay trùng và text trùng chính xác.
  Một lượt model đề xuất node có quote, guard kiểm tra cấu trúc/evidence, lượt riêng
  cùng model review ngữ nghĩa. Đạt thì tự kích hoạt version `auto-<hash>` có status
  `experimental_auto`, approval pending. Chỉ thêm con của node có sẵn, không thêm cấp 1,
  đổi cha/xóa/gộp; tối đa depth 4 và 32 node mới trên nhánh phiên bản hiện hành.
- Request tiếp theo dùng cây mới; request kích hoạt vẫn giữ analysis/version cũ.
  Chưa backfill/reclassify lịch sử tự động, chưa Kafka/sink/profile V2. Gửi lại bài qua
  analyze để phân loại lại nếu cần; không cộng kết quả cũ/mới vào profile.
- Có `GET /v2/taxonomy?version=...`, `/v2/taxonomy/evolution`,
  `POST /v2/taxonomy/rollback` (đổi pointer và pause bền vững), `/v2/taxonomy/resume`.
  Historical validation và HTTP client resolve đúng snapshot theo version, không làm
  đổi cây của API/V1/process khác. Script `start-ai-service.ps1` bật auto mặc định;
  `-DisableAutoExpansion` tắt. Factory chạy trực tiếp cần `TAXONOMY_AUTO_EXPAND=1`.
- Mỗi request thêm tối đa 2 lượt Ollama, không retry; SQLite reservation chặn trùng
  batch, lỗi mở rộng không thay kết quả phân loại thành công. Client CLI timeout
  mặc định tăng lên 1.000 giây. Xem [policy/vận hành](18-automatic-taxonomy.md).
- Kiểm chứng lượt này: **107 pytest passed, 3 PostgreSQL tests skipped**, Ruff
  check/format đạt. 11 test mới bao phủ activate/inference mới, historical client và
  validation, rollback/restart/pause, lỗi/rejection/quote sai, duplicate/creator/synthetic,
  giới hạn budget, stale support và reservation đồng thời. Đây là mock, chưa kiểm chứng
  chất lượng nhánh bằng model thật. Không chạy lại Docker/PostgreSQL hoặc gọi Groq.
- Đã bật service local 8002 và Ollama local 11434 bằng process background ẩn;
  HTTP health/capabilities/taxonomy/evolution và `/ready` đạt, auto enabled, base
  `draft-0.2` có 280 node, 0 pending/0 history. Không gọi inference hoặc tạo node giả.
  Log mới: `.local/logs/ai-taxonomy.*.log`, `.local/logs/ollama-taxonomy.*.log`.
  Các process không tự khởi động lại sau reboot.
- Còn lại: đánh giá độ đúng/ổn định node trên dữ liệu thật, semantic clustering và
  phát hiện cross-post/cắt lại; tinh chỉnh policy bằng dữ liệu đã duyệt; backfill V2.
  Lượt review cùng model có thể đồng thuận sai; guard không bảo đảm ngữ nghĩa. Đánh
  giá test khóa cần cố định cây hoặc tách riêng thí nghiệm evolution, tránh rò rỉ test.

### Cập nhật STT Groq — 11/12/2026

- Người dùng chọn **Groq Whisper**. Có `projects/kol_content_intelligence/src/kol/stt.py`, adapter multipart
  `/audio/transcriptions`, mặc định `whisper-large-v3-turbo`, language hint `vi`.
  Không dùng key annotation hoặc tự sửa cấu hình hệ thống.
- API `POST /v2/transcribe` trên service AI riêng 8002; CLI `python -m kol.stt` có
  dry-run, limit mặc định 1 và output V2. `/v2/analyze` không tự gọi STT. Xem
  [hướng dẫn STT](17-speech-to-text.md), cấu hình mẫu `.env.stt.example`.
- Đã tạo `.env.stt` local key trống nếu file chưa tồn tại; process env ưu tiên file.
  Key/config đọc từ nguồn local dành riêng STT, không in key vào log/artifact.
- Chỉ nhận video ready **MP4/WebM/MPEG local trong STT_MEDIA_ROOT**, checksum đúng,
  tối đa 24.000.000 byte. Upload nguyên video nên source/upload checksum bằng nhau;
  không đổi audio ID/hash thành video. Giữ bài gốc, revision/timestamps và media khác.
- Cache `data/extractions/stt/` theo content/revision/media/hash/provider/model/language/
  adapter; lock chặn gọi trùng, không tự retry lỗi mạng/429/5xx. Ghép transcript vào
  request V2 tạo input version mới; không ghi DB/publish Kafka hoặc sửa raw.
- Kiểm chứng **96 pytest passed, 3 PostgreSQL tests skipped**, Ruff check/format đạt;
  có 27 test mới mock Groq, multipart/checksum, nhiều media, cache, dry-run CLI,
  lỗi/không retry, secret không vào artifact và request trùng đồng thời.
- Đã restart service local 8002 bằng code mới; capabilities báo Groq Whisper,
  `configured=false` (key trống). HTTP smoke bằng fixture synthetic pending nhận
  409 như thiết kế; không gọi Groq hoặc tạo transcript. Log service tại
  `.local/logs/ai-stt.stdout.log` và `.local/logs/ai-stt.stderr.log`.
- **Chưa gọi Groq thật**, chưa có transcript thật hoặc đánh giá STT. Cần key và video
  đã tải hợp lệ để kiểm tra thực tế. Chưa tách/chia audio, tải Drive/remote, STT worker
  Kafka/Airflow hoặc sink/profile V2. Tool crawler bên ngoài không bị sửa.

### Cập nhật Served AI — 10/12/2026

- Người dùng chọn hệ thống gọi AI service qua API; service dùng Ollama, trước mắt chạy
  trên máy Windows hiện tại (khoảng 16 GB RAM, Intel Iris Xe). Cấu hình baseline CPU
  `llama3.2:3b`, chỉ text/transcript/OCR. Mục tiêu đa phương thức chưa hoàn tất.
- Có `projects/kol_content_intelligence/src/kol/ollama_service.py`, endpoint `POST /v2/analyze`, `/health`, `/ready`,
  capabilities riêng; client HTTP/CLI `kol.inference_client`, fixture text tổng hợp,
  scripts khởi động và [hướng dẫn vận hành](16-ollama-served-ai.md).
- Service mới ở cổng **8002**, Ollama **11434**. Model digest/prompt/policy/tham số
  nằm trong version kết quả; kiểm tra input version, đường dẫn và modalities. Ảnh
  không được gửi tới model và được báo omitted; không có text thì abstain. Output
  model chưa được người duyệt xác nhận, không phải ground truth.
- API/service V1 cũ vẫn giữ nguyên. Chưa nối worker/Kafka/sink/profile V2; **không đổi
  `AI_SERVICE_URL` của worker V1 sang service mới**, không gửi V2 vào replay V1.
- Kiểm chứng local: **69 pytest passed, 3 PostgreSQL tests skipped**, Ruff check/format đạt.
  Trong đó 24 test mới dùng mock HTTP cho client/service/backend, lỗi model, timeout,
  thiếu modality, giới hạn input/context và version. Runtime yêu cầu Ollama 0.40.21+
  để dùng `truncate=false`, `shift=false`; context mặc định 8K nhằm giảm RAM.
- Đã cài Ollama 0.40.21 CPU portable dưới `.local/ollama/`, model dưới
  `.local/ollama-models/` (gitignore). Service chạy background local; logs ở
  `.local/logs/`. Không tự chạy lại sau reboot; dùng scripts trong docs 16.
- Lượt thật đầu tiên: client → service → Ollama → validator thành công sau **136,4 giây**
  ở context 32K, nhưng **gán sai** bài mẫu tẩy trang sang nhánh điện thoại Android.
  Artifact `data/experiments/ollama-local-smoke-20261210.jsonl` là synthetic/pending,
  không dùng làm ground truth hoặc minh chứng chất lượng. Mặc định sau đó giảm xuống
  context 8K và tắt truncation. Lượt cuối cấu hình 8K cũng trả HTTP 200 sau **130,62 giây**,
  giữ cùng nhãn sai; log runner ghi 5.694 prompt tokens, `truncated=0`. Artifact cuối:
  `data/experiments/ollama-local-smoke-8k-20261210.jsonl`; report hai lượt ở
  `data/experiments/ollama-local-smoke-report-20261210.json`. `/ready` đạt sau kiểm tra.
- Còn lại: đánh giá tiếng Việt/phân cấp và text ablation trên nhãn đã duyệt; xử lý ảnh,
  transcript dài/STT/OCR, V2 envelope/worker/sink/profile/dashboard và benchmark CPU.

Các mốc tool/pilot và kiểm chứng 25–30/11 bên dưới được giữ nguyên theo ngày ghi nhận.

## 1. Dự án giải quyết việc gì?

Dynamic KOL/KOC Content Intelligence là đồ án **SE363 — Phát triển ứng dụng trên nền tảng dữ liệu lớn**. Hệ thống thu nội dung KOL/KOC, phân loại từng bài/video vào cây chủ đề, rồi tổng hợp phân bố chủ đề theo KOL và thời gian, truy vết được bài nguồn.

Ngày 25/11/2026, nhóm xác nhận giảng viên giới hạn AI vào **phân loại chủ đề phân cấp**. ABSA, sentiment, brand extraction như tác vụ riêng đã bỏ khỏi mục tiêu. Code cũ vẫn còn những chức năng này để giữ prototype hoạt động; không xem chúng là phạm vi nghiệm thu hiện hành.

Đầu vào mục tiêu cập nhật 29/11/2026:

- Video YouTube/TikTok: title/description/caption, transcript từ STT ngoài và một thumbnail/ảnh bìa.
- Post Facebook/Instagram: text/caption, ảnh đính kèm; từng video đính kèm bổ sung transcript/thumbnail.
- Một bài gốc là một đơn vị dù có nhiều media. Không phân tích chuỗi frame/keyframe.
- OCR là nguồn chữ bổ trợ, không thay image encoder. Không bắt mọi bài có đủ modality; phải ghi nguồn thiếu và trạng thái xử lý.
- Bình luận/engagement không phải đầu vào bắt buộc để phân loại bài. Không dùng danh tính KOL thay cho nội dung để suy nhãn.

## 2. Hai codebase cần phân biệt

| Codebase | Vị trí trên máy hiện tại | Vai trò |
| --- | --- | --- |
| Main repo | `D:\Data\Project\dynamic-KOL-KOC-content-intelligence` | Streaming, hợp đồng V1/V2, taxonomy, API/profile/dashboard |
| Tool crawler | `D:\Data\Project\tool\crawl-data-for-se363` | Thu dữ liệu/media, normalize, xuất tương thích V2 và đề xuất nhãn qua API |

Tool nằm ngoài main repo, không tự được clone/phân phối cùng main. Tại thời điểm triển khai tool, thư mục tool chưa phải Git repository. Credential và dữ liệu local không được lưu trong tài liệu này.

Các tài liệu main nói “chưa có collector TikTok/Facebook/Instagram” mô tả **code tích hợp trong main**. Tool bên ngoài đã có adapter, nhưng chưa nối chúng vào streaming V2 của main. `/v2/capabilities` cũng chỉ phản ánh main.

## 3. Trạng thái main repo

| Phần | Đã có | Chưa có/giới hạn |
| --- | --- | --- |
| Hạ tầng | Docker Compose, Kafka, Spark Structured Streaming, PostgreSQL, FastAPI, Airflow | Cấu hình local, chưa benchmark scale/HA |
| Runtime V1 | Replay → Kafka → Spark → AI request → worker → AI service → result → Spark → PostgreSQL → API/dashboard | AI là luật cố định `rules-v1`, nhãn phẳng/brand/opinion cũ |
| Lưu trữ V1 | Lịch sử event, current pointer, analysis theo model; idempotent DB sink, raw archive Parquet, checkpoint | Profile tổng hợp lúc query; chưa materialized aggregate/window/watermark nghiên cứu |
| Airflow | DAG V1 và DAG V2 nhập Drive/chờ profile | V2 chưa chạy scheduler thật, không có training workflow |
| Hợp đồng V2 | Content/media/extraction, duration, prepare/hash/version, validation, envelope riêng | Không phải schema raw đầy đủ của crawler; giữ provenance/quarantine |
| API V2 | Contract API và `/v2/pipeline/*` cho queue/import/profile/history/reprocess | Shared capabilities chỉ phản ánh router contract; runtime capabilities ở pipeline |
| Served AI Ollama | Text/vision/OCR/chunking, service 8002, worker và sink/profile V2 | Chưa dataset đánh giá chất lượng; CPU chậm và có giới hạn input |
| Taxonomy tự mở rộng | Registry, guard/review/activation/rollback; worker reprocess theo release | Chưa giảng viên duyệt hoặc đo chất lượng nhánh/semantic clustering |
| STT Groq | Direct API/CLI và FFmpeg segmentation, cache/provenance, worker V2 | Key trống, chưa gọi Groq thật; có giới hạn source/video |
| Tích hợp V2 | Drive CLI/API, media worker, Kafka/Spark/PostgreSQL/profile/dashboard | Chưa xử lý toàn kho, DAG V2 chưa chạy thật |
| Model/dataset | Kế hoạch đánh giá, cây draft, pilot metadata; adapter inference Ollama pretrained text | Chưa dataset nhãn chuẩn/split khóa, chưa huấn luyện/fine-tune hoặc điểm F1 |

`ContentRecord` là bản ghi nội dung. `ContentEnvelope` trong `kol.v2_events` bổ sung
run/mode/ingested time cho topic/checkpoint V2. Reader `kol.replay` tiếp tục từ chối V2.

## 4. Taxonomy và dữ liệu đã có

Taxonomy hiện hành để thử cấu trúc là `kol-content-topics`, version **`draft-0.2`**:

- 16 lĩnh vực cấp 1; 279 node chủ đề, 196 lá; tối đa 4 tầng. Có 280 node nếu tính root kỹ thuật.
- Chưa được giảng viên duyệt. Đa nhãn và cho dừng tại cha là chính sách đề xuất.
- File gốc `data/taxonomies/kol-topics-draft-v0.2.json`; mirror đóng gói ở `projects/kol_content_intelligence/src/kol/taxonomies/kol-topics-draft-v0.2.json`. Test kiểm tra hai file giống nhau.
- Không tự coi đủ dữ liệu cho mọi lá; có thể chọn phạm vi thực nghiệm hẹp hơn với version/chính sách riêng đã xác định.

Pilot main ngày 29/11/2026 có **206 video metadata** từ Vật Vờ Studio, Call Me Duy và Khoai Lang Thang, tại `data/raw/youtube-pilot-01/` trên máy hiện tại (gitignore). Đã audit, khảo sát 36 ca ranh giới; annotations vẫn unlabeled, chưa ground truth. Có 59 video không có mô tả. Không gán nhãn theo tên kênh; chú ý footer lặp và video tổng hợp/cắt lại gây rò rỉ split.

`data/raw/youtube-v2-check-01/` của main là thử sidecar video/thumbnail reference, không phải media đã tải hoặc STT thật. Fixture V2 trong `data/samples/` là dữ liệu tổng hợp, không dùng chứng minh chất lượng classifier.

## 5. Tool crawler: luồng và trạng thái

Luồng hiện được thống nhất là **các lệnh riêng**, không gán nhãn tự động khi cào:

```text
crawl/collect → normalize → export-project → annotate
             → người duyệt → tạo dataset/split → train/evaluate (chưa triển khai)
```

| Lệnh | Chức năng |
| --- | --- |
| `crawl` / `collect` | Thu metadata, tùy chọn tải media; discovery kênh/profile và resume theo tool |
| `normalize` | Ghép content với artifact STT/OCR bên ngoài theo media ID/checksum; chưa có artifact thì extractions rỗng |
| `export-project` | Chạy validator thật của main, tạo `multimodal.jsonl`, `quarantine.jsonl`, `provenance.jsonl`, `report.json` |
| `annotate` | Gọi API Claude Messages-compatible để đề xuất nhãn; có dry-run, limit, request cap, retry, cache/resume, ảnh local checksum |

Không có STT/OCR thật được tự chạy bởi các lệnh này. `annotate` không gửi audio/video bytes; nó dùng text/transcript/OCR đã chuẩn bị và ảnh local khi bật `--include-images`.

Raw của tool rộng hơn schema main: cho phép creator/time null, collection warnings, audio/audio_track và metadata Drive. Adapter export xử lý như sau:

- Thiếu `creator_id`/`published_at` bắt buộc: quarantine, không điền giả.
- Warnings, Drive fields, audio tracks giữ trong provenance; bỏ các trường không được main nhận khỏi request tương thích.
- Transcript gắn audio track giữ trong provenance; không tự đổi media ID/checksum sang video.
- Media Drive chưa resolve chuyển pending trong bản export. Không tự tải Drive; muốn dùng ảnh cần materialize và kiểm tra checksum/URI.
- Nhiều provider/model cùng media/kind: cần policy chọn đúng một kết quả hiện hành.
- Có storage URI prefix mapping; mapping không tự mount Docker hoặc chứng minh file đọc được.

Đã thử export 22 bản ghi qua các batch local/cache: 14 được nhận, 8 Facebook thiếu creator/time vào quarantine. Đây là số bản ghi qua batch, có thể trùng nội dung; không phải 14 content duy nhất hay dataset đa phương thức hoàn chỉnh. Bundle local: `data/exports/project-v2-check-1b26cf02/` trong tool. Mẫu CLI: `data/exports/cli-project-v2-check-01/multimodal.jsonl`.

Tài liệu chi tiết **trong tool**: `README.md`, `docs/advanced.md`, `docs/project-integration.md`, `docs/claude-annotation.md`, `docs/google-drive.md`. Module mới liên quan: `se363_crawler/project_export.py`, `se363_crawler/annotation.py`, `se363_crawler/cli.py`.

## 6. API gán nhãn đã kiểm chứng

Người dùng có key từ shop, đã tự điền trong `.env.claude` **của tool**. Key không được ghi ở main/context. Tool không cần Claude Code, VS Code extension, OpenClaw hoặc thay đổi hệ thống.

Cấu hình gateway đã thử thành công ngày 30/11/2026:

```dotenv
ANTHROPIC_BASE_URL=https://1gw.gwai.cloud
ANNOTATION_MODEL=claude-sonnet-4-6
ANTHROPIC_AUTH_MODE=x-api-key
ANTHROPIC_USER_AGENT=curl/8.7.1
ANTHROPIC_API_VERSION=2023-06-01
```

Endpoint `POST /v1/messages`. Key có thể vẫn nằm ở `ANTHROPIC_AUTH_TOKEN`; khi chọn rõ x-api-key, tool dùng API_KEY trước rồi fallback AUTH_TOKEN để đặt header x-api-key. Không in key hoặc đọc toàn bộ file credential khi kiểm tra. Biến môi trường process có thể override file local.

Cấu hình trước đó Bearer + `claude-sonnet-5-5` gặp HTTP 403. Đã đổi đồng thời auth, User-Agent và model theo hướng dẫn shop; chưa tách thử từng biến nên không quy nguyên nhân 403 cho riêng yếu tố nào. Tên model gateway báo không tự chứng minh backend thực tế.

Hai request thật đã thành công, mỗi phép thử giới hạn 1 request và không retry:

1. Text nhỏ trả “OK”; gateway báo 47 input tokens, 5 output tokens.
2. Gửi text + thumbnail của một mẫu YouTube, tạo 1 proposal, 0 lỗi; qua validator V2. Model trả `health → health.general_health`, khai báo `used_modalities=[text]` dù đã gửi ảnh. Đây chưa phải nhãn được người duyệt xác nhận.

Artifact phép thử thứ hai trong tool: `data/annotations/claude-gateway-fixed-20261130-115614/`. `proposals.jsonl` chứa nhãn đề xuất; `manifest.json` ghi 14.196 input tokens và 396 output tokens do gateway báo. Prompt hiện gửi toàn bộ cây nên cần khảo sát chi phí trước khi mở rộng; chưa có giá tiền được xác minh.

Proposal có `label_origin=llm_proposal`, `review_status=pending`, input/model/taxonomy/prompt version, bằng chứng và modality. Validator xác nhận cấu trúc/tham chiếu, không xác nhận nhãn đúng hoặc model sử dụng ảnh hiệu quả. Chưa chạy gán nhãn hàng loạt, duyệt nhãn, tạo training set hoặc train model trong phiên này.

## 7. Bản đồ code main

| File/module | Vai trò |
| --- | --- |
| `models.py`, `replay.py`, `broker.py` | Event V1, fingerprint, producer/replay |
| `streaming.py`, `worker.py`, `ai.py` | Hai query Spark V1, retry/DLQ, baseline luật |
| `db.py`, `sql/001_initial.sql`, `profiles.py`, `api.py` | Migration/lưu V1, current event, profile/API |
| `static/index.html` | Dashboard V1, còn brand/opinion |
| `multimodal.py`, `taxonomy.py`, `contracts_api.py` | Schema/preparation/validation V2, cây đóng gói |
| `ollama_service.py`, `inference_client.py` | Served AI V2 qua HTTP/Ollama text, chưa lưu DB/publish Kafka |
| `stt.py` | API/CLI Groq Whisper cho video local, cache/provenance và ghép transcript V2 |
| `pilot.py`, `collector_adapters.py` | Pilot YouTube metadata và sidecar reference |
| `orchestration.py`, `dags/kol_replay_pipeline.py` | Workflow replay/sensor V1 |

Đường dẫn module trong bảng là tương đối với `projects/kol_content_intelligence/src/kol/`, trừ `dags/`.

## 8. Kiểm chứng và cách chạy

Các kết quả dưới đây là lần kiểm tra đã quan sát trước bản bàn giao, **không phải vừa chạy lại trong lượt chỉ sửa tài liệu này**:

| Phạm vi | Kết quả gần nhất |
| --- | --- |
| Main repo, 30/11/2026 | 45 pytest passed, 3 PostgreSQL tests skipped vì không bật RUN_DB_TESTS; Ruff lint/format đạt |
| Tool, 30/11/2026 | 81 unittest đạt khi bật SE363_PROJECT_ROOT; Ruff kiểm tra import/cú pháp các file thay đổi đạt |
| Main Docker/Airflow | Có minh chứng chạy từ 25/11 trong docs 09/10; chưa chạy lại toàn stack trong các lượt cập nhật tool |
| Chất lượng AI/hiệu năng đa phương thức | Chưa có đánh giá F1, benchmark hoặc ablation |

Main repo, PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
```

Tool, PowerShell, chạy từ thư mục tool:

```powershell
$env:SE363_PROJECT_ROOT = 'D:\Data\Project\dynamic-KOL-KOC-content-intelligence'
.\.venv-win\Scripts\python.exe -m unittest discover -s tests -v
Remove-Item Env:SE363_PROJECT_ROOT
```

Test tích hợp validator skip nếu không đặt biến. Chỉ bật `RUN_DB_TESTS=1` hoặc chạy `scripts/smoke.py` khi PostgreSQL/stack đã sẵn sàng; xem docs 09. Khởi động main bằng `docker compose up -d --build`, replay V1 bằng `docker compose run --rm replay`; dashboard/API tại localhost:8000, AI 8001, Airflow 8080. Không tự khởi động stack/cào hàng loạt/gọi API chỉ để đọc hiểu dự án.

## 9. Bước tiếp theo và quyết định còn mở

Đây là thứ tự đề xuất, **không phải lệnh chạy ngay hoặc ủy quyền gọi API hàng loạt**:

1. Chốt phạm vi taxonomy/codebook và chính sách đa nhãn/node cha với nhóm/giảng viên; chọn các nhánh đủ dữ liệu cho thực nghiệm đầu tiên.
2. Thu nhiều creator mỗi miền, audit độ phủ/media/metadata, bổ sung cơ chế xử lý Facebook thiếu thông tin. Danh sách creator đã được gợi ý trong chat, chưa có bằng chứng đã cào hàng loạt từ danh sách đó.
3. Nối STT/OCR thật và provenance audio/video; thống nhất schema main/tool cho audio tracks, metadata thiếu và storage. Giữ đúng ranh giới một bài gốc.
4. Gán nhãn thử nhỏ bằng API, người kiểm tra mẫu ngẫu nhiên/ca khó, đo lỗi và chi phí trước khi mở rộng. Chưa dùng confidence do model tự khai báo như xác suất đã hiệu chuẩn.
5. Quản lý nhãn đã duyệt riêng; nhóm cross-post/cắt lại/tổng hợp, khóa train/dev/test và test có người phân xử; có creator holdout khi đánh giá sang creator mới.
6. Huấn luyện baseline text/transcript, sau đó image/fusion và classifier cây; ablation cùng split/test. Không suy đủ dữ liệu từ tổng số video hoặc thành công API.
7. Tích hợp media worker, envelope/sink V2 canonical, API/profile/dashboard/Airflow với version/idempotency; đo tải, dữ liệu muộn và phục hồi.

Còn mở: cây chính thức, chính sách nhãn được duyệt, nguồn truy cập media từng nền tảng, STT/OCR provider, backbone/loss/fusion, quy mô dataset, nhân sự/tài nguyên và ngưỡng nghiệm thu AI/hệ thống. Không tự biến các mốc đề xuất thành yêu cầu của giảng viên.

## 10. Tài liệu đọc tiếp và prompt bàn giao

- [Phạm vi](01-project-proposal.md), [yêu cầu](02-requirements.md), [kiến trúc](03-architecture.md).
- [Dữ liệu](04-data-plan.md), [thiết kế AI](05-ai-design.md), [đánh giá](06-evaluation-plan.md).
- [Roadmap](07-roadmap.md), [quyết định](08-decisions-and-risks.md), [vận hành](09-development.md), [Airflow](10-airflow.md).
- [Pilot](12-youtube-pilot.md), [khảo sát](13-pilot-findings.md), [taxonomy v0.2](14-topic-taxonomy-v0.2.md), [V2 đa phương thức](15-multimodal-system.md).
- [Served AI Ollama](16-ollama-served-ai.md): quyết định 10/12, service/client V2, cách chạy CPU local và giới hạn.
- [STT Groq](17-speech-to-text.md): quyết định 11/12, API/CLI, key local, cache và giới hạn video upload.

Prompt dùng cho chat/agent mới:

> Đọc AGENTS.md và docs/PROJECT_CONTEXT.md trước. Đối chiếu code/artifact liên quan để xác nhận trạng thái hiện tại, phân biệt main repo với tool crawler bên ngoài và V1 với V2. Sau đó thực hiện yêu cầu sau: [ghi công việc cụ thể]. Không giả định các bước đề xuất trong context đã được triển khai hoặc được phép chạy ngay.

Khi cập nhật bản bàn giao: đổi ngày, ghi rõ bằng chứng mới và việc còn lại; không chép key hoặc nội dung nhạy cảm vào đây.
