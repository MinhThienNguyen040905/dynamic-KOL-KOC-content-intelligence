# Thiết kế AI: phân loại chủ đề phân cấp, đa phương thức

**Cập nhật triển khai 11/12/2026:** service hỗ trợ Ollama text/vision (mặc định vision
`qwen3-vl:2b` khi dùng script), OCR, chunk/fusion cấp bài; worker hỗ trợ audio/STT.
Đã có sink/profile V2. Đây là inference LLM pretrained, không phải encoder/fusion
tự huấn luyện trong phương án nghiên cứu cũ. Xem [V2](19-v2-pipeline.md).

**Bổ sung 11/12/2026:** theo yêu cầu người dùng, AI tự mở rộng taxonomy bằng node
mới từ nhóm bài collected ngoài cây, qua kiểm tra xác định và lượt review riêng
cùng model. Node được tự kích hoạt trong version experimental, không thành approved.
Xem [thiết kế/vận hành](18-automatic-taxonomy.md); chưa được giảng viên xác nhận và
chưa đánh giá chất lượng nhánh bằng model thật.

**Cập nhật 11/12/2026:** có [adapter STT Groq Whisper](17-speech-to-text.md),
upload video local để bổ sung transcript trước classifier. Chưa kiểm chứng bằng
request Groq thật, chưa có WER hoặc đánh giá lợi ích transcript trên classifier.

## Phạm vi hiện hành

**Quyết định 10/12/2026:** dùng Served AI qua Ollama; đã có service/client V2 độc lập,
baseline `llama3.2:3b` chạy local cho text/transcript/OCR. Xem
[thiết lập và giới hạn](16-ollama-served-ai.md). Phương án encoder/fusion bên dưới là
thiết kế nghiên cứu trước quyết định này; chưa triển khai. Hướng hiện tại dùng LLM
inference, chưa fine-tune, chưa vision và chưa nối sink/profile streaming V2.
Các mô tả “chưa có classifier/inference V2” bên dưới là mốc 29/11 cho code lúc đó;
service Ollama mới không đồng nghĩa đã hoàn tất classifier đa phương thức.

AI chỉ phân loại chủ đề theo cây, theo giới hạn giảng viên mà nhóm xác nhận ngày **25/11/2026**. ABSA, sentiment và trích xuất thương hiệu như tác vụ riêng đã được bỏ khỏi kế hoạch.

Taxonomy hiện có bản thiết kế `draft-0.2` (16 lĩnh vực, tối đa 4 tầng), chưa được giảng viên xác nhận. Đa nhãn và dừng tại node cha là chính sách đề xuất. Ngày **29/11/2026**, nhóm thống nhất đầu vào đa nền tảng/đa phương thức; xem [thiết kế và hợp đồng V2](15-multimodal-system.md). V2 đã có preparation/validation trong code, chưa có classifier thật hoặc sink streaming.

## Input

Một bài/video gốc là một đơn vị, bất kể số media. Nguồn mục tiêu: YouTube, TikTok, Facebook, Instagram.

- Video: title/description/caption, transcript từ STT bên ngoài và một thumbnail/ảnh bìa; không trích chuỗi frame.
- Post: text/caption, ảnh đính kèm theo thứ tự; từng video đính kèm cung cấp transcript và thumbnail.
- OCR đọc chữ trên ảnh; image encoder khai thác hình ảnh ngoài chữ. Giữ liên kết media ID/parent video và provenance extraction.
- Text-only/image-only và thiếu transcript/thumbnail phải được biểu diễn bằng modality mask/trạng thái, không tạo dữ liệu giả để lấp chỗ trống.

Bình luận không phải đầu vào mặc định. Không dùng danh tính KOL để suy ra chủ đề thay cho phân tích nội dung. Engagement không phải nhãn hoặc tín hiệu bắt buộc của classifier.

## Output minh họa

Ví dụ bên dưới mô tả ý tưởng đường dẫn của bản cũ `example-v0`. Hợp đồng thực thi V2 dùng `content_key`, `input_version`, `used_modalities`, taxonomy ID/version và ID đầy đủ kiểu `beauty.skincare`; xem `TopicAnalysis` trong `projects/kol_content_intelligence/src/kol/multimodal.py`. Không gửi ví dụ cũ vào validator draft-0.2.

```json
{
  "content_id": "example-content",
  "input_version": "v1",
  "model_version": "candidate-v1",
  "taxonomy_version": "example-v0",
  "status": "classified",
  "topic_paths": [
    ["technology", "personal_devices", "smartphones"]
  ]
}
```

Input minh họa: “Review pin và camera điện thoại”. Cây `example-v0` chỉ để giải thích, chưa được duyệt. `topic_paths` dùng dạng danh sách để mô tả hợp đồng; việc chấp nhận một hay nhiều đường dẫn phải theo chính sách đã chốt. Root kỹ thuật không tính là nhãn dự đoán.

Các trạng thái mục tiêu: `classified`, `insufficient_information`, `out_of_taxonomy`, `needs_review`; lỗi vận hành dùng trạng thái xử lý riêng, không giả làm kết quả phân loại hợp lệ. Phải xác thực quan hệ cha–con, phiên bản cây và độ sâu output.

## Các phương án để so sánh sau khi chốt dữ liệu

STT/OCR là các model có sẵn dùng chuẩn bị dữ liệu. Phần nghiên cứu chính là text encoder + image encoder + fusion + classifier theo cây; chưa chọn backbone, loss, pooling/fusion hoặc provider cụ thể. Caption/description/transcript/OCR giữ thành các text block có nguồn; ảnh đính kèm và thumbnail giữ role/parent video.

So sánh lần lượt text nguồn, thêm transcript, thêm OCR, thêm image features và fusion đầy đủ trên cùng split. Transcript dài cần chunk/tổng hợp; nhiều ảnh cần tổng hợp cấp bài. Chưa triển khai các bước encoder/chunk/pooling trong code preparation hiện tại, và chưa đặt giới hạn token/ảnh như một kết quả thực nghiệm.

- **Baseline phẳng:** dự đoán nhãn ở mức chi tiết đã thống nhất, suy ra tổ tiên bằng cây. Chốt cách xử lý node cha nếu cho phép nhãn nội bộ.
- **Phân loại theo cây:** chọn nhóm cấp cao, sau đó phân loại trong các nhóm con. Cần đo lỗi lan truyền khi chọn sai nút cha.
- **Model chung cho các tầng:** dự đoán nhiều tầng và kiểm soát đường dẫn hợp lệ; chỉ triển khai nếu quy mô nhãn/tài nguyên phù hợp.

Đây là các thiết kế ứng viên, chưa chốt kiến trúc model hoặc thư viện. Có thể dùng model pretrained, fine-tune hoặc train baseline đơn giản; không bắt buộc train từ đầu và không mặc định cần một model riêng cho mỗi node.

## Training và inference

Training offline: chuẩn bị dữ liệu → gán nhãn cây → chia train/dev/test → huấn luyện/fine-tune → chọn tham số trên dev → đánh giá test khóa → phát hành model có version.

Inference online mục tiêu: nhận nội dung → lưu/kiểm tra media → STT/OCR worker → ghép artifact theo revision → chuẩn bị text/ảnh khả dụng → encoder/fusion/classifier → kiểm tra đường dẫn/input version → lưu canonical → profile. Airflow điều phối workflow hữu hạn; dữ liệu mới không tự kích hoạt training lại. STT chậm không chạy trong từng dòng Spark.

## Độ tin cậy

- Khi chưa đủ thông tin, không ép model chọn một lá.
- Nếu cho phép dừng ở node cha, phải ghi rõ mức chi tiết và tính coverage; không báo như dự đoán lá thành công.
- Confidence chỉ có ý nghĩa khi có định nghĩa/kiểm chứng; ngưỡng chọn trên dev.
- Lưu text/provenance cần thiết để kiểm tra nhãn; trích đoạn minh họa không tự được xem là lời giải thích trung thực của model.
- Input mạng xã hội là dữ liệu, không phải chỉ dẫn để model thực thi.
- Thumbnail có thể mang tính quảng bá; transcript có thể sai hoặc không có lời nói. Lưu trạng thái và đo hiệu quả từng nguồn; không mặc định nguồn nào luôn đúng.

## Profile chủ đề

Profile tổng hợp số lượng nội dung thuộc từng node và các tổ tiên trong khoảng thời gian. Đếm tối đa một lần mỗi content/node; khi đa nhãn, cùng một content có thể thuộc nhiều nhánh nên tỷ lệ không bắt buộc cộng thành 100%.

Tách số nội dung đã phân loại, chưa xử lý, thiếu thông tin và ngoài cây. Nội dung được sửa hoặc model/taxonomy đổi phải thay thế kết quả hiện hành hoặc tính lại; không cộng thêm như một bài mới. Không trộn taxonomy version khi chưa mapping hoặc phân loại lại.

## Khoảng cách với prototype

`rules-v1` vẫn là runtime V1 với nhãn phẳng và brand/opinion. Code V2 có schema đa nền tảng, media/extraction, deterministic preparation, taxonomy validator, HTTP API và fixture. Từ 10/12 có endpoint inference text tại service Ollama độc lập cổng 8002; chưa có STT/OCR provider, inference ảnh, embedding/fusion tự huấn luyện hoặc persistence/profile/dashboard V2. Cần tích hợp các bước còn lại với migration/checkpoint có version sau khi chốt dữ liệu/chính sách; validator không thay đánh giá model.
