# Dashboard: tổng quan, creator và vận hành

Dashboard `/` có bốn mục, đổi bằng sidebar hoặc hash URL:

Giao diện dùng chung `static/ui.css` qua route `/assets/ui.css` để đồng bộ màu,
kiểu chữ, bảng, form, dialog và trạng thái focus. Streaming và Prototype V1
có khung điều hướng cùng phong cách. Nhánh bình luận vẫn theo cờ bật/tắt hiện hành.
Tổng quan ưu tiên tiến độ bài. Vận hành ưu tiên nguồn theo dõi; lịch sử
xử lý, phạm vi và phân loại lại nằm trong mục mở rộng. Bookmark processing tự mở mục này.

| Mục | Nội dung |
| --- | --- |
| `#overview` | Hoạt động hiện tại, bài hoàn tất/đang phân tích/đang chờ, kết quả gần đây, dữ liệu cần kiểm tra, lượt thu thập tiếp theo |
| `#creators` | Danh sách creator và tiến độ; chọn thẻ để tới hồ sơ, biểu đồ, cây chủ đề và bài gốc |
| `#comments` | Lọc bình luận theo creator, xem phản ứng, trích dẫn, tiến độ thu mẫu và ngân sách API. Link cũ `/comments` chuyển đến đây, giữ bộ lọc creator. |
| `#operations` | Lịch nguồn, tạm dừng/tiếp tục, xóa theo dõi, chi tiết thu thập, lịch sử job và phân loại lại theo phiên |

Liên kết **Xem chi tiết vận hành** trong **Cần lưu ý** mở thẳng bảng
**Bài cần kiểm tra**. Bảng dùng cùng phạm vi toàn hệ thống với số bài lỗi và
cần rà soát ở Tổng quan, mỗi bài hiện hành một dòng. Mỗi dòng có **Xem chi tiết**
để mở đúng lượt xử lý và **Phân loại lại** để xếp hàng riêng bài đó với cấu hình
của lượt trước. Cần xác nhận trước khi gửi yêu cầu. Bảng lịch sử theo hồ sơ nằm
ở mục riêng bên dưới.

Nút **Phân loại lại tất cả** xác nhận số bài lỗi và cần rà soát trên mọi trang,
rồi xếp hàng theo từng đợt. Mỗi bài dùng cấu hình của lượt trước. Bài đổi trạng
thái từ lúc xác nhận sẽ được bỏ qua. Giữ trang mở trong lúc xếp hàng để gửi đủ
các đợt và nhận số bài đã xếp hàng.

Trong chi tiết của bài đang lỗi hoặc cần rà soát, **Gán chủ đề thủ công** cho
phép nhập tên người gán và chọn chủ đề cấp 1, rồi chọn lần lượt các cấp con
trong cây hiện hành. Có thể dừng ở bất kỳ cấp nào. Dùng **Thêm nhánh đã chọn**
để gán thêm nhánh khác cho cùng bài. Tên người gán do người dùng tự khai báo. Khi lưu, nhãn người gán trở
thành kết quả hiện hành theo phiên bản Gán thủ công; hồ sơ giữ riêng thống kê
của phiên bản này. Lịch sử giữ lượt tự động và ghi người gán, thời điểm, revision
nguồn và phiên bản cây. Lượt tự phân loại lại khi model hoặc cây đổi bảo toàn
kết quả thủ công hiện hành. Với bài lỗi, người gán có thể mở bài nguồn để xem
trực tiếp trước khi quyết định chủ đề.

Tổng quan gom bốn chỉ số vào một dải; mở **Lịch thu thập và tiến độ từng bước** để xem từng khâu.
Danh sách Creator theo dõi ẩn hồ sơ của tài khoản đã xóa nguồn theo dõi.
Hồ sơ lịch sử vẫn mở được bằng liên kết trực tiếp. Hồ sơ gộp vẫn xuất hiện
nếu còn tài khoản đủ điều kiện hiển thị.

Thẻ creator và đầu hồ sơ hiển thị tên công khai cùng ảnh đại diện lấy từ hồ sơ
nguồn đã đối chiếu theo ID tài khoản. Khi nguồn thiếu tên, hiển thị tên tài khoản
đã biết. Khi ảnh chưa có hoặc tải lỗi, hiển thị chữ viết tắt. Việc xem dashboard
dùng ảnh CDN từ hồ sơ đã lưu, không kích hoạt lượt thu bài.

Trang Creator có danh sách chọn bên trái và hồ sơ bên phải trên desktop.
Hồ sơ chia ba tab Tổng quan / Bài đăng / Cây chủ đề, hỗ trợ phím mũi tên/Home/End.
Chọn creator khác về tab Tổng quan; bấm chủ đề trong tóm tắt hoặc cây chuyển sang
tab Bài đăng với bộ lọc nhánh. Bộ lọc thời gian có nút riêng ở đầu hồ sơ;
phạm vi, phiên bản và biểu đồ mặc định thu gọn. Màn hình nhỏ xếp danh sách
creator lên trên hồ sơ, giới hạn chiều cao danh sách để giữ nội dung dễ tiếp cận.
Trang kiểm thử riêng `/simulation` dùng để phát lại bài từ Drive, đặt nhịp gửi,
chọn STT/OCR và điều khiển phiên. Mở trang bằng địa chỉ trực tiếp khi kiểm thử.
Xem [cơ chế và giới hạn replay](23-streaming-handoff.md).
Khung **Hoạt động xử lý** cập nhật mỗi 5 giây khi mở Tổng quan. Ba tab dùng cùng
một vùng danh sách và hiển thị tối đa 4 bài mỗi trang. **Đang xử lý** cho biết bài
đang phân tích hoặc lưu, **Hàng đợi** hiển thị bài chờ với thời gian chờ, **Kết quả
mới** hiển thị bài đã hoàn tất hoặc lỗi. API cung cấp tối đa 20 bài hoạt động và
6 kết quả gần đây, mỗi bài gốc một mục. Nhịp làm mới giữ tab đã chọn. Mất kết nối
đánh dấu dữ liệu cũ. Thông báo hoàn tất theo dõi các bài chuyển trạng thái.
Trang bình luận hiển thị ba chỉ số theo creator và danh sách bình luận dạng thẻ, lọc riêng theo bài.
Danh sách nội dung có nút Bình luận mở chi tiết bài. Ngay dưới nội dung bài là mẫu bình luận
của đúng content_key, kèm số đã thu và số có kết quả. Mục tổng hợp nhóm các thẻ theo tiêu đề bài nguồn.
Mỗi lần hiển thị thêm 10 bình luận có kết quả. Thẻ ghi trạng thái tiếng Việt, đối tượng, khía cạnh, sắc thái và trích dẫn.
Chi tiết model ở trong từng thẻ; tiến độ theo bài, bảng tổng hợp theo phiên bản và ngân sách API mở theo nhu cầu.

Phiên nhập, bộ lọc phạm vi và phiên bản model/taxonomy nằm trong các mục mở rộng.
Tab **Tổng quan** hiển thị trực tiếp mục **Tổng quan nội dung creator**, tính từ bài
hiện hành của profile trong cùng taxonomy/model đang chọn. Biểu đồ tròn chia tỷ trọng
theo tổng lượt gán chủ đề cấp 1, với tối đa ba chủ đề nổi bật và một lát gộp các chủ đề
còn lại nếu có. Mỗi bài được tính một lượt cho mỗi nhóm cấp 1 của bài. Bấm tên một
chủ đề nổi bật để lọc danh sách bài theo nhóm.
Phần thay đổi so sánh hai cửa sổ 30 ngày liên tiếp, chốt tại ngày đăng mới nhất
trong dữ liệu của phiên bản và bộ lọc thời gian đang xem (UTC+7). Hiển thị tối đa
ba chủ đề tăng nhiều nhất và ba chủ đề giảm nhiều nhất theo điểm phần trăm, kèm
số bài thuộc chủ đề và số bài có nhãn từng kỳ. Một kỳ không có bài có nhãn
thì báo chưa đủ dữ liệu để so sánh. Các bài review/thiếu dữ liệu không đóng góp chủ đề.
Tóm tắt độc lập với bộ lọc nhánh đang mở nhưng vẫn theo bộ lọc ngày và phiên bản.
Không gọi model để tạo phần tóm tắt.

Phía trên các tab hồ sơ, mục **Tỷ trọng chủ đề theo tháng**
hiển thị nhóm cấp 1 đang chọn theo tháng đăng, giờ Việt Nam. Mỗi hàng có tỷ
trọng, số bài có chủ đề, số bài có nhãn và tổng số bài đã xử lý của tháng
trong phiên bản đang xem. Mỗi bài đóng góp tối đa một lần cho mỗi chủ đề.
Chênh lệch hiện cạnh tỷ trọng của tháng đang xem, tính theo điểm phần trăm khi cả tháng đó và tháng liền trước có
bài được gán nhãn. Bấm hàng có bài thuộc chủ đề để xem các liên kết nguồn.
Biểu đồ dùng cùng bộ lọc ngày, model và taxonomy với hồ sơ và cập nhật theo
chu kỳ làm mới dashboard.

Chi tiết media/lỗi nguồn của từng lượt thu cũng mặc định thu gọn. Bài có nhiều
chủ đề hiển thị ba nhãn đầu, nút `+N chủ đề` mở chi tiết đầy đủ; không sửa nhãn.
Trang streaming `/streaming`, API và prototype V1 vẫn truy cập từ Vận hành.
Bookmark cũ `#topics`, `#source`, `#processing` được chuyển tới mục chứa nội dung.

Danh sách bài trong hồ sơ và hoạt động gần đây có ảnh đại diện. Bấm vùng ảnh/
tiêu đề mở **link bài gốc trong tab mới**; nút **Phân tích** và nút thêm chủ đề mở
chi tiết nội bộ. Bấm nhãn trong cột **Chủ đề / Kết quả** để xem đầy đủ đường dẫn
từ chủ đề cấp 1 đến nhánh được gán. Nếu danh sách đang lọc theo phiên bản cũ, cửa
sổ mở đúng lượt đó trong lịch sử. Ưu tiên thumbnail có sẵn của video, nếu là bài ảnh thì lấy ảnh
attachment đầu theo position. Không tạo keyframe hoặc đếm ảnh thành bài riêng.
Ảnh thiếu/lỗi dùng khung “Chưa có ảnh”, link gốc vẫn dùng bình thường.

Ảnh đi qua `/v2/pipeline/jobs/{job_id}/thumbnail?sha256=...`. Ảnh lấy từ request/result
đã lưu của job, gồm ảnh ready và ảnh Drive đang pending đã có file theo checksum
trong cache cục bộ. Endpoint kiểm tra đường dẫn, checksum và giới hạn giải mã ảnh.
Trả JPEG với nosniff/cache private 5 phút; không nhận URI tùy ý,
không phục vụ nguyên file raw/SVG, không gọi CDN/Drive/model để lấy ảnh. UI chỉ
nhận URL ảnh cùng origin ở endpoint này. Có `thumbnail_url` trong evidence/recent;
không đổi dữ liệu gốc/profile/input_version. Thumbnail vẫn được giữ theo chính
sách retention video hiện hành.

Cửa sổ phân tích phân biệt **Kết quả hiện hành** và **Lượt cũ** (mặc định thu gọn).
Kết quả có citations cho mở phần bằng chứng; quote nguyên văn và mô tả ảnh do model
đề xuất được ghi khác nhau. Các lượt lỗi/nhãn cũ vẫn truy cập được để so sánh, không
được gắn thành kết quả hiện hành chỉ vì chúng hoàn tất trước đó.

## Ý nghĩa số liệu

`GET /v2/pipeline/dashboard/status` là snapshot read-only cho Tổng quan:

- `current`: dùng cùng CTE canonical của creator profile, chọn quan sát/revision
  và desired job hiện hành xuyên run, đếm một content gốc một lần. Failed cũ đã
  được thay bằng kết quả mới không tăng cảnh báo lỗi hiện hành.
- `processing`: toàn bộ job chưa kết thúc, gom theo content_key, ưu tiên running,
  rồi awaiting_sink, rồi queued. Hai job cho cùng bài không biến thành hai bài
  đang xử lý. Đây là trạng thái hàng đợi, không phải đo CPU hoặc chất lượng model.
- `recent`: tối đa sáu bài hiện hành, ưu tiên trạng thái đang xử lý rồi cập nhật
  mới nhất. Không phải toàn bộ lịch sử job.
- `recent_results`: tối đa sáu kết quả hiện hành đã hoàn tất hoặc lỗi, dùng trong tab kết quả.
- `watches`: số nguồn bật và lịch kế tiếp. Trạng thái collector, lỗi/quarantine
  của lượt thu gần nhất vẫn lấy từ automation API. Bản ghi quarantine không được
  cộng thành bài đã phân loại; chưa khẳng định số bản ghi đó là số bài gốc duy nhất.

Tổng quan không đổi khi đổi creator/bộ lọc hồ sơ. Số liệu ở hồ sơ creator vẫn áp
dụng phạm vi đã chọn, tách model/taxonomy như trước. Lịch sử trong Vận hành giữ cả
job lỗi cũ; vì vậy tổng số lượt ở đó có thể lớn hơn số bài và số lỗi ở Tổng quan.
Hoàn tất xử lý không đồng nghĩa nhãn đúng, STT đủ hoặc đã được người duyệt xác nhận.

Snapshot/lịch nguồn tải độc lập với hồ sơ để truy vấn hồ sơ chậm không chặn tiến
độ chung. Tự cập nhật mỗi 15 giây khi tab hiển thị và không mở dialog; nếu request
snapshot lỗi, giao diện báo chưa đọc được tiến độ, đánh dấu dữ liệu cũ thay vì báo
đang rảnh. Sidebar trên màn hình nhỏ đóng/mở với aria-expanded và inert.

## Code và kiểm chứng

- UI: `projects/kol_content_intelligence/src/kol/static/v2.html`.
- Snapshot: `kol.dashboard_status`, route trong `kol.v2_api`.
- Creator cards: `creator_profiles.creators` và `identity_links.people` bổ sung
  queued/running/awaiting_sink/failed; không thay quy tắc canonical hoặc liên kết danh tính.
- Không migration, không sửa taxonomy/model, không tạo crawl/reprocess khi mở trang.

```powershell
npm install --prefix .local/dashboard-checks jsdom
node scripts/check_dashboard.cjs
python scripts/check_streaming.py tests/test_dashboard_status.py tests/test_creator_profiles.py tests/test_automation.py
```

DOM check mock toàn bộ HTTP, gồm điều hướng ba mục, global/creator độc lập,
profile chậm, lỗi cũ, safe text, mất kết nối/phục hồi, lỗi nguồn, chi tiết đa nhãn,
dialog và menu mobile. Kiểm tra DB chạy trong schema tạm, không dùng fixture live.
Đăng ký/tạm dừng nguồn và phân loại lại được kiểm tra bằng mock; kiểm tra
trên trình duyệt thật chỉ thực hiện thao tác đọc, không gọi crawl/model để thử UI.
