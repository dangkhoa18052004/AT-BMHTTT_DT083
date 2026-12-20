# Nghiệm thu và bàn giao quality-v2

Ngày rà soát: 2026-12-01T09:48:39.738016+07:00. Run cuối `quality-v2-confirm-02`. Pipeline confirmation/benchmark hoàn tất lúc09:23:09 ngày2026-12-01; report/package tự động khoảng09:25. Tài liệu này là rà soát sau chạy, không tuning từ confirmation.

## Kết luận nghiên cứu

**Không xác nhận cải thiện chất lượng của E2 so với E1.** Primary recall là mean đều của hai tỷ lệ mã hóa5/10%, có weighting group/source/base/layout đã đăng ký. E1=8,33%, E2=5,15%; delta=-3,18 percentage points, paired group CI95%[-5,53;-1,06]pp. Đây là kết quả âm của contrast đã định trước trên holdout110 groups, không phải mục tiêu code thất bại.

Q1: threshold/rule giảm báo nhầm nhưng mất nhiều recall. Với M1 cùng bundle, E0 threshold0.60 có primary recall22,35%, FPR original6,36%/GZIP18,18%; E1 threshold0.95 có recall8,33%, FPR2,73%/6,36%. E1 validation target5% **không giữ được observed GZIP FPR<=5%** ở confirmation. Không nới target sau test.

Q2: E2 C/M2/cutoff25%/score0.95/k1 có recall5,15% và FPR1,82%/4,55%. Hai FPR point estimates đều dưới5%, nhưng CI delta FPR chứa0 và upper uncertainty còn cao. Không thể gọi population FPR đã được bảo đảm ở5%. C so B có recall cao hơn nhưng cũng có FPR cao hơn; B dùng k2 trong khi C dùng k1 do selection validation, nên không quy toàn bộ chênh lệch riêng cho mixed features/training. C so A cải thiện point recall nhỏ, vẫn thua E1 ở primary contrast. Không chọn ablation/seed phụ thuận lợi để thay primary.

Q3: xác nhận trên nguồn mới có isolation audit, nhưng mọi nguồn vẫn từ Commons. Chưa chứng minh chuyển miền sang bộ nguồn khác. Source grouping là heuristic, không chứng minh độc lập ngữ nghĩa tuyệt đối. Không có ransomware thực hoặc hành vi process được đo.

## Tất cả rules đã khóa

| rule_id | role | primary_recall | fpr_original | fpr_gzip | fpr_joint | tp | fp | tn | fn | inconclusive_rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E0_B0_seed42 | baseline | 0.3818 | 0.1182 | 0.3727 | 0.2455 | 1717 | 54 | 166 | 1143 | 0.0045 |
| E0_B1_seed42 | baseline | 0.3402 | 0.0909 | 0.3455 | 0.2182 | 1585 | 48 | 172 | 1275 | 0.0045 |
| E0_M1_seed42 | baseline | 0.2235 | 0.0636 | 0.1818 | 0.1227 | 1351 | 27 | 193 | 1509 | 0.0045 |
| E0_M2_seed42 | baseline | 0.2712 | 0.0909 | 0.2273 | 0.1591 | 1474 | 35 | 185 | 1386 | 0.0045 |
| E1_primary_target0.05 | primary | 0.0833 | 0.0273 | 0.0636 | 0.0455 | 590 | 10 | 210 | 2270 | 0.0045 |
| E1_sensitivity_seed123 | sensitivity | 0.0833 | 0.0273 | 0.0636 | 0.0455 | 590 | 10 | 210 | 2270 | 0.0045 |
| E1_sensitivity_seed2026 | sensitivity | 0.0833 | 0.0273 | 0.0636 | 0.0455 | 590 | 10 | 210 | 2270 | 0.0045 |
| E2_primary_target0.05 | primary | 0.0515 | 0.0182 | 0.0455 | 0.0318 | 420 | 7 | 213 | 2440 | 0.0045 |
| E2_A_target0.05 | ablation | 0.0439 | 0.0182 | 0.0455 | 0.0318 | 303 | 7 | 213 | 2557 | 0.0045 |
| E2_B_target0.05 | ablation | 0.0159 | 0.0091 | 0.0182 | 0.0136 | 189 | 3 | 217 | 2671 | 0.0045 |
| E2_sensitivity_seed123 | sensitivity | 0.0583 | 0.0182 | 0.0545 | 0.0364 | 462 | 8 | 212 | 2398 | 0.0045 |
| E2_sensitivity_seed2026 | sensitivity | 0.0500 | 0.0182 | 0.0455 | 0.0318 | 410 | 7 | 213 | 2450 | 0.0045 |
| E1_primary_target0.1 | secondary | 0.1424 | 0.0364 | 0.1182 | 0.0773 | 949 | 17 | 203 | 1911 | 0.0045 |
| E2_primary_target0.1 | secondary | 0.0705 | 0.0182 | 0.0545 | 0.0364 | 545 | 8 | 212 | 2315 | 0.0045 |
| E2_A_target0.1 | ablation | 0.0386 | 0.0091 | 0.0545 | 0.0318 | 502 | 7 | 213 | 2358 | 0.0045 |
| E2_B_target0.1 | ablation | 0.1061 | 0.0182 | 0.0727 | 0.0455 | 809 | 10 | 210 | 2051 | 0.0045 |

Target10 và sensitivity là secondary/exploratory, không thay primary target5/seed42. E1 frozen42 giữ nguyên giữa sensitivity labels; chỉ E2 thay RF RNG. Mỗi rule có3080 variants (2860 positive/220 negative),110 nguồn/nhóm; prevalence thiết kế92,86%. Có14 inconclusive/rule (0,4545%), vẫn tính positive inconclusive là miss. ROC/PR phụ là unweighted file-observation; không dùng để chọn threshold sau test.

## Uncertainty và prevalence

| metric | estimate | lower_95 | upper_95 | groups | replicates | valid_replicates |
| --- | --- | --- | --- | --- | --- | --- |
| primary_recall | -0.0318 | -0.0553 | -0.0106 | 110 | 2000 | 2000 |
| fpr_original | -0.0091 | -0.0366 | 0.0182 | 110 | 2000 | 2000 |
| fpr_gzip | -0.0182 | -0.0636 | 0.0273 | 110 | 2000 | 2000 |
| fpr_joint | -0.0136 | -0.0455 | 0.0136 | 110 | 2000 | 2000 |

2000 paired group replicates, seed20261130, giữ mọi variants cùng group. CI riêng từng metric và primary contrast; không bootstrap segments IID. Các khoảng của file-FPR và group-any-false-alert là hai đại lượng khác nhau:

| rule_id | control | observed_file_fpr | bootstrap_file_upper_95 | group_binomial_upper_95 | groups_with_false_alert | groups |
| --- | --- | --- | --- | --- | --- | --- |
| E1_primary_target0.05 | original | 0.0273 | 0.0636 | 0.0776 | 3 | 110 |
| E1_primary_target0.05 | gzip | 0.0636 | 0.1093 | 0.1267 | 7 | 110 |
| E2_primary_target0.05 | original | 0.0182 | 0.0455 | 0.0641 | 2 | 110 |
| E2_primary_target0.05 | gzip | 0.0455 | 0.0909 | 0.1029 | 5 | 110 |

Group binomial CI là khoảng Clopper–Pearson cho ít nhất một false alert mỗi group, không gọi là file-FPR CI. Trong corpus này mỗi group có một source/control nên point estimate trùng, nhưng không mặc nhiên đúng khi có nhiều source mỗi group. Zero-event bootstrap không chứng minh population FPR0 (được kiểm bằng tests).

Bayes scenarios dưới đây giả định mixture low-encryption5/10% giống primary TPR và original/GZIP controls ngang nhau. Đây không phải precision đo ở môi trường thực:

| rule_id | assumed_prevalence | expected_precision |
| --- | --- | --- |
| E1_primary_target0.05 | 0.0100 | 0.0182 |
| E1_primary_target0.05 | 0.0500 | 0.0880 |
| E1_primary_target0.05 | 0.1000 | 0.1692 |
| E2_primary_target0.05 | 0.0100 | 0.0161 |
| E2_primary_target0.05 | 0.0500 | 0.0785 |
| E2_primary_target0.05 | 0.1000 | 0.1525 |

## Dữ liệu, train và phạm vi

150 nguồn v1 được đối chiếu hoàn toàn;75 train nguồn v1 seed42/75 unused. Đã tải220 nguồn mới; một MPO có metadata JPEG bị exclude trước split, có ID/hash/type trong source_content_exclusions.jsonl. Còn219 new groups:109 validation/110 confirmation, không giao source/group/work/hash theo audit work/exact/image-dHash/chunk. Không đổi ciphertext/seed/layout trên nguồn cũ để giả là confirmation mới.

Size64 KiB/budget256 KiB/uniform margin0, original/GZIP controls, AES-GCM partial ratios0/5/10/25/50/100, layouts head/middle/scattered. Không nhân controls/full theo layout. Nhãn chỉ về biến đổi mô phỏng; natural encryption có thể unknown. 36 E2 bundles, mỗi fit1200 segments/75 groups (600 mỗi lớp), cap16/group, total weight1/group,0.5/class/group. Bank16800 views có thể chồng lấn; không gọi đó là16800 nguồn độc lập. Cutoff25/50% loại2400/7200 low-overlap views trong toàn bank; A/B còn bỏ mixed theo ablation, không được hiểu các count đó là số final fitting samples.

## Benchmark thật và chi phí

| rule_id | adaptive | median_ms | p95_ms | classifier_median_ms | mean_bytes | jobs |
| --- | --- | --- | --- | --- | --- | --- |
| E1_primary_target0.05 | False | 17.8362 | 25.4294 | 12.2698 | 260058.7636 | 6160 |
| E1_primary_target0.05 | True | 17.4025 | 25.0106 | 12.0347 | 240717.1325 | 6160 |
| E2_primary_target0.05 | False | 23.3242 | 33.3503 | 12.5051 | 260058.7636 | 6160 |
| E2_primary_target0.05 | True | 22.9183 | 31.7254 | 12.3158 | 246589.8390 | 6160 |

24.640 jobs,2 repeats,2 warm-up, seeded shuffle,1 I/O/feature/RF thread. Fixed/adaptive cùng rule/offsets cho predictions giống nhau; không phải tăng recall. Median/p95 ở bảng này là quantile trên jobs benchmark của đúng rule, không trộn score-cache validation hoặc model fit. OS cache và tải nền không kiểm soát, RSS before/after không peak. Protocol ghi CPU benchmark511,25s và RSS522.346.496→547.958.784 byte.

Development full từ08:43:14 tới08:54:09; confirmation/benchmark08:54:39–09:23:09. Không dùng chi phí toàn study làm inference latency. Resource forecast pilot không phải completion-time promise. Không có size128/256 KiB, calibration hoặc vị trí adaptive thông minh trong scope bắt buộc v2.

## Nghiệm thu kỹ thuật

| artifact | tests | seconds |
| --- | --- | --- |
| tests-quality-v2-import-fix.xml | 102 | 79.8160 |
| tests-quality-v2-import-fix-fresh.xml | 102 | 94.4490 |

Full audit artifact `results/final_audit/verification.json` kiểm lock và receipt, hash v1, source isolation/hashes, crypto whole-file và bank round-trips, nonce theo key, labels/caps/weights, recompute metrics/paired CI, cohort/budget/trace consistency, benchmark replay và fixed/adaptive equality. Audit không train lại hoặc thay rule, không chạy lựa chọn trên confirmation. Core `results/verification.json` và `replay_verification.json` có scope development/validation-only từ lúc sinh; không đọc flag false trong đó như trạng thái toàn run. Confirmation thực được chứng minh bằng confirmation_opened/commit, progress confirmation DONE và audit cuối.

## Lệnh và gói bàn giao

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/run_quality.py confirm --config configs/quality_v2_confirm.json --run quality-v2-confirm-02 --resume
.\.venv\Scripts\python.exe -X utf8 scripts/audit_v2.py --run quality-v2-confirm-02
.\.venv-repro\Scripts\python.exe -X utf8 scripts/replay_quality.py --run quality-v2-confirm-02
.\.venv\Scripts\python.exe -X utf8 scripts/package_quality.py --run quality-v2-confirm-02
```

Không chạy lại confirmation với config mới. Receipt resume kiểm output hashes, không mở/chấm test lại. Nếu đổi phương pháp sau khi xem confirmation, cần nghiên cứu/holdout mới. Replay script đọc byte validation/feature/model; không tuyên bố đã replay toàn bộ confirmation inference khi chỉ chạy script này. Fresh smoke và replay ở `.venv-repro` có run riêng sau sửa import.

Gói `results/DT083_quality_v2_quality-v2-confirm-02.zip`; verification JSON tên `quality-v2-confirm-02_package_verification.json` chứa SHA256/CRC/entry checks/model provenance. Gói v1 `results/DT083_submission.zip` giữ nguyên. Source snapshot đi cùng package; raw/third-party corpus/private/AES keys không phân phối. Để replay đúng byte, giữ local corpus/models/private phục vụ crypto audit hoặc tải lại URL/hash đã lưu; rebuild AES material mới không cho ciphertext/model checksum y hệt.

R01–R09 nghiệm thu nghiên cứu có thể hoàn tất với kết quả âm này. Không đặt lại success criterion để biến nó thành cải thiện. Các hướng tăng chất lượng tiếp theo cần protocol và holdout độc lập mới.
