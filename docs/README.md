# Bộ tài liệu đồ án

**Runtime hiện hành sau refactor 11/12/2026:** xem [README](../README.md),
[context](PROJECT_CONTEXT.md), [Airflow Celery](10-airflow.md) và [V2](19-v2-pipeline.md).
Một `docker-compose.yaml` chạy toàn stack; source ở `projects/kol_content_intelligence/src/kol/`,
DAG ở `dags/`, Dockerfile ở `base/`. Các mốc cũ bên dưới cần đọc theo ngày ghi nhận.

Bộ tài liệu này chuyển hướng đề tài đã thống nhất thành kế hoạch có thể triển khai và kiểm chứng. Ngày khởi tạo: **25/11/2026**.

**Bắt đầu cho phiên làm việc mới:** đọc [AGENTS.md](../AGENTS.md) và [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md). Context tổng hợp phạm vi, tiến độ đã kiểm chứng đến 30/11/2026, tool crawler/API annotation bên ngoài, giới hạn và bước tiếp theo; các tài liệu thiết kế bên dưới cung cấp chi tiết theo chủ đề.

**Cập nhật phạm vi cùng ngày:** giảng viên giới hạn AI vào phân loại chủ đề theo cây; chưa cung cấp taxonomy. Chỉ đạo riêng này được ưu tiên so với đề xuất AI rộng trong tài liệu chung. Runtime vẫn là prototype cũ; xem [thiết kế AI](05-ai-design.md) và [bản thảo taxonomy](11-topic-taxonomy.md).

## Thứ tự đọc

1. [Đề cương và phạm vi](01-project-proposal.md).
2. [Yêu cầu và nghiệm thu](02-requirements.md).
3. [Kiến trúc hệ thống](03-architecture.md).
4. [Kế hoạch dữ liệu](04-data-plan.md).
5. [Thiết kế AI](05-ai-design.md).
6. [Kế hoạch đánh giá](06-evaluation-plan.md).
7. [Lộ trình triển khai](07-roadmap.md).
8. [Quyết định và rủi ro](08-decisions-and-risks.md).
9. [Thiết lập và phát triển](09-development.md).
10. [Điều phối bằng Airflow](10-airflow.md).
11. [Bản thảo cây chủ đề](11-topic-taxonomy.md).
12. [Khảo sát YouTube và công cụ lấy mẫu](12-youtube-pilot.md).
13. [Kết quả khảo sát YouTube lần 01](13-pilot-findings.md).
14. [Thiết kế cây chủ đề mở rộng v0.2](14-topic-taxonomy-v0.2.md) — bản đề xuất hiện tại, kèm JSON taxonomy.
15. [Thiết kế hệ thống đa nền tảng/đa phương thức](15-multimodal-system.md) — cập nhật đầu vào ngày 29/11/2026, hợp đồng V2 và trạng thái triển khai.
16. [Served AI với Ollama](16-ollama-served-ai.md) — service/client HTTP V2, Llama text local và giới hạn tích hợp.
17. [Speech-to-text qua Groq Whisper](17-speech-to-text.md) — API/CLI video local, cache/provenance, cấu hình key và giới hạn.
18. [AI tự mở rộng cây](18-automatic-taxonomy.md) — policy tự thêm nhánh, snapshot/runtime registry, rollback và giới hạn.
19. [Pipeline V2 hoàn chỉnh theo chức năng](19-v2-pipeline.md) — nhập Drive, media, vision, queue/streaming, PostgreSQL, profile/dashboard, reprocess và Airflow.
20. [Served AI qua Tailscale](20-remote-ai-tailscale.md) — hai máy Windows, Ollama remote, preflight host/container và hướng dẫn máy đồng đội.
21. [Hồ sơ creator xuyên phiên](21-creator-profiles.md) — danh tính tài khoản, chọn revision hiện hành, chống đếm trùng và truy vết lượt nhập.
22. [Theo dõi creator tự động](22-collection-automation.md) — collector Compose, lịch thu bài, bằng chứng nối tài khoản, hồ sơ person và giới hạn nguồn thật.
23. [Bàn giao từng bài streaming](23-streaming-handoff.md) — checkpoint tăng dần, outbox độc lập, backpressure, profile bucket, số liệu và replay V2 có nhịp.
24. [Nguồn TikTok công khai](24-tiktok-public-source.md) — embed discovery, browser metadata/session media, lỗi nguồn, giới hạn và smoke thật.
25. [Lưu và xóa video](25-media-retention.md) — retention, audit và giới hạn thu thập lại.
26. [Dashboard](26-dashboard-workspaces.md) — tổng quan, creator và vận hành.
27. [Phân loại có bằng chứng](27-grounded-topic-classification.md) — route/refine và kiểm tra nguồn.
28. [Airflow quản lý lịch creator](28-airflow-collection-scheduling.md) — dispatch, workflow từng lượt, retry và pause/resume.
29. [Comment qua API ngoài](29-comment-intelligence.md) — mẫu TikTok, đối tượng/khía cạnh/sắc thái, quota, queue và profile riêng.
30. [Lựa chọn model đã train](30-trained-classifier.md) — adapter văn bản, policy/fallback và hợp đồng predictor.
31. [Gán nhãn dataset Drive](31-dataset-annotation.md) — media/STT/OCR, Claude → local, checkpoint và nhãn đề xuất chờ duyệt.
32. [Train PhoBERT và train tiếp](32-phobert-training.md) — baseline CPU 16 nhóm lớn, dataset version, checkpoint và kết quả thử nghiệm.
33. [Training GPU trên Colab](33-colab-training.md) — notebook, bundle Drive, full encoder, checkpoint/resume và trạng thái chạy thật.

## Tài liệu nguồn trong thư mục

- [Hướng dẫn đồ án SE363](Hướng%20dẫn%20đồ%20án%20môn%20SE363%20–%20Phát%20triển%20ứng%20dụng%20trên%20nền%20tảng%20dữ%20liệu%20lớn.pdf): trang 1–2 nêu yêu cầu chung; trang 6 mô tả đề tài số 13, Dynamic KOL/KOC Content Intelligence.
- [Slide hướng dẫn đồ án](SE363_Project_Guidance_Deck.pptx.pdf): trang 4–8 về kiến trúc, AI và đánh giá; trang 17 về lộ trình và sản phẩm bàn giao.
- [Ảnh tổng quan SE363](Copy%20of%20SE363.png): minh họa luồng offline/online và các cách triển khai AI.

## Cách hiểu trạng thái tài liệu

- **Yêu cầu môn học:** rút ra từ tài liệu giảng viên, như streaming/near-real-time, AI đủ sâu, đánh giá AI và hệ thống, giải thích khả năng mở rộng.
- **Thiết kế đề xuất:** lựa chọn của project để đáp ứng yêu cầu; được điều chỉnh khi có bằng chứng thực nghiệm.
- **Chưa chốt:** thiếu thông tin về nguồn dữ liệu, tài nguyên hoặc nhân sự; không được coi là cam kết đã hoàn thành.

Chưa có rubric chấm điểm chi tiết, ngưỡng latency/F1 bắt buộc hay yêu cầu xử lý đủ mọi loại media trong tài liệu nguồn. Không tự biến mốc thử nghiệm của nhóm thành yêu cầu của giảng viên.

Khi thay đổi phạm vi, cập nhật đồng thời yêu cầu, kế hoạch đánh giá và lộ trình; ghi lý do vào [nhật ký quyết định](08-decisions-and-risks.md).
