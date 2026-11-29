# Thiết kế cây chủ đề mở rộng v0.2

Ngày thiết kế: **29/11/2026**. Phiên bản: `draft-0.2`, trạng thái **đề xuất, chưa duyệt, chưa kích hoạt trong runtime**. Bản này thay v0.1 làm thiết kế để thảo luận theo yêu cầu mở rộng của nhóm. Pilot 206 video giúp nhận diện một số ranh giới; chưa đủ để xác nhận mọi nhánh trong cây.

Đầu vào mục tiêu đã cập nhật thành đa phương thức theo [thiết kế hệ thống](15-multimodal-system.md), nhưng không thay node/version của cây trong lượt cập nhật input này. Cây đã được đóng gói cho endpoint/validator V2 để kiểm tra cấu trúc; “chưa kích hoạt” ở đây nghĩa là chưa có classifier và profile streaming sử dụng làm nhãn sản phẩm đã duyệt. Các ví dụ pilot bên dưới vẫn dựa vào metadata thu tại thời điểm khảo sát.

## Quy mô và cách đọc

- **16 lĩnh vực cấp 1, 61 nhánh cấp 2, 184 nhóm cấp 3, 18 nhãn cấp 4**.
- **279 node chủ đề**, trong đó **196 node lá**; không tính root kỹ thuật.
- Nhãn sâu từ 1 đến 4 tầng. Nhánh không cần tách thêm dừng ở tầng 3; không ép mọi nhánh sâu bằng nhau.
- Node cha có thể là điểm dừng khi chỉ đủ bằng chứng ở mức đó, theo chính sách đề xuất dưới đây.

File dữ liệu: [`kol-topics-draft-v0.2.json`](../data/taxonomies/kol-topics-draft-v0.2.json). Mỗi node có ID, tên, cha, độ sâu; mọi lĩnh vực và nhánh cấp 2 có mô tả phạm vi. Định nghĩa chi tiết cho mọi lá cần bổ sung ví dụ thật trước khi gán nhãn quy mô lớn.

## Các lĩnh vực cấp 1

| ID | Lĩnh vực | Ranh giới chính |
| --- | --- | --- |
| `technology` | Công nghệ | Thiết bị số, phần mềm, AI, mạng và bảo mật |
| `beauty` | Làm đẹp và chăm sóc cá nhân | Da, trang điểm, tóc, chăm sóc cơ thể và dịch vụ làm đẹp |
| `fashion` | Thời trang và phong cách | Trang phục, phụ kiện và phối đồ |
| `food` | Ẩm thực và đồ uống | Chế biến, thưởng thức, nguyên liệu và văn hóa ẩm thực |
| `travel` | Du lịch và khám phá | Hành trình, điểm đến và trải nghiệm chuyến đi |
| `home` | Nhà ở, gia dụng và không gian sống | Thiết bị gia đình, nội thất và chăm sóc nơi ở |
| `mobility` | Ô tô, xe máy và phương tiện cá nhân | Kỹ thuật xe, lựa chọn, sử dụng và bảo dưỡng |
| `health` | Sức khỏe thể chất, tinh thần | Dinh dưỡng, chăm sóc sức khỏe và thông tin bệnh lý |
| `sports` | Thể thao và rèn luyện | Tập luyện, môn thể thao, giải đấu và dụng cụ |
| `education` | Giáo dục, kỹ năng và nghề nghiệp | Học tập, đào tạo và năng lực nghề nghiệp cá nhân |
| `business_finance` | Kinh doanh, tài chính và tiêu dùng | Quản lý tiền, đầu tư, doanh nghiệp và kinh tế |
| `entertainment` | Nghệ thuật và giải trí | Phim, nhạc, biểu diễn, hoa hậu và văn hóa đại chúng |
| `gaming` | Trò chơi điện tử và esports | Tác phẩm game, kỹ năng chơi, thi đấu và ngành game |
| `family_lifestyle` | Gia đình, quan hệ và đời sống cá nhân | Quan hệ, nuôi dạy con, câu chuyện và lựa chọn lối sống |
| `nature_pets` | Động vật, cây trồng và môi trường | Thú cưng, nông nghiệp, sinh thái và bảo tồn |
| `society_culture` | Xã hội, văn hóa và kiến thức cộng đồng | Lịch sử, pháp luật, khoa học và vấn đề xã hội |

## Toàn bộ cây

```text
Nội dung
├── Công nghệ
│   ├── Thiết bị cá nhân
│   │   ├── Điện thoại thông minh
│   │   │   ├── Điện thoại Android
│   │   │   ├── Điện thoại iOS
│   │   │   └── Điện thoại dùng hệ điều hành khác
│   │   ├── Máy tính cá nhân
│   │   │   ├── Laptop
│   │   │   ├── Máy tính để bàn
│   │   │   └── Máy tính bảng
│   │   └── Thiết bị đeo và phụ kiện
│   │       ├── Đồng hồ, vòng đeo thông minh
│   │       ├── Tai nghe, loa cá nhân
│   │       └── Sạc, pin dự phòng, phụ kiện kết nối
│   ├── Thiết bị hình ảnh
│   │   ├── Máy ảnh, ống kính
│   │   ├── Camera hành động, gimbal, thiết bị quay
│   │   └── Màn hình, máy chiếu
│   ├── Phần mềm và dịch vụ số
│   │   ├── Hệ điều hành
│   │   ├── Ứng dụng làm việc và sáng tạo
│   │   └── Mạng xã hội, lưu trữ và dịch vụ số
│   ├── Trí tuệ nhân tạo
│   │   ├── Trợ lý AI và mô hình ngôn ngữ
│   │   ├── AI tạo ảnh, âm thanh, video
│   │   └── Ứng dụng AI và tự động hóa
│   └── Kết nối và an toàn số
│       ├── SIM, Internet, Wi-Fi, mạng di động
│       ├── Máy chủ, NAS, sao lưu dữ liệu
│       └── Bảo mật, quyền riêng tư, phòng tránh lừa đảo số
├── Làm đẹp và chăm sóc cá nhân
│   ├── Chăm sóc da
│   │   ├── Làm sạch da
│   │   │   ├── Sữa rửa mặt và làm sạch mặt
│   │   │   ├── Tẩy trang
│   │   │   └── Tẩy tế bào chết
│   │   ├── Dưỡng ẩm và hỗ trợ hàng rào da
│   │   ├── Chống nắng và bảo vệ da
│   │   └── Quy trình chăm sóc da theo nhu cầu
│   ├── Trang điểm
│   │   ├── Trang điểm nền, má và tạo khối
│   │   ├── Trang điểm mắt, môi
│   │   └── Trang điểm nghệ thuật, hóa trang SFX
│   ├── Chăm sóc và tạo kiểu tóc
│   │   ├── Dầu gội, dầu xả, làm sạch tóc
│   │   ├── Dưỡng tóc và chăm sóc da đầu
│   │   └── Cắt, nhuộm, tết và tạo kiểu tóc
│   └── Chăm sóc cá nhân và dịch vụ làm đẹp
│       ├── Chăm sóc cơ thể và vệ sinh răng miệng
│       ├── Nước hoa, chăm sóc móng
│       └── Spa, dịch vụ chăm sóc và thẩm mỹ
├── Thời trang và phong cách
│   ├── Trang phục
│   │   ├── Trang phục thường ngày
│   │   ├── Trang phục công sở, sự kiện
│   │   └── Đồ thể thao, trang phục chuyên dụng
│   ├── Giày dép và phụ kiện
│   │   ├── Giày, dép
│   │   ├── Túi, ba lô, hành lý cá nhân
│   │   └── Trang sức, đồng hồ thời trang, phụ kiện
│   └── Phối đồ và văn hóa thời trang
│       ├── Phối đồ theo dáng người, dịp và mùa
│       ├── Thiết kế, sàn diễn, xu hướng thời trang
│       └── Bảo quản, tái sử dụng và thời trang bền vững
├── Ẩm thực và đồ uống
│   ├── Chế biến và làm bánh
│   │   ├── Nấu món ăn
│   │   │   ├── Bữa cơm và món ăn gia đình
│   │   │   ├── Công thức món vùng miền, quốc tế
│   │   │   └── Món chay
│   │   ├── Làm bánh và món tráng miệng
│   │   └── Kỹ thuật sơ chế, chế biến, bảo quản thực phẩm
│   ├── Trải nghiệm ăn uống
│   │   ├── Nhà hàng, quán ăn
│   │   ├── Ẩm thực đường phố, chợ ẩm thực
│   │   └── Thưởng thức, so sánh món ăn và đồ ăn đóng gói
│   ├── Đồ uống
│   │   ├── Cà phê
│   │   ├── Trà
│   │   └── Nước ép, đồ uống pha chế, đồ uống có cồn
│   └── Nguyên liệu và văn hóa ẩm thực
│       ├── Nguyên liệu, gia vị, đặc sản
│       ├── Lịch sử và văn hóa món ăn
│       └── Lựa chọn, đánh giá chất lượng thực phẩm
├── Du lịch và khám phá
│   ├── Điểm đến và hành trình
│   │   ├── Thành phố, di tích, điểm tham quan
│   │   ├── Biển, núi, rừng và cảnh quan
│   │   └── Hành trình đường dài, du lịch tự túc
│   ├── Trải nghiệm địa phương
│   │   ├── Sinh hoạt, giao lưu cộng đồng
│   │   ├── Làng nghề, lễ hội, phong tục tại điểm đến
│   │   └── Hoạt động khám phá, giải trí tại điểm đến
│   ├── Lưu trú và di chuyển
│   │   ├── Khách sạn, homestay, resort
│   │   ├── Máy bay, tàu, xe khách, dịch vụ di chuyển
│   │   └── Cắm trại, nhà di động và lưu trú ngoài trời
│   └── Kinh nghiệm tổ chức chuyến đi
│       ├── Lịch trình, ngân sách chuyến đi
│       ├── Visa, giấy tờ, thủ tục chuyến đi
│       └── Chuẩn bị hành lý, an toàn và tình huống du lịch
├── Nhà ở, gia dụng và không gian sống
│   ├── Thiết bị gia dụng
│   │   ├── Nồi, bếp, tủ lạnh và thiết bị bếp
│   │   ├── Máy giặt, máy sấy, máy hút bụi
│   │   └── Quạt, điều hòa, lọc không khí
│   ├── Nội thất và thiết kế không gian
│   │   ├── Bàn ghế, giường tủ và đồ nội thất
│   │   ├── Trang trí, chiếu sáng và vật dụng nhà
│   │   └── Thiết kế, cải tạo nhà ở
│   ├── Chăm sóc và tổ chức nhà cửa
│   │   ├── Dọn dẹp, vệ sinh nhà cửa
│   │   ├── Sắp xếp, lưu trữ đồ dùng
│   │   └── Sửa chữa, bảo dưỡng và DIY gia đình
│   └── Nhà thông minh
│       ├── Camera, khóa, chuông cửa thông minh
│       ├── Điều khiển và tự động hóa nhà
│       └── Điện, nước và quản lý năng lượng tại nhà
├── Ô tô, xe máy và phương tiện cá nhân
│   ├── Ô tô
│   │   ├── Ô tô động cơ đốt trong
│   │   ├── Ô tô điện và hybrid
│   │   │   ├── Ô tô điện thuần
│   │   │   ├── Hybrid và plug-in hybrid
│   │   │   └── Xe điện mở rộng phạm vi REEV
│   │   └── So sánh, lựa chọn ô tô nhiều dòng
│   ├── Xe hai bánh và di chuyển cá nhân
│   │   ├── Xe máy động cơ đốt trong
│   │   ├── Xe máy điện, xe đạp điện
│   │   └── Xe đạp và phương tiện cá nhân khác
│   └── Sử dụng và chăm sóc xe
│       ├── Bảo dưỡng, sửa chữa, phụ tùng
│       ├── Kỹ năng lái, an toàn và trang bị xe
│       └── Sạc, nhiên liệu và chi phí sử dụng
├── Sức khỏe và chăm sóc thể chất, tinh thần
│   ├── Kiến thức và chăm sóc sức khỏe
│   │   ├── Phòng bệnh, vệ sinh, tiêm chủng
│   │   ├── Bệnh lý, triệu chứng và điều trị
│   │   └── Khám, xét nghiệm và trải nghiệm dịch vụ y tế
│   ├── Dinh dưỡng và chế độ ăn
│   │   ├── Ăn uống cân bằng và nhu cầu dinh dưỡng
│   │   ├── Dinh dưỡng trong quản lý cân nặng
│   │   └── Thực phẩm bổ sung, vi chất
│   ├── Sức khỏe tinh thần
│   │   ├── Căng thẳng, cảm xúc và sức khỏe tâm lý
│   │   ├── Trị liệu, tìm kiếm hỗ trợ và phục hồi
│   │   └── Thư giãn, chánh niệm và thực hành tinh thần
│   └── Sức khỏe trong sinh hoạt
│       ├── Giấc ngủ và nhịp sinh hoạt
│       ├── Tư thế, công thái học và phục hồi chức năng
│       └── Sức khỏe sinh sản, trẻ em và người cao tuổi
├── Thể thao và rèn luyện
│   ├── Tập luyện thể chất
│   │   ├── Gym, sức mạnh và thể hình
│   │   ├── Chạy bộ, đạp xe, bài tập sức bền
│   │   └── Yoga, Pilates, độ linh hoạt
│   ├── Môn thể thao và thi đấu
│   │   ├── Bóng đá, bóng rổ, bóng chuyền
│   │   ├── Cầu lông, tennis, bóng bàn
│   │   └── Võ thuật, bơi và các môn cá nhân khác
│   ├── Thể thao ngoài trời
│   │   ├── Trekking, leo núi
│   │   ├── Lướt sóng, chèo thuyền, lặn thể thao
│   │   └── Thể thao mạo hiểm và hoạt động sức bền ngoài trời
│   └── Dụng cụ và cộng đồng thể thao
│       ├── Dụng cụ và trang bị thể thao
│       ├── Giải đấu, kết quả và bình luận thể thao
│       └── Đời sống và hành trình vận động viên
├── Giáo dục, kỹ năng và nghề nghiệp
│   ├── Học tập và đào tạo
│   │   ├── Môn học phổ thông, ôn thi
│   │   ├── Đại học, du học, học nghề
│   │   └── Phương pháp học và công cụ học tập
│   ├── Ngôn ngữ
│   │   ├── Tiếng Anh
│   │   ├── Các ngoại ngữ khác
│   │   └── Phát âm, dịch thuật và giao tiếp ngôn ngữ
│   ├── Kỹ năng công nghệ và sáng tạo
│   │   ├── Lập trình, dữ liệu và phát triển hệ thống
│   │   ├── Thiết kế, chụp ảnh, quay và dựng nội dung
│   │   └── Tin học văn phòng, phân tích và tự động hóa công việc
│   └── Nghề nghiệp và phát triển bản thân
│       ├── CV, phỏng vấn, lựa chọn nghề
│       ├── Kỹ năng làm việc, lãnh đạo, giao tiếp
│       └── Quản lý thời gian, mục tiêu và thói quen học/làm
├── Kinh doanh, tài chính và tiêu dùng
│   ├── Tài chính cá nhân
│   │   ├── Ngân sách, tiết kiệm và quản lý chi tiêu
│   │   ├── Ngân hàng, thanh toán, vay và tín dụng
│   │   └── Bảo hiểm, thuế và kế hoạch tài chính
│   ├── Đầu tư và tài sản
│   │   ├── Cổ phiếu, trái phiếu, quỹ
│   │   ├── Bất động sản đầu tư, mua bán và cho thuê
│   │   └── Vàng, tài sản số và tài sản thay thế
│   ├── Kinh doanh và quản trị
│   │   ├── Khởi nghiệp, mô hình kinh doanh
│   │   ├── Marketing, bán hàng, thương mại điện tử
│   │   └── Quản trị, nhân sự, vận hành và chuỗi cung ứng
│   └── Tiêu dùng và kinh tế
│       ├── So sánh giá, khuyến mãi và kinh nghiệm mua sắm
│       ├── Bảo hành, đổi trả, quyền lợi người tiêu dùng
│       └── Thị trường, kinh tế vĩ mô và chính sách kinh tế
├── Nghệ thuật và giải trí
│   ├── Phim, truyền hình và nội dung nghe nhìn
│   │   ├── Nhận xét, phân tích phim và chương trình
│   │   ├── Hậu trường, diễn xuất, sản xuất phim
│   │   └── Chương trình truyền hình, web show, hoạt hình
│   ├── Âm nhạc
│   │   ├── Bài hát, MV, cover, trình diễn
│   │   ├── Nhạc cụ, sáng tác và kỹ thuật âm nhạc
│   │   └── Phân tích tác phẩm, nghệ sĩ và thị trường âm nhạc
│   ├── Văn hóa đại chúng
│   │   ├── Người nổi tiếng và sự kiện giải trí
│   │   ├── Hoa hậu, cuộc thi sắc đẹp
│   │   └── Fandom, trào lưu và văn hóa người hâm mộ
│   └── Nội dung sáng tạo giải trí
│       ├── Hài, tiểu phẩm, nội dung vui nhộn
│       ├── Vũ đạo và trình diễn múa
│       └── Mỹ thuật, thủ công nghệ thuật và triển lãm
├── Trò chơi điện tử và esports
│   ├── Tác phẩm và trải nghiệm game
│   │   ├── Đánh giá, giới thiệu trò chơi
│   │   ├── Chơi game, walkthrough, livestream gameplay
│   │   └── Bản cập nhật, nội dung mới trong game
│   ├── Kỹ năng và cộng đồng chơi
│   │   ├── Chiến thuật, mẹo và hướng dẫn chơi
│   │   ├── Cộng đồng, mod và sáng tạo trong game
│   │   └── Nghề streamer và hoạt động phát nội dung game
│   └── Esports và ngành game
│       ├── Giải đấu, đội tuyển, tuyển thủ esports
│       ├── Phát triển và thiết kế trò chơi
│       └── Thị trường, phát hành và sự kiện ngành game
├── Gia đình, quan hệ và đời sống cá nhân
│   ├── Quan hệ và giao tiếp đời sống
│   │   ├── Hẹn hò, tình yêu, hôn nhân
│   │   ├── Quan hệ gia đình, bạn bè
│   │   └── Giao tiếp, ranh giới và giải quyết xung đột đời sống
│   ├── Nuôi dạy và chăm sóc trẻ
│   │   ├── Chăm sóc trẻ sơ sinh, trẻ nhỏ
│   │   ├── Nuôi dạy, vui chơi và phát triển của trẻ
│   │   └── Đồ dùng trẻ em và tổ chức sinh hoạt với con
│   ├── Nhật ký và câu chuyện cá nhân
│   │   ├── Sinh hoạt thường ngày, một ngày của tôi
│   │   ├── Sinh nhật, cột mốc, nhìn lại trải nghiệm cá nhân
│   │   └── Tâm sự, hỏi đáp, lời nhắn với khán giả
│   └── Lựa chọn lối sống và sở thích
│       ├── Nếp sống, tối giản, cân bằng sinh hoạt
│       ├── Sưu tầm, sở thích và hoạt động giải trí cá nhân
│       └── Sống độc lập, sống chung và chuyển nơi sống
├── Động vật, cây trồng và môi trường
│   ├── Thú cưng
│   │   ├── Ăn uống, vệ sinh và chăm sóc thú cưng
│   │   ├── Huấn luyện, hành vi và tương tác thú cưng
│   │   └── Sức khỏe và dịch vụ thú y
│   ├── Cây trồng và nông nghiệp
│   │   ├── Cây cảnh, làm vườn tại nhà
│   │   ├── Trồng trọt, mùa vụ và nông sản
│   │   └── Chăn nuôi và thực hành nông nghiệp
│   └── Thiên nhiên và môi trường
│       ├── Động vật hoang dã và hệ sinh thái
│       ├── Bảo tồn, đa dạng sinh học
│       └── Rác thải, tài nguyên, khí hậu và sống xanh
└── Xã hội, văn hóa và kiến thức cộng đồng
    ├── Văn hóa và lịch sử
    │   ├── Di sản, phong tục, tín ngưỡng
    │   ├── Lịch sử, nhân vật và sự kiện lịch sử
    │   └── Sách, văn học và văn hóa đọc
    ├── Đời sống xã hội
    │   ├── Vấn đề xã hội và thảo luận công chúng
    │   ├── Thiện nguyện, hoạt động cộng đồng
    │   └── Tin tức, sự kiện và đời sống công dân
    ├── Pháp luật và kiến thức công dân
    │   ├── Quyền, nghĩa vụ và kiến thức pháp luật
    │   ├── Thủ tục hành chính, dịch vụ công
    │   └── Phân tích quy định và chính sách công
    └── Khoa học và kiến thức phổ thông
        ├── Vật lý, hóa học, sinh học và Trái Đất
        ├── Thiên văn và khám phá vũ trụ
        └── Tâm lý học, xã hội học và phương pháp nghiên cứu
```

## Nguyên tắc phân loại đề xuất

Đơn vị là một bài đăng/video. Cây mô tả **chủ đề nội dung**, không gán lĩnh vực theo danh tính creator. Review, hướng dẫn, livestream, Shorts, nội dung tài trợ, nền tảng, thương hiệu, quốc gia và sentiment là metadata riêng. Có thể phân biệt hoạt động bên trong một miền (chơi game so với phát triển game), nhưng không tạo một nhánh “Review” dùng chung để thay chủ đề.

Một node chỉ có một cha. Các nhóm con cùng cha không bắt buộc loại trừ nhau trong chế độ đa nhãn: một nội dung có thể vừa giới thiệu món gia đình vừa hướng dẫn món chay. Ngược lại, chỉ nhắc một chủ đề không đủ tạo thêm nhãn. Một số lá ghép các chủ đề gần nhau để giữ quy mô thiết kế; có thể tách tiếp khi có dữ liệu, không coi mọi dấu phẩy là một lớp riêng.

Quy trình gán đề nghị:

1. Đọc input thực tế có sẵn, xác định các nội dung trọng tâm; bỏ qua thông tin giới thiệu kênh/footer không liên quan khi ra quyết định nhưng giữ raw nguyên vẹn.
2. Với mỗi chủ đề trọng tâm, đi từ lĩnh vực xuống nhóm cụ thể nhất mà input đủ chứng cứ. Không suy thêm hệ điều hành, dòng xe hoặc kỹ thuật chỉ từ tên kênh hay kiến thức không có trong input; nếu chưa đủ thì dừng ở cha.
3. Lưu một hoặc nhiều đường dẫn hợp lệ theo ID. Mỗi đường dẫn cần đoạn text nguồn hoặc bằng chứng media có provenance để annotator kiểm tra. Đoạn chứng cứ không tự được coi là giải thích trung thực của model.
4. Không lưu riêng đường dẫn cha khi đã có một đường dẫn sâu hơn bao hàm nó. Có thể lưu nhiều nhánh con khác nhau nếu từng nhánh đều là trọng tâm.
5. Chỉ chọn `primary_topic` nếu có một chủ đề trội rõ ràng; nếu không thì để trống. Chưa đặt ngưỡng số giây hay số phần trăm thời lượng vì pilot chỉ có title/description.
6. Khi tính profile, hợp các node của tất cả đường dẫn và đếm mỗi content/node tối đa một lần. Đa nhãn khiến tỷ lệ các nhánh có thể cộng vượt 100%.

Không ép chọn lá khi nội dung bao quát. Ví dụ so sánh nhiều loại xe có thể vào `mobility.cars.car_comparisons`, hoặc dừng ở `mobility.cars` nếu input chưa làm rõ hoạt động. Video về skincare chung có thể dừng ở `beauty.skincare`. Khi đánh giá, báo coverage từng tầng và không tính dự đoán node cha là đúng ở lá.

Các trạng thái nằm **ngoài cây**:

| Trạng thái | Khi dùng | Không dùng để |
| --- | --- | --- |
| `classified` | Có ít nhất một đường dẫn được hỗ trợ bởi input | Báo model thành công ở mọi tầng dù chỉ dừng ở cha |
| `insufficient_information` | Input không đủ xác định chủ đề nào đáng tin cậy | Gom mọi nội dung có mô tả ngắn vào lỗi |
| `out_of_taxonomy` | Biết chủ đề nhưng không có node phù hợp, kể cả khi cây rộng | Tạo node “Khác” gom nhiều miền không liên quan |
| `needs_review` | Còn mâu thuẫn/rào cản quy tắc cần người phân xử | Giả là nhãn cuối đã duyệt |

`unlabeled`/`pending` là trạng thái công việc, lỗi timeout/schema/database là trạng thái vận hành. Nếu đã xác định một phần chủ đề nhưng còn phần chưa giải quyết, giữ đường dẫn ứng viên trong ghi chú và dùng `needs_review`; không tuyên bố phân loại đầy đủ.

## Ranh giới dễ nhầm và ví dụ

Ví dụ biên soạn dưới đây dùng để giải thích chính sách, không phải nhãn thật đã phân xử.

| Input / trọng tâm | Đường dẫn đề nghị | Ranh giới |
| --- | --- | --- |
| So sánh hai điện thoại Android | Công nghệ → Thiết bị cá nhân → Điện thoại → Android | Nếu input không nêu/không đủ nhận diện hệ điều hành thì dừng tại Điện thoại |
| Hướng dẫn bật tính năng hệ điều hành | Công nghệ → Phần mềm → Hệ điều hành | Không thêm Thiết bị chỉ vì nhắc model điện thoại |
| Hướng dẫn lập trình một ứng dụng | Giáo dục → Kỹ năng công nghệ → Lập trình | Review tính năng ứng dụng thuộc technology.software |
| Giới thiệu ba công cụ AI hỗ trợ làm việc | Công nghệ → AI → Trợ lý AI | Nếu trọng tâm là quản lý thời gian, cân nhắc education.careers thay vì chỉ vì công cụ được nhắc |
| Tẩy trang sau hóa trang | Làm đẹp → Chăm sóc da → Làm sạch → Tẩy trang | Nếu hướng dẫn tạo hóa trang SFX thì vào beauty.makeup.artistic |
| Dầu gội khô, làm tóc Braid | Làm đẹp → Chăm sóc tóc → Làm sạch / Tạo kiểu | Bệnh da đầu với trọng tâm chẩn đoán/điều trị thuộc health |
| Cách phối đồ đi tập | Thời trang → Trang phục → Đồ thể thao | Kỹ thuật tập luyện thuộc sports; đồ được mặc không tự tạo nhãn fashion |
| Hướng dẫn nấu món chay gia đình | Ẩm thực → Nấu món ăn → Món chay; thêm Bữa cơm gia đình nếu cả hai là trọng tâm | Không bắt buộc các nhánh con loại trừ nhau; không đếm trùng tổ tiên |
| Review món ở một quán | Ẩm thực → Trải nghiệm ăn uống → Quán ăn | Nhắc địa chỉ không tự tạo nhãn Du lịch |
| Hành trình khám phá vùng mới và ăn món địa phương | Du lịch → Điểm đến; Ẩm thực → Trải nghiệm ăn uống nếu có trọng tâm riêng | Chọn đa nhãn bằng chứng cứ nội dung, không bằng footer “du lịch ẩm thực” |
| Trekking giới thiệu cảnh đẹp | Du lịch → Điểm đến → Cảnh quan | Hướng dẫn kỹ thuật/huấn luyện trekking thuộc sports.outdoor_sports |
| Review robot hút bụi | Nhà ở → Thiết bị gia dụng → Thiết bị vệ sinh | Không vào technology chỉ vì thiết bị có chip/app |
| Tự động hóa robot hút bụi với hệ thống nhà | Nhà ở → Nhà thông minh → Tự động hóa nhà | Có thể thêm appliances khi thực sự đánh giá cả công năng máy |
| So sánh pin, bảo dưỡng xe REEV | Phương tiện → Ô tô → Ô tô điện và hybrid → REEV | Đi xe trong vlog không tự là review xe |
| Nhận xét ghế trên chuyến bay | Du lịch → Lưu trú và di chuyển → Dịch vụ di chuyển | Không thuộc mobility chỉ vì là phương tiện |
| Phân tích bữa ăn theo nhu cầu dinh dưỡng | Sức khỏe → Dinh dưỡng | Video tập trung công thức/hương vị thuộc food; không xác nhận lời khuyên sức khỏe bằng nhãn |
| Chơi game có đánh giá FPS của máy | Gaming → Chơi game; Công nghệ → Thiết bị nếu đánh giá hiệu năng là trọng tâm riêng | Livestream game đơn thuần không tự thuộc review phần cứng |
| Tin thi đấu esports | Gaming → Esports → Giải đấu | Giải đấu thể thao thể chất thuộc sports |
| Review thiết kế căn hộ để ở | Nhà ở → Nội thất → Thiết kế nhà | Phân tích mua/cho thuê để sinh lời thuộc business_finance.investing.property |
| Tham quan lễ hội trong một chuyến đi | Du lịch → Trải nghiệm địa phương → Lễ hội | Giải thích lịch sử/phong tục không gắn hành trình thuộc society_culture.culture_history |
| Video sinh nhật có lời kể về cuộc sống | Đời sống cá nhân → Nhật ký → Cột mốc | Title “Hôm nay vui quá” không đủ để tự gán daily_vlogs |

Với sức khỏe, tài chính và pháp luật, nhãn chỉ mô tả nội dung đang nói về gì, không bảo đảm thông tin đúng hoặc có giá trị tư vấn. Đây là quy tắc ngữ nghĩa của nhãn, không thêm tác vụ kiểm chứng vào phạm vi AI hiện tại.

## Đối chiếu một số ca pilot với bản mới

Các đường dẫn là đề nghị khảo sát, chưa sửa `annotations.jsonl` và chưa là nhãn ground truth. Đối chiếu dựa trên title/description đã lưu, chưa xem media.

| Video ID | Ca còn thiếu trong v0.1 | Ứng viên trong v0.2 |
| --- | --- | --- |
| `xnBk8EIhJ3k` | Dầu gội khô | `beauty.haircare.washing` |
| `VBQSERDzcnw` | Làm tóc Braid | `beauty.haircare.styling` |
| `YmGSHuqAPw4` | Thay đổi mẫu ô tô | `mobility.cars` — chưa tự suy loại truyền động từ title |
| `IG2Vf74sUvo` | Xe REEV | `mobility.cars.electric_hybrid.range_extended`; xem xét thêm ownership.maintenance nếu là trọng tâm riêng |
| `9RSPLB-SjTA` | Đồ gia dụng và pin sạc trong một video | Rà soát đa nhãn giữa `home.appliances` và `technology.devices.wearables.charging` |
| `k61-2ORhe8U` | Miss Universe | `entertainment.popular_culture.pageants` |
| `SSW_gxnnr84` | Lời nhắn với khán giả | `family_lifestyle.personal_stories.audience_messages` |
| `xrYu8VSyCIg` | SIM data, gói cước | `technology.infrastructure_security.connectivity` |
| `932UYCuip7I` | Sự cố an ninh mạng | `technology.infrastructure_security.cybersecurity` |
| `Yd3XskX6kc4` | Avatar/SFX chưa rõ trọng tâm | Vẫn `needs_review`: makeup.artistic hay film_tv; mở rộng cây không tự giải quyết thiếu bằng chứng |
| `mGK4UBOagcw` | “Vũ khí bí mật”, không có mô tả | Vẫn `insufficient_information` |
| `xWwj3Wk8kpo` | Title mơ hồ và footer kênh | Vẫn `insufficient_information` |

Không tính tỷ lệ “đã bao phủ” từ bảng này. Những nhánh mới như tài chính, thú cưng hoặc giáo dục chưa có tập nhãn được kiểm chứng trong pilot hiện tại.

## ID, phiên bản và hợp đồng output

ID đầy đủ phân biệt các tên lặp: `technology.software.productivity` và `education.careers.productivity` có nghĩa khác nhau. Không dựng ID bằng cách dịch tên hiển thị tại runtime. Các ID hiện là đề xuất; sau khi khóa phiên bản, đổi tên/cha/gộp/tách phải phát hành version mới.

Đường dẫn output chứa tất cả ID từ cấp 1 đến node kết thúc, bỏ root kỹ thuật. Ví dụ minh họa:

```json
{
  "content_id": "illustration-only",
  "input_version": "v1",
  "taxonomy_id": "kol-content-topics",
  "taxonomy_version": "draft-0.2",
  "model_version": "candidate-not-implemented",
  "status": "classified",
  "topic_paths": [
    [
      "beauty",
      "beauty.skincare",
      "beauty.skincare.cleansing",
      "beauty.skincare.cleansing.makeup_removal"
    ]
  ]
}
```

Đây là **hợp đồng minh họa cho thiết kế**, không phải response `/analyze` hiện hành. Cần kiểm tra version, node tồn tại, cha–con liên tiếp và chính sách đa nhãn. Một taxonomy version phải đi kèm một chính sách đã khóa; metadata `proposed` trong JSON hiện chưa phải cấu hình chạy thật.

v0.1 và v0.2 có khác cấu trúc/ý nghĩa: `personal_devices` cũ mở rộng thành nhiều nhóm dưới `technology.devices`; phần software cũ nay có nhánh AI riêng. Không tự đổi ID rồi coi nhãn cũ tương đương. Với 206 bản ghi vẫn chưa gán nhãn, nên gán theo phiên bản được duyệt sau cùng; dữ liệu đã gán ở bản khác cần rà soát/phân loại lại trước khi trộn thống kê.

## Cách đưa bản rộng vào thực nghiệm

1. Dùng toàn bộ cây này làm danh mục thiết kế; chọn một tập con có đủ dữ liệu cho thực nghiệm ban đầu. Khi chọn tập con phải giữ đầy đủ tổ tiên và version riêng, không âm thầm lược nhánh trong cùng một version.
2. Khảo sát nhiều creator cho mỗi lĩnh vực dự định triển khai. Giữ trạng thái dữ liệu từng node trong manifest dataset: chưa khảo sát, đã có mẫu, đã gán nhãn, đủ điều kiện đánh giá. Không tự đặt mọi node thành đã sẵn sàng.
3. Với nhánh cấp 4 ít mẫu, cho phép dừng tại cha hoặc tạm chưa train ở độ sâu đó theo chính sách được duyệt; báo support và coverage theo tầng.
4. Hoàn thiện codebook cho các lá sẽ gán: mô tả, điều kiện thuộc/không thuộc, ví dụ thật, phản ví dụ, ranh giới với lá gần nhất và bằng chứng cần có. Gán thử độc lập và ghi kết quả phân xử.
5. Khóa cây cùng chính sách, nhóm video cắt lại/tổng hợp và chia train/dev/test trước khi huấn luyện. Không coi 206 mẫu hiện tại đủ để học 196 nhãn lá.
6. Sau xác nhận, chuyển schema/inference/profile/UI/test đồng bộ. Bản thiết kế này chưa thay `rules-v1` và chưa thay dữ liệu mẫu runtime.
