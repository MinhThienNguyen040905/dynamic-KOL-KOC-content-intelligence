# Tăng thu thập và gán nhãn theo batch

Ngày20/12/2026 người dùng yêu cầu tăng số bài cào và số bài/request để tối ưu
pipeline. Đã kiểm catalog authenticated: model đúng, ưu đãi100%, RPM50/RPD2000.
Không mặc định giá input/output miễn phí nghĩa là mọi endpoint đều không có phí.
Guard catalog trước mỗi HTTP và usage/cost sau mỗi HTTP vẫn được giữ.

## Policy mới

| Tham số supervisor | Trước | Hiện tại |
| --- | ---: | ---: |
| Creator/lượt | 6 | 12 |
| Bài tối đa/creator | 10 | 25 |
| Bài tối đa/lượt | 60 | 300 |
| Bài/request | 1 | tối đa10 |
| HTTP teacher/ngày | 200 | 1800 |
| Lượt/ngày | 4 | 24 |
| Nghỉ giữa lượt | 0 | 0 |

Tối đa lý thuyết7200 bài/ngày theo trần số lượt, **không phải cam kết throughput**.
Số thực tế phụ thuộc nguồn trả bài, dedup/quarantine, API và thời gian chạy máy.
Crawler metadata tuần tự, giữ delay2s và timeout; không tăng media download hoặc
mở nhiều crawler độc lập để vượt giới hạn nguồn. GPU vẫn tắt, student lexical CPU.

Mỗi cycle mới lưu `profile` gồm creators/posts/max_posts/batch_size, độc lập với
policy mutable của supervisor. Cycle cũ không có profile tiếp tục6×10,batch1 với
api_cap cũ; không thay identity/request set khi đang dở. Policy migration có audit,
giữ seed/best/cycle/reservation. CLI mở bound12creator/25bài/300posts/1800calls.

## Hợp đồng batch

`kol.beeknoee_batch.BeeknoeeBatchAnnotator` gửi taxonomy/schema chung một lần,
mỗi input có ID p0..p9 và sources riêng. Chỉ text nguồn chuẩn hóa, không creator ID,
URL, ảnh/video hoặc trộn transcript giả. Model trả items{id,decision}; map theo ID,
không dựa thứ tự. Duplicate/unknown ID làm envelope không hợp lệ; thiếu ID hoặc
decision lỗi chỉ đánh dấu item tương ứng. Evidence được kiểm riêng với đúng bài;
quote từ bài khác không tạo nhãn cho bài này.

Max output16384 token cho mọi kích thước, kể cả batch ngắn; đây là trần, không ép
sinh đủ16k token. Payload user tối đa64KiB,10 bài; đầu vào quá lớn được chia nhóm,
không cắt text để qua validator. Một bài quá lớn được ghi batch-skipped.jsonl,
không HTTP và không tự thành training data. Response/stream vẫn có byte/time bound.
Truncation/invalid envelope/stream limit giảm kích thước các nhóm **chưa gửi**;
không tự gọi lại những item đã reserve, kể cả không có kết quả xác định.

## Journal và ngân sách

Giữ bảng calls hiện có làm item ledger; thêm bảng batches và batch_items bằng
CREATE TABLE IF NOT EXISTS, không sửa/xóa dữ liệu cũ. Transaction BEGIN IMMEDIATE
ghi batch reservation và toàn bộ membership trước HTTP. Duplicate membership
không tạo request mới; partial/unknown sau crash vẫn dùng reservation.

`kol.annotation_budget.http_reservations` đếm single legacy không thuộc batch +
số batch, có lọc thời gian/round. Daily count tính mọi journal trong autolearn,
kể cả pilot; 10 item rows trong một batch tính1 HTTP. Token usage lưu một lần ở
batches, không nhân vào từng proposal. Mỗi proposal giữ batch id/item id/size và
result qua validator như trước, vẫn weak supervision, không tự thành ground truth.

Dashboard/CLI phân biệt số bài reserve, proposal/error và HTTP requests. Policy
panel hiển thị batch10/1800/ngày; cycle cũ vẫn được hiển thị đúng batch1.

## Pilot thật và giới hạn chất lượng

Pilot được phép gọi lại10 bài đã có nhãn AI **chỉ để đánh giá cấu trúc batch**,
không tự nhập nhãn pilot vào train. Hai journal riêng:
`autolearn/kol-batch-pilot-20261220`, `autolearn/kol-batch5-pilot-20261220`.

| Thử | HTTP | Kết quả | Tổng thời gian |
| --- | ---: | --- | ---: |
| 10 bài/request | 1 | 10 proposal hợp lệ,0 lỗi | 27,8s |
| 5 bài/request ×2 | 2 | 5 proposal hợp lệ,5 lỗi incomplete_output | 106,5s |

Pilot10 có1268 completion/18763 prompt tokens.7/10 bộ nhãn broad trùng nhãn AI
single cũ,4/10 path chi tiết trùng. Đó là agreement với teacher cũ, không phải
accuracy: chưa có nhãn người để xác định nhãn nào đúng. Không tuyên bố batch giữ
nguyên chất lượng. Pilot5 sử dụng output cap7680 tại thời điểm thử; source sau đó
nâng trần mọi batch lên16384 để tránh giảm headroom cho tail batch. Chưa có pilot
tail5 mới với cap16384; tiếp tục quan sát journal production.

Chọn mặc định10 theo bằng chứng throughput/cấu trúc tốt hơn ở thử nhỏ, chưa chứng
minh tối ưu toàn cục. Không tăng concurrency API trong thay đổi này. Vẫn2s delay
giữa request và tuần tự, không paid fallback; phát hiện phí/auth/quota lỗi thì dừng.

Lượt002 cũ đã hoàn tất; supervisor đã bắt đầu `kol-continuous-20261220-003`,
identity12creator/25posts/max300/batch10. Tổng203 HTTP hôm nay tại mốc đó,
đã gồm3 HTTP pilot. `api_cap=300` của cycle là trần dự phòng trường hợp batch phải
giảm, không phải số request dự kiến:300 bài thường chỉ cần khoảng30 batch10,
nhưng có thể khác do source/size/error. Global1800 vẫn là trần tổng/ngày.

Kiểm chứng:395 main tests passed/56 skipped,40 targeted passed; Ruff/JS syntax đạt.
Tests kiểm map ID đảo thứ tự, missing/duplicate/unknown ID, quote chéo bài, không
truncation input, reservation trước HTTP, resume không lặp, HTTP count và policy
migration. Test chức năng và pilot không xác nhận chất lượng phân loại thực tế.
