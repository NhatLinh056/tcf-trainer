# TCF Trainer — Bản thiết kế

Ngày: 2026-12-19 · Trạng thái: chờ duyệt

## 1. Mục đích và lý do

Hai mục đích, quan trọng ngang nhau:

1. **Học:** giúp người dùng (đang ở khoảng A2, đọc và viết khá hơn, **nghe yếu**) đạt **B1 ở kỳ thi TCF tout public trước tháng 6/2027**, tức còn khoảng 6 tháng. **Trình độ mục tiêu chọn được** (A2, B1, B2 hoặc C1), B1 chỉ là mặc định. App không gắn cứng với B1.
2. **CV:** dự án để đưa vào CV khi ứng tuyển vị trí **Backend và AI**. Code, kiến trúc, test và tài liệu phải đủ tốt để nhà tuyển dụng đọc trên GitHub và để người dùng giải thích được khi phỏng vấn.

Kỳ thi gồm 3 phần bắt buộc, tất cả là trắc nghiệm:

| Phần | Số câu | Thời gian |
|---|---|---|
| Compréhension orale (nghe) | 29 | 25 phút |
| Maîtrise des structures de la langue (ngữ pháp, từ vựng) | 18 | 15 phút |
| Compréhension écrite (đọc) | 29 | 45 phút |

Không thi nói và viết. Thang điểm: 100–699, trong đó B1 là 300–399.

## 2. Mục tiêu, không làm, thất bại nếu

**Mục tiêu**
- Người dùng chọn trình độ mục tiêu và ngày thi, đổi được bất cứ lúc nào. Lộ trình, độ khó bài tập và dự báo tiến độ đều tính theo mục tiêu đã chọn.
- Mỗi ngày mở app là biết hôm nay cần học gì, khoảng 60 phút (chỉnh được), ưu tiên phần nghe.
- Luyện đủ 3 phần thi theo đúng dạng đề, cộng với từ vựng và chép chính tả.
- Thi thử đủ 76 câu, bấm giờ, ước tính điểm.
- Thêm bộ đề mới dễ dàng: thêm một file nội dung rồi chạy lệnh nhập.
- Repo sạch, có test, có CI (GitHub tự chạy test), README và tài liệu kiến trúc rõ ràng.

**Không làm**
- Không deploy lên mạng, chỉ chạy trên laptop.
- Không dùng API key hay dịch vụ AI trả phí.
- Không tự động sinh đề bằng AI. Đề do Claude soạn khi người dùng yêu cầu trong Claude Code, rồi lưu thành file trong repo.
- Không luyện nói và viết, không có nhiều tài khoản người dùng, không có app điện thoại.

**Thất bại nếu**
- App chạy được nhưng phải vào bằng các thao tác phức tạp, khiến người dùng bỏ học.
- Nội dung sai tiếng Pháp hoặc sai đáp án. Học sai còn tệ hơn không học.
- Repo chứa nội dung có bản quyền (đề TCF thật, nội dung chép từ sách luyện thi), làm hỏng giá trị của repo khi để công khai.
- Code quá phức tạp, người dùng không giải thích được khi phỏng vấn.

## 3. Ràng buộc

- Laptop Windows 11. Máy đã có: Docker 29, Python 3.14, Node 25, uv, git.
- Chạy được không cần mạng. Giọng đọc được tạo sẵn trên máy.
- Nội dung trong repo phải là **tự soạn** hoặc có **giấy phép mở** (ghi rõ nguồn trong `CREDITS.md`).
- Thư mục dự án: `D:\PUM\tcf-trainer`.

## 4. Các hướng đã cân nhắc

| Hướng | Ưu | Nhược | Kết quả |
|---|---|---|---|
| A. Web app chỉ có React + TypeScript, lưu dữ liệu trong trình duyệt | Nhanh làm, nhẹ | Không thể hiện kỹ năng backend | Loại |
| B. App desktop (Tauri hoặc Electron) | Có file cài .exe, có thông báo nhắc | Ít liên quan Backend/AI, nhà tuyển dụng khó dùng thử | Loại |
| **C. Full-stack: FastAPI + PostgreSQL + React, chạy bằng Docker** | Thể hiện đúng kỹ năng Backend và Python (ngôn ngữ chính của mảng AI) | Nhiều phần phải làm | **Chọn** |

Người dùng chọn C vì mục tiêu CV. Phần sinh đề bằng AI qua API đã bị **bỏ** theo yêu cầu: không dùng API key, không tự động sinh đề.

## 5. Công nghệ

- **Backend:** Python 3.12 (do uv/Docker quản lý; không dùng bản 3.14 trên máy để tránh thư viện chưa hỗ trợ), FastAPI, Pydantic v2, SQLAlchemy 2 và Alembic (quản lý thay đổi cấu trúc cơ sở dữ liệu), PostgreSQL 16. Test bằng pytest. Kiểm tra code bằng ruff và mypy.
- **Frontend:** React, TypeScript, Vite, TanStack Query. Giao diện tiếng Việt, nội dung học bằng tiếng Pháp.
- **Chạy:** `docker compose up` khởi động cơ sở dữ liệu, API và giao diện. Thêm một shortcut trên desktop mở app trong cửa sổ riêng của Edge (chế độ `--app`).
- **CI:** GitHub Actions chạy lint, kiểm tra kiểu, test backend, test frontend, và kiểm tra tính hợp lệ của nội dung.
- **Ngôn ngữ trong repo:** code, README và tài liệu bằng tiếng Anh, vì nhà tuyển dụng sẽ đọc. File này là ngoại lệ.

## 6. Các phần thể hiện kỹ năng Backend và AI, đều chạy trên máy

1. **Giọng đọc AI chạy offline (Piper TTS):** một lệnh tạo file âm thanh cho mọi câu hỏi nghe và bài chép chính tả. Hội thoại có nhiều người nói thì mỗi người một giọng, ghép lại có khoảng nghỉ. File được lưu cache theo mã băm nội dung, nên chỉ tạo lại khi văn bản thay đổi.
2. **Lịch ôn từ vựng bằng thuật toán FSRS:** thuật toán lặp lại ngắt quãng hiện đại. Tự cài đặt có test, hoặc dùng thư viện `fsrs` (giấy phép MIT) và bọc lại trong một service riêng.
3. **Học thích ứng:** ước lượng trình độ người dùng cho từng phần và từng chủ điểm, cùng độ khó của từng câu, theo kiểu xếp hạng Elo. App dùng các ước lượng này để chọn bài vừa sức và để ước tính điểm TCF.
4. **Nhập nội dung:** file YAML được kiểm tra bằng schema Pydantic, rồi nhập vào cơ sở dữ liệu theo id cố định, chạy lại nhiều lần vẫn ra cùng kết quả. Kèm báo cáo lỗi rõ ràng.
5. **API thiết kế chuẩn:** tài liệu OpenAPI tự sinh, chia lớp rõ ràng (router → service → repository), có test tích hợp với PostgreSQL thật.

## 7. Tính năng

### Giai đoạn 1 — học được ngay
- **Bắt đầu:**
  - Lần đầu mở app, người dùng chọn trình độ mục tiêu (A2, B1, B2, C1) và ngày thi.
  - Sau đó làm một bài kiểm tra đầu vào ngắn, khoảng 20 câu trộn cả 3 phần, để app ước lượng trình độ hiện tại của từng phần.
- **Chọn bài theo trình độ:** bài mỗi ngày chủ yếu ở trình độ hiện tại và cao hơn một bậc. Khi đã vững thì tăng dần lên đến mục tiêu. Từ vựng mới cũng được lấy theo cấp độ phù hợp.
- **Hôm nay:** đếm ngược đến ngày thi, danh sách bài của ngày (ôn từ, nghe, chép chính tả, ngữ pháp, đọc), chuỗi ngày học liên tục. Phân bổ mặc định: khoảng 45% nghe và chép chính tả, 20% từ vựng, 15% ngữ pháp, 20% đọc.
- **Nghe:**
  - Chế độ *thi thật*: nghe một lần.
  - Chế độ *luyện tập*: nghe lại, chỉnh tốc độ 0.8 hoặc 1.0, xem lời thoại sau khi đã trả lời.
  - Câu hỏi được gắn cấp độ A2, B1 hoặc B2.
- **Chép chính tả:**
  - Nghe từng câu, gõ lại. Có hàng nút gõ dấu (é è ê à â ç ù û î ô œ ë ï).
  - Có gợi ý chữ cái đầu của mỗi từ.
  - Chấm từng từ: đúng, sai, thiếu, thừa. Có tùy chọn bỏ qua lỗi dấu câu hoặc lỗi dấu chữ.
  - Từ chép sai tự động vào sổ từ.
- **Ngữ pháp:** trắc nghiệm theo chủ điểm. Câu sai có giải thích bằng tiếng Việt kèm liên kết đến ghi chú ngữ pháp.
- **Đọc:** văn bản dạng TCF (thông báo, email, quảng cáo, bài báo) kèm câu hỏi. Bấm vào một từ để xem nghĩa (nếu có trong từ điển của app) và thêm vào sổ từ.
- **Từ vựng:**
  - Bộ từ B1 theo chủ đề, cộng sổ từ cá nhân.
  - Thẻ ghi nhớ theo lịch FSRS, nghe phát âm, nghe rồi gõ lại, câu ví dụ.
- **Cài đặt:** trình độ mục tiêu, ngày thi, số phút mỗi ngày (mặc định 60), mức độ chấm chép chính tả.
- **Sao lưu:** xuất và nhập toàn bộ tiến độ ra file JSON.

### Giai đoạn 2
- **Thi thử:** 29 + 18 + 29 câu, bấm giờ 25 / 15 / 45 phút, không cho xem lại. Hiện **điểm ước tính** 100–699 và cấp độ tương ứng, ghi rõ là ước tính.
- **Thống kê:** tỉ lệ đúng theo phần, chủ điểm và cấp độ theo thời gian. Danh sách điểm yếu. Dự báo có kịp đạt trình độ mục tiêu vào ngày thi hay không. Sau mỗi lần thi thử, hiện khoảng cách còn thiếu so với mục tiêu.
- **Học thích ứng:** bài mỗi ngày được chọn dựa trên điểm yếu và trình độ ước lượng.

### Giai đoạn 3 — hoàn thiện cho CV
- README có ảnh chụp màn hình và GIF demo, sơ đồ kiến trúc, `docs/architecture.md`, CI hiện trạng thái xanh.
- Tùy chọn, chỉ làm nếu người dùng muốn: AI giải thích lỗi chạy trên máy qua Ollama, không cần API key.

## 8. Nội dung

Nội dung nằm trong `content/` thành các gói YAML, quản lý bằng git. Các loại:

- `vocab`: từ tiếng Pháp, nghĩa tiếng Việt, từ loại, giống, câu ví dụ (Pháp và Việt), chủ đề, cấp độ
- `listening`: kịch bản (các lượt thoại, mỗi lượt có người nói và giọng), câu hỏi, 4 lựa chọn, đáp án, cấp độ, chủ đề, giải thích tiếng Việt
- `structures`: câu hỏi, 4 lựa chọn, đáp án, chủ điểm ngữ pháp, giải thích tiếng Việt
- `reading`: văn bản kèm danh sách câu hỏi
- `dictation`: đoạn văn chia theo câu
- `grammar_notes`: ghi chú ngắn bằng tiếng Việt theo chủ điểm

Mọi mục nội dung đều gắn cấp độ CEFR (A1–C2). Nhờ vậy app lọc được bài theo trình độ đã chọn.

**Khối lượng giai đoạn 1**, trải từ A2 đến B2 và tập trung nhiều nhất ở B1 (sẽ bổ sung dần khi người dùng yêu cầu):
- khoảng 600 từ
- 80 câu nghe
- 120 câu ngữ pháp
- 20 bài đọc với 60 câu hỏi
- 30 bài chép chính tả
- ghi chú ngữ pháp cho các chủ điểm A2–B2

Nội dung cho A1 và C1 sẽ được thêm thành gói riêng khi cần. Nếu người dùng chọn một mục tiêu mà nội dung ở cấp đó còn ít, app sẽ báo cho họ biết.

Toàn bộ do Claude tự soạn theo dạng đề TCF, không chép từ đề thật.

**Cập nhật bộ đề:** người dùng nhờ Claude Code soạn thêm một gói, sau đó chạy `make import` (lệnh này tự tạo âm thanh cho nội dung mới). CI kiểm tra mọi gói nội dung có đúng schema hay không.

## 9. Nguồn và giấy phép

- **Danh sách từ theo tần suất:** Lexique 3 (CC BY-SA 4.0), dùng để chọn từ thông dụng. Nghĩa tiếng Việt do Claude soạn.
- **Câu ví dụ (tùy chọn):** Tatoeba (CC BY 2.0 FR), ghi nguồn trong `CREDITS.md`.
- **Giọng đọc:** các model giọng tiếng Pháp của Piper. Mỗi model có giấy phép riêng, nên chỉ dùng model cho phép và ghi nguồn. Hạn chế: chủ yếu là giọng Pháp chính quốc, không có giọng Canada hay Bỉ, nên app sẽ gợi ý thêm RFI "Français facile" và TV5Monde để nghe nhiều giọng thật (chỉ đặt link, không tải về).
- **Định dạng đề:** theo mô tả công khai của France Éducation international. Không đưa đề mẫu chính thức vào repo.

## 10. Những gì để người xây dựng tự quyết

- Tổ chức thư mục chi tiết, tên các bảng trong cơ sở dữ liệu, thư viện giao diện nhỏ.
- Chọn model giọng Piper cụ thể, miễn là giấy phép cho phép.
- Công thức ước tính điểm TCF (giải thích công thức trong tài liệu).
- Mức độ chú thích trong code. Mặc định: có docstring đầy đủ và `docs/architecture.md` giải thích từng lớp, để người dùng đọc hiểu được.

## 11. Những gì Claude đã tự quyết (người dùng kiểm tra lại)

- Đặt thư mục ở `D:\PUM\tcf-trainer` (đổi tên từ `tcf-b1-trainer` vì app không còn gắn với B1).
- Các mức mục tiêu chọn được là A2, B1, B2, C1. Không có A1 vì người dùng đã qua A1, và không có C2 vì C2 rất hiếm người cần.
- Code và README bằng tiếng Anh, giao diện bằng tiếng Việt.
- Thời gian học mặc định 60 phút mỗi ngày, chỉnh được trong cài đặt.
- Dùng Piper làm giọng đọc offline, chấp nhận hạn chế chỉ có giọng Pháp chính quốc.
- Khối lượng nội dung giai đoạn 1 như mục 8.
- Ứng dụng chỉ có một người dùng, không cần đăng nhập.
