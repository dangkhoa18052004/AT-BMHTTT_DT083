# Bàn giao và tái lập nghiên cứu mã hóa một phần

Ngày: 2026-11-30, Asia/Saigon. Phạm vi hoàn tất: ma trận 64 KiB/đoạn, budget 256 KiB/tệp, 3 split seeds, 4 models và 6 samplers, đã chốt trong `configs/partial_real_full.json` trước test. Các size 128/256 KiB và budgets mở rộng chưa đo, được ghi riêng là hướng tiếp theo.

## Điểm bắt đầu

- Báo cáo đọc chính: [partial_final_report.md](partial_final_report.md).
- Run chính: `runs/partial-real-full-01`; báo cáo tự động gốc là `results/RESULTS.md`, báo cáo nghiệm thu nằm ở `results/final_review/FINAL_REPORT.md`.
- Kiểm tra nghiệm thu: `runs/partial-real-full-01/results/final_review/verification.json`.
- Bảng/số liệu: `results/test/file_metrics.csv`, `metrics_summary.csv`, `subgroup_metrics.csv`, `cohort_metrics.csv`, `paired_comparisons.csv`, `confidence_intervals.csv`, `benchmark_summary.csv`, `stopping_ablation.csv` trong run chính.
- Truy nguyên: `results/test/file_predictions.csv`, `samples.jsonl`, `sample_truth.jsonl`, `error_cases.csv`; manifest/split dưới `data/manifests`; model provenance dưới `models/provenance.json`.
- Hình bổ sung: `results/final_review/figures/recall_by_ratio.png` và `control_fpr.png`; bảng nguồn và hash input trong `report_sources.json`.

Corpus: 150 Commons files thực đã kiểm chứng, 25 dùng pilot, 125 dùng full, source IDs/groups/work IDs/SHA không giao pilot/full. Mỗi seed full có 75/25/25 nhóm train/validation/test. Không dùng kết quả test để sửa classifier/threshold/decision rule. Nhãn nói về mã hóa mô phỏng, không chứng nhận trạng thái mã hóa tự nhiên hoặc ransomware.

## Môi trường và smoke

Chạy ở root repository, Python 3.12 trở lên. Dependency versions trong `requirements-lock.txt`. Tạo một venv mới nếu cần:

```powershell
python -m venv .venv-new
.\.venv-new\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv-new\Scripts\python.exe -X utf8 -m pytest -q
.\.venv-new\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_smoke.json --run partial-smoke-reproduce-new
.\.venv-new\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_smoke.json --run partial-smoke-reproduce-new --resume
.\.venv-new\Scripts\python.exe -X utf8 scripts/replay_partial.py --run partial-smoke-reproduce-new
```

Luôn dùng tên run mới. `.venv-repro` đã có trên máy là môi trường độc lập, không system site-packages; kiểm tra phiên cuối ở `results/final_environment.json`. 86 tests cuối đạt cả hai môi trường. Smoke thực thi mới từ `.venv-repro`: `partial-handoff-fresh-20261130`, đủ 7 stage, resume/replay đều đạt. Replay pilot thực từ môi trường này có 3360 predictions/10721 reads trùng; tolerance score 1e-12.

Smoke rebuild dùng material AES ngẫu nhiên mới; không đòi score/model/hash giống run khác. Replay đúng byte dùng corpus/key/model của run được lưu, không rebuild. Mọi thay đổi code/config/model/corpus phá lock phải dùng run mới, không sửa lock lịch sử cho khớp.

## Kiểm tra run đã lưu

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_real_full.json --run partial-real-full-01 --resume
.\.venv\Scripts\python.exe -X utf8 scripts/final_review_partial.py --run partial-real-full-01
.\.venv-repro\Scripts\python.exe -X utf8 scripts/replay_partial.py --run partial-real-pilot-01
.\.venv\Scripts\python.exe -X utf8 scripts/analyze_partial.py --run partial-real-full-01
.\.venv\Scripts\python.exe -X utf8 scripts/write_partial_final_report.py --run partial-real-full-01
```

`final_review_partial.py` đọc toàn corpus và kiểm tra checksum, giải mã vùng, byte ngoài vùng, nonce/AAD, output hashes của stages, cohort/budget/trace counts, recompute metrics/group CI và benchmark quyết định giống test. Checksum/crypto audit nằm ngoài inference budget/latency. Source snapshot của revision chạy nằm ở `results/final_review/source_snapshot/{src,scripts}` kèm `source_snapshot_sha256.json`. Nếu repo đã thay đổi code, tạo thư mục tái lập riêng và khôi phục snapshot đúng cấu trúc src/scripts cùng config/run paths trước khi chạy; không ghi đè repo đang sửa. Khóa kiểm tra phiên bản dependency nên dùng lock đi cùng snapshot.

Chạy full replay cũng được với `scripts/replay_partial.py --run partial-real-full-01`, nhưng không bắt buộc để xem báo cáo và tốn thời gian đọc/feature/predict tất cả test. Phiên nghiệm thu đã replay độc lập pilot, audit đầy đủ full và kiểm tra resume full; không tuyên bố đã replay toàn full nếu chưa chạy lệnh này.

## Tải lại nguồn và tái sinh nghiên cứu

Metadata nguồn tại `runs/partial-acquisition-20261130/`: acquisition plan, manifest, contract, metadata JSON từ API, partition contract, pilot/full manifests. Byte source không phân phối trong ZIP. Collector `fetch` có thể tải lại vào thư mục này theo plan/checksum; tuân thủ Retry-After khi gặp HTTP 429. Không tự discovery lại rồi coi danh sách mới là cùng corpus. Nếu URL/byte nguồn đổi, hash mismatch phải dừng; tái sinh exact corpus không được bảo đảm nếu nguồn ngoài không còn.

Để rebuild study bằng nguồn đã lưu, tạo config mới dựa trên real configs và đặt tên pilot/full mới; `pilot_run` của full mới phải trỏ pilot mới. Giữ manifests đã partition để tránh chọn nguồn sau test. Chạy pilot trước, xem resource summary/dry-run/disk allowance rồi khóa config full trước test. Hướng dẫn chọn và nhóm nguồn đầy đủ ở [real_source_acquisition.md](real_source_acquisition.md).

## Gói bàn giao

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/package_submission.py
.\.venv\Scripts\python.exe -X utf8 scripts/verify_submission.py
```

Đầu ra `results/DT083_submission.zip`, checksum SHA256 tại `results/submission_sha256.txt`, inventory từng entry trong ZIP và `results/submission_inventory.json`; kiểm tra ở `results/submission_verification.json`.

Gói có mã/config/docs/test evidence/model nội bộ đã sinh tại máy, reports và manifests/provenance/hash. Bỏ private/key/recovery/secret, source/derived byte corpus, upstream references có nội dung bên thứ ba và stage workspace. Giữ local run đầy đủ ngoài ZIP để replay đúng byte; không gửi private AES recovery key. Không commit/push trong phiên này. Giấy phép tổng thể repository chưa được khai báo; không suy ra giấy phép model/code từ giấy phép Commons.

## Giới hạn đã ghi nhận

Recall uniform trung bình 50,21–58,87%, FPR 12,67–23,33% trên prevalence nhân tạo 92,86%; chưa đủ làm hệ thống bảo vệ thực. Adaptive giữ cùng predictions, giảm byte trung bình 21,93–26,15%. Ba seed mô tả split sensitivity, CI paired bootstrap theo group từng seed. Bộ nguồn tiện lợi chỉ Commons/300–1024 KiB, có heuristic grouping và unknown natural encryption. Benchmark OS cache/tải nền không kiểm soát, RSS chỉ before/after; không dùng số đo làm cam kết latency. Các phần mở rộng size/budget/calibration/vị trí thông minh cần protocol và holdout mới, không được tuning trên test đã xem.
