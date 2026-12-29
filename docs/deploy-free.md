# Hướng dẫn Deploy miễn phí 24/7 (Nhiều người học / Nhiều thiết bị)

Kiến trúc: **Render.com (Docker Free — 512 MB RAM, không cần thẻ)** + **Neon PostgreSQL (Free 0.5 GB)** + **GitHub Release** (chứa file âm thanh `.mp3` nén + `lexicon.tsv`).

*(Lưu ý: Hugging Face Spaces hiện yêu cầu gói PRO cho Docker Spaces, nên hướng dẫn này ưu tiên **Render Free**.)*

## Cách tách tiến độ theo từng người / thiết bị

Khi bật `TCF_MULTI_USER=true` (mặc định trong [Dockerfile](../Dockerfile)):
- Mỗi trình duyệt/người dùng truy cập lần đầu sẽ được cấp **một mã hồ sơ riêng** (ví dụ `u_a1b2c3d4e5`) lưu bằng cookie `tcf_space`.
- Backend tạo một **PostgreSQL schema riêng** cho mỗi mã hồ sơ (tiến độ, từ vựng FSRS, sổ lỗi sai, câu đã lưu, ghim bài ngữ pháp, lịch sử thi thử **tách biệt hoàn toàn**).
- Dữ liệu đề thi / bài học dùng chung (`public` schema), được copy vào từng hồ sơ khi tạo mới.
- **Đồng bộ giữa PC và điện thoại:** vào **Cài đặt → Đồng bộ thiết bị & Mã hồ sơ**, copy mã hồ sơ của bạn rồi dán sang máy kia (hoặc nhập ngay ở màn hình Onboarding).
- Bạn có thể chia sẻ link cho bạn bè học thoải mái — mỗi người có tiến trình riêng, không bao giờ đụng nhau!

---

## Bước 1 — Tạo Database PostgreSQL miễn phí trên Neon

1. Đăng ký tài khoản miễn phí tại <https://neon.tech>.
2. Tạo project mới (ví dụ `tcf-trainer`, region Singapore để gần Việt Nam).
3. Copy **Connection string** (dạng `postgresql://user:pass@ep-xxx.neon.tech/neondb?sslmode=require`).
   - App tự động đổi `postgresql://` sang `postgresql+psycopg://`.

---

## Bước 2 — Tải gói âm thanh `tcf-media.tar.gz` lên GitHub Release

1. Chạy script nén âm thanh (chuyển `.wav` sang `.mp3` 48 kbps mono + `lexicon.tsv`, từ ~320 MB xuống ~55 MB):
   ```powershell
   python scripts/pack_media.py
   ```
   File đầu ra nằm ở `data/tcf-media.tar.gz`.
2. Trên GitHub repo của bạn → **Releases** → **Create a new release**:
   - Tag: `media-v1`
   - Đính kèm file `data/tcf-media.tar.gz`
   - Bấm **Publish release**
3. Chuột phải vào file `tcf-media.tar.gz` vừa đăng → **Copy link address** (dạng `https://github.com/<user>/tcf-trainer/releases/download/media-v1/tcf-media.tar.gz`).

---

## Bước 3 — Deploy lên Render.com Free (không cần thẻ)

1. Vào <https://render.com> → đăng nhập bằng **GitHub**.
2. Bấm **New +** → **Web Service**.
3. Chọn repo **`tcf-trainer`** → bấm **Connect**.
4. Điền cấu hình:
   - **Name:** `tcf-trainer`
   - **Language / Runtime:** `Docker` *(tự nhận [Dockerfile](../Dockerfile) ở thư mục gốc)*
   - **Region:** `Singapore`
   - **Instance Type:** `Free ($0/month)`
5. Thêm **Environment Variables**:
   - `TCF_DATABASE_URL`: dán Connection string Neon ở Bước 1.
   - `TCF_MEDIA_URL`: dán link `tcf-media.tar.gz` ở Bước 2.
   - `TCF_MULTI_USER`: `true`
   - *(Tuỳ chọn)* `TCF_APP_PASSWORD`: nếu bạn muốn đặt mật khẩu chung trước khi vào web.
   - *(Tuỳ chọn)* `TCF_MAX_SPACES`: `100` (giới hạn số hồ sơ tối đa để bảo vệ dung lượng DB free).
6. Mục **Advanced** → **Health Check Path:** `/api/health`.
7. Bấm **Deploy Web Service**.

Lần khởi động đầu tiên (~2–3 phút), `deploy_boot` tự động:
- Tải và giải nén `tcf-media.tar.gz` vào `/data`.
- Chạy `alembic upgrade head`.
- Nạp toàn bộ 53 gói nội dung (`content/`, 2.177 mục) vào Neon DB.
- Mở web tại URL `https://<name>.onrender.com`!

---

## Cập nhật bài học mới cho bản deploy

Mỗi khi nội dung trong `content/` thay đổi trên nhánh `main`:

1. **Bài học:** Render tự deploy lại. Lúc khởi động, app thấy nội dung khác lần nạp trước nên tự nạp bài mới vào Neon. Hồ sơ người học nhận bài mới ở lần mở app kế tiếp, tiến độ giữ nguyên.
2. **Âm thanh:** workflow [Media](../.github/workflows/media.yml) trên GitHub tạo giọng đọc cho bài mới, rồi thay file `tcf-media.tar.gz` trong release `media-v1`. Link `TCF_MEDIA_URL` không đổi.
3. **Khởi động lại để tải âm thanh mới:** khi workflow xong, vào Render → **Manual Deploy** → **Deploy latest commit**.

Để bước 3 cũng tự động: trên Render vào **Settings → Deploy → Deploy Hook**, copy URL. Trên GitHub repo vào **Settings → Secrets and variables → Actions → New repository secret**, đặt tên `RENDER_DEPLOY_HOOK_URL` và dán URL đó. URL này là bí mật, không gửi cho ai.

Lưu ý: bài đã có mà được *sửa* hoặc *gỡ* chỉ thay đổi ở hồ sơ tạo sau đó; hồ sơ cũ giữ bản cũ.

---

## Bước 4 — Mẹo giữ web thức 24/7 (tuỳ chọn, miễn phí)

Render Free tự ngủ sau 15 phút không truy cập (mở lại đợi ~30s), nhưng gói Free cấp **750 giờ/tháng** (hơn 1 tháng 744 giờ).
Bạn có thể tạo 1 job miễn phí trên <https://cron-job.org> ping `https://<name>.onrender.com/api/health` mỗi **10 phút** để web luôn sẵn sàng tức thì.

---

## Bước 5 — Chuyển tiến độ cũ từ máy tính lên web (tuỳ chọn)

1. Mở app local (`http://127.0.0.1:8080/settings`) → **Tải bản sao lưu** (`.json`).
2. Mở app trên web → vào **Cài đặt** → **Khôi phục từ file** → chọn file `.json` vừa tải.
3. Ghi lại **Mã hồ sơ** (`u_...`) của bạn để mở tiếp trên điện thoại!
