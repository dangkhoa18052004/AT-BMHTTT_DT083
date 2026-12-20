# Chạy và tiếp tục nghiên cứu quality-v2

Ngày lập2026-11-30, cập nhật nghiệm thu2026-12-01, Asia/Saigon. Đây là nhánh riêng; [protocol](quality_v2_protocol.md) và [kế hoạch](KE_HOACH_NANG_CHAT_LUONG_NGHIEN_CUU.md) phân biệt development với confirmation. **Run chính đã hoàn tất: quality-v2-confirm-02**, sau khi run01 dừng lỗi MPO trước test; [báo cáo](quality_v2_final_report.md) và [handoff](quality_v2_handoff.md) ghi kết quả âm, audit và lệnh đúng revision. Phần mô tả collector/supervisor bên dưới giữ quy trình đã dùng; không khởi chạy lại nghiên cứu trên cùng confirmation để tuning.

## Artifact và bảo toàn

V1 nằm ở `runs/partial-real-full-01` và `results/DT083_submission.zip`; không ghi đè, không chạy lại script package v1 cho tác vụ v2. R01 lưu hash read-only mọi artifact v1 và ZIP ở `runs/quality-v2-development-audit-01/results/baseline_reference.json`. R02 đã xuất 8400 uniform file observations và kiểm byte thật 3443 unique segments; đây là phân tích hậu nghiệm trên dữ liệu cũ đã xem, không phải holdout mới.

Các module v2 dưới `src/dt083/quality_v2/` giữ nguyên top-level v1 code hash/feature semantics. Các run mới có prefix `quality-v2-`; code/config bị sửa sau stage phải dùng run mới hoặc đúng snapshot, không chỉnh checksum để ép resume.

## Development smoke và pilot

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/run_quality.py pipeline --config configs/quality_v2_smoke.json --run quality-v2-smoke-new
.\.venv\Scripts\python.exe -X utf8 scripts/run_quality.py pipeline --config configs/quality_v2_smoke.json --run quality-v2-smoke-new --resume
.\.venv-repro\Scripts\python.exe -X utf8 scripts/replay_quality.py --run quality-v2-smoke-new
.\.venv\Scripts\python.exe -X utf8 scripts/package_quality.py --run quality-v2-smoke-new
```

Stages development: `prepare`, `derive_validation`, `baseline_select`, `train`, `select`, `report`. E0/E1 được đo/chọn trước fitting E2. Selection score-cache validation tính một lần; E2 predict theo batch cùng features, không dùng thời gian này làm inference latency. Smoke RF12 trees; pilot RF100 trees. Cả smoke/pilot trên nguồn v1 đều `mode=exploratory`, không tạo lock confirmation.

A/B/C dùng cùng eligible groups/cap16, bank views train tối đa8 cửa sổ/base có thể chồng lấn. A: full-encryption original + compressed ZIP/GZIP/BZIP2; B thêm original negatives; C thêm mixed positives. Cutoff25/50%; overlap dương dưới cutoff loại fitting. Group total weight1, class total0.5/group, source ngang nhau bên trong class; `class_weight=None` để không cân bằng hai lần. `training_exclusions.csv` ghi nhóm không đủ matched complete bank. Đọc counts/IDs/weights/provenance để biết số mẫu thực; không dùng bank size thay fitting sample count.

`quality-v2-smoke-01` là run triển khai bị lỗi thiếu results directory của wrapper, đã sửa và giữ nguyên log. `quality-v2-smoke-02` là smoke phát triển trước các chỉnh sửa cuối về bank/partition/guard nên không dùng làm kết quả xác nhận hoặc nghiệm thu revision cuối. Run smoke revision ổn định là `quality-v2-smoke-03`; kiểm tra progress/replay trước khi ghi DONE. Các outputs code ở revision khác bị resume từ chối là đúng thiết kế.

Pilot nguồn cũ `quality-v2-pilot-01` đo fit/score/search và disk bytes qua `scripts/quality_resources.py`. Pilot này đo chi phí và logic; không dùng để xác nhận chất lượng. Sau khi đủ nguồn mới, development cuối chạy lại trên partition mới trước lock.

## Nguồn mới và tiến trình nền

`runs/quality-v2-acquisition-01` có acquisition plan 220 files (44 mỗi JPEG/PNG/PDF/OGG/WebM), loại source ID/work/server SHA1 của toàn bộ150 v1 trước tải. Metadata có URL/creator/license/access date, bytes được kiểm size/SHA1 và lưu SHA256. Near-duplicate theo byte với v1 và trong corpus mới chỉ thực hiện sau tải; 220 files dự kiến chưa bảo đảm >=200 eligible groups. Nguồn thứ hai ngoài Commons chưa có, phải giữ giới hạn đó trong kết luận.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/collect_quality_sources.py pipeline
```

Không chạy nhiều collector cùng lúc. Tiến trình hiện tại đã được mở nền, ghi `collector.log` và `collector.err.log`; `status.json` có số bytes/files kiểm chứng và `confirmation_opened=false`. HTTP429 phải chờ theo Retry-After; collector không đổi endpoint/tài khoản để vượt hạn mức. Supervisor ghi `supervisor.log`/`supervisor.err.log`, đợi collector có sẵn và tự tiếp tục nếu acquisition hoàn tất; nếu retry budget hết hoặc không đạt source gates sẽ dừng rõ thay vì mở confirmation.

Supervisor entry point: `scripts/continue_quality_study.py --existing-download-pid <PID-collector-thực>`. Kiểm tra tiến trình trước khi dùng, không dùng PID ghi cũ sau khi process đã kết thúc. Không chạy supervisor thứ hai khi bản hiện tại còn hoạt động. Supervisor chạy pilot exploratory, chờ tải, sau đó gọi development confirmatory → resource summary → lock → confirm → replay/confirm resume → report → gói v2. Khi lỗi stage dở dang, giữ artifact; CLI phát triển hiện yêu cầu run mới cho stage chưa commit, không tự xóa/ghi đè stage lỗi.

## Confirmation sau khi nguồn đạt gate

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/run_quality.py pipeline --config configs/quality_v2_confirm.json --run quality-v2-confirm-01 --dry-run
.\.venv\Scripts\python.exe -X utf8 scripts/run_quality.py pipeline --config configs/quality_v2_confirm.json --run quality-v2-confirm-01
.\.venv\Scripts\python.exe -X utf8 scripts/quality_resources.py --run quality-v2-confirm-01
.\.venv\Scripts\python.exe -X utf8 scripts/run_quality.py lock --config configs/quality_v2_confirm.json --run quality-v2-confirm-01
.\.venv\Scripts\python.exe -X utf8 scripts/run_quality.py confirm --config configs/quality_v2_confirm.json --run quality-v2-confirm-01
.\.venv\Scripts\python.exe -X utf8 scripts/run_quality.py confirm --config configs/quality_v2_confirm.json --run quality-v2-confirm-01 --resume
```

Nguồn train confirmatory dùng source IDs train của v1 seed42 (75 trước exclusions); mọi150 nguồn cũ đều được audit và không được vào confirmation. Nguồn mới được nhóm chung với v1 để phát hiện near-duplicate; new group dính v1 bị loại. Cần >=200 nhóm mới sau kiểm tra, validation/confirmation mỗi partition >=100 groups. Whole-group partition cố định theo hash/group/định dạng trước feature/score. Primary seed42; seeds123/2026 chỉ đổi E2 RF RNG, E1 frozen42 giữ nguyên.

`pipeline` chỉ development; `lock` xác minh các stage DONE, code/config/outputs/partition/model hashes và đóng rule matrix; `confirm` kiểm lock/receipt/dependency hashes trước khi mở test. Selection/training loaders từ chối confirmation. Các kiểm tra source bytes để audit/near-duplicate trước lock là cần thiết, không cung cấp features/labels confirmation cho lựa chọn.

Nếu không đủ nguồn hoặc không feasible candidate, không tự nới FPR mục tiêu và không điền kết quả đẹp. E2 thua development thì giữ E1 làm preferred output; E2 vẫn có thể được đo trong contrast đã đăng ký để báo kết quả âm. Các rules E0/all-model, primary/secondary targets, ablations và sensitivity nằm trong locked_protocol.json trước test. Confirmation dở dang phải được giữ để audit; không silent rerun sau khi sửa code/rules.

## Báo cáo và tái lập v2

```powershell
.\.venv-repro\Scripts\python.exe -X utf8 scripts/replay_quality.py --run quality-v2-confirm-01
.\.venv\Scripts\python.exe -X utf8 scripts/write_quality_report.py --run quality-v2-confirm-01
.\.venv\Scripts\python.exe -X utf8 scripts/package_quality.py --run quality-v2-confirm-01
```

Replay đọc byte thật/feature/score validation và checksums v1, kiểm selected decisions không đổi; không mở confirmation lần nữa. Confirmation resume chỉ kiểm artifact đã lưu. Benchmark đã đo thật fixed/adaptive và xác nhận cùng predictions/rule/budget. Code/sources/model thay đổi phá lock phải dùng nghiên cứu/holdout mới, không chỉnh lock cũ.

2000 paired group replicates, CI FPR delta và zero-event uncertainty được xuất riêng. Group-any-false-alert binomial CI không phải CI file FPR. ROC/PR chỉ mô tả sau lock, không tune threshold. Precision scenarios1/5/10% là giả định Bayes, zero observed FPR không bảo đảm precision100%. Cột precision/F1 file-observation là phụ, không thay primary group-balanced recall/FPR.

ZIP mới tên `DT083_quality_v2_<run>.zip`, CRC/entry hashes và model provenance được kiểm, bỏ private/key/raw/third-party bytes. Source snapshot đi kèm; metadata tải và corpus bytes cục bộ vẫn cần để replay/rebuild đúng. `mode=exploratory` trên package development không đồng nghĩa đã nghiệm thu confirmation hoặc R09 cuối.
