# Sửa đồng bộ checkpoint và đầu nhãn con PhoBERT

**Kết quả GPU đã xác nhận:** repair-v2 finished, đủ checkpoint và
cleanup_confirmed=true, không còn lỗi sync. Supervisor đã resume010/crawling.
Broad dev micro0.604982/macro0.348230 giữ nguyên. Child raw_best_candidate
micro0.356394/precision0.377778/recall0.337302;170 head/93 chưa đủ. Precision
gate0.5 vẫn fail nên đầu ra sau guard là nhãn cha, child F1 vẫn0. Bản sửa đã
khắc phục đường đồng bộ và tăng điểm thử nghiệm, chưa giải quyết chất lượng
nhãn con đủ sử dụng. Không bỏ guard hoặc deploy chỉ để có số F1 khác0.

Metrics/checkpoint thật ở
`%LOCALAPPDATA%/kol-phobert/continual/main/phobert-bootstrap-repair-v2/training/`;
metrics tại artifacts/metrics.json, best_checkpoint_dir trong run.json.
Registry hierarchy/phobert-latest.json trỏ báo cáo này. Các mô tả đang upload/
trích feature bên dưới là lịch sử của lượt kiểm chứng đã kết thúc.

Theo yêu cầu fix ngày21/12/2026. Đọc mục mới nhất trong PROJECT_CONTEXT.md và
state thực tế; không dùng log đường bootstrap cũ để báo tiến độ lượt mới.

## Bằng chứng của lượt đầu

Bootstrap đầu fine-tune3 epoch, cả3 không vượt epoch0. Best broad dev micro-F1
0.604982/macro0.348230. Đầu child train170 node,93 chưa đủ, history có F1 trước
guard tới khoảng0.312. Không cấu hình nào vượt precision gate0.5 nên threshold
cuối=1.0, dừng ở cha, child F1 đầu ra=0. Không có đánh giá test.

Controller báo ValueError khi sync, sau đó RuntimeError và needs_attention.
API xác nhận runtime sở hữu đã không còn; không suy nguyên nhân mất runtime.
Code cũ inventory hash file live rồi tải đúng đường live trong khi trainer luân
phiên resume slot. Test tái hiện lỗi thiết kế này; không có đủ chẩn đoán để quy
mọi ValueError của lượt cũ về đúng một nguyên nhân.

Inventory đã commit thiếu nhiều file, nhưng các file tải riêng trước khi commit
vẫn còn. Đã đối chiếu encoder/head/child config hashes, object-store hashes,
tokenizer/base-config và normalization arrays. Phục hồi12 file vào
`%LOCALAPPDATA%/kol-phobert/recovered/phobert-bootstrap-v1-20261221/`.
recovery.json ghi predictor hoàn chỉnh nhưng optimizer resume không hoàn chỉnh,
child gate=false, không deploy. Không tự tạo status finished cho lượt lỗi.
Run cũ chỉ bổ sung cleanup_confirmed=true với lý do API xác nhận runtime vắng mặt.

## Bản sửa

`inventory_code` tạo thư mục snapshot bất biến bằng hard links trong runtime sở
hữu; producer dùng atomic replace nên phiên bản đang tải không bị thay khi
resume slot quay vòng. Hash và download cùng snapshot; giữ3 snapshot gần nhất,
chỉ dọn thư mục tên UUID bên trong snapshots của đúng run. Checksum, Range và
commit inventory sau khi tải đủ vẫn giữ. State write retry tối đa5 lần khi
Windows có reader lock tạm thời. Object rác bị khóa hoãn dọn, không làm hỏng
snapshot đã tải. Không bỏ kiểm checksum để vượt lỗi đồng bộ.

Đầu nhãn con v2 vẫn PyTorch linear heads trên pooled features PhoBERT. Bổ sung
mean/std học chỉ trên train, lưu trong hierarchy-config.json để inference cùng
phép biến đổi. Loss BCE được cân bằng theo node; tối đa300 epoch, early stop
theo dev loss sau ít nhất50 epoch, patience30. Vẫn5 positive/5 negative có mask,
ancestor reachable và precision gate0.5. Report raw_best_candidate tách với
child_quality_gate_passed và điểm sau guard; thiếu chất lượng vẫn trả nhãn cha.
Số head được train không đồng nghĩa số nhãn đã đạt chất lượng sử dụng.

## Lượt kiểm chứng đang chạy

State.phobert_bootstrap.directory là `phobert-bootstrap-repair-v2`.
Artifact ở `%LOCALAPPDATA%/kol-phobert/continual/main/phobert-bootstrap-repair-v2/`.
Bundle401723521 byte giữ dataset2634/142/141. Experiment broad_frozen=true:
giữ encoder và head16 nhãn PhoBERT V2 tốt nhất, trích features trên GPU rồi train
child heads v2. Không train lại các epoch broad đã không cải thiện, không chạy
SVC, không đọc test để chọn cấu hình. Lượt mới dùng run/output riêng, lưu audit
before-phobert-repair-v2.json; giữ raw/journal/reservation của010.

Đã cấp Tesla T4/CUDA, upload xong và worker đang trích features; đã quan sát
1100/2776 train+dev, không gồm test. Chưa có F1 của bản sửa.
Giữ máy bật/có mạng, theo dõi dashboard8767. Sau khi bootstrap hoàn tất, controller
phải nhận đủ checkpoint và xác nhận cleanup rồi mới resume010. Nếu needs_attention,
đọc log trong thư mục repair-v2; không tự reset quota hoặc tạo thêm runtime.

## Kiểm chứng local

412 main tests passed/62 skipped;2 numeric child-head tests trong training venv
đạt. Test phân tách rõ phải đạt child F1>=0.95, giữ mask và reload khớp; đây là
functional test, không phải chất lượng trên dữ liệu thật. Test snapshot thay live
checkpoint vẫn giữ bytes/hash cũ, download dùng đúng snapshot, Windows lock retry
đạt. Ruff/JS/dashboard targeted đạt. Chất lượng dữ liệu nhãn AI và benchmark người
vẫn còn mở; không tuyên bố bản sửa đã tốt hơn trước khi có kết quả GPU.

Kiểm chứng transfer thật qua Colab proxy trên runtime của lượt mới: tạo file
validation riêng, snapshot/hard-link, thay live file bằng atomic replace rồi tải
snapshot. Nội dung cũ và SHA khớp. Báo cáo ở
`%LOCALAPPDATA%/kol-phobert/validation/colab-snapshot-repair-v2/report.json`.
File validation nằm ngoài persist/dataset thật, không thêm mẫu hoặc nhãn train.
