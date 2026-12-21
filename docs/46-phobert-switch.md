# Chuyển luồng tự động về PhoBERT trên Colab

**Mới hơn:** lượt đầu đã kết thúc training nhưng lỗi sync, nhãn con bị guard trả
về cha. Đã phục hồi predictor và chạy [repair-v2](47-phobert-repair.md) trên T4,
giữ encoder PhoBERT và sửa child heads/snapshot sync. Đọc docs47 và state thực tế;
mô tả uploading bootstrap đầu bên dưới là lịch sử.

**Cập nhật mới nhất21/12: đã sửa và chạy lại.** Kết nối user OAuth chuyển sang
requests-oauthlib2.0.0 (được hỗ trợ chuẩn OAuth2), dùng token DPAPI đã có, endpoint
Google cố định và HTTPS verification. Không cần tải signing backend service
account ở luồng user OAuth; không đổi hoặc tắt Windows Smart App Control.
Ba API probe trả200, T4 eligible. Supervisor đang training_colab_bootstrap;
runtime đã xác nhận Tesla T4/CUDA, torch2.14.1+cu130. Đang uploading_bundle khi
bàn giao, chưa chạy epoch hoặc có điểm F1 mới. Các đoạn “bị chặn” dưới là lịch sử.

Dashboard8767 hiển thị GPU/tiến độ upload của bootstrap riêng. Sau bootstrap sẽ
resume010 bằng raw cũ. Giữ máy bật/có mạng; muốn tắt cần stop và kiểm cleanup GPU.
Kiểm gần nhất408 main passed/62 skipped,3 OAuth tests riêng trong control venv
đạt (refresh, DPAPI store, scope/endpoint/TLS); bootstrap privacy/dashboard và
Ruff/JS đạt. Login mới vẫn dùng Google SDK cũ và chưa kiểm lại; phiên token hiện
có đã refresh/probe thành công bằng transport mới. Không bỏ scope/HTTPS khi lỗi.

Nguồn: [Google user OAuth2](https://developers.google.com/identity/protocols/oauth2/native-app),
[requests-oauthlib OAuth2Session](https://requests-oauthlib.readthedocs.io/en/latest/api.html).

Ngày21/12/2026, người dùng yêu cầu dùng PhoBERT làm hướng chính. Các lượt
continuous001–009 trước đó dùng TF-IDF/SVC; giữ chúng làm baseline, không xem
số154 nhãn con của SVC là kết quả PhoBERT.

## Trạng thái đã thực hiện

Action `scripts/continual-training.py switch-phobert` chỉ chạy khi supervisor
stopped và cycle chưa có kết quả training. Giữ raw/journal/seed/split, chụp
before-phobert-switch.json trước đổi identity có audit. Chuyển010 sang Colab,
pin baseline PhoBERT V2 và lưu model SVC cũ vào svc_baseline. Không đổi taxonomy
draft hoặc tự triển khai model vào sản phẩm.

Policy mới: phobert-colab-dev-only/gpu_enabled=true,4 epoch/3 giờ mỗi job,
T4 standard. Không fallback CPU/SVC hoặc tự nâng gói. Giữ12 creator,150 bài
mới/creator/lần,1800 bài/lượt,1800 HTTP/ngày, batch tối đa10; tổng mỗi creator
không bị giới hạn150. Cơ chế kiểm miễn phí/cost API teacher giữ nguyên.

Lần run kế tiếp bootstrap dataset seed009 đã hoàn chỉnh trước khi resume010.
Sau bootstrap,010 dùng raw đã giữ rồi gán nhãn/build dataset/train Colab. Mỗi
lượt hiện warm-start từ PhoBERT V2 gốc, train trên dataset tích lũy; không lấy
trọng số SVC hoặc nối optimizer khác lượt. Đồng hồ timeout campaign010 được
bắt đầu lại khi switch có audit, không reset reservation/API cap1107 của010.

## Model và đầu vào

Bundle2917 bài:2634 train/142 dev/141 test, chuẩn hóa/tách từ VnCoreNLP. Input
là text đã có: tiêu đề/nội dung/caption và transcript/OCR nếu nguồn cung cấp.
Không tự tạo transcript hoặc metadata. Chia đoạn theo token rồi pooling theo
bài; không coi đoạn là ví dụ riêng. Chưa phân tích ảnh trực tiếp.

`kol.phobert_colab` fine-tune encoder và broad head16 nhãn trên Colab. Chọn
encoder bằng dev, rồi `kol.phobert_hierarchy` giữ encoder frozen, trích pooled
features bằng GPU và train linear child heads bằng PyTorch trên GPU. Đây là
PhoBERT với các đầu phân loại, không phải TF-IDF/SVC. Chỉ học node có5 positive/
5 negative đã biết trong parent, ancestor có head. Mask unknown/image-only,
dừng cha khi chưa đủ điều kiện/điểm. Nhãn API vẫn weak supervision.

Ngưỡng/epoch chỉ chọn bằng dev; nhánh mới test=null, không đánh giá test mỗi
vòng. Bundle Colab cũ không dùng experiment mới giữ hành vi cũ. Checkpoint mới
có encoder/head/normalization/tokenizer, child-head.safetensors và
hierarchy-config.json có checksum. predict_children nhận pooled normalized
features của đúng encoder. Chưa tích hợp inference PhoBERT vào service sản phẩm.

## Lỗi đang chặn chạy GPU

Kiểm tra tiếp theo21/12: người dùng xác nhận máy cá nhân có quyền quản trị.
Smart App Control registry VerifiedAndReputablePolicyState=1. DLL _rust.pyd
NotSigned, checksum khớp RECORD của bản cài cryptography51.0.1; pip check không
báo dependency hỏng. google-auth2.63.7 import vẫn bị Application Control chặn.
Không có bằng chứng sửa code training hay cài lại cùng file sẽ giải quyết lỗi.
Report không chứa credential ở `.local/colab-control/application-control-diagnostic.json`.
Microsoft cho biết Smart App Control không hỗ trợ ngoại lệ riêng từng ứng dụng:
[FAQ chính thức](https://support.microsoft.com/en-gb/windows/security/threat-malware-protection/smart-app-control-frequently-asked-questions).
Chưa sửa xong môi trường; giữ stopped/blocked_colab_environment, chưa cấp GPU.

Probe Google auth thất bại trước HTTP:

```text
ImportError: DLL load failed while importing _rust:
An Application Control policy has blocked this file.
```

Component cryptography.hazmat.bindings._rust nằm trong
`%LOCALAPPDATA%/kol-colab-control/venv`. Không in token, đổi credential hoặc
sửa/tắt/bỏ qua Windows Application Control; không cài bản khác để né chặn.
Chủ máy/quản trị viên cần xử lý quyền chạy component theo chính sách máy.
Đây không phải bằng chứng hết quota hoặc cần nạp tiền Colab.

State hiện stopped/blocked_colab_environment, bootstrap prepared có
activation_check=blocked. Không cấp GPU, không có process công việc. Sau khi
xử lý quyền chạy thư viện, kiểm tra kết nối rồi chạy:

```powershell
.\scripts\colab-control.ps1 -Command probe -QuotaProject crawl-data-se363
.\scripts\continual-training.ps1 -Action run -Detached
.\scripts\training-dashboard.ps1 -Open
```

Nếu probe vẫn lỗi thì kiểm tra cùng state, không tạo campaign/runtime khác để
né lỗi. Nếu controller lỗi sau khi cấp Colab, giữ checkpoint và kiểm cleanup
trước khi tắt máy; PID local thoát không chứng minh GPU đã xóa.

## Kiểm chứng và giới hạn

Bundle ở `%LOCALAPPDATA%/kol-phobert/continual/main/phobert-bootstrap/bundle/training.zip`,
401722800 byte, inspect_bundle kiểm toàn bộ file/checksum đạt. Controller plan
prepared,4 epoch/max3 giờ, không gọi API hoặc cấp runtime.010 có891 raw/9 file
khi kiểm tra, giữ nguyên qua switch.

Kiểm gần nhất408 main passed/59 skipped;2 numeric tests trong training venv
kiểm mask/training/reload/checksum/test exclusion đạt. E2E giả lập Colab phân cấp
xác nhận projection cùng broad dataset. Ruff/JS/live dashboard policy/learner/
controller plan đạt. Chưa chạy GPU thật cho nhánh mới do lỗi hệ điều hành; chưa
có F1/checkpoint nhãn con PhoBERT mới, không dùng điểm SVC để thay thế.
