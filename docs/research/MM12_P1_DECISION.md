# MM12-P1 Phase B · Pilot thăm dò nội bộ trên RCA100 v1.1

```json
{
  "gate_p1": "HOLD_P1_COVERAGE",
  "reporting": "INCONCLUSIVE_LIMITED_EVIDENCE",
  "independent_confirmation": "HOLD_SAMPLE"
}
```

**Miền coverage chung quá hẹp để quyết định hiệu quả thuật toán.** Với 77 ca, độ rộng (K−1)/77 phải đạt 0,10, tức K ≥ 9. Cả ba kịch bản quyết định đều thiếu miền. Quy tắc ưu tiên đầu tiên của [V2.1](MM12_P1_PROTOCOL_V2.md) kết thúc Gate ở đây. Không suy ra thất bại thuật toán, xác nhận độc lập, kết luận Q1 hay quyền mở P2–P4.

## Miền chung và kết quả OOF

K là số RANK nhỏ nhất qua hai nhánh chính và ba seed 17, 29, 43. Các bộ ba trong bảng theo thứ tự seed đó. Mỗi mẫu số giữ cả ca từ chối và ca thiếu bằng chứng. Chỉ tính AURC chuẩn hóa trên miền đủ rộng của mỗi lượt rồi trung bình đều, không gộp điểm thành ensemble.

| Kịch bản quyết định | RANK của BW | RANK của CONCAT observed-only + aug | Giao hai nhánh | K | Độ rộng | AURC |
|---|---|---|---|---:|---:|---|
| target-trace-drop | 11 / 11 / 9 | 8 / 8 / 8 | 8 / 8 / 8 | 8 | 9,09% | NA |
| random-50%-trace-drop | 5 / 9 / 11 | 5 / 7 / 10 | 4 / 7 / 10 | 5 | 5,19% | NA |
| caller-trace-drop | 3 / 2 / 3 | 2 / 2 / 2 | 2 / 2 / 2 | 2 | 1,30% | NA |

K nhỏ nhất bằng 2. Không tính gain hay chênh lệch đảo chiều khi miền thiếu. Trong caller-trace-drop, cả hai nhánh chính không có RANK đúng ở cả ba seed. Ở target-trace-drop, BW trả đúng 6 / 7 / 6 ca, CONCAT đúng 6 / 6 / 6, M-only đúng 7 / 7 / 7. Với seed 17, BW từ chối 66 ca, gồm 21 ca thiếu bằng chứng, 31 tập ứng viên không đơn nhất và 14 ca thiếu độ phủ bằng chứng.

| Tập | N | K target / random / caller | AURC target BW | AURC target CONCAT | Tỷ lệ lớp lớn nhất | Trung bình 1/∣V∣ |
|---|---:|---|---:|---:|---:|---:|
| Toàn bộ | 77 | 8 / 5 / 2 | NA | NA | 71,43% | 5,26% |
| P0 đã xem | 18 | 1 / 1 / 1 | NA | NA | 50,00% | 5,26% |
| P0 chưa xem telemetry | 59 | 7 / 3 / 1 | 0,03968 | 0,05079 | 77,97% | 5,26% |
| Chưa phơi nhiễm theo cặp | 11 | 1 / 0 / 0 | NA | NA | 54,55% | 5,26% |

Trong nhóm 59 ca, D = 0,01111 trên [1/59, 7/59]. Kết quả mô tả này không thay mẫu số Gate. 11 ca thuộc sáu nhóm là tập con của 59 ca. Bootstrap ghép cặp PCG64 seed 42 rút nguyên 24 nhóm với mọi seed và mask đi cùng. 5.970/10.000 lượt thiếu miền target nên CI 95% của D không xác định. Không loại bỏ lượt thiếu miền.

**Đối chứng lối tắt.** Mask-only từ chối cả 77 ca ở mỗi seed trong ba kịch bản quyết định. Riêng alert-window-only-drop theo đích, Mask-only trả lời đúng 10/10 ca nhận ở từng seed, tức 10/77 tính trên toàn tập. Dấu hiệu này cho thấy mẫu hiện diện có thể tiết lộ can thiệp. CONCAT-raw-mask + aug nhận 17 / 18 / 18 ca target và đúng 15 / 14 / 15. Không dùng đối chứng đó thay comparator chính. BW kèm sibling chỉ nhận 2 / 2 / 1 ca target và không có RANK đúng.

## Kiểm tra ngoài Gate

Evaluator tạo non-root-trace-drop sau khi khóa ngưỡng clean, dùng chung mask giữa các nhánh và giữ 53/231 mask rỗng. Đây là can thiệp có oracle. K chung bằng 7, AURC là NA. Các kịch bản clean, pre-only-drop và alert-window-only-drop theo đích đều có K bằng 8.

C1 dùng cùng hàng span, cùng hai cửa sổ, cùng số hàng xóa cho hai vế, mục tiêu 40% và dung sai ±5 điểm phần trăm. Chỉ so sánh trên ID ghép được ở cả ba seed. C1 theo cửa sổ áp dụng cho toàn bộ dịch vụ. Hai vế của từng cặp đều dùng ngưỡng clean đã cố định.

| Cặp với random-drop | UNMATCHED_SEVERITY theo seed, N=77 | ID trượt ≥1 lần | Ghép đủ trên 77 / 59 / 11 | K tương ứng |
|---|---|---:|---|---|
| correlated-service/caller-drop | 27 / 33 / 24 | 61 | 16 / 13 / 3 | 1 / 1 / 0 |
| alert-window-only-drop | 8 / 8 / 8 | 8 | 69 / 53 / 11 | 5 / 4 / 1 |

Cả hai cặp đều thiếu miền đủ rộng trong các tập trên. Không dùng các ca không ghép được để suy luận. [OOF](MM12_P1_OOF.json) lưu số hàng, tỷ lệ, lý do và 2.541 khóa ca × seed × mask với 15.246 quyết định. Chỉ xuất hành động, lý do, xác suất, evidence_coverage_score và tính đúng của RANK. Mã dịch vụ đã chọn và nhãn gốc giữ riêng trong bộ đánh giá.

## Thực thi và toàn vẹn

- Điểm xuất phát `d980bad`. Sáu outer fold theo cặp, mỗi fold có một split 15 nhóm dev và 5 nhóm cal. Theo bàn giao retry, tách BW chính chỉ có temporal contrast khỏi BW + sibling, tổng cộng sáu cấu hình. Sibling thiếu ở top buộc nhánh phụ từ chối. Giao thức gốc giữ nguyên.
- 108 lượt fit, mỗi lượt có sáu bộ ngưỡng thực nghiệm riêng. Dùng lại ngưỡng clean cho non-root và C1. Không tìm tham số hay hiệu chỉnh bằng OOF. Không có bảo đảm conformal dưới dịch chuyển missingness.
- Đối chiếu đúng 77 cửa sổ và nguồn với khóa preflight. Không có bản ghi chung phải loại giữa các cặp cùng nguồn sau khi xét cả pre. Mã cục bộ riêng từng ca chỉ dùng để nối. Bỏ văn bản alerts và logs, không đọc entity_name vào feature. Kiểm tra 84.234.522 ô số, không có trường văn bản hoặc trường ngoài danh sách cho phép được giữ lại.
- [Manifest](MM12_P1_TELEMETRY_MANIFEST.json) có 539 SHA-256. 385 Parquet khớp qua Git OID của con trỏ LFS dựng từ SHA-256 và độ dài, 154 JSON khớp Git blob OID. SOURCE_DIGEST_UNAVAILABLE = 0, không có pointer chưa giải quyết hoặc tệp hỏng. Đã giải mã đủ hàng. Không đưa dữ liệu thô hay cache vào Git.
- [Bản gốc lần dừng kỹ thuật](mm12_p1_initial_smoke/MM12_P1_DECISION.md) và hai JSON đi cùng được lưu nguyên byte. [Retry](MM12_P1_RETRY_SMOKE.json) xác minh lại t084, t063, t062 rồi chỉ tính tốc độ mạng trên t056, t001, t054. Ba ca mới có 105.982.594 byte, tải trong 20,38 giây. Sáu ca mất 9,96 giây để đọc và che định danh, 10,97 giây để xác minh. Sáu worker mạng dùng session riêng. Không có HTTP 429/5xx.
- Dự báo tại thời điểm quyết định bằng 172,28 giây đã dùng + 2.164,03 giây còn lại + 900 giây giả định **chưa đo** của Pha A = 3.236,31 giây (53,94 phút). Phần còn lại gồm tải 485,70, xác minh 129,89, đọc và che định danh 117,91, đo giải mã lặp 1.430,53 giây. Dự kiến đĩa 4.108.582.358 byte, RSS smoke 352.952.320 byte.
- Phiên retry tải mới 2.631.673.779 byte qua 518 phản hồi HTTP 200, mất 313,13 giây. Xác minh 120,37 giây, đọc và tổng hợp có che định danh 174,12 giây, đo I/O kể cả làm nóng 1.579,99 giây. Các thành phần gồm cả phép đo ở bước retry nên không cộng thêm thời gian smoke vào tổng. Đến khi hoàn tất thống kê là 2.364,27 giây (39,40 phút). Dữ liệu và cache chiếm 2.966.097.920 byte, RSS đỉnh 368.001.024 byte.

## RQ4 trên CPU của phiên retry

Máy Intel Xeon Platinum 8573C khác AMD EPYC 9V74 tham chiếu. Chỉ dùng timing Intel trong bảng, kể cả đo lại ba ca cache. VM thấy 5 CPU logic, quota 4, ghim CPU 0, một worker, một luồng Arrow và BLAS. Python 3.12.14, NumPy 2.5.5, SciPy 1.18.1, PyArrow 26.0.1. Một ca mỗi lượt, phân vị theo hạng ceil. I/O, tạo feature trong RAM và ranking có 5 lượt làm nóng và 30 lượt đo. Các bước tổng hợp được đo riêng khi thực hiện. Thông lượng là của từng bước.

| Bước | n | p50 ms | p95 ms | p99 ms | Ca/giây |
|---|---:|---:|---:|---:|---:|
| Mở, đọc và giải mã tệp cục bộ | 2.310 | 594,610 | 784,162 | 854,097 | 1,71 |
| Đọc, che định danh và tổng hợp ban đầu | 77 | 2.077,547 | 4.566,496 | 4.906,933 | 0,44 |
| Tổng hợp span theo nguồn từ RAM | 77 | 11,884 | 33,290 | 76,983 | 66,62 |
| Tổng hợp contrast | 2.541 | 0,407 | 0,747 | 1,048 | 2.386 |
| Tạo ma trận feature từ thống kê trong RAM | 457.380 | 0,004137 | 0,010688 | 0,028721 | 171.755 |
| Ranking và quyết định từ feature sẵn có | 457.380 | 0,017374 | 0,025143 | 0,108014 | 49.423 |

[Kết quả](MM12_P1_RESULTS.json) tách timing theo nhánh, seed và kịch bản, cùng ngưỡng, số lần từ chối và đường risk trên miền đủ rộng. Lượt lặp dùng đo thời gian, không tăng cỡ mẫu. Verifier P0, preflight có đối chiếu byte và Phase A có dựng lại fold đều qua. 76 kiểm thử đích danh đã qua. Các kiểm thử Phase B tái tính kết quả từ OOF công khai mà không mở telemetry.

Nguồn [RCA100 v1.1, Alibaba Cloud AIOps Team](https://www.aiops.cn/gitlab/aiops-live-benchmark/agenticopseval/-/tree/69cf36430b43024d02530c610b1a4738b5c9a7fb/RCA100) và [Cai et al.](https://doi.org/10.48550/arXiv.2606.29193). Các thống kê và quyết định đã biến đổi từ dữ liệu được áp dụng [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Không phân phối lại telemetry hay answer key.
