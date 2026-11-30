# Protocol mã hóa một phần — partial-v1

Ngày triển khai: 2026-11-29, cập nhật 2026-11-30 (Asia/Saigon). Đọc cùng `KE_HOACH_PHAT_TRIEN.md` và `real_source_acquisition.md`.

Cập nhật nghiệm thu: acquisition 150 nguồn thực đã hoàn tất, pilot 25/full 125 nguồn chạy đủ stage; báo cáo cuối 64 KiB/256 KiB budget/3 seeds ở `partial_final_report.md`, hướng dẫn replay/gói bàn giao ở `partial_handoff.md`. Các mô tả thiếu dữ liệu dưới đây ghi nhận giai đoạn thiết lập trước thí nghiệm; không còn blocker tải cho run đã nghiệm thu.

## Trạng thái và mục đích

Đường CLI mới nghiên cứu phát hiện **mã hóa mô phỏng cấp tệp**. Smoke/pilot tổng hợp exploratory và pilot/full nguồn public thật có tên run riêng. HTTP 429 gặp trong acquisition đã được giải quyết bằng chờ đúng Retry-After, đủ 150 nguồn đã kiểm chứng. Kết quả không xác nhận phát hiện ransomware thực hay tổng quát mọi loại tài liệu. `partial_real_full.json` được chấp nhận sau gate >=100 nguồn/nhóm, 4 họ định dạng và pilot nguồn thực không giao nguồn/group/work/hash đã hoàn tất. `partial_full.json` synthetic cũ tiếp tục chỉ cho dry-run. Không dùng model cũ từ `runs/full`: baseline được huấn luyện lại trên split nguồn mới trước khi mở test.

## Dữ liệu và mật mã

`prepare` sinh inventory SHA256, provenance CC0-1.0 và split theo template group trước `derive`. Giữ các định dạng/biến thể cùng template chung split; SHA nguồn trùng bị từ chối. Các split seed khai báo trong config. Smoke có 12 template groups, pilot có 10. Framework sinh chung làm giới hạn tính độc lập ngay cả giữa các group.

Mỗi base có một control ratio 0 và một biến thể phủ toàn tệp ratio 1. Ratio trung gian có head/middle/scattered. Số byte mã hóa là `floor(ratio * size)`, vùng nửa mở không giao nhau. Scattered dùng weak composition các khoảng trống với RNG được seed từ region seed và variant ID; khi thiếu byte giảm số vùng xuống `min(scattered_regions, target_bytes)`. Các vùng có thể liền kề. Dương tính làm tròn thành 0 được ghi exclusion.

AES-256-GCM dùng key mới cho mỗi corpus build, nonce 96 bit từ RNG mật mã và chống lặp trong corpus. AAD liên kết schema, ID, offset và length. Ciphertext thay đúng số byte nguồn; nonce/tag/key/recovery nằm trong `private/`, không đưa vào classifier. Kiểm tra round-trip từng biến thể và byte ngoài vùng, kiểm tra lại hash nguồn/biến thể. `regions.jsonl` được đối chiếu với recovery. Không đòi mọi byte ciphertext phải khác plaintext.

Rebuild giữ split/vị trí nhưng tạo ciphertext mới. Replay giữ corpus và đối chiếu hash. Không tuyên bố rebuild cho checksum giống hệt.

## Baseline model và chống rò rỉ

`validate` kiểm tra corpus và huấn luyện B0/B1/M1/M2 được cấu hình trên bài toán đoạn compressed/encrypted cũ. Dữ liệu huấn luyện mới: ZIP/GZIP/BZIP2 là negative, AES-GCM toàn bộ là positive; không huấn luyện trên original hoặc nhãn partial. Chỉ đọc nguồn train/validation, tối đa hai đoạn interior, margin 4096. Thiếu hai lớp ở mỗi split/size thì dừng.

Feature schema/thứ tự dùng nguyên module cũ; RF parameters và threshold grid khai báo trước trong JSON. B0 dùng candidate entropy từ train; threshold segment chọn validation F1, tie theo FPR và gần 0.5. Model được lưu checksum, source IDs train/validation/test và size, chỉ load bundle do run hiện tại tạo có provenance khớp split. Kiểm tra hash đoạn baseline qua split; inference từ chối đoạn trùng với baseline ở split khác. Metadata, filename, ratio, layout và nhãn không vào ma trận feature.

Audit hash mọi đoạn đã quan sát trong baseline train/validation và partial validation/test đã tích hợp bắt buộc trong evaluate; giao hash làm stage thất bại trước xuất metrics. Importer gộp duplicate/near-duplicate theo work/group, SHA, image dHash và chunk 64 KiB trước split. Heuristic không bảo đảm phát hiện mọi near-duplicate hoặc chứng minh độc lập ngữ nghĩa. Audit không chứng nhận mọi offset chưa đọc. Script audit riêng vẫn phục vụ đọc lại artifact lịch sử.

## Sampling và quyết định

Sampler chỉ nhận size/length/budget/domain/seed. Head sequential, uniform, random và adaptive dùng margin 0 mặc định. Legacy start/interior giữ `offsets()` cũ và tối đa hai đoạn; legacy interior bỏ 4096 byte hai đầu, thuộc bảng đối chiếu hành vi cũ.

Uniform đặt các đoạn trên lưới không chồng lấn trải đều trong toàn tệp; vị trí phụ thuộc budget, không có quan hệ prefix giữa budgets. Random hoán vị các slot bằng sampling seed độc lập split seed, có prefix consistency. Adaptive dùng cùng thứ tự uniform tại từng budget, chỉ thích ứng số mẫu/điều kiện dừng. Không có quét miễn phí hoặc feature cache.

File decision dùng cùng required-positive rule cho các sampler. Grid mặc định 1/2 positive segments. Chọn rule trên uniform validation bằng file F1, tie FPR thấp, byte thực đọc thấp, rule ID ổn định; dùng lựa chọn đó cho mọi sampler. Adaptive đọc tối thiểu hai đoạn rồi dừng nếu đủ positive; không dừng sớm âm tính. Nếu chỉ có một đoạn, quyết định sau khi đọc hết vị trí.

Đoạn positive khi score >= threshold. B0 score là entropy; RF score chưa calibration. Tệp nhỏ hơn một đoạn hoặc budget không đủ là inconclusive, đọc 0 byte. Short read và lỗi I/O có reason riêng, byte đã đọc vẫn được tính. `no_evidence` không chứng nhận tệp an toàn.

## Lock, metrics và benchmark

`select` lưu toàn bộ candidate predictions/traces và tạo lock chứa config/code/environment/features, source/variant/manifest/model hashes và rule. `evaluate`/`benchmark` kiểm tra lại lock trước test. Checksum toàn corpus thực hiện ngoài inference timing/budget. Không đổi protocol sau khi xem test; nghiên cứu sửa thiết kế cần holdout mới độc lập.

Trace từng read được tạo trước khi join overlap. Primary recall tính mọi positive inconclusive là miss. Báo mẫu số toàn bộ đầu vào, eligible/decided cohorts riêng, prevalence, confusion counts, inconclusive rate, coverage và lỗi sampling/classifier. FPR tách source/base; subgroup theo ratio/layout/source type. Bootstrap paired adaptive/uniform theo group, mặc định 1000 replicates, riêng từng seed/size/model/budget; báo số group và replicate hợp lệ. CI với 2–3 nhóm test tổng hợp chỉ mang tính thăm dò.

Benchmark đọc byte thật và tính feature theo yêu cầu, warm-up theo config, shuffle file/model/sampler jobs có seed mỗi repeat. Báo end-to-end và classifier prediction time riêng, CPU tổng benchmark và RSS trước/sau (không phải peak). OS cache không điều khiển, thường warm. Chi phí lựa chọn/dừng adaptive nằm trong end-to-end. Không suy ra production latency từ số đo này.

## CLI và tái lập

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_smoke.json --run partial-smoke-new
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_smoke.json --run partial-smoke-new --resume
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_pilot.json --run partial-pilot-new --dry-run
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_full.json --run partial-full-new --dry-run
```

Stages: prepare → derive → validate → select → evaluate → benchmark → report. Pipeline mặc định smoke. Mỗi stage thực thi trong bản sao run cục bộ `.stage-work/`, đánh dấu PREPARED trước khi chuyển outputs; resume hoàn tất commit bị ngắt hoặc chạy lại workspace cô lập. Workspace lỗi được giữ `.stage-failed/` để audit. Resume stage DONE kiểm tra config/code/output hashes, không append predictions. Chi phí sao chép stage và hash phục vụ kiểm tra nằm ngoài benchmark inference; cần tính cả dung lượng workspace khi lập tài nguyên.

Dry-run không sinh corpus/model hoặc mở predictions test. Đầu vào imported có storage allowance từ size metadata; có pilot tương ứng thì time estimate dùng tổng stage compute nhân tỷ lệ jobs và công bố giả định, chưa có số đo trả null. Full nguồn thực đã chạy xong với phạm vi 64 KiB/256 KiB budget/3 seed. Submission chọn partial run đủ stage DONE cùng metadata thu thập/import-check được chỉ định; loại byte bên thứ ba, private/key/recovery/secret và nội dung key_hex. Snapshot source, replay pilot, fresh smoke và audit gói ghi trong `partial_handoff.md`.
