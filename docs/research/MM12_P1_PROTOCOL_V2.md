# MM12-P1 · Protocol v2 · exploratory_grouped_pilot

**Chưa mở Pha B.** Tài liệu này khóa thiết kế thăm dò nội bộ. Chỉ thực thi sau khi người dùng duyệt Pha B và các tài liệu v2. Giữ nguyên HOLD_SAMPLE đối với xác nhận độc lập. Không thay khóa bốn tập, không có P4_confirm mới, không tự chuyển sang P2, không kết luận Q1.

## 1. Đơn vị, thời gian và chống rò rỉ

Dùng [bảng fold](../../artifacts/audits/MM12_P1_EXPLORATORY_FOLDS_V2.json) và đúng 77 task RCA100 v1.1 có oracle service thuần từ preflight. Một nhóm là một cặp (expected_fault_id, target_service) nhất quán trong answer key. **Outer grouped CV K=6 với một lần chia dev/cal nội bộ**. Mỗi lần giữ nguyên bốn cặp outer_test, dùng 15 trong 20 cặp còn lại để fit và năm cặp để chọn ngưỡng. Không lặp chọn cấu hình trong cal. Mọi cửa sổ, bản xóa và seed đi theo task. Không dùng nhãn outer_test trước khi cố định dự đoán OOF, ngoại trừ bộ sinh can thiệp biệt lập. Mỗi task có đúng một dự đoán OOF cho mỗi nhánh, seed và kịch bản. Không học tham số chung qua nhiều fold.

Mẫu P0 đã xem có 18 ca. 59 ca khác chưa tải telemetry trong P0 nhưng chỉ 11 ca thuộc sáu cặp hoàn toàn không phơi nhiễm theo quy tắc này. Cả 77 ca đều đã tham gia thiết kế qua metadata. Run ID không đầy đủ. Không gọi OOF hay bootstrap theo cặp là xác nhận độc lập.

Chỉ khi được duyệt, lấy [a,b) từ alert_window chính thức của task v1.1 với timezone rõ ràng. Đặt W=b−a dương. **Pre = [a−W,a), alert = [a,b)**. Không thay bằng thời gian lỗi hay nội suy alert_window từ incident window. Trước fit, đối chiếu thời gian thực với bảng preflight, kiểm tra trùng bản ghi giữa các vai trò trong mỗi fold. Loại phần thời gian chung của hai task khác cặp trong cùng workspace/region khỏi cả hai trước tạo đặc trưng, gồm cả pre. Ghi số bản ghi bị loại. Thiếu một phía sau lọc thì ghi thiếu. Nếu sai pin, thiếu tệp bắt buộc, không xác định được cửa sổ hoặc còn bản ghi chung giữa các vai trò thì dừng vì dữ liệu không hợp lệ, không chạy chọn nhãn cho kết quả chưa hoàn chỉnh.

Dùng event time UTC, M theo Unix µs, L theo ISO kèm offset, T theo startTime ns. Không giả định arrival_time. Không có khoảng lỗi active xác minh được. collector_vs_outage_label = UNKNOWN. Không đánh giá OBSERVABILITY_ONLY, không kết luận outage hay phân biệt collector-drop tự nhiên.

### Định danh

1. Chỉ bộ phân giải tên biệt lập được đọc roster apm.service từ topology, ánh xạ entity, pod và thuộc tính client định danh đích. Không dùng đồ thị calls làm nhãn. Cố định roster trước can thiệp. Mã cục bộ hoán vị riêng từng task chỉ phục vụ join. Không cho mô hình đọc tên, mã, ID, đường dẫn, thứ tự, fault type, prompt, thời điểm tuyệt đối hay số fold.
2. Cấm toàn bộ văn bản tự do của alerts và logs, cả nội dung, annotations, labels, URL, template, stack trace và chuỗi kịch bản. Không dùng token, embedding hoặc hash của chúng. L chỉ giữ số đếm và thời gian sau ánh xạ cấu trúc. Không dùng nội dung cảnh báo làm feature. T chỉ giữ các trường số đã duyệt sau phân giải. M chỉ cho phép thống kê số theo mã loại metric đã rà soát, loại key chứa tên workload, pod, endpoint hay lỗi tiêm.
3. Kiểm tra trước fit cả tên cột, từ điển và giá trị sau biến đổi bằng allowlist kiểu số, so trùng sau chuẩn hóa Unicode, casefold và tách dấu với roster, alias và taxonomy. Không ghi chuỗi gốc vào log kiểm tra. Nếu phát hiện rò rỉ, dừng để sửa bộ lọc trước lượt chấm. Không bỏ hàng khó để cải thiện kết quả.

## 2. Tín hiệu và so sánh

Chỉ nhận client span kind=3 HTTP/RPC u → v khác nguồn. Yêu cầu host/peer/cluster hoặc hostname URL phía gọi ánh xạ duy nhất vào roster APM và K8s cms-demo. Không dựa riêng rpc.service, không nối parent hay span đích. Loại bằng chứng mâu thuẫn hoặc IP chưa ánh xạ. Có startTime, duration ≥ 0 khớp endTime − startTime. Ưu tiên gRPC 0–16 (lỗi khi khác 0), kế đến HTTP 100–599 (lỗi khi ≥400), rồi OTel 1/2 (lỗi khi 2). OTel 0 đứng riêng chưa cho biết kết quả.

Mỗi cạnh cần ít nhất một request hợp lệ mỗi cửa sổ. **Client-side temporal contrast** là hiệu alert trừ pre của tỷ lệ lỗi và trung vị log(1 + latency_ms). Gộp bằng trung vị theo các caller đủ điều kiện. Sibling contrast bổ trợ lấy hiệu trên trừ trung vị hiệu của các đích khác đủ hai cửa sổ cùng caller, rồi trung vị theo caller. Thiếu sibling chỉ bỏ thành phần đó.

I(v) = **evidence_coverage_score**, số caller có cạnh hợp lệ cả hai cửa sổ chia cho số caller ánh xạ duy nhất được tới v trong hợp hai cửa sổ. Không có request, không ánh xạ duy nhất, thiếu kết quả hoặc không có cạnh đủ hai cửa sổ thì I thiếu, v là NOT_EVALUABLE. Không điền 0, không dùng I để chứng minh khả năng nhận dạng. Nếu top thiếu bằng chứng, từ chối luôn, không chuyển sang ứng viên tiếp theo.

Dùng đúng năm cấu hình, không tìm thêm trong giới hạn sáu. Điểm tuyến tính chia sẻ theo ứng viên, softmax trong task. Tối thiểu hóa trung bình cross-entropy theo task cộng 0,01 lần bình phương chuẩn L2, L-BFGS khởi tạo 0, tối đa 200 vòng. Thống kê chuẩn hóa theo trung bình và độ lệch chuẩn của các giá trị quan sát ở inner_dev, bỏ biến hằng. Chỉ cộng đóng góp trường có quan sát. Không học từ điển trên cal hoặc test. M gồm median và IQR theo loại metric hữu hạn. L gồm số bản ghi hợp lệ. T gồm số span, median log(1 + latency_ms) và tỷ lệ lỗi đọc được. Tính riêng hai cửa sổ, không hàng là thiếu. Giá trị đo 0 hợp lệ vẫn được giữ.

| Nhánh | Đầu vào và fit |
|---|---|
| BW-ABSTAIN v2 | M/L/T quan sát và hai contrast, có augmentation |
| CONCAT-observed-only + aug | Comparator chính duy nhất. Cùng M/L/T quan sát và augmentation, không contrast hay bit mask |
| M-only | Chỉ M, fit clean |
| CONCAT-raw-mask + aug | CONCAT cộng sáu bit hiện diện M/L/T theo cửa sổ |
| Mask-only | Chỉ sáu bit, fit clean |

Cùng roster, seed, mask xóa, quy tắc đủ bằng chứng, bộ hiệu chỉnh và quyền ABSTAIN cho mọi nhánh. I chỉ dùng tại quyết định. Đối chứng M-only và Mask-only không dùng giá trị contrast trong chấm điểm. Ba nhánh augmentation lấy trung bình sáu loss trong mỗi task. Fit một lần mỗi nhánh/fold/seed rồi dùng chung giữa các kịch bản.

### Can thiệp

Xóa theo nguồn phát span trước tổng hợp, giữ nguyên M/L. Chỉ bộ tạo mask được xem nhãn để tạo can thiệp, không đưa mask can thiệp hay ID đích cho mô hình. Giữ cả ca mask rỗng và báo riêng. Dùng seeds 17, 29, 43.

| Kịch bản | Phạm vi xóa |
|---|---|
| clean | Không xóa |
| target-trace-drop | Span do đích phát ở cả hai cửa sổ |
| caller-trace-drop | Span của mọi caller trực tiếp tới đích trong cả hai cửa sổ, xác định trên clean từ client có đích duy nhất, không cần có đủ hai phía |
| random-50%-trace-drop | Cả hai cửa sổ của floor(số dịch vụ / 2) dịch vụ đầu sau sắp tăng SHA-256 trên UTF-8 seed/task_id/service_name, hòa theo tên, trong bộ tạo mask |
| pre-only-drop | Span do đích phát trong pre |
| alert-window-only-drop | Span do đích phát trong alert_window |

## 3. Hiệu chỉnh ngưỡng chọn lọc thực nghiệm

**Empirical selective-threshold calibration** riêng từng nhánh, fold, seed và kịch bản. Năm nhóm inner_cal chỉ cho ước lượng thực nghiệm. Không có bảo đảm conformal khi missingness thay đổi.

- Mỗi nhóm cal có trọng số bằng nhau, mỗi task trong nhóm chia đều trọng số nhóm. Phân vị mức r là phần tử nhỏ nhất có trọng số tích lũy ≥ r sau chuẩn hóa tổng trọng số về 1. q là phân vị 0,90 của 1 − p(y|x) trong cal, dùng +∞ cho ca không có phân phối hợp lệ. C(x) gồm v thỏa 1 − p(v|x) ≤ q.
- Trên các top duy nhất có đủ bằng chứng trong cal, tính lại trọng số đều giữa các nhóm có quan sát rồi lấy phân vị 0,50 riêng cho p_top và I_top làm tau_p, tau_id. Không có top hợp lệ thì nhánh đó từ chối toàn bộ fold trong kịch bản đó. Không chỉnh lại theo OOF.
- Chỉ xuất **RANK(v_top)** khi top duy nhất, đủ bằng chứng và `|C(x)| = 1 AND v_top in C(x) AND p_top >= tau_p AND I_top >= tau_id`. Còn lại **ABSTAIN**, kể cả tập rỗng, hòa top và NOT_EVALUABLE. Lưu lý do, điểm thiếu để null.

## 4. Coverage và quyết định duy nhất

Mẫu số coverage cố định N = 77 ID OOF, kể cả ca NOT_EVALUABLE. Không gộp seeds làm ca mới. Với mỗi kịch bản s, giữ các RANK đã qua ngưỡng của hai nhánh chính, sắp p_top giảm dần, hòa theo SHA-256 của task_id. K_s là số RANK nhỏ nhất trong sáu danh sách (hai nhánh × ba seed). Miền chung **[1/77, K_s/77]**, không cho ca đã từ chối trở lại. Nếu K_s=0 miền rỗng. Điều kiện độ rộng ≥0,10 tương đương K_s ≥9.

Tại c=k/77, k=1..K_s, Risk@Coverage là tỷ lệ sai trong k RANK đầu. Selective AC@1(c) = 1 − Risk@Coverage. Tính normalized AURC bằng tích phân hình thang trên lưới trên chia cho độ rộng, sau đó trung bình ba seed. Không cộng lỗi giả vào trường hợp thiếu. Báo coverage thực tế, lý do ABSTAIN và kích thước giao tập nhận của hai nhánh. So sánh cùng coverage có thể dùng ID được nhận khác nhau.

Ba kịch bản quyết định là target-trace-drop (chính), random-50%-trace-drop và caller-trace-drop (đảo chiều). Ba kịch bản còn lại chỉ mô tả, nếu thiếu miền thì ghi NA. K trong bộ quyết định là min K_s của ba kịch bản quyết định. Không ngoại suy lên 100%.

- Trên target-trace-drop đặt D = AURC chính của CONCAT trừ AURC của BW. G = D / AURC của CONCAT. Nếu mẫu số bằng 0 thì không thể vượt điều kiện giảm 10%, đặt G=0 theo quy tắc quyết định.
- Kiểm tra vượt M-only bằng số RANK đúng ở ngưỡng khóa chia 77, trung bình seed trên target-trace-drop, yêu cầu BW lớn hơn nghiêm ngặt. Đây là tỷ lệ trả lời đúng trên toàn bộ ca, không gán giá trị tín hiệu cho ABSTAIN.
- Đảo chiều dùng chênh lệch Selective AC@1 của BW trừ CONCAT tại c_max riêng từng kịch bản, cùng K_s, lấy trung bình ba chênh lệch theo seed. Không làm tròn trước so sánh. Đúng −0,03 không vi phạm.
- CI mô tả của D dùng 10.000 lượt paired cluster bootstrap bằng NumPy PCG64 seed 42. Mỗi lượt rút 24 mã G có hoàn lại từ danh sách tăng dần, giữ mọi ID, dự đoán, seed và cả hai nhánh của từng nhóm, kể cả số lần lặp. Không refit. Tính lại miền, thay 77 bằng N của lượt. Dùng phân vị tuyến tính 2,5% và 97,5% của D. Nếu có lượt không đủ độ rộng thì CI không xác định, không bỏ lượt để làm hẹp CI. So dấu D riêng cho 18 và 59 ca theo cách tính lại miền với N tương ứng. Báo riêng mô tả 11 ca không phơi nhiễm theo cặp. Khoảng này không xác nhận độc lập.
- **Lấy dòng khớp đầu tiên rồi dừng**, áp dụng một lần trên toàn bộ kết quả OOF đã khóa.

| Ưu tiên | Nhãn | Điều kiện |
|---|---|---|
| 1 | HOLD_P1_COVERAGE | Miền rỗng hoặc độ rộng <0,10 ở bất kỳ kịch bản quyết định nào |
| 2 | NO_GO_ALGO_PIVOT_EMPIRICAL | G < 0,10 hoặc có đảo chiều < −0,03 ở một trong hai kịch bản đảo chiều hoặc không vượt M-only |
| 3 | HOLD_P1_UNCERTAIN | CI chứa 0, không hoàn toàn dương hay không tính được, hai D phân nhóm trái dấu hoặc không tính được |
| 4 | EXPLORATORY_PASS_REVIEW_FOR_P2 | Các điều kiện trên đều không khớp. Chỉ đề nghị người dùng xem xét |

Các nhãn này chưa áp dụng ở Pha A. Dù nhãn nào cũng không tự mở P2–P4.

## 5. Điều kiện vận hành nếu được duyệt

CPU một luồng, tổng 60 phút, RAM 4.000.000.000 byte, đĩa phát sinh 5.000.000.000 byte, không GPU. Kiểm hash pin và kích thước GitLab trước đọc. Xử lý từng ca và từng batch, không bung toàn bộ Parquet, không tạo bản sao theo seed hay fold. Hạn chế cache và tệp tạm theo [kiểm kê](../../artifacts/audits/MM12_P1_SIZE_AND_P4_SCREENING.json). Dừng khi chạm trần, không rút bớt mẫu hoặc báo nhãn từ lượt dở dang. Pha A chỉ dùng metadata, không thực thi các bước trên.
