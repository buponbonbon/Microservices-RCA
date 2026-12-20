# MM12-P1 Phase B · Dừng ở bước kiểm tra tài nguyên

`TECHNICAL_STOP` • `gate_p1 = null` • Xác nhận độc lập vẫn giữ `HOLD_SAMPLE`.

Tại checkpoint `d980bad`, dự báo 4.026,51 giây cho 77 ca vượt trần 3.600 giây. Áp dụng điều kiện dừng ở bước 2. Chưa tải 74 ca còn lại, huấn luyện, hiệu chỉnh hay chấm điểm. Không có kết quả OOF, AURC, đối chứng, bootstrap hoặc RQ4 đầy đủ để quyết định Gate P1.

## Quan sát trên mẫu cố định

Chọn theo dung lượng đã khóa, trước khi đo. Thời gian trích xuất gồm một lần đọc và tổng hợp số trên hai cửa sổ. Không giữ văn bản tự do trong các nhóm số đã kiểm tra. Đây chỉ là kiểm tra kỹ thuật trên mẫu.

| Ca | Cỡ | Tải (s) | Trích xuất (s) |
|---|---|---:|---:|
| t084 | Nhỏ nhất | 10,06 | 2,37 |
| t063 | Trung vị | 14,37 | 1,03 |
| t062 | Lớn nhất | 21,47 | 2,83 |

Từ lúc bắt đầu đến khi có dự báo là 373,57 giây. Payload 107.381.126 byte chiếm 107.438.080 byte đĩa. RSS đỉnh quan sát 339.746.816 byte cho xử lý tuần tự từng ca. Chưa đo RSS khi fit mô hình. Mức đĩa dự kiến 4.108.582.358 byte gồm 50% dự phòng, dưới ngưỡng dừng ghi 4,7 GB.

Đã tính SHA-256 cho 21 tệp. Sáu JSON khớp Git blob OID. Với 15 Parquet, con trỏ LFS dựng lại từ SHA-256 và số byte khớp Git OID đã ghim. Một lần đọc sớm khi t062 chưa tải xong thiếu footer. Sau khi tải xong, toàn bộ tệp đọc được, không còn pointer hoặc tệp hỏng. Chi tiết từng tệp và từng lần đo nằm trong [manifest](MM12_P1_TELEMETRY_MANIFEST.json).

## Cách dự báo

Nhân tổng từng thành phần trên ba ca với tỷ lệ byte 2.739.054.905 / 107.381.126. Dự báo tải 1.170,50 giây, kiểm tra toàn vẹn 106,69 giây, trích xuất 158,81 giây và đọc lặp 1.690,51 giây. Mỗi ca có 5 lượt làm nóng và 30 lượt đo I/O dùng chung. Để tránh tính trùng, dự toán gộp một lượt đọc vào trích xuất và tính thêm 34 lượt theo trung bình đo của từng ca.

Tổng ngoại suy là 3.126,51 giây, còn 473,49 giây. Cộng 600 giây cho mô hình và tổng hợp cùng 300 giây cho việc khác theo giả định minh họa trong `MM12_P1_SIZE_AND_P4_SCREENING.json`. Hai khoản này chưa được đo. Ngay cả khi bỏ 300 giây dự phòng khác, dự báo vẫn vượt trần. Tốc độ mạng và chi phí giải mã có thể thay đổi. Đây là dự báo phục vụ điều kiện dừng, không phải thời gian chạy thực tế của pilot.

[Tóm tắt tài nguyên](MM12_P1_RESULTS.json) chỉ chứa chẩn đoán smoke. Đã dừng trước bước kiểm thử pilot, kiểm toán lịch sử, commit và push.
