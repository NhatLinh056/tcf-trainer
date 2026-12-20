# Tiến độ học và thi thử TCF

## Mục tiêu
Người học B1 cần mở lại đúng phần còn thiếu, tin được điểm từng lần thi, có thêm tài liệu nghe và biết phần cần ôn. Giữ ứng dụng một người dùng, tiếng Việt, PostgreSQL, FastAPI, React và Piper. Không yêu cầu tài khoản, dịch vụ đám mây hoặc API key. Giữ lịch học và dữ liệu đã lưu. Không công bố điểm ước tính như kết quả chính thức.

## Các phương án
Đếm số lượt rồi lấy phần tử kế tiếp rẻ nhưng sai khi học chéo giữa bài học và luyện tập. Chọn tính danh sách ID còn thiếu từ lịch đã lưu và hoạt động của ngày địa phương. Với bài kiểm tra, khoá một tab không giải quyết được việc tải lại hay hai cửa sổ. Chọn lưu bộ câu do máy chủ cấp và gắn câu trả lời với phiên trong PostgreSQL. Cần một migration bổ sung, không xoá lịch sử cũ.

## Tiêu chí nghiệm thu

1. Hôm nay giữ tổng số ban đầu. Làm câu 5 trong bài học rồi luyện 11 câu còn lại phải đủ 12/12, không lặp. Một unit hai bài mở bài chưa đọc. Học từ mới mở đúng tab. Sổ từ chuyển được trang 50 mục, lọc từ trang đầu, xử lý trang cuối sau khi xoá.
2. Mỗi phiên thi thử chỉ chấm câu của chính nó. Mỗi checkpoint lưu đúng 10 ID khác nhau do máy chủ chọn cho unit, thiếu kho thì báo rõ. Không cho nộp thiếu, trùng, tráo câu, dùng lại phiên đã đóng hoặc lấy điểm của phiên trước. Ngưỡng 8/10. Thi thử vẫn tính câu bỏ trống là sai. Mỗi câu chỉ nhận một lần trong phiên. Làm lại tạo lượt mới. Sau nâng cấp, cần làm lại bài kiểm tra đang dở vì dữ liệu cũ thiếu mã phiên. Lịch sử lượt làm trước đây vẫn được giữ.
3. Sao lưu cả độ khó, trạng thái ẩn và lịch sử báo lỗi. Bản cũ thiếu trường vẫn đọc được và giữ trạng thái hiện tại của các trường thiếu. Khôi phục theo giao dịch, chỉ giữ các kỳ thi đã kết thúc, không hồi sinh phiên dở dang. Cổng Docker chỉ mở trên 127.0.0.1.
4. Tách câu ngữ pháp thi khỏi kho luyện và kiểm tra nhanh theo nội dung câu đã chuẩn hoá. Giữ ID khi thay câu trùng ở đề A. Thêm đề B và C độc lập, mỗi đề 29 nghe, 18 ngữ pháp, 29 đọc trải từ A1 đến C1. Nghe và đọc có dẫn chứng chính xác, lời giải tiếng Việt. Sau khi thi xong, chỉ đề đã nộp mới được đưa vào luyện.
5. Bổ sung ít nhất 20 câu luyện nghe B1 mới, ưu tiên hội thoại dài có thông tin gây nhiễu hợp lý. Dùng giọng Piper đã cài để chạy ngoại tuyến. Chỉ dùng bản thu thật khi có nguồn, giấy phép và ghi công xác minh được. Không giả lập danh tính người nói. Mở rộng toàn bộ C1 và thu âm mới nằm ngoài đợt này.
6. Trang tiến độ hiển thị xu hướng 4 tuần, chủ đề hay sai, lịch sử thi theo ngày, điểm từng phần và khoảng cách đến mức mục tiêu hiện tại. Dùng ngày địa phương, ghi rõ dữ liệu ít và trạng thái trống. Giữ nguyên công thức chấm hiện tại.
7. Kiểm thử hồi quy trên PostgreSQL tạm, kiểm tra nội dung, giao diện và ít nhất một luồng trình duyệt xuyên suốt. Không ghi vào tiến độ thật khi kiểm thử. Tách bước nâng cấp dữ liệu đang dùng khỏi chạy test.
