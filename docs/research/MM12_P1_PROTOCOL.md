# MM12-P1 · Giao thức khóa trước cho controlled_missingness_pilot

**HOLD_SAMPLE. Không thực thi.** Giao thức này chỉ áp dụng sau khi có bằng chứng nhóm độc lập, khóa bốn phần mới vượt kiểm tra và người dùng phê duyệt cả hai tài liệu. Không mở P2–P4. Không có kết quả mô hình trong preflight. SHA-256 byte UTF-8 của tài liệu được lưu trong split lock.

## 1. Đơn vị và ranh giới

- Chỉ xét RCA100 v1.1 theo commit trong [biên nhận](../../artifacts/audits/MM12_P1_DATA_VERIFICATION.json). Giữ một hàng cho mỗi task có đúng một root, tên nhất quán giữa root_cause_entities và target_entities, kiểu apm.service. Loại xung đột trước chia. Không đổi pod/node thành service.
- Cần ánh xạ do bên phát hành xác nhận từ task sang chiến dịch, lần chạy và cụm sự cố chung nguồn. Lấy bao đóng bắc cầu của quan hệ cùng nguồn, cùng chiến dịch hoặc cùng lần chạy trong cùng workspace, và cửa sổ sự cố chồng lấn trong cùng workspace/region. Nếu ID chỉ duy nhất trong một phạm vi thì ghép với phạm vi đó. Chỉ chấp nhận nhóm độc lập khi có bằng chứng phân tách nguồn. Thiếu bằng chứng thì HOLD_SAMPLE. Không thay bằng ngày, task_id, fault_type hoặc số thứ tự.
- Sắp nhóm theo UTC bắt đầu sớm nhất, hòa thì theo task_id nhỏ nhất. Khóa toàn nhóm trước mọi phép biến đổi. Giữ tất cả nhóm chứa ca P0 trong P1_dev. Mọi bản sao, cửa sổ, seed và can thiệp đi theo ca gốc. Mỗi ID xuất hiện đúng một lần. Không suy diễn đánh giá tiến cứu từ thứ tự này.
- P1_dev dành riêng cho fit và thống kê chuẩn hóa. P1_cal dành riêng cho khóa ngưỡng và conformal. P1_eval chấm đúng một lần sau khi đóng băng tất cả arm. P4_confirm niêm phong, không đọc telemetry, không chấm. Không dùng cal hoặc P4 thay eval.
- Điều kiện tối thiểu đề xuất cho khóa mới là dev ≥10 nhóm và ≥20 ca, cal ≥14 nhóm (5 chọn ngưỡng và ít nhất 9 conformal), eval ≥10 nhóm và ≥15 ca, P4 ≥5 nhóm và ≥10 ca. Đây là sàn vận hành cho pilot, không phải chứng nhận power. Với alpha 0,10 cần ít nhất 9 đơn vị hiệu chỉnh độc lập để phân vị hữu hạn có thể tồn tại. Không đạt thì HOLD_SAMPLE. Không thử chia ngẫu nhiên hoặc đổi ngưỡng. Seed quản lý split 42, không xáo trộn thời gian. Chưa có phép gán nào được duyệt.

## 2. Bằng chứng và ẩn danh

Chỉ có alert_window [a,b), chưa xác minh active_fault_window hoặc thời gian đến độc lập. collector_vs_outage_label = UNKNOWN. Dùng event time UTC. Chia [a,b) tại m = (a+b)/2. Gọi nửa đầu là pre và nửa sau là active **chỉ trong tên can thiệp**. Không diễn giải đây là pha tiêm lỗi thật hoặc tái hiện online. Không dùng alert để suy nhãn, chỉ dùng giới hạn cửa sổ. Tập ứng viên là tất cả apm.service duy nhất trong snapshot topology trước xóa.

Đã thấy tên workload ở P0. Bắt buộc ánh xạ sang ID cục bộ bằng hoán vị ổn định trong từng task, khác giữa các task, trước khi tạo đặc trưng. Không cho mô hình đọc ID, tên, đường dẫn, prompt, văn bản cảnh báo/log tự do, metadata nhãn, timestamps tuyệt đối hoặc thứ tự gốc. Chỉ dùng tên trong bộ phân giải cô lập trước khi bỏ định danh. Không giữ bảng nối trong kết quả. Nếu còn định danh hoặc oracle vào đặc trưng thì dừng và hủy lượt chấm.

- Cạnh u → v hợp lệ khi span client kind=3 HTTP/RPC tự cho biết duy nhất một host/peer/cluster hoặc hostname URL khớp một dịch vụ trong roster APM và K8s cms-demo. Loại tự gọi, ánh xạ mâu thuẫn, rpc.service đơn độc và IP không phân giải. Không dùng span server, parent ID hay join vào v. Có startTime, duration = endTime − startTime ≥ 0 và mã kết quả. Ưu tiên gRPC 0–16 (lỗi nếu khác 0), sau đó HTTP 100–599 (lỗi nếu ≥400), sau đó OTel 1/2 (lỗi nếu 2). OTel 0 đơn độc là thiếu.
- Tín hiệu chính là client-side temporal contrast. Với mỗi cạnh có ≥1 cuộc gọi hợp lệ ở cả hai nửa, tính hiệu sau trừ trước cho tỷ lệ lỗi và trung vị log(1 + latency_ms). Lấy trung vị các hiệu trên caller hợp lệ của v. Sibling contrast tùy chọn trừ trung vị hiệu của các đích khác cùng caller, cùng hai nửa, trước khi tổng hợp. Thiếu sibling chỉ bỏ thành phần này.
- I(v) = **evidence_coverage_score** = số cạnh vào v đủ cả hai nửa chia cho số cạnh vào v có ít nhất một cuộc gọi ánh xạ được trong cửa sổ. Mẫu số rỗng hoặc không có cạnh đủ hai nửa thì I(v) thiếu và v là NOT_EVALUABLE. Đây là điểm độ phủ bằng chứng, không chứng minh khả năng nhận dạng. Không gán số 0 cho tín hiệu thiếu. Không có request, không ánh xạ được duy nhất hoặc thiếu dữ kiện bắt buộc cho top thì buộc ABSTAIN. Không chuyển sang ứng viên thứ hai.

## 3. Các arm, can thiệp và tài nguyên

Đúng 5 cấu hình cố định, không tìm kiếm thêm (trần 6). **BW-ABSTAIN v2** so với duy nhất **CONCAT-observed-only + aug** ở Gate P1. Ba đối chứng phụ là M-only, CONCAT-raw-mask + aug, Mask-only. Không đổi comparator theo kết quả. Cùng roster, tình huống, seed, quyền từ chối, điều kiện bằng chứng và thuật toán hiệu chỉnh, tham số hiệu chỉnh riêng từng arm.

Dùng một điểm tuyến tính chia sẻ giữa các ứng viên, softmax trong ca, tối thiểu hóa cross-entropy trung bình theo task cộng 0,01 lần bình phương chuẩn L2, L-BFGS tối đa 200 vòng, không tuning. Mỗi ca dev có trọng số bằng nhau, trung bình các bản can thiệp trong ca cho BW và hai CONCAT. M-only và Mask-only fit clean. Chuẩn hóa từng đại lượng bằng trung bình và độ lệch chuẩn tổng thể dev trên giá trị quan sát, bỏ biến hằng. Chỉ cộng đóng góp biến quan sát, không tạo giá trị đo giả hoặc bit thiếu ngầm trong dữ liệu đầu vào.

- M là trung vị và khoảng tứ phân vị giá trị hữu hạn theo tên metric chuẩn, mỗi nửa. L là số log gán duy nhất qua topology và tỷ lệ dòng chứa từ ERROR hoặc FATAL, không phân biệt hoa thường. T là số span, trung vị log(1 + latency_ms) và tỷ lệ lỗi theo dịch vụ phát span, mỗi nửa. Không hàng thì trường tương ứng thiếu.
- CONCAT-observed-only ghép M/L/T quan sát. BW thêm hai contrast ở mục 2. CONCAT-raw-mask thêm sáu bit hiện diện M/L/T theo nửa vào CONCAT-observed-only. Mask-only chỉ có sáu bit. M-only chỉ có M. I chỉ dùng cho quyết định từ chối. Không dùng dữ liệu cal/eval để học từ điển metric.

Áp dụng xóa trước mọi tổng hợp, cùng mask cho tất cả arm. Xóa theo dịch vụ phát span, không xóa theo đích trong thuộc tính. Chỉ bộ sinh can thiệp được đọc oracle để chọn dịch vụ. M/L không đổi. Sáu kịch bản có trọng số bằng nhau trong augmentation.

| Kịch bản | Trace bị xóa |
|---|---|
| clean | Không xóa |
| target-trace-drop | Toàn bộ span do đích phát |
| caller-trace-drop | Toàn bộ span do các caller trực tiếp của đích phát, xác định trên clean bằng quy tắc ánh xạ trên, không cần đủ hai nửa |
| random-50%-trace-drop | Xóa floor(số dịch vụ / 2) dịch vụ đầu khi sắp tăng SHA-256 của chuỗi UTF-8 seed/task_id/service_name, hòa theo tên |
| pre-only-drop | Span đích có startTime trong [a,m) |
| active-only-drop | Span đích có startTime trong [m,b) |

Khi không có caller để can thiệp, ghi rõ mask rỗng, vẫn giữ ca. Không chuyển kịch bản. Seeds 17, 29, 43. Lặp seed không làm tăng N. Xóa theo oracle không mô phỏng đầy đủ collector-drop. Không đánh giá OBSERVABILITY_ONLY, không kết luận chẩn đoán outage hay phân biệt collector-drop tự nhiên. Mọi lượt sau phê duyệt bị giới hạn CPU một luồng, RAM 2 GB, 5 GB tải và lưu mới cộng dồn, 120 phút tổng, không GPU. Vượt trần hoặc thiếu tệp thì dừng, không đổi mẫu. Preflight riêng có trần 2 GB, 200 MB và 20 phút.

## 4. Conformal và quyết định

Khóa riêng từng arm, seed và kịch bản. Trong cal, năm nhóm đầu theo thứ tự đã khóa dùng chọn ngưỡng, phần còn lại chỉ dùng conformal. Trên năm nhóm đầu lấy trung vị thực nghiệm dưới (hạng ceil(n/2) tăng dần) riêng cho p_top và I_top của mọi top đánh giá được, không dùng nhãn. Đó là tau_p và tau_id. Không có top dùng được thì HOLD_SAMPLE. Không điều chỉnh lại theo eval.

Với mỗi nhóm conformal lấy cực đại của 1 − p(y|x) trên mọi ca thuộc nhóm, kể cả ca buộc từ chối. Nếu không có phân phối hợp lệ hoặc thiếu root trong roster, dùng điểm bất lợi +∞, buộc từ chối ca đó. Với G nhóm, q là phần tử thứ ceil((G+1)×0,90) tăng dần, vượt G thì +∞. C_alpha(x) gồm mọi v có 1 − p(v|x) ≤ q. Đây là hiệu chỉnh theo nhóm với alpha=0,10, không bảo đảm coverage dưới dịch chuyển phân phối hay sau chọn lọc.

Chỉ xuất **RANK(v_top)** khi top duy nhất, đánh giá được và đồng thời
`|C_alpha(x)| = 1 AND v_top in C_alpha(x) AND p(v_top|x) >= tau_p AND I(v_top) >= tau_id`.
Mọi trường hợp khác trả **ABSTAIN**, gồm tập rỗng, hòa top, NOT_EVALUABLE hoặc thiếu điểm.

## 5. Gate P1 duy nhất trên P1_eval

N là toàn bộ ID eval đã khóa. Mọi ca NOT_EVALUABLE vẫn thuộc N. Coverage = số RANK / N. AC@1 = số RANK đúng / N. ABSTAIN không tạo hit. **Chỉ AC@1** dùng cho ngưỡng đảo chiều. Lấy chỉ báo hit BW trừ comparator chính theo cùng ID, kịch bản và seed, trung bình ba seed trong ca rồi trung bình N ca. Dừng nếu chênh lệch < −0,03 ở **bất kỳ** random-50%-trace-drop hoặc caller-trace-drop. Bằng −0,03 không vượt ngưỡng đảo chiều.

Trong từng kịch bản, chỉ xét hai arm chính và ba seed. Giữ nguyên tất cả từ chối bắt buộc và ngưỡng đã khóa. Sắp các RANK còn lại theo p_top giảm dần, hòa theo SHA-256 của task_id. Đặt K bằng số RANK nhỏ nhất trong sáu danh sách. Miền chung [c_min,c_max] = [1/N,K/N]. Nếu K < 2, miền không đủ để tích phân, báo NA và HOLD_SAMPLE, không ép phủ 100%. Tại c=k/N, Risk@Coverage là tỷ lệ sai trong k RANK đầu của từng danh sách, k=1..K. Tích phân hình thang trên lưới này chia cho c_max − c_min là normalized AURC. Báo toàn bộ lưới và trung bình seed. Các đối chứng phụ không thay đổi miền chính, điểm không đạt được ghi NA.

Điều kiện đề xuất để Gate P1 đạt là đủ miền ở cả sáu kịch bản, không đảo chiều theo AC@1, và normalized AURC trung bình seed của BW thấp hơn comparator trên target-trace-drop. Không đạt điều kiện cải thiện hoặc đảo chiều thì NO-GO. Đây là quy tắc quyết định pilot mô tả, không phải kiểm định ưu thế. Không tự động mở giai đoạn sau.
