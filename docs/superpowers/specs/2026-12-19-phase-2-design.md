# TCF Trainer giai đoạn 2: lộ trình, kiến thức, chép chính tả, dữ liệu mở

Ngày: 2026-12-19 · Trạng thái: chờ duyệt · Nối tiếp `docs/design.md` và `docs/research/2026-12-19-nguon-du-lieu-va-lo-trinh.md`

## 1. Mục đích

Người dùng đang ở khoảng A2 và nghe yếu. Mục tiêu là trình độ họ tự chọn (mặc định B1), thi TCF trước tháng 6/2027.

App giai đoạn 1 cho luyện tập hằng ngày nhưng **không dạy kiến thức mới theo thứ tự**: người học có thể gặp câu hỏi về subjonctif trước khi được học subjonctif. Giai đoạn 2 thêm:

1. **Lộ trình** gồm các bài học xếp từ trình độ hiện tại đến trình độ mục tiêu, tự chia theo số tuần còn lại.
2. **Phần Kiến thức**: bài ngữ pháp có ví dụ và bài tập nhỏ, chủ đề từ vựng, mẹo làm bài TCF. Mở được bất cứ lúc nào, sắp theo lộ trình.
3. **Chép chính tả kiểu mới**:
   - Ctrl để nghe lại.
   - Enter để kiểm tra từng từ.
   - Từ đúng hiện đúng, từ sai hiện sai, **không lộ đáp án**, để nghe lại rồi sửa tiếp.
4. **Dữ liệu mở** đã tải về (Tatoeba, Service-Public, FLELex, Lexique): làm thêm bài nghe chép bằng giọng người thật, bài đọc B1–B2, và gắn cấp độ tự động.
5. **Đề giữ riêng** để đo tiến bộ, tách hẳn khỏi kho luyện tập.

Người dùng đã chọn cách A (lộ trình theo bài học), thay vì chỉ luyện thích ứng (B) hoặc lịch cố định theo tuần (C). B không có thứ tự học kiến thức mới. C không thay đổi theo kết quả học.

## 2. Nguyên tắc học (vì sao thiết kế như vậy)

- **Học trước, dùng ngay:** mỗi bài học giới thiệu một điểm ngữ pháp và khoảng 12–15 từ, rồi cho nghe và đọc **chính những thứ vừa học**.
- **Bài vừa sức:** bài nghe và đọc chọn sao cho khoảng 95 % số từ người học đã biết, và xác suất làm đúng khoảng 70 %.
- **Tự nhớ lại thay vì đọc lại:** mỗi bài học kết thúc bằng câu hỏi, không chỉ đọc lý thuyết. Chép chính tả bắt người học tự nghe ra từ, không cho xem đáp án ngay.
- **Ôn ngắt quãng và trộn lẫn:** từ vựng ôn theo FSRS. Khoảng 30 % thời gian mỗi ngày dành cho bài của các bài học cũ và điểm yếu, trộn lẫn với nhau.
- **Phản hồi ngay, đúng chỗ:** sai câu nào có giải thích tiếng Việt và link đến bài ngữ pháp liên quan.
- **Nghe nhiều:** nghe và chép chính tả vẫn chiếm khoảng 45 % thời gian. Có mục "Nghe ngoài" với link RFI và TV5Monde; app ghi số phút nghe mà không lưu nội dung.

## 3. Lộ trình

### 3.1 Bài học (unit)

- **Định nghĩa** trong `content/path/core.yaml`. Mỗi bài học có:
  - `id`, `level`, `title_vi`
  - `grammar_note_ids` (một hoặc hai điểm)
  - `theme` (một trong 15 chủ đề), `format_focus` (dạng bài nghe hoặc đọc chính, không bắt buộc)
- **Nội dung luyện của bài học được chọn theo các trường đã có**, không phải gắn lại nội dung cũ:

  | Phần | Cách chọn |
  |---|---|
  | Ngữ pháp | Câu có `grammar_note_id` thuộc bài học |
  | Từ mới | Từ cùng `level` và `theme` |
  | Nghe, đọc, chép chính tả | Cùng `level`, ưu tiên cùng `theme`, rồi đến cấp và chủ đề lân cận |

  Bài học thiếu nội dung thì báo trong trang Lộ trình (dựa vào báo cáo độ phủ hiện có).
- **Số lượng:** khoảng 8 bài A2, 12 bài B1, 8 bài B2. C1 thêm sau, cùng định dạng.

### 3.2 Một bài học diễn ra thế nào (khoảng 3–5 ngày, 60 phút mỗi ngày)

1. **Học:** đọc bài ngữ pháp với ví dụ có audio, làm 4–6 câu kiểm tra nhanh, học từ mới của chủ đề.
2. **Luyện:** khoảng 70 % thời gian kế hoạch ngày lấy từ kho của bài học (nghe, đọc, ngữ pháp, chép chính tả). 30 % còn lại là ôn và điểm yếu (mục 5).
3. **Kiểm tra cuối bài:** 10 câu trộn từ kho của bài học, ưu tiên câu chưa từng làm. Nếu thiếu thì lấy câu làm lâu nhất, và trang Lộ trình báo bài học đó thiếu nội dung. Đạt 80 % thì xong bài và mở bài tiếp. Chưa đạt thì thêm một ngày luyện vào đúng các câu sai.
4. **Bỏ qua:** làm bài kiểm tra cuối bài ngay từ đầu. Đạt 80 % thì bỏ qua được bài học đó.

### 3.3 Lập lộ trình

- **Điểm bắt đầu:** bài đầu tiên ở cấp độ ước lượng của người học, lấy theo phần yếu nhất trong nghe, đọc và ngữ pháp. Các bài trước đó hiện là "có thể bỏ qua".
- **Điểm kết thúc:** bài cuối cùng ở cấp mục tiêu. Đổi mục tiêu thì lộ trình tính lại; tiến độ cũ được giữ.
- **Nhịp độ:** số bài còn lại chia cho (số tuần đến ngày thi − 4). Bốn tuần cuối dành cho thi thử và ôn điểm yếu. Nếu nhịp quá nhanh (hơn 2 bài mỗi tuần), app báo cho người học và gợi ý tăng số phút mỗi ngày hoặc hạ mục tiêu.
- **Trang Lộ trình:**
  - Bản đồ bài học theo cấp, mỗi bài có trạng thái: xong, đang học, chưa mở, có thể bỏ qua.
  - % hoàn thành, ngày dự kiến xong, và các mốc đề giữ riêng.

## 4. Phần Kiến thức

- **Ngữ pháp:**
  - Danh sách bài ngữ pháp theo cấp, theo đúng thứ tự trên lộ trình.
  - Mỗi bài gồm: phần giải thích tiếng Việt (đã có 22 bài, mở rộng lên khoảng 30), **ví dụ** tiếng Pháp và tiếng Việt có audio, **lỗi hay gặp**, và **4–6 câu kiểm tra nhanh**.
  - Bài ngữ pháp mở được bất cứ lúc nào, không bị khóa.
- **Từ vựng theo chủ đề:** danh sách từ theo chủ đề và cấp, kèm số từ đã học và đã thuộc (lấy từ FSRS).
- **Mẹo TCF:** 6–8 ghi chú về chiến thuật làm bài: đọc câu hỏi trước khi nghe, loại trừ phương án, phân bổ thời gian phần đọc, các dạng câu hỏi hay gặp. Viết theo mô tả công khai của đề thi, không chép đề.
- **Mở rộng schema** `grammar_notes`: thêm `examples` (danh sách `fr` và `vi`), `pitfalls_vi`, `quick_check` (câu trắc nghiệm, cùng định dạng với câu ngữ pháp). Audio ví dụ do Piper tạo như hiện nay.

## 5. Chọn bài: lộ trình cộng điểm yếu

Giữ khung planner hiện có (khoảng độ khó, mức ưu tiên, kế hoạch cố định trong ngày), thêm các thay đổi sau:

- **Kho của bài học đang học** chiếm khoảng 70 % số bài mỗi phần. Ngày đầu của bài học có thêm nhiệm vụ "Học bài: <tên bài ngữ pháp>".
- **30 % còn lại là ôn và điểm yếu:**
  - Mỗi bài có điểm `|expected(điểm người học, độ khó) − 0,70|`. Bài có điểm thấp hơn (gần mức vừa sức) được chọn trước.
  - Bài thuộc chủ điểm, dạng bài hoặc bài ngữ pháp có khoảng cách lớn so với điểm của cả phần được ưu tiên.
  - Chủ điểm có dưới 5 lần làm được cộng điểm thăm dò.
- **Câu sai** được làm lại sau 2 ngày, rồi sau 7 ngày.
- **Độ khó bài đọc và chép chính tả cũng học được:** bài đọc lấy trung bình độ khó các câu hỏi; chép chính tả học theo độ chính xác lần đầu.

## 6. Chép chính tả kiểu mới

### 6.1 Cách dùng

| Phím hoặc thao tác | Tác dụng |
|---|---|
| **Ctrl** (bấm rồi thả, không kèm phím khác) | Nghe lại câu hiện tại. Ctrl+C, Ctrl+V… vẫn hoạt động bình thường, không phát âm thanh |
| **Enter** | Kiểm tra từng từ |
| Shift+Enter | Xuống dòng (như hiện tại) |
| Nút "Gợi ý chữ đầu", "Chậm 0.8×", "Xem đáp án", "Câu tiếp" | Như mô tả dưới đây |

### 6.2 Kiểm tra từng từ, không lộ đáp án

- Sau khi bấm Enter, **ô gõ vẫn sửa được**. Ngay dưới ô gõ hiện lại câu đã gõ:
  - Từ đúng: màu xanh.
  - Từ sai: màu đỏ gạch dưới, chỉ hiện chữ người học đã gõ.
  - Từ thừa: gạch ngang.
  - Chỗ thiếu từ: hiện ô trống `▁▁▁`.
- **Không hiện từ đúng** cho đến khi câu đúng 100 % hoặc người học bấm "Xem đáp án".
- Người học nghe lại (Ctrl), sửa, rồi Enter tiếp. Lặp đến khi đúng hết.
- Khi đúng 100 %: hiện "Chính xác", Enter chuyển sang câu tiếp.
- Khi bấm "Xem đáp án": hiện bảng so sánh đầy đủ như hiện nay, Enter chuyển sang câu tiếp.

### 6.3 Ghi điểm

- **Lần kiểm tra đầu tiên** của mỗi câu là điểm được ghi lại (`DictationAttempt.accuracy`). Điểm này dùng cho kế hoạch ngày, độ khó và thống kê, để việc sửa nhiều lần không làm điểm đẹp giả.
- Ghi thêm số lần kiểm tra và đã xem đáp án hay chưa.
- **Từ viết sai** được thêm vào sổ từ khi câu kết thúc (đúng hết hoặc xem đáp án), lấy theo lần kiểm tra đầu tiên.
- **API:** `POST …/check` nhận thêm `reveal: bool`.
  - Khi `reveal` là false và câu chưa đúng hết: chỉ trả trạng thái từng từ của chữ đã gõ, cùng vị trí và số lượng chỗ thiếu. Không trả từ đúng.
  - Khi `reveal` là true hoặc câu đã đúng hết: trả đầy đủ như hiện nay.

### 6.4 Bài chép chính tả từ Tatoeba (giọng người thật)

- Mỗi bài là 6–8 câu Tatoeba cùng cấp và cùng chủ đề, có audio người thật.
- Bài nào có audio **CC BY-NC** thì nằm trong `content-local/`. Bài có audio **CC BY-SA** được vào `content/`, và gói đó ghi rõ giấy phép CC BY-SA.
- **Audio người thật được tải một lần** khi nhập (`tatoeba.org/audio/download/{id}`, tối đa 1 file mỗi giây) và lưu ở `data/audio/human/`. Schema có thêm `audio_source: tts | human`.

## 7. Dữ liệu mở

Dữ liệu thô đã tải vào `data/sources/` (git bỏ qua). `manifest.json` ghi URL, giấy phép, sha256 và ngày tải.

- **Lệnh mới** trong CLI `tcf`:
  - `tcf sources fetch <tên>`: tải lại có kiểm tra sha256. Chỉ dùng file dump chính thức, không crawl HTML.
  - `tcf tag <file>`: gắn cấp độ bằng bảng FLELex, dự phòng bằng Lexique.
  - `tcf candidates <nguồn> --level B1 --theme logement`: xuất ứng viên cho Claude soạn câu hỏi.
- **Bộ gắn cấp độ:**
  - Một văn bản ở cấp L khi ít nhất 95 % từ (bỏ tên riêng và số) có cấp FLELex ≤ L. Cộng thêm một bậc nếu dày đặc ngữ pháp khó.
  - Hiệu chỉnh trên 100 mục đã có nhãn. Chỉ dùng khi lệch tối đa một cấp ≥ 90 %.
  - Ghi `level_source: auto | reviewed`.
- **Lọc Tatoeba:**
  - Bỏ câu có tag trích dẫn, văn học, tiếng lóng, thô tục hoặc "@check".
  - Ưu tiên câu có audio, dài 5–15 từ.
  - Nghĩa tiếng Việt do Claude soạn. Chỉ 55 câu có audio kèm bản dịch tiếng Việt của Tatoeba.
- **Bài đọc từ Service-Public:**
  - Cắt thành đoạn 150–300 từ theo tiêu đề con, gắn chủ đề theo `dc:subject`.
  - Claude soạn 3 câu hỏi kèm `evidence`. Ghi nguồn "Service-Public.gouv.fr / DILA", URL của trang và ngày.
- **Schema mới:**
  - `source` (`name`, `url`, `licence`, `author`, `retrieved`): bắt buộc với mọi mục không tự soạn.
  - `split: practice | exam`
  - `evidence`: bắt buộc với câu nghe và câu đọc mới.
  - `level_source`, `audio_source`
- **Quy tắc giấy phép** trong `tcf validate`:
  - `content/` chỉ nhận: tự soạn, CC0, CC BY, CC BY-SA, Licence Ouverte.
  - NC và giấy phép không rõ chỉ được ở `content-local/` (git bỏ qua, Docker gắn chỉ đọc).
  - `CREDITS.md` có thêm phần sinh tự động từ trường `source`.
- **Kiểm tra đáp án:**
  - `tcf check`: `evidence` có thật trong văn bản, phương án không trùng nhau, đáp án đúng không thường là phương án dài nhất, văn bản không bị dùng hai lần, đề giữ riêng không trùng kho luyện tập.
  - Claude giải mù, và thử giải không có bài đọc, khi soạn.
  - `tcf items report` dựa trên các lần trả lời.
  - Nút "Báo lỗi câu này": câu bị báo tạm ẩn cho đến khi được sửa.

## 8. Đề giữ riêng

- Mục có `split: exam` không bao giờ được chọn trong luyện tập, kiểm tra đầu vào, kế hoạch ngày, bài kiểm tra cuối bài học hay chép chính tả. Có test riêng cho từng nơi chọn bài.
- **Ba đề song song** A, B, C, mỗi đề 29 + 18 + 29 câu, sắp từ dễ đến khó. Giai đoạn 2 làm **đề A**; đề B và C làm khi bạn yêu cầu soạn thêm nội dung.
- **Thi thử:** bấm giờ 25 / 15 / 45 phút, không xem lại, không cập nhật độ khó câu hỏi.
  - Ước tính điểm bằng mô hình Rasch dựa trên độ khó các câu, hiện kèm khoảng sai số và ghi rõ là ước tính.
  - **Thang điểm quy đổi sang CECR phải đối chiếu với tài liệu chính thức** "Grilles de niveaux du TCF" trước khi hiển thị cấp độ.
- Làm xong một đề thì đề đó chuyển sang kho luyện tập để xem lại lời giải.

## 9. Khối lượng nội dung giai đoạn 2

| Loại | Hiện có | Thêm | Nguồn |
|---|---|---|---|
| Bài học trên lộ trình | 0 | 28 (A2 8, B1 12, B2 8) | Tự soạn |
| Bài ngữ pháp | 22 | +8, và thêm ví dụ, lỗi hay gặp, câu kiểm tra nhanh cho cả 30 bài | Tự soạn |
| Mẹo TCF | 0 | 6–8 | Tự soạn |
| Câu ngữ pháp | 128 | +100, để mỗi bài ngữ pháp có ít nhất 8 câu | Tự soạn |
| Câu nghe | 80 | +80 | Tự soạn, đọc bằng Piper |
| Bài đọc | 20 | +25 | Service-Public (B1–B2), tự soạn (A2) |
| Chép chính tả | 30 | +40 | Tatoeba, giọng người thật |
| Đề giữ riêng | 0 | Đề A, 76 câu (cần thêm vài câu A1 và C1) | Tự soạn và Service-Public |

## 10. Không làm trong giai đoạn 2

Wikinews, Common Voice, Lingua Libre (giai đoạn 3 nếu cần), đề B và C, nội dung C1 đầy đủ, AI chạy trong app, luyện nói và viết, deploy.

## 11. Thất bại nếu

- Lộ trình bắt người học làm những gì đã biết mà không cho bỏ qua, hoặc không theo kịp ngày thi mà không cảnh báo.
- Chép chính tả lộ đáp án trước khi người học tự sửa, hoặc phím Ctrl làm hỏng các phím tắt sao chép và dán.
- Có câu trong đề giữ riêng lọt vào luyện tập.
- Có nội dung với giấy phép NC hoặc không rõ trong `content/` công khai.
- Đáp án sai. Học sai còn tệ hơn không học.

## 12. Những gì Claude đã tự quyết (người dùng kiểm tra lại)

- Số bài học (8 / 12 / 8), bài học kéo dài 3–5 ngày, ngưỡng qua bài 80 %, tỉ lệ 70 % bài mới và 30 % ôn.
- Nội dung bài học chọn theo trường có sẵn (cấp, chủ đề, bài ngữ pháp), không gắn lại nội dung cũ.
- Bốn tuần cuối trước ngày thi dành cho thi thử và ôn.
- Chép chính tả ghi điểm theo lần kiểm tra đầu tiên. Phím Ctrl chỉ phát khi bấm và thả Ctrl không kèm phím khác.
- Giai đoạn 2 chỉ làm đề A trong ba đề giữ riêng.
- Làm trên nhánh `phase-2` tách từ `phase-1`. Trước đó làm nốt rà soát cuối của phase 1, nạp nội dung và xóa dữ liệu chạy thử.
- Chia thành hai kế hoạch: **2a nền tảng** (lộ trình, Kiến thức, chép chính tả, schema, các lệnh dữ liệu, đề giữ riêng, thi thử) và **2b nội dung** (soạn và nhập theo mục 9).
