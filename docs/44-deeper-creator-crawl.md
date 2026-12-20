# Cào nối tiếp cho mỗi creator

**Cập nhật yêu cầu tiếp theo ngày20/12:**150 là số bài mới tối đa mỗi lần chọn
creator, không còn là trần tổng. Profile mới có `continue_known=true`, truyền
`--backfill-known --continue-known`; identity dùng `creator_crawl_mode=incremental-v1`.
Creator cũ25 bài có thể nhận thêm150, creator đã150/300 bài vẫn được chọn tiếp.
History bỏ bài trùng; số bài thực tế phụ thuộc nguồn. Trong cùng mức ưu tiên
chủ đề/nền tảng, nguồn lâu chưa được thử được xét trước. Lấy không đủ giới hạn
thì chờ24 giờ trước khi thử tiếp. Giữ12 creator/1800 bài mỗi lượt và1800 HTTP/ngày.
Lượt đã tạo vẫn giữ profile cũ; các đoạn mục tiêu tổng150 bên dưới ghi lại phiên
bản trước của cơ chế backfill, chỉ áp dụng profile không có `continue_known`.

Kiểm chứng bản nối tiếp:406 main tests passed/57 skipped, Ruff đạt. Test kiểm
creator25/150/300/1200 bài vẫn eligible, feed hết bài chờ24 giờ, lượt cũ không
nhận cờ mới. Plan xác nhận incremental-v1,150 bài/lần, không có trần tổng và
không gọi API. Supervisor restart hợp tác, resume009; profile mới áp dụng lượt sau.

Ở phiên bản đầu ngày20/12/2026, người dùng yêu cầu mỗi creator phải có hơn100 bài. Supervisor
đặt mục tiêu150 bài riêng biệt/creator, tối đa12 creator và1800 bài/lượt.
Giới hạn API vẫn1800 HTTP/ngày, batch tối đa10 bài/request, không nghỉ cố định.
Đây là trần thu thập, không phải bảo đảm có đủ bài công khai hoặc đủ mẫu train.

Campaign mới nhận `--backfill-known`. `kol.autotrain.creator_history` đếm ID
nguồn riêng biệt trong raw của các campaign đã lưu, ghép với creator đã chọn.
Creator có25 bài được yêu cầu bổ sung125 bài; creator mới có giới hạn150.
Creator đã đủ150 không được chọn lại trong chế độ này. Lần thử không đủ bài
ở cùng mục tiêu có cooldown24 giờ. Nguồn chưa từng thu được bài vẫn giữ cơ chế
tránh chọn lại/cooldown lỗi hiện có; không giả lập dữ liệu để đủ chỉ tiêu.

Danh sách history root được chốt trong `crawl-history-roots.json`, gồm raw các
lượt cũ và history của tool ngoài nếu có. Crawler bỏ các ID đã biết. Tool ngoài
không bị sửa; chỉ thay tham số gọi. Thời gian tối đa mỗi creator tăng theo giới
hạn,150 bài có trần1920 giây. Facebook tăng số lần scroll theo giới hạn và dừng
khi không còn bài mới. TikTok/YouTube dùng limit metadata; Instagram vẫn phụ
thuộc truy cập/cooldown. Không tải video, không bật bình luận hoặc vượt đăng nhập.

Lượt đã tạo giữ profile/identity cũ để resume an toàn;150 chỉ áp dụng lượt mới.
Khi số bài tăng vượt ngân sách gán nhãn, `pending-annotation.jsonl` giữ phần
chưa reserve. Lượt sau ưu tiên hàng chờ trước raw mới, bỏ mọi key đã reserve
trong journal; không tự retry request lỗi/không rõ kết quả. Raw luôn được giữ.

Dashboard8767 có cột số bài raw lượt này/giới hạn cào và số bài đã có trước;
các số liệu là số bài thu được, không phải số nhãn hợp lệ hoặc mẫu train.

Kiểm chứng ngày20/12:405 main tests passed,57 skipped; test mới kiểm đếm unique
history, cooldown/backfill, giữ profile cũ khi nâng policy và tiếp tục phần chưa
reserve sau khi hết quota. Ruff/JS syntax đạt. Supervisor đã chạy lại và resume009
ở labeling với profile25 trước khi chuyển lượt150. Chưa khẳng định đủ150 bài
thực tế hoặc chất lượng model tăng từ thay đổi này.
