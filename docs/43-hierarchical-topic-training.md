# Model phân loại nhãn con theo cây chủ đề

Ngày20/12/2026 người dùng yêu cầu model tự train nhận biết các nhãn con. Đã thêm
dataset/model phân cấp riêng; không ghi đè dataset16 nhóm hoặc checkpoint cũ.
Taxonomy vẫn **draft-0.2, chưa được duyệt**, không thay mirror hoặc auto activation.
Cây hiện có280 node gồm1 root kỹ thuật,16 nhóm lớn,263 node con.

## Dữ liệu và nhãn chưa biết

`kol.hierarchy_data` ghép canonical content_key của broad dataset với proposal gốc
trong combined-labels.jsonl. Kiểm checksum taxonomy, đường dẫn cây, text/text_digest,
source_revision và nhãn nhóm lớn; thiếu/xung đột thì dừng, không suy ra nhãn con.
Giữ nguyên mọi content, split train/dev/test và nhãn cũ. Tạo projection version riêng
có topic_paths, positive_nodes, unknown_nodes và bản snapshot taxonomy.

Teacher text-only giữ paths và ancestors; nếu proposal dừng ở node cha, descendants
của node đó là **unknown**, không biến thành negative samples. Với proposal từng dùng
ảnh, chỉ giữ phần chi tiết được evidence text exact_source_span hỗ trợ trong chính
văn bản chuẩn hóa. Phần chỉ từ ảnh được mask unknown; không dạy text model nhìn ảnh.
Known text-positive vẫn giữ nếu một nhánh ảnh khác làm subtree còn lại chưa biết.
Nhãn vẫn AI weak supervision; projection không tạo human ground truth.

## Kiến trúc

Router là checkpoint16 nhóm lexical tốt nhất hiện có, được sao chép/pin vào model
phân cấp để giữ hành vi ở nhóm lớn. Một TF-IDF word/char khác fit chỉ train phục vụ
các head LinearSVC nhãn con. Mỗi child chỉ học trên mẫu có parent tương ứng và biết
nhãn child đó; cần ít nhất5 positive và5 negative. Nhãn ít mẫu/không có đối chứng
hoặc thiếu head ancestor không được coi là đã học/khả dụng.

Inference bắt đầu từ nhóm router đã chọn, duyệt các child đã học vượt ngưỡng;
không vượt sang nhóm khác hoặc bỏ qua ancestor. Không có child đủ điểm thì dừng
ở cha. Có thể có nhiều path; output luôn validate với snapshot cây. Router không
chọn nhóm nào thì trả rỗng, không ép một nhãn. Score sigmoid chưa calibrated.

Search hữu hạn12 cấu hình: C={0.25,1,4}, threshold={0.4,0.5,0.6,0.7}. Chọn bằng
dev child micro-F1 với precision>=0.5. So candidate registry cũ trên cùng dev
reference/mask: chỉ thay pointer khi child micro tăng, child macro không giảm và
broad micro/macro không giảm. Đây là guard thử nghiệm, không chứng nhận model
đủ tốt. **Test không được đánh giá** trong trainer này.

Child metrics tính trên263 node con, mask nhãn unknown; node chưa học vẫn có thể
tạo FN nếu reference biết positive. Macro trên toàn bộ263 node nên phản ánh độ
phủ còn thấp. Không so trực tiếp child F1 với broad F1 hoặc gọi đó là accuracy.

## Kết quả chạy thật

| Artifact | Train/dev/test | Child đã học | Dev child micro-F1 | Precision | Recall |
| --- | --- | ---: | ---: | ---: | ---: |
| hierarchical-v1-20261220 | 1458/142/141 | 105 | 0.376344 | 0.583333 | 0.277778 |
| hierarchical-v2-20261220 | 1683/142/141 | **122** | **0.453515** | 0.529101 | 0.396825 |
| continuous006/hierarchy | 2024/142/141 | 147 | 0.457778 | 0.520202 | 0.408730 |
| continuous007/hierarchy | 2236/142/141 | **154** | **0.466368** | 0.536082 | 0.412698 |

006/007 là lượt tự động thật đã hoàn tất. Best registry hiện trỏ hierarchy của007,
còn109 child chưa đủ điều kiện; broad dev micro0.685714/macro0.438100.
Child macroall263=0.078639; chất lượng còn không đều. Test vẫn không đánh giá lại.
Các mô tả H1/H2 bên dưới là snapshot thử nghiệm đầu, không phải best pointer hiện tại.

V2 có52 head cấp2,64 head cấp3,6 head cấp4; còn141 node con chưa đủ điều kiện.
Broad dev micro0.661972/macro0.436652 giữ nguyên router được dùng. Child macro trên
263 node=0.068224. Chất lượng chi tiết còn thấp/không đồng đều; chưa có human
benchmark/creator holdout. Chọn V2 theo F1/macro có tradeoff giảm precision so H1.
Mọi kết quả trên nhãn AI và dev đã được dùng qua nhiều lượt tìm model.

Model đã nạp lại cho đúng metrics dev, keys train không chứa dev/test, và validate
mọi path. Ví dụ thử mới về iPhone/Samsung nhận:
`technology → technology.devices → technology.devices.smartphones`.
Một ví dụ đúng không chứng minh chất lượng toàn hệ thống.

Root `%LOCALAPPDATA%/kol-phobert/improvements/hierarchical-v{1,2}-20261220/` có
dataset projection/manifest/taxonomy, history, metrics, status, validation và
best-model. V2 khoảng12,2MB gồm router copy, detail-vectorizer.joblib,heads.npz,
config/checksums. Chỉ nạp joblib artifact local đáng tin cậy trong venv training.
Registry `%LOCALAPPDATA%/kol-phobert/hierarchy/best.json` riêng với broad best;
pointer là training candidate, **không triển khai vào service hoặc human approval**.

## Train tự động và thao tác

Campaign lexical có seed **mới** mặc định thêm hierarchy_training=conditional-v1
vào identity, chạy broad train rồi hierarchical sidecar, ghi stage training_hierarchy.
Source query còn ưu tiên node con thiếu mẫu từ train_counts của model phân cấp;
hint query không được dùng làm label. coverage.json được giữ cố định khi resume.

Campaign đang dở/có identity cũ giữ hành vi cũ. Tại mốc kiểm tra,005 đang cào và
chưa có hierarchy flag vì được khởi chạy trước khi tích hợp; campaign mới tiếp
theo tự nhận bước này. Plan mới đã kiểm identity conditional-v1. Không restart
nguồn đang cào hoặc gọi lại API chỉ để đổi pipeline. Có thể dùng --hierarchy/
--no-hierarchy rõ ràng khi tạo campaign mới; sidecar hiện chỉ hỗ trợ lexical.
Không tăng API/GPU budget, không tự gán lại nhãn; các paths chi tiết đã có trong
proposal gốc/response batch. Dữ liệu cào/gán nhãn vẫn tiếp tục độc lập.

```powershell
$trainingRoot = Join-Path $env:LOCALAPPDATA 'kol-phobert'
& "$trainingRoot/venv/Scripts/python.exe" scripts/hierarchical-training.py `
  --round "$trainingRoot/autolearn/TEN_CAMPAIGN/round-01" `
  --router "$trainingRoot/DUONG_DAN_ROUTER/best-model" `
  --output "$trainingRoot/improvements/TEN_HIERARCHY_RUN_MOI" `
  --registry "$trainingRoot/hierarchy/best.json"
```

Python inference: `kol.hierarchical_training.predict(Path(checkpoint), texts)` trả
list topic_paths, không nhận ảnh hoặc sinh hội thoại. Chưa có endpoint deployment
cho checkpoint mới. Dùng output mới cho dataset/router/config khác; resume run
finished kiểm identity, không âm thầm dùng lại kết quả khác nguồn.

Dashboard8767 có panel nhãn con: số head đã học/chưa học, độ phủ theo cấp, dev
F1/precision và trạng thái. Tránh hiểu trained_child_nodes là mọi child đều đúng.

Kiểm chứng local:402 main passed/57 skipped;4 numeric
tests trong venv training đạt, gồm E2E projection→train→export→predict/registry,
split lock và identity resume. Có test mask coarse/image, không nhảy root/ancestor,
đủ positive/negative, E2E campaign broad+hierarchy và query chỉ dựa train support.
Model thật đã kiểm reload/metrics/path/split; không đọc test để tinh chỉnh.
