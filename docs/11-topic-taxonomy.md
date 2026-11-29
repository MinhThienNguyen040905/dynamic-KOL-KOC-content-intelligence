# Cây chủ đề: bản thảo để thảo luận

## Bản thiết kế hiện tại: v0.2

Theo yêu cầu mở rộng ngày **29/11/2026**, đã có [cây v0.2 đầy đủ](14-topic-taxonomy-v0.2.md): **16 lĩnh vực, 279 node chủ đề, sâu tối đa 4 tầng**, kèm [JSON taxonomy](../data/taxonomies/kol-topics-draft-v0.2.json). Bản mới bổ sung tóc, ô tô, gia dụng, game, đời sống cá nhân và các lĩnh vực khác, cùng quy tắc phân biệt nhánh/đa nhãn.

**v0.2 là bản đề xuất hiện tại để thảo luận; chưa duyệt, chưa có dữ liệu bao phủ mọi nhánh và chưa kích hoạt runtime.** Nội dung ví dụ và v0.1 bên dưới được giữ làm lịch sử thiết kế. Các nhận xét “ngoài cây” trong báo cáo pilot lần 01 là so với v0.1; xem phần đối chiếu v0.2 trong tài liệu mới.

Phạm vi input hiện tại theo [thiết kế đa phương thức](15-multimodal-system.md): text/transcript/thumbnail và ảnh đính kèm, một bài gốc là một đơn vị. Các mô tả input chỉ có title/description trong phần lịch sử không giới hạn input mục tiêu. Bộ load/validator cây V2 đã có trong code; chưa có classifier phân cấp chạy thật.

## Trạng thái

**Chưa có taxonomy do giảng viên cung cấp.** Ngày 25/11/2026, nhóm xác nhận yêu cầu là phân loại chủ đề theo cây. Cây dưới đây chỉ giải thích hình thức, chưa được duyệt và chưa được đưa vào model/runtime.

## Ví dụ hình thức cây

```text
Nội dung
├── Công nghệ
│   ├── Thiết bị cá nhân
│   │   ├── Điện thoại
│   │   └── Máy tính cá nhân
│   └── Phần mềm
│       ├── Ứng dụng di động
│       └── Công cụ làm việc
└── Làm đẹp
    ├── Chăm sóc da
    │   ├── Chống nắng
    │   └── Làm sạch
    └── Trang điểm
        ├── Trang điểm môi
        └── Trang điểm mắt
```

Ví dụ: “Đánh giá thời lượng pin điện thoại” → `Công nghệ → Thiết bị cá nhân → Điện thoại`.

Đây là chủ đề nội dung, không phải cây sentiment hoặc danh sách thương hiệu. Chủ đề “Điện thoại” không đồng nghĩa đang đánh giá tích cực/tiêu cực và không phụ thuộc nhãn hiệu thiết bị.

## Hợp đồng taxonomy dự kiến

Mỗi node có `id`, `name`, `parent_id`, `description`, ví dụ thuộc/không thuộc nhãn. Cây có `taxonomy_id`, `version`, `status` và ngày hiệu lực. Root kỹ thuật không được tính như một nhãn giúp tăng điểm AI.

Đường dẫn mẫu theo ID: `["technology", "personal_devices", "smartphones"]`, version `example-v0`.

- Một node có tối đa một cha; không chu trình, không node mồ côi.
- ID ổn định trong một phiên bản; đổi tên/cha hoặc gộp/tách node phải có lịch sử thay đổi.
- Kết quả phải ghi đúng version; không ghép đường dẫn từ nhiều phiên bản.
- Độ sâu và số nhánh cần phù hợp dữ liệu; không cố tạo cây sâu chỉ để có nhiều tầng.

## Các điểm phải chốt trước khi gán nhãn

| Quyết định | Ví dụ cần xử lý | Trạng thái |
| --- | --- | --- |
| Phạm vi cây | Chỉ công nghệ hay nhiều lĩnh vực? | Chưa chốt |
| Đơn nhãn/đa nhãn | Bài vừa giới thiệu điện thoại vừa hướng dẫn app | Chưa chốt |
| Nhãn kết thúc | Bắt buộc đến lá hay được dừng ở “Thiết bị cá nhân”? | Chưa chốt |
| Đơn vị phân loại | Một bài/video hay từng đoạn video? | Dự kiến bài/video, cần xác nhận |
| Thiếu thông tin | Caption “Mọi người thấy sao?” nhưng chưa lấy được media | Cần trạng thái riêng và hướng dẫn |
| Ngoài cây | Nội dung không thuộc bất kỳ nhánh đã định nghĩa | Cần quy tắc, không tự thêm nhãn |

## Cách xây dựng bản để trình giảng viên

1. Khảo sát nội dung thật để đề xuất phạm vi và các nhánh ứng viên.
2. Mỗi nhãn có mô tả, ví dụ, phản ví dụ và ranh giới với nhãn anh em.
3. Gán thử, ghi các bất đồng và đo số mẫu tại từng tầng.
4. Điều chỉnh/gộp nhánh chưa phân biệt được hoặc quá ít mẫu.
5. Xác nhận chính sách nhãn và cây với giảng viên, rồi khóa version cho dataset/thực nghiệm.

Chưa dùng cây ví dụ này để gán nhãn sản xuất hoặc khẳng định đã có mô hình phân cấp.

## Đề xuất khảo sát v0.1 ngày 29/11/2026

Đây là **đề xuất để thử trên pilot**, chưa được giảng viên xác nhận và chưa kích hoạt trong runtime. Bản v0.1 ban đầu được soạn trước khi lấy mẫu; nay đã có [khảo sát 206 video và 36 ca ranh giới](13-pilot-findings.md) để xem xét điều chỉnh. Nguồn và cách chạy nằm ở [khảo sát YouTube](12-youtube-pilot.md).

Đề xuất bắt đầu với hai tầng nhãn để tránh nhánh quá ít mẫu; chỉ tách tầng ba khi dữ liệu cho thấy cần thiết. Không coi các nhánh dưới đây là toàn bộ chủ đề của mạng xã hội.

| Node ID | Cha | Tên / nội dung thuộc nhánh | Ranh giới, phản ví dụ minh họa |
| --- | --- | --- | --- |
| `technology` | root kỹ thuật | Công nghệ: thiết bị và phần mềm | Không gán chỉ vì video được quay bằng điện thoại |
| `personal_devices` | `technology` | Thiết bị cá nhân: điện thoại, máy tính, thiết bị đeo/phụ kiện | Hướng dẫn thao tác ứng dụng nằm ở software; nếu có cả hai, ghi trường hợp đa chủ đề |
| `software` | `technology` | Phần mềm: tính năng ứng dụng, công cụ làm việc | Đánh giá pin phần cứng không thuộc nhánh này |
| `beauty` | root kỹ thuật | Làm đẹp: chăm sóc da, trang điểm | Tâm sự cá nhân của beauty creator không tự thuộc làm đẹp |
| `skincare` | `beauty` | Chăm sóc da: làm sạch, chống nắng, quy trình dưỡng da | Trang điểm tạo màu môi thuộc makeup |
| `makeup` | `beauty` | Trang điểm: mỹ phẩm trang điểm và kỹ thuật sử dụng | Kem dưỡng da thuần túy thuộc skincare |
| `food` | root kỹ thuật | Ẩm thực: món ăn, chế biến, trải nghiệm ăn uống | Không gán vì có cảnh ăn thoáng qua trong hành trình |
| `cooking` | `food` | Chế biến: hướng dẫn nguyên liệu, thao tác nấu | Chỉ thưởng thức món tại quán thuộc dining |
| `dining` | `food` | Trải nghiệm món/quán, món ăn địa phương | Nếu trọng tâm là hành trình khám phá, cân nhắc travel hoặc ghi đa chủ đề |
| `travel` | root kỹ thuật | Du lịch: điểm đến, hành trình, trải nghiệm địa phương | Video chỉ review một quán không tự là du lịch |
| `destinations` | `travel` | Hành trình, điểm tham quan, phương tiện/lưu trú phục vụ chuyến đi | So sánh thiết bị công nghệ không nhằm trải nghiệm điểm đến thuộc technology |
| `local_experiences` | `travel` | Trải nghiệm đời sống/văn hóa tại điểm đến | Không ép nội dung văn hóa độc lập, không có ngữ cảnh du lịch, vào nhánh này |

Ví dụ trong bảng là ví dụ biên soạn để phân biệt nhãn, không phải dữ liệu thu thập hoặc ground truth.

Chính sách **đề nghị để trình duyệt**, chưa phải quyết định đã chốt:

- Đơn vị là toàn bộ một video; input pilot chỉ gồm title/description. Không suy từ creator ID hoặc kiến thức ngoài input.
- Cho phép nhiều đường dẫn nếu mỗi nhánh có nội dung trọng tâm riêng; không dùng sự nhắc tên thoáng qua để gán thêm nhánh. Ghi lại ca bất đồng để chốt định nghĩa trọng tâm.
- Cho phép dừng ở node cha khi có đủ bằng chứng cho miền nhưng chưa đủ cho nhánh con. Báo coverage theo tầng, không tính như đúng ở lá.
- `insufficient_information`: input không đủ để xác định; `out_of_taxonomy`: biết chủ đề nhưng cây không có nhánh phù hợp; `needs_review`: có bất đồng/chưa áp dụng được quy tắc. Không dùng các trạng thái này như node của cây.
- `unlabeled` chỉ là trạng thái công việc gán nhãn, chưa phải output classifier.
- Khi duyệt cây, cấp version chính thức riêng; không tái sử dụng `example-v0` hoặc mặc định `pilot-v1` của prototype.

Sau khi lấy dữ liệu thật, thay ví dụ biên soạn bằng ID nội dung đã khảo sát và bổ sung thống kê support trước khi xin xác nhận.

Kết quả pilot lần 01 đã bổ sung các ví dụ thật và phản ví dụ trong `13-pilot-findings.md`. Bản v0.1 thiếu các miền như tóc, ô tô, gia dụng, game và tự sự cá nhân; bản thiết kế v0.2 ở trên đã mở rộng theo yêu cầu nhóm. Các ca giao giữa công nghệ/du lịch và ẩm thực/văn hóa vẫn cần được dùng để xác nhận đa nhãn. Chưa có support nhãn được người gán xác nhận.
