# Nguồn dữ liệu và lộ trình luyện TCF cá nhân: nghiên cứu và kế hoạch

Ngày: 2026-12-19 · Trạng thái: nghiên cứu, chờ người dùng quyết định · Chưa sửa code, chưa tải dữ liệu

## 1. Kết luận ngắn

1. **Không có nguồn mở nào cung cấp sẵn câu hỏi trắc nghiệm kiểu TCF.** Đề chính thức, sách luyện thi và các trang luyện TCF đều có bản quyền. Nguồn mở chỉ cho ta **nguyên liệu**: câu, bài báo, văn bản hành chính, giọng đọc thật, danh sách từ có gắn cấp độ. Câu hỏi vẫn phải soạn. Claude soạn trong Claude Code khi bạn yêu cầu, đúng như bản thiết kế, app không gọi AI.
2. **RFI không được tải về hay crawl, kể cả để dùng riêng.** Điều kiện sử dụng của France Médias Monde (áp dụng cho francaisfacile.rfi.fr) cấm thu thập và trích xuất, thủ công hay tự động. Họ khai báo từ chối khai thác dữ liệu (TDM opt-out) và chỉ cho phép xem và nghe cá nhân. TV5Monde chưa xác minh được (công cụ của tôi bị chặn), nên tạm coi như RFI: **chỉ đặt link**.
3. **Nguồn dùng được ngay:**
   - Tatoeba: câu có giọng người thật.
   - Service-Public.fr: văn bản hành chính, rất giống bài đọc TCF.
   - Wikinews: tin tức cho B2 và C1.
   - Lexique và FLELex: tần suất từ và cấp độ CECR, dùng để gắn cấp độ.
   - Common Voice: giọng thật nhiều vùng, chỉ để trên máy.
   - Lingua Libre: phát âm từ.
4. **Chia nội dung thành hai nơi.**
   - `content/` (công khai trên GitHub): chỉ nội dung tự soạn hoặc giấy phép cho phép chia sẻ lại.
   - `content-local/` (git bỏ qua): nguồn chỉ được dùng cá nhân hoặc không được chia sẻ lại.
5. **Đề kiểm tra tiến bộ phải tách khỏi kho luyện tập ngay từ dữ liệu**, bằng trường `split: exam`. Code luyện tập không bao giờ chọn những câu này, và có test để giữ quy tắc đó.

## 2. App hiện chọn bài như thế nào (đã đọc code)

| Phần | Hiện tại | Hạn chế liên quan đến kế hoạch này |
|---|---|---|
| Độ khó câu hỏi | `Question.difficulty` khởi đầu theo cấp độ (A2=250, B1=350…), học dần theo Elo (k_item=8) | Bài đọc và chép chính tả dùng độ khó cố định theo cấp, không học được |
| Trình độ người học | `SkillRating` theo phần và theo chủ điểm | Có lưu điểm theo chủ điểm nhưng **planner không dùng**, chỉ dùng điểm của cả phần |
| Chọn bài | Khoảng độ khó [điểm − 75, min(điểm + 100, mục tiêu + 100)], mở rộng dần nếu thiếu bài. Ưu tiên: chưa làm → sai cách đây hơn 2 ngày → còn lại | Chưa nhắm vào điểm yếu theo chủ điểm, dạng bài hay chủ điểm ngữ pháp |
| Kiểm tra đầu vào | Lấy từ cùng kho với luyện tập | Câu đã làm trong bài kiểm tra đầu vào sau đó lại xuất hiện khi luyện |
| Dữ liệu trả lời | `Attempt.chosen` lưu phương án đã chọn | Chưa được dùng để phát hiện câu hỏi lỗi |
| Schema nội dung | Không có trường nguồn, giấy phép, `split` hay bằng chứng cho đáp án | Cần thêm trước khi nhập dữ liệu ngoài |
| Thi thử, ước tính điểm | Chưa có (giai đoạn 2) | Đề giữ riêng là đầu vào của thi thử |

## 3. Đánh giá từng nguồn

Nhãn "Đã xác minh" nghĩa là tôi đã đọc trang điều kiện hoặc trang tải trong lần nghiên cứu này. "Chưa xác minh" nghĩa là không mở được trang, nên không được dựa vào.

### 3.1 Dùng được

| Nguồn | Nội dung có ích | Cách lấy | Điều kiện | Chất lượng | Dùng cho |
|---|---|---|---|---|---|
| **Tatoeba** | Câu tiếng Pháp, liên kết bản dịch (tiếng Anh nhiều, tiếng Việt ít), tag, **audio người thật** cho một phần câu | File xuất hằng tuần (`downloads.tatoeba.org/exports/`, CSV hoặc tar.bz2): câu theo ngôn ngữ, `links`, `sentences_with_audio` (có cột giấy phép của từng audio), `sentences_CC0` | Câu: CC BY 2.0 FR, một phần CC0. **Mỗi audio có giấy phép riêng**: trường giấy phép trống thì không được dùng ngoài Tatoeba. Đã xác minh | Người dùng tự đóng góp nên có câu sai hoặc gượng. Cần lọc: chỉ lấy câu có audio, ưu tiên người đóng góp tin cậy, bỏ câu quá ngắn | Chép chính tả bằng giọng thật (A2–B1), câu ví dụ cho từ vựng, câu ngắn "nghe rồi chọn" |
| **Service-Public.fr** (dữ liệu trên data.gouv.fr) | Hướng dẫn thủ tục hành chính: thuê nhà, giấy tờ, việc làm, sức khỏe, giao thông | Bộ dữ liệu "Fiches pratiques" dạng XML trên data.gouv.fr. Lưu ý: phiên bản 3.3 của luồng dữ liệu bị gỡ từ 4/5/2026, cần chọn phiên bản đang còn | Licence Ouverte 2.0. Phải ghi "Service-Public.gouv.fr / DILA", URL, tên file và ngày. Đã xác minh qua data.gouv.fr | Tiếng Pháp chuẩn, chính xác, đúng chủ đề đời sống. Văn hơi dài và khô, cần cắt thành đoạn 150–300 từ | Bài đọc B1–B2 kiểu thông báo và hướng dẫn, rất giống TCF |
| **Wikinews (tiếng Pháp)** | Tin tức ngắn | Bản dump của Wikimedia hoặc MediaWiki API, không crawl HTML | Bài trước 2/1/2025: CC BY 2.5. Bài từ 2/1/2025: CC BY-SA 4.0. Ảnh có giấy phép riêng. Phải ghi tác giả, tiêu đề, link. Đã xác minh | Không đều: có bài viết vội, ít bài mới. Cần lọc theo độ dài và chất lượng | Bài đọc B2–C1 dạng bài báo |
| **Lexique 4** | Tần suất của khoảng 190.000 dạng từ (tính trên phụ đề phim), lemma, hình thái, phiên âm | Một file zip (`lexique.org/databases/Lexique/Lexique415.zip`) | CC BY-SA 4.0, kèm trích dẫn bài báo năm 2026. Đã xác minh | Tốt, là chuẩn trong nghiên cứu. Tần suất phụ đề gần với tiếng nói, có lợi cho phần nghe | Gắn cấp độ, chọn từ vựng thông dụng |
| **FLELex** | Tần suất của từng lemma ở từng cấp A1–C2, đếm trên giáo trình và sách đọc FLE. Bản CRF có 17.871 lemma, gồm cả cụm từ | Tải từ trang CENTAL (UCLouvain). Máy chủ bị timeout khi tôi thử; còn có bản trên Hugging Face (FrancophonIA/FLELex) | **CC BY-NC-SA 4.0**: không thương mại, chia sẻ cùng giấy phép. Xác minh qua kết quả tìm kiếm, chưa đọc được trang tải | Gắn cấp độ trực tiếp theo CECR nên rất hợp. Kho văn bản gốc là sách giáo khoa, nên thiếu từ đời thường mới | Tín hiệu chính để gắn cấp độ. **Để trong `content-local/` hoặc `data/`, không commit** |
| **Common Voice FR** (Mozilla Data Collective) | Khoảng 1.200 giờ câu đọc bởi nhiều giọng (nhiều vùng, có cả Canada, Bỉ, châu Phi) | Tải từ Mozilla Data Collective (cần tài khoản, **bạn tự tạo**). Bản đầy đủ khoảng 28 GB, chỉ lấy một phần | CC0. Nhưng một số bản trên Data Collective yêu cầu **không đăng lại, không chia sẻ lại** và không tìm danh tính người nói. Đã xác minh qua trang dữ liệu | Chất lượng thu âm không đều. Chỉ dùng clip có nhiều phiếu bầu tốt | Chép chính tả và nghe câu với **giọng không phải Pháp chính quốc**, bù cho hạn chế của Piper. **Chỉ để trên máy** |
| **Lingua Libre** | Phát âm từ bởi người thật | Qua Wikimedia Commons | CC BY-SA 4.0 theo trang dự án. Cần kiểm tra trên trang từng file | Tốt cho từ đơn | Phát âm thật trong thẻ từ vựng (thay giọng TTS) |
| **UniversalCEFR (phần tiếng Pháp)** | Câu và văn bản tiếng Pháp có nhãn A1–C2 | Hugging Face | Ghi theo từng bản ghi, nhiều bản ghi là CC BY-NC-SA. Chưa đọc được trang dữ liệu | Không dùng làm bài học | **Chỉ dùng để đo độ chính xác** của bộ gắn cấp độ. Không commit |
| **Piper TTS** (đang dùng) | Giọng đọc cho mọi văn bản | Đã có | Đã ghi trong CREDITS.md | Hội thoại tự nhiên vừa phải, chỉ có giọng Pháp chính quốc | Hội thoại và thông báo tự soạn |

### 3.2 Chỉ đặt link, không tải về

| Nguồn | Lý do |
|---|---|
| **RFI, Le français facile** | Điều kiện sử dụng của France Médias Monde (điều 6.1) cấm sao chép, kể cả tải về hay in, và cấm chuyển nội dung sang nơi khác. Họ cấm thu thập và trích xuất tự động hay thủ công, kể cả để huấn luyện AI, và khai báo `tdm-reservation` theo luật Pháp. Không có ngoại lệ cho giáo dục. Đã xác minh |
| **TV5Monde Apprendre** | Không đọc được điều kiện của chính trang này (công cụ bị chặn). Điều kiện của TV5MONDEplus chỉ cho xem riêng trong gia đình; trang khuyến khích dùng mã nhúng chứ không tải về. Chưa xác minh, nên coi như RFI |
| **Đề mẫu của France Éducation international** | Chỉ có 7 câu nghe, 3 câu ngữ pháp và 4 câu đọc, làm trực tuyến. Trang pháp lý ghi "Tous les autres contenus… couverts par le droit d'auteur". Dùng để **hiểu dạng đề**, và bạn có thể tự làm trên trang của họ |
| podcastfrancaisfacile.com và các podcast FLE khác | Không tìm thấy điều kiện sử dụng, nên mặc định là có bản quyền |
| Sách luyện thi, trang "đề TCF", nhóm chia sẻ đề | Có bản quyền, và có thể là đề thật bị lộ. Tuyệt đối không dùng |

**Cách tận dụng các nguồn chỉ có link:** app thêm mục "Nghe ngoài" có link đến các bài RFI và TV5Monde theo cấp độ. Bạn tự nghe trên trang của họ rồi bấm "đã nghe 10 phút". App tính thời gian đó vào kế hoạch ngày mà không lưu nội dung nào.

### 3.3 Chưa xác minh, cần kiểm tra trước khi dùng

- **Vikidia:** trang giấy phép trả lỗi 403. Không được giả định là CC BY-SA.
- **kaikki.org (Wiktionary dạng dữ liệu):**
  - Trang không ghi giấy phép.
  - Dữ liệu lấy từ Wiktionary tiếng Anh nên nghĩa giải thích bằng tiếng Anh.
  - File tiếng Pháp đã bị đánh dấu sắp gỡ.
  - Chỉ nên dùng để kiểm tra giống và từ loại.
- **LibriVox (sách nói phạm vi công cộng):** chưa kiểm tra. Văn cổ, cấp C1 trở lên, ưu tiên thấp.
- **Thang điểm 100–699 so với CECR:**
  - Trang chính thức chỉ nói điểm được quy ra cấp độ CECR.
  - Bảng ngưỡng nằm trong file PDF "Grilles de niveaux du TCF", nhưng tôi không đọc được (máy thiếu công cụ đọc PDF).
  - Các ngưỡng trong `rating.py` (B1 = 300–399…) cần được đối chiếu với file đó **trước khi làm phần ước tính điểm**.

## 4. Gắn cấp độ và chủ điểm

### 4.1 Cấp độ: hai bước

**Bước 1, ước lượng trước khi soạn câu hỏi** (dùng lệnh `tcf tag`, chạy trên máy):

1. Tách từ và đưa từ về lemma.
2. Tra FLELex để lấy **cấp thấp nhất mà lemma đã xuất hiện đủ nhiều**. Lemma không có trong FLELex thì dùng tần suất Lexique làm dự phòng. Bỏ qua tên riêng và số.
3. **Độ phủ từ vựng:** cấp của văn bản là cấp L thấp nhất mà ít nhất 95 % từ đã có ở cấp ≤ L. Mốc 95–98 % là ngưỡng hiểu bài thường dùng; sẽ hiệu chỉnh ở bước 6.
4. **Ngữ pháp:** đếm dấu hiệu của các thì và cấu trúc khó (subjonctif, plus-que-parfait, passé simple, đại từ quan hệ ghép, câu bị động, gérondif). Vượt ngưỡng thì cộng nửa bậc hoặc một bậc.
5. **Độ dài và tốc độ:** độ dài câu trung bình. Với audio thì tính thêm số từ mỗi phút.
6. **Hiệu chỉnh:** chạy trên 80 câu nghe và 20 bài đọc đã soạn (đã có nhãn), cộng phần tiếng Pháp của UniversalCEFR. Báo tỉ lệ đúng cấp và tỉ lệ lệch tối đa một cấp. Chỉ dùng bộ gắn cấp khi lệch tối đa một cấp ≥ 90 %.

Kết quả ghi vào `level` kèm `level_source: auto|reviewed`. Người duyệt có thể sửa.

**Bước 2, học từ dữ liệu sau khi dùng:**
- Elo của câu hỏi đã có sẵn.
- Mở rộng thêm cho bài đọc (độ khó = trung bình các câu hỏi của bài) và chép chính tả (độ khó học từ độ chính xác).
- Câu nào có độ khó học được lệch quá 100 điểm so với nhãn cấp độ thì vào báo cáo để gắn lại cấp.

### 4.2 Chủ điểm

- **Giữ danh sách 15 chủ đề đang dùng:** travail, logement, santé, transports, études, loisirs, environnement, médias, administration, consommation, relations, alimentation, voyage, technologie, société.
- **Gắn tự động:**
  - Lấy chuyên mục có sẵn từ nguồn: chuyên mục của Service-Public, thể loại của Wikinews, tag của Tatoeba.
  - Cộng thêm một bộ từ khóa cho mỗi chủ đề, viết thành file YAML trong repo.
- **Thêm chiều dạng bài** (dialogue, announcement, voicemail, interview, news, notice, email, ad, article, letter): điểm yếu thường nằm ở dạng bài nhiều hơn ở chủ đề.
- **Câu ngữ pháp** đã có `grammar_note_id`, dùng nó làm chủ điểm ngữ pháp.

## 5. Kiểm tra đáp án

Mục tiêu: không câu nào có hai đáp án đúng hoặc không có đáp án đúng. Kiểm tra theo bốn lớp, từ rẻ đến đắt.

1. **Schema (đã có):** đủ 4 phương án, chỉ số đáp án hợp lệ, id không trùng.
2. **Kiểm tra tự động bằng lệnh mới `tcf check`:**
   - Các phương án khác nhau sau khi chuẩn hóa dấu và chữ hoa.
   - Đáp án đúng không thường xuyên là phương án dài nhất: thống kê theo gói, cảnh báo khi trên 40 %.
   - Vị trí đáp án đều (test đã có).
   - Câu nghe và câu đọc **bắt buộc có trường `evidence`**: một đoạn trích nguyên văn từ bài đọc hoặc lời thoại làm căn cứ cho đáp án. Lệnh kiểm tra đoạn trích đó có thật trong văn bản.
   - Mỗi văn bản chỉ dùng ở một nơi: không xuất hiện ở hai gói, và không nằm cả trong kho luyện tập lẫn đề giữ riêng (so mã băm văn bản và id nguồn).
3. **Giải mù khi soạn.** Phần này làm trong Claude Code, không nằm trong app:
   - Một phiên Claude mới, không thấy đáp án, giải lại từng câu. Câu nào trả lời khác đáp án thì gắn cờ.
   - **Thử không có bài đọc:** giải câu hỏi mà không đưa văn bản. Nếu vẫn đúng thì câu hỏi đang kiểm tra hiểu biết chung chứ không kiểm tra kỹ năng đọc, nên phải sửa.
   - Bạn duyệt nhanh danh sách câu bị gắn cờ, và một mẫu ngẫu nhiên 10 % số câu.
4. **Thống kê sau khi dùng,** dùng `Attempt.chosen` đã có sẵn (lệnh `tcf items report`):
   - Một phương án sai được chọn nhiều hơn đáp án đúng.
   - Người học có điểm cao lại sai nhiều hơn người điểm thấp. Với một người dùng duy nhất thì so theo thời gian: lúc điểm cao sai, lúc điểm thấp đúng.
   - Tỉ lệ đúng gần 0 % hoặc 100 % sau nhiều lần làm.
   - Thêm nút "Báo lỗi câu này" trong app, lưu vào một bảng riêng. Câu bị báo lỗi tạm ẩn cho đến khi được sửa.

Với chép chính tả lấy từ Tatoeba hay Common Voice, văn bản gốc chính là đáp án. Vẫn phải nghe lại mẫu để chắc audio khớp với văn bản.

## 6. Nhập dữ liệu vào app

### 6.1 Các bước xử lý dữ liệu

```
tải về ─► chuẩn hóa ─► chọn ứng viên ─► soạn câu hỏi ─► kiểm tra ─► duyệt ─► nhập
(fetch)    (clean)      (tag + lọc)     (Claude Code)  (check)    (bạn)    (import)
```

- **Tải về** (`tcf sources fetch <tên>`):
  - Chỉ dùng file dump và API chính thức, không crawl HTML.
  - Có giới hạn tốc độ và tuân theo robots.txt.
  - File lưu vào `data/sources/<tên>/<ngày>/`, kèm `manifest.json` ghi URL, sha256, giấy phép, ngày tải và câu ghi nguồn.
- **Chuẩn hóa:** làm sạch văn bản, tách câu, bỏ phần trùng.
- **Chọn ứng viên** (`tcf candidates`): gắn cấp độ và chủ điểm, lọc theo độ dài, xuất danh sách ứng viên cho từng cấp và chủ điểm còn thiếu (đọc từ báo cáo độ phủ đã có trong API).
- **Soạn câu hỏi:** bạn bảo Claude "soạn 10 bài đọc B1 chủ đề logement từ ứng viên". Claude viết YAML có câu hỏi, `evidence` và thông tin nguồn.
- **Kiểm tra và duyệt:** các lớp ở mục 5.
- **Nhập:** `tcf import /content /content-local`. Lệnh import hiện có đã cập nhật theo id, chỉ cần nhận thêm nhiều thư mục.

### 6.2 Thay đổi schema dự kiến

| Trường | Áp dụng cho | Ý nghĩa |
|---|---|---|
| `source` (`name`, `url`, `licence`, `author`, `retrieved`) | Mọi mục không tự soạn | Bắt buộc với dữ liệu ngoài. `tcf validate` từ chối mục thiếu trường này. CREDITS.md tạo tự động từ đây |
| `split: practice \| exam` | Câu hỏi, bài đọc, chép chính tả | Mặc định `practice` |
| `evidence` | Câu nghe và câu đọc | Đoạn trích làm căn cứ cho đáp án |
| `level_source: auto \| reviewed` | Mọi mục | Cấp độ do máy gắn hay đã được người duyệt |
| `audio_source: tts \| human`, kèm giấy phép audio | Câu nghe, chép chính tả, từ vựng | Audio người thật mang giấy phép riêng |

Quy tắc giấy phép, kiểm tra bằng `tcf validate`:
- `content/` chỉ nhận: tự soạn, CC0, CC BY, CC BY-SA (ghi rõ), Licence Ouverte.
- NC, "không chia sẻ lại" và các giấy phép không rõ chỉ được nằm trong `content-local/`.
- Docker gắn thêm `./content-local:/content-local:ro`.

**Lưu ý về CC BY-SA:** một gói có văn bản CC BY-SA (Wikinews sau 2025, Lingua Libre) thì câu hỏi soạn dựa trên văn bản đó nên dùng cùng giấy phép. Repo đang theo giấy phép MIT, nên ghi trong CREDITS.md rằng gói đó theo CC BY-SA. Phần code vẫn là MIT.

## 7. Chọn bài theo trình độ và điểm yếu (phiên bản 2)

Giữ nguyên khung hiện tại (khoảng độ khó, các mức ưu tiên, bài kế hoạch cố định trong ngày) và thêm ba thứ.

1. **Nhắm vào xác suất làm đúng khoảng 70 %.** Mỗi bài có điểm phù hợp `|expected(điểm người học, độ khó) − 0,70|`, dùng hàm `expected` có sẵn trong `rating.py`. Bài vừa sức hơn được chọn trước, thay vì chọn ngẫu nhiên trong khoảng.
2. **Trọng số điểm yếu:**
   - Khoảng cách = điểm của phần − điểm của chủ điểm (dữ liệu đã được lưu). Tính tương tự theo dạng bài và chủ điểm ngữ pháp.
   - Khoảng 60 % số bài lấy từ 3 chủ điểm hoặc dạng bài yếu nhất. 40 % còn lại trải đều, để không học lệch.
   - Chủ điểm có dưới 5 lần làm được cộng điểm thăm dò, vì ta chưa biết bạn mạnh hay yếu ở đó.
3. **Ôn lại câu sai và phân bổ theo khoảng cách đến mục tiêu:**
   - Câu sai được làm lại sau 2 ngày, rồi sau 7 ngày. Hiện app chỉ có mốc 2 ngày.
   - Tỉ lệ các phần mỗi ngày điều chỉnh theo khoảng cách đến mục tiêu. Phần cách mục tiêu xa nhất được cộng tối đa 10 điểm phần trăm, phần nghe luôn ít nhất 25 %.
   - Mục tiêu vẫn do bạn chọn (A2, B1, B2, C1). Trần độ khó là mục tiêu + 100, như hiện tại.

Mọi điều trên kiểm tra được bằng test với hạt giống ngẫu nhiên cố định, giống planner hiện tại.

## 8. Đề giữ riêng để đo tiến bộ

- **Tách hẳn:** mục có `split: exam` không bao giờ xuất hiện ở luyện tập, kiểm tra đầu vào, kế hoạch ngày hay chép chính tả. Lọc ngay trong truy vấn, kèm test riêng: có câu `exam` trong cơ sở dữ liệu nhưng `select_items` và `placement_question_ids` không bao giờ trả về nó.
- **Ba đề song song** A, B, C. Mỗi đề đủ 29 câu nghe, 18 câu ngữ pháp và 29 câu đọc, sắp từ dễ đến khó như đề thật. Tổng cộng 228 câu.
- **Phân bổ cấp độ mỗi đề** (tôi đề xuất, vì FEI không công bố): A1 3 · A2 6 · B1 8 · B2 7 · C1 4 · C2 1 cho mỗi phần 29 câu, và tỉ lệ tương tự cho phần 18 câu. Như vậy cần nội dung A1, C1 và C2, những cấp hiện chưa có, để đề không bị "đụng trần" khi bạn tiến bộ.
- **Lịch dùng:** đề A vào tháng 1/2027 làm mốc đầu, đề B vào tháng 3, đề C vào tháng 5, trước kỳ thi tháng 6.
  - Mỗi đề chỉ làm một lần.
  - Làm xong, đề đó mới chuyển sang kho luyện tập để xem lại lời giải.
- **Không cập nhật độ khó từ đề giữ riêng.** Làm như chế độ kiểm tra đầu vào (k_item = 0). Điểm ước tính tính bằng mô hình Rasch: ước lượng năng lực từ các câu đã biết độ khó, kèm khoảng sai số, và ghi rõ là ước tính.
- **Chống lộ đề:** đề giữ riêng có mã băm văn bản không trùng với bất kỳ mục luyện tập nào (lệnh `tcf check` kiểm tra). Từ vựng và chép chính tả không lấy câu từ bài của đề.

## 9. Lộ trình triển khai đề xuất

| Giai đoạn | Việc | Kết quả kiểm tra được |
|---|---|---|
| **0. Bạn quyết định** (không code) | Chọn nguồn từ mục 3.1. Nếu muốn giọng nhiều vùng thì tự tạo tài khoản Mozilla Data Collective. Tự đọc điều kiện của TV5Monde. Gửi tôi file PDF bảng ngưỡng điểm TCF hoặc chép bảng ra | Danh sách nguồn đã duyệt |
| **1. Nền tảng** | Thêm các trường schema ở mục 6.2. `content-local/` và gắn vào Docker. Quy tắc giấy phép trong `tcf validate`. `tcf check` (evidence, trùng lặp, đáp án dài nhất). Lọc `split: exam` kèm test | Test mới đỏ rồi xanh. Nội dung hiện có vẫn hợp lệ |
| **2. Gắn cấp độ** | `tcf sources fetch` cho Lexique và FLELex. `tcf tag` và báo cáo hiệu chỉnh trên 100 mục đã có nhãn | Lệch tối đa một cấp ≥ 90 % |
| **3. Nguồn đầu tiên** | Tatoeba (câu và audio người thật), Service-Public (bài đọc). Có ứng viên, Claude soạn, kiểm tra 4 lớp, nhập | +20 bài chép chính tả giọng thật, +15 bài đọc B1–B2 |
| **4. Đề giữ riêng** | Soạn đề A trước (76 câu), cần thêm nội dung A1 và C1. Đề B và C soạn dần | Có đề A trước buổi kiểm tra mốc đầu |
| **5. Chọn bài v2, thi thử** | Mục 7 và chế độ thi thử bấm giờ có ước tính điểm | Test planner, kiểm tra trên trình duyệt |
| **6. Mở rộng** | Wikinews (B2–C1), Common Voice (giọng nhiều vùng, trên máy), Lingua Libre (phát âm từ), mục "Nghe ngoài" có link RFI và TV5Monde | Theo nhu cầu |

Giai đoạn 1–3 vừa một kế hoạch triển khai như phase 1. Giai đoạn 4 chủ yếu là soạn nội dung.

## 10. Rủi ro

- **Nguồn mở hầu như không có hội thoại nghe tự nhiên** kiểu TCF. Phần nghe vẫn phải dựa vào kịch bản tự soạn và Piper. Giọng thật (Tatoeba, Common Voice) chỉ là câu đơn, và tài liệu nghe thật lâu thì đến từ các link ngoài.
- **FLELex** có máy chủ không ổn định và giấy phép NC: luôn giữ trên máy. Nếu không tải được thì dùng tần suất Lexique, nhưng gắn cấp độ kém chính xác hơn.
- **Gắn cấp độ tự động sai vài bậc** với văn bản chuyên ngành. Có bước hiệu chỉnh, và Elo sẽ sửa dần sau khi dùng.
- **Dữ liệu chỉ từ một người dùng** nên thống kê câu hỏi cần nhiều lần làm mới có ý nghĩa. Lớp 3 (giải mù) mới là kiểm tra chính.
- **Điều kiện sử dụng có thể đổi.** Ghi ngày đọc điều kiện vào `manifest.json`, và đọc lại trước mỗi lần tải mới.
