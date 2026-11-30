# Kế hoạch phát triển DT083 dành cho agent triển khai

Ngày lập: 2026-11-29, múi giờ Asia/Saigon.

Trạng thái: **T01–T10 đã có bằng chứng nghiệm thu cho ma trận 64 KiB/đoạn, budget 256 KiB/tệp, 3 seed đã chốt trước test. Đã tải đủ 150 nguồn thực, pilot 25 và full 125 nguồn; full/test/benchmark/report/resume và rà soát cuối đạt. Các size 128/256 KiB, budget bổ sung và 300–600 nguồn chưa triển khai, được ghi rõ là phần mở rộng. Báo cáo: partial_final_report.md; tái lập/bàn giao: partial_handoff.md.**

Mục tiêu: mở rộng pipeline Python/CLI để đánh giá khả năng phát hiện mã hóa một phần và nghiên cứu chiến lược lấy mẫu thích ứng. Sản phẩm bàn giao gồm mã nguồn, cấu hình, dữ liệu thực nghiệm có truy nguyên, kết quả đo và báo cáo. Không phát triển website, GUI, mobile app hoặc chương trình giám sát máy.

Tên đề tài làm việc: **Đánh giá và cải tiến chiến lược lấy mẫu trong phát hiện mã hóa một phần của tệp bằng đặc trưng thống kê và học máy**.

## 1. Hướng dẫn bắt đầu và tiếp tục công việc

Agent nhận nhiệm vụ triển khai phải:

1. Đọc hướng dẫn repository áp dụng nếu có, kiểm tra `git status --short`, rồi đọc mục 2, 3 và bảng tiến độ ở mục 12.
2. Đọc tài liệu hiện có: [STATUS](STATUS.md), [research_protocol](research_protocol.md), [features](features.md), [dataset_card](dataset_card.md), [paper_mapping](paper_mapping.md), [environment_and_safety](environment_and_safety.md).
3. Bắt đầu từ nhiệm vụ chưa hoàn thành đầu tiên có đủ phụ thuộc. Không chạy thí nghiệm full trước khi các kiểm tra dữ liệu, rò rỉ và smoke đã đạt.
4. Triển khai theo từng nhiệm vụ, chạy kiểm tra liên quan, lưu bằng chứng rồi cập nhật bảng tiến độ. Không đánh dấu hoàn thành chỉ vì đã viết code.
5. Cuối mỗi phiên, ghi các file đã sửa, lệnh đã chạy, kết quả, vấn đề còn lại và hành động tiếp theo vào nhật ký ở cuối tài liệu này.
6. Tự quyết định chi tiết triển khai thông thường trong phạm vi kế hoạch. Khi thiếu dữ liệu/quyền/tài nguyên, ghi rõ trở ngại và tiếp tục phần độc lập có thể làm; không coi toàn bộ đề tài đã hoàn thành.

Việc tạo tài liệu này không có nghĩa các thí nghiệm đã được chạy. Các đường dẫn/module/CLI đánh dấu **dự kiến** bên dưới là đầu ra cần xây dựng, không phải tính năng hiện có.

## 2. Hiện trạng đã đối chiếu với repository

| Thành phần | Hiện có | Cách sử dụng trong kế hoạch |
| --- | --- | --- |
| `src/dt083/cli.py`, `scripts/run.py` | Pipeline và CLI theo stage; demo giới hạn trong dữ liệu của run | Giữ tương thích; bổ sung entry point nghiên cứu riêng |
| `corpus.py`, `transforms.py` | Nguồn tổng hợp, original/ZIP/GZIP/BZIP2/AES-GCM, kiểm tra round-trip | Tái sử dụng phép biến đổi và kiểm tra; mã hóa một phần là luồng mới |
| `splits.py` | Chia theo `source_group_id`, kiểm tra hash leakage | Dùng cho mọi biến thể của cùng nguồn; mở rộng kiểm tra trùng nguồn |
| `features.py` | Entropy, chi-square, serial correlation, bit-one ratio, runs z, recompression | Giữ định nghĩa và thứ tự đặc trưng khi dùng model cũ |
| `extraction.py`, `learning.py` | Trích xuất đoạn, B0/B1/M1/M2, chọn threshold bằng validation | Tái sử dụng mô hình; không đổi nhãn huấn luyện cũ một cách ngầm định |
| `benchmark.py`, `reporting.py` | Benchmark đọc byte và báo cáo cấp đoạn | Bổ sung đo cấp tệp và báo cáo chi phí lấy mẫu |
| `configs/full.json` | 64/128/256 KiB, `start`/`interior`, tối đa 2 đoạn/tệp, 3 seed | Giữ làm cấu hình đối chiếu cũ; không ghi đè |
| Corpus full theo `STATUS.md` | 360 tệp nhưng chỉ 12 nhóm nguồn tổng hợp | Dùng cho kiểm tra kỹ thuật; không coi là 360 nguồn độc lập |
| Kết quả hiện tại | Phân loại đoạn nén/mã hóa mô phỏng; chưa tổng hợp cấp tệp | Phải xây dựng và đánh giá riêng quyết định cấp tệp |

`STATUS.md` ghi nhận 28 tests đạt ở lần bàn giao trước. Agent phải kiểm tra lại ở môi trường hiện tại, không lấy số này làm kết quả chạy mới.

Bài báo nền: Casino và cộng sự, *Not on my watch: ransomware detection through classification of high-entropy file segments*, 2025, DOI: <https://doi.org/10.1093/cybsec/tyaf009>. Bản PDF cục bộ nếu còn: `references/paper.pdf`. Bộ đặc trưng DT083 không phải bản triển khai đầy đủ, chính xác của bộ đặc trưng tác giả.

## 3. Phạm vi và các quy tắc cố định

### 3.1 Trong phạm vi

- Dữ liệu mã hóa một phần được tạo có kiểm soát từ bản sao của nguồn đã quản lý.
- Đánh giá lấy mẫu cố định và thích ứng trên cùng tệp, model và ngân sách đọc.
- Quyết định cấp tệp, trạng thái thiếu bằng chứng, phân tích lỗi và chi phí.
- Mở rộng nguồn tệp thực có nguồn gốc/điều kiện sử dụng rõ ràng.
- Tất cả thao tác thông qua CLI, cấu hình và script tái lập.

### 3.2 Ngoài phạm vi bản này

- Website, API phục vụ giao diện, desktop/mobile GUI.
- Watcher theo dõi thư mục thực, thu thập tiến trình, driver, dừng tiến trình hoặc cách ly tệp.
- Tải/chạy ransomware, thử trên tài liệu cá nhân, mã hóa tệp gốc.
- Huấn luyện deep learning hoặc đổi họ mô hình chỉ để tăng số lượng mô hình.
- Khẳng định phát hiện ransomware thực tế hoặc tính mới khoa học chưa được khảo sát/chứng minh.

### 3.3 Quy tắc thực hiện

- Không ghi đè `runs/full`, model, cấu hình và kết quả đã bàn giao. Dùng run mới có tên riêng.
- Không sửa/xóa thay đổi có sẵn của người dùng. Không tự commit/push.
- Mọi đường dẫn đầu ra phải nằm trong thư mục run đã quản lý, kiểm tra bằng `confined` hoặc cơ chế tương đương.
- Tách dữ liệu chấm điểm có nhãn/vùng mã hóa khỏi dữ liệu mà sampler và classifier được phép nhận.
- Không sử dụng test để chọn model, threshold, vị trí lấy mẫu, số đoạn hay điều kiện dừng.
- Đo và báo cáo kết quả không cải thiện; không bỏ seed, loại tệp hoặc cấu hình xấu sau khi xem test.
- Không cam kết ngày hoàn thành hoặc hiệu năng trước khi đo pilot. Ước lượng tài nguyên dựa trên dữ liệu chạy thật.

## 4. Câu hỏi nghiên cứu và các phép so sánh

- **RQ1:** Model phân loại đoạn hiện tại suy giảm thế nào khi tệp chỉ mã hóa một phần?
- **RQ2:** Với cùng giới hạn byte đọc, chiến lược lấy mẫu nào đạt recall tốt hơn tại mức báo nhầm đã đo?
- **RQ3:** Lấy mẫu thích ứng có giảm byte đọc hoặc thời gian so với lấy mẫu cố định mà không làm suy giảm chất lượng quá mức?

Ba đường thí nghiệm phải được đặt tên riêng:

1. **Legacy baseline:** tái hiện cách `start`/`interior`, tối đa 2 đoạn theo cấu hình hiện tại. Đây là mốc hành vi cũ.
2. **Controlled sampling comparison:** cố định một bundle model và một quy tắc quyết định cho tất cả sampler trong mỗi tổ hợp seed/kích thước/model; chỉ thay sampler. Không dùng model được train riêng theo từng sampler để tuyên bố tác động của sampling.
3. **Retraining extension, tùy chọn:** nếu cần huấn luyện với dữ liệu hỗn hợp/mã hóa một phần, chạy bằng protocol và tên thí nghiệm khác. Không gộp với kết quả model giữ nguyên.

Model cũ chỉ được dùng cho đánh giá độc lập nếu xác minh nguồn train/validation cũ không trùng nguồn test mới. Nếu không truy nguyên được, gắn nhãn exploratory hoặc train lại baseline trên split mới trước khi khóa.

## 5. Hợp đồng dữ liệu và mã hóa một phần

### 5.1 Nguồn, split và nhãn

- Tạo inventory nguồn trước: ID, đường dẫn tương đối, SHA256, kích thước, định dạng, nhóm độc lập và nguồn tải/giấy phép nếu có.
- Chia train/validation/test theo nhóm nguồn trước khi tạo dữ liệu thực nghiệm mới. Cùng nguồn, các bản gần trùng đã nhận diện, các kiểu nén và các biến thể mã hóa phải cùng split trong từng seed.
- Duplicate SHA256 phải được hợp nhất nhóm hoặc loại trùng trước split. Hash biến thể/đoạn trùng giữa các split phải được phát hiện và xử lý có ghi nhận; không âm thầm bỏ kiểm tra.
- Nhãn cấp tệp mới: `has_simulated_encryption = true` khi có ít nhất một byte thuộc vùng mã hóa do bộ sinh tạo; tỷ lệ 0 là đối chứng âm. Nhãn này không có nghĩa tệp độc hại.
- Dữ liệu gốc và dữ liệu nén là hai nhóm đối chứng tách biệt. Không đổi lớp `compressed` trong bài toán huấn luyện cũ thành toàn bộ tệp hợp lệ.
- Tệp có mã hóa tự nhiên hoặc trạng thái chưa biết phải được ghi nhận/exclude khỏi phép đo nhãn mã hóa thật; nếu vẫn dùng, chỉ diễn giải theo nhãn biến đổi mô phỏng, không gọi là ground truth của mọi dạng mã hóa.

### 5.2 Bộ sinh biến thể

- Giai đoạn đầu áp dụng AES-256-GCM cho từng vùng được chọn trên bản sao nguồn nguyên bản. Vòng mở rộng thử thêm nguồn nền là tệp nén.
- Giữ nguyên độ dài tệp: thay đúng vùng plaintext bằng ciphertext cùng độ dài; nonce/tag/AAD nằm ngoài byte đưa vào classifier.
- Một key ngẫu nhiên cho corpus build, nonce không lặp dưới cùng key cho mọi vùng/tệp; dùng RNG mật mã. Seed chỉ điều khiển chọn nguồn/vùng, không điều khiển key/nonce.
- AAD liên kết variant ID, offset, length và phiên bản schema. Lưu metadata đủ để giải mã kiểm tra lại.
- Khóa chỉ nằm trong run cục bộ, không vào Git/báo cáo/gói phát hành. Bộ kiểm tra đóng gói phải loại cả khóa mới, không chỉ tên khóa cũ.
- Kiểm tra round-trip toàn tệp bằng checksum; ngoài hợp các vùng mã hóa phải khớp nguồn từng byte. Không đòi mỗi byte trong vùng mã hóa phải khác nguồn vì có thể trùng ngẫu nhiên.
- Tỷ lệ 0: một control duy nhất cho mỗi base, không nhân bản theo layout. Tỷ lệ 100%: một biến thể phủ toàn tệp, không nhân bản các layout tương đương.
- Số byte mục tiêu: `floor(ratio * size_bytes)`. Hợp vùng phải có đúng số byte đó; nếu tỷ lệ dương làm tròn thành 0 thì ghi exclusion, không tạo positive giả.
- Vùng dùng tọa độ nửa mở `[offset, offset + length)`, không chồng lấn, không vượt cuối tệp. `head` bắt đầu ở 0; `middle` căn giữa; `scattered` chia số byte mục tiêu thành các vùng không giao nhau với RNG có seed và số vùng khai báo trong config.
- Nếu kích thước không đủ cho layout rải rác đã cấu hình, ghi rõ điều chỉnh số vùng theo quy tắc đã khóa hoặc loại mẫu; không thay đổi âm thầm.

### 5.3 Schema tối thiểu dự kiến

| Artifact | Trường bắt buộc |
| --- | --- |
| `source_inventory.csv` | `schema_version`, `source_id`, `source_group_id`, `source_sha256`, `source_type`, `size_bytes`, `path`, `provenance_id` |
| `splits_<seed>.csv` | `source_id`, `source_group_id`, `split`, `split_seed` |
| `variants.jsonl` | `variant_id`, `source_id`, `source_group_id`, `base_transform`, `base_sha256`, `variant_sha256`, `size_bytes`, `path`, `requested_ratio`, `actual_ratio`, `layout`, `has_simulated_encryption` |
| `regions.jsonl` | `variant_id`, `region_id`, `offset`, `length`; crypto metadata riêng trong vùng dữ liệu phục hồi |
| `samples.jsonl` | `run_id`, `split_seed`, `sampling_seed`, `variant_id`, `model_id`, `sampler`, `budget_bytes`, `step`, `offset`, `length`, `score`, `bytes_read`, `elapsed_ms`, `stop_reason` |
| `sample_truth.jsonl` | `variant_id`, `offset`, `length`, `encrypted_bytes_overlap`, `overlap_fraction`; evaluator tạo sau, sampler không được đọc |
| `file_predictions.csv` | `variant_id`, `split_seed`, `model_id`, `sampler`, `budget_bytes`, `prediction`, `stop_reason`, `segments_read`, `actual_bytes_read`, `unique_bytes_read`, `elapsed_ms` |
| `exclusions.csv` | `source_id` hoặc `variant_id`, tổ hợp cấu hình, `reason` |

Prediction dùng `encrypted_like`, `no_evidence`, `inconclusive`. `no_evidence` chỉ nói chưa thấy bằng chứng theo quy tắc, không chứng nhận tệp an toàn.

Không đưa path, ID, layout, ratio, nhãn, nonce/tag hay overlap vào ma trận feature. Metadata được dùng để join/chấm điểm/nhóm kết quả.

### 5.4 Tái lập

- Cùng seed tái tạo cùng split, vùng biến đổi và thứ tự lấy mẫu.
- Ciphertext khác giữa các lần build là bình thường do vật liệu mật mã mới. Không tuyên bố checksum dữ liệu giống hệt khi tái sinh.
- Muốn chạy lại đúng byte phải dùng corpus đã lưu và đối chiếu manifest/hash. Phân biệt rõ replay cùng corpus với rebuild corpus.

## 6. Lấy mẫu và quyết định cấp tệp

### 6.1 Sampler

- **Legacy:** giữ đúng hành vi `offsets()` cũ, gồm margin và giới hạn 2 đoạn.
- **Head sequential:** đọc lần lượt từ đầu trong miền hợp lệ của phép so sánh mới.
- **Uniform:** trải đều các đoạn không chồng lấn trên miền hợp lệ.
- **Random:** chọn đoạn không chồng lấn bằng RNG tái lập; seed sampling độc lập seed split.
- **Adaptive:** bản đầu dùng cùng thứ tự rải đều xác định trước, đọc tối thiểu 2 đoạn rồi tăng số đoạn khi chưa đủ bằng chứng. Gọi đúng đây là thích ứng số mẫu/điều kiện dừng; chưa tuyên bố chọn vị trí thông minh.

Đối với controlled comparison, mọi sampler có cùng miền hợp lệ, mặc định toàn bộ tệp với `margin_bytes=0`. Nhạy cảm header là phép thử phụ riêng với margin 4096. Không trộn khác biệt miền lấy mẫu vào kết luận về chính sách.

Tệp ngắn hơn một đoạn: `inconclusive`, reason `too_small`, byte đọc cho classifier bằng 0. Không padding/nối tệp hoặc tự đổi kích thước mà vẫn dùng model cùng tên. Trường hợp chỉ có 1 đoạn được đánh giá ở cohort riêng; chưa đủ 2 đoạn cho early stop thì chỉ ra quyết định ở cuối.

### 6.2 Ngân sách và chi phí

- Dùng giới hạn byte đọc, suy ra số đoạn tối đa theo kích thước đoạn. Không vượt ngân sách khi có retry/read lại.
- Budget là giới hạn, không phải yêu cầu mọi tệp phải đọc hết. Ghi cả budget, lượng đọc thực và số byte duy nhất.
- Không cung cấp feature đã tính sẵn của toàn tệp cho sampler thích ứng trong benchmark.
- Checksum đầy đủ phục vụ kiểm tra corpus thực hiện ngoài đường inference; ghi riêng chi phí kiểm tra. Mọi lần đọc ảnh hưởng quyết định đều tính vào inference budget/timing.
- Candidate offsets được tạo từ kích thước, config và RNG; không quét toàn tệp miễn phí để chọn vị trí tốt.
- Cùng seed lấy mẫu, dùng prefix của cùng chuỗi vị trí khi tăng budget nếu có thể; nếu thuật toán uniform phụ thuộc budget, ghi rõ và không tuyên bố quan hệ prefix.
- Chi phí adaptive gồm cả quyết định đọc tiếp/dừng. Việc bỏ lặp feature trong cùng tệp chỉ hợp lệ nếu mọi phương pháp dùng cùng cơ chế cache và được công bố.

### 6.3 Quy tắc quyết định khởi đầu

Giữ segment threshold của bundle đã khóa. Với mỗi đoạn, `positive_segment = score >= bundle.threshold`; B0 dùng entropy, không coi score B0 là xác suất.

- Fixed baseline: cảnh báo khi có ít nhất một positive segment, nếu không là `no_evidence`. Đây là quy tắc `any_positive`, phải đo FPR tăng theo số đoạn.
- Adaptive mặc định: đọc ít nhất 2 đoạn; dừng với `encrypted_like` khi có positive segment. Nếu không có, đọc tiếp đến budget/hết vị trí rồi trả `no_evidence`. Trường hợp không đủ dữ liệu/lỗi đọc hợp lệ: `inconclusive` kèm reason.
- Bản đầu không dừng sớm âm tính. Đây là adaptive stopping đơn giản, có thể chỉ tiết kiệm ở tệp dương; phải báo đúng giới hạn.
- Mở rộng validation: so sánh ngưỡng cần 1 hoặc 2 positive segments; nếu thêm early negative stop hoặc tỷ lệ phiếu, phải định nghĩa grid, số mẫu tối thiểu và mục tiêu chọn trước khi mở test.
- Với controlled comparison, dùng cùng quy tắc cho fixed và adaptive để cô lập lợi ích early stopping. Cấu hình tối ưu riêng cho từng sampler là bảng bổ sung, không phải phép so sánh nhân quả chính.
- Không dùng entropy thấp làm bằng chứng chắc chắn loại bỏ tệp; không suy ra xác suất từ `predict_proba` nếu chưa calibration.

## 7. Ma trận thực nghiệm và kiểm soát quy mô

| Profile dự kiến | Phạm vi |
| --- | --- |
| `partial_smoke` | Corpus tổng hợp nhỏ đủ 2 lớp và các split; 64 KiB; tỷ lệ 0/10/100%; 3 layout cho 10%; 1 split seed; B0 và M1; fixed baseline + adaptive; 1 budget |
| `partial_pilot` | 64 KiB; tỷ lệ 0/5/10/25/50/100%; các layout không trùng; B0/B1/M1/M2; tối đa 50 nguồn đủ điều kiện hoặc bộ tổng hợp ghi rõ giới hạn; đo thời gian/dung lượng |
| `partial_full` | Nguồn độc lập mở rộng; 3 split seed 42/123/2026; tất cả sampler; các ratio/layout đã khóa; 64/128/256 KiB nếu đủ tệp |

- Mốc ngân sách chính dự kiến: 256 KiB và 512 KiB/tệp, chung cho các kích thước đoạn. Mốc 128 KiB chỉ dành cho phép thử 64/128 KiB, không so với 256 KiB.
- Báo kết quả trên cohort chung đủ kích thước cho phép so sánh và cohort riêng từng size. Công bố số tệp/nhóm bị loại; tránh kết luận size lớn tốt hơn chỉ vì tập tệp dễ hơn.
- Mục tiêu thu thập nguồn thực ban đầu: 100 nguồn độc lập thuộc ít nhất 4 nhóm định dạng; có thể mở rộng 300–600 nếu phù hợp tài nguyên. Đây là mục tiêu thu thập, không phải chứng minh đủ lực thống kê.
- Ảnh/âm thanh/video và tệp đã nén cần có trong mở rộng để kiểm tra negative khó. Không thay thế nguồn độc lập bằng tăng số biến thể của cùng template.
- Ưu tiên hoàn thành 64 KiB trước. Chưa chạy 512/1024 KiB hoặc thêm thuật toán mã hóa trong phạm vi bắt buộc.
- Trước full, xuất dry-run: số nguồn/biến thể, số lượt file-model-policy, byte dự kiến, dung lượng lưu và thời gian ước lượng từ pilot. Nếu vượt khả năng, giảm các chiều mở rộng theo thứ tự size, số budget, model bổ sung; ghi lý do trước test.

## 8. Chỉ số, chọn cấu hình và chống dùng lại test

### 8.1 Chỉ số bắt buộc

- Confusion counts cấp tệp và recall theo ratio/layout/source type; FPR tách nhóm original và compressed.
- Precision/F1 kèm prevalence và số nguồn/tệp; không quảng bá precision này như prevalence thực tế.
- Primary alert metrics: `encrypted_like` là cảnh báo, mọi trạng thái còn lại là không cảnh báo. Tệp dương `inconclusive` phải tính là bỏ sót trong recall chính.
- Báo thêm abstention/inconclusive rate và metrics trên tập quyết định được; không dùng selective metrics thay thế metrics chính.
- Hai mẫu số: toàn bộ tệp đưa vào và cohort đủ điều kiện; exclusion/too-small/error được báo riêng, không làm biến mất khỏi tổng số.
- Byte thực đọc, byte duy nhất, số đoạn; latency median/p95; CPU và RSS có mô tả cách lấy mẫu. Lỗi đọc cần lý do, không đổi thành dự đoán âm chắc chắn.
- Diagnostic coverage: có chạm vùng mã hóa không, overlap của mẫu, bỏ sót do không lấy trúng hay do classifier không nhận ra. Ground truth chỉ được join sau inference.

### 8.2 Validation và khóa cấu hình

- Ghi grid trước khi chạy. Mặc định giữ RF hyperparameters cũ; lựa chọn aggregation giữa 1/2 positive segments bằng file F1 trên validation; tie lần lượt FPR thấp, byte đọc trung bình thấp, thứ tự config ID ổn định.
- Chỉ số byte dùng trong lựa chọn lấy từ đọc thật hoặc từ simulation được ghi rõ; benchmark cuối phải đọc thật.
- Ngưỡng segment giữ từ bundle; khi nghiên cứu thay đổi threshold cần một thí nghiệm validation riêng có tên và grid.
- Tạo `locked_protocol.json`: hash config, corpus manifest, splits, model bundles, feature schema, sampling/decision rules, environment và revision code nếu có.
- Khóa xong mới chạy test. Task baseline ban đầu dùng train/validation để phân tích; không mở test rồi điều chỉnh sampler.
- Nếu đã xem test và muốn thiết kế lại, ghi là exploratory và cần holdout mới độc lập để xác nhận. Đổi seed cùng corpus không tự tạo holdout độc lập sau khi đã dùng hết nguồn để thiết kế.

### 8.3 Bất định và kết luận

- Ba seed mô tả độ nhạy chia dữ liệu, không phải ba bộ dữ liệu độc lập.
- Bootstrap theo `source_group_id`, giữ mọi biến thể/đoạn của nhóm đi cùng nhau; so sánh paired trên cùng nhóm/tệp.
- Mặc định 1000 bootstrap replicates, seed cố định; báo số nhóm, số replicate hợp lệ và metric không xác định. Không dùng segment bootstrap IID.
- CI của chênh lệch báo theo từng split seed; không pool các bản sao cùng tệp qua seed như quan sát độc lập. Corpus 12 nhóm chỉ cho kết quả thăm dò, không suy diễn độ chính xác CI thành chứng cứ tổng quát hóa.
- Thành công kỹ thuật là pipeline đúng và tái lập. Kết luận cải thiện cần bằng chứng chất lượng/chi phí; báo trade-off và bất định, không đặt chỉ tiêu F1 bắt buộc để lựa kết quả.

## 9. Thiết kế code và đầu ra dự kiến

Ưu tiên module mới, chỉ sửa module hiện tại khi cần dùng chung logic hoặc sửa lỗi có kiểm thử. Không thay định nghĩa feature trong lúc nghiên cứu sampling.

| File dự kiến | Trách nhiệm |
| --- | --- |
| `src/dt083/partial_corpus.py` | Sinh vùng, biến thể, phục hồi và manifest |
| `src/dt083/sampling.py` | Sampler không được truy cập ground truth; kiểm soát budget |
| `src/dt083/file_inference.py` | Đọc đoạn, gọi bundle, aggregation, trace và stop reason |
| `src/dt083/partial_evaluation.py` | Join nhãn sau inference, metrics/subgroup/bootstrap |
| `src/dt083/partial_reporting.py` | Bảng và hình nghiên cứu mới |
| `src/dt083/partial_cli.py`, `scripts/run_partial.py` | CLI nghiên cứu, config/schema validation, stages |
| `configs/partial_smoke.json`, `partial_pilot.json`, `partial_full.json` | Cấu hình có phiên bản; không ghi đè cấu hình cũ |
| `tests/test_partial_corpus.py`, `test_sampling.py`, `test_file_inference.py`, `test_partial_pipeline.py` | Kiểm thử bất biến và tích hợp |
| `docs/partial_encryption_protocol.md`, `partial_encryption_results.md` | Protocol khóa và báo cáo cuối |

Cấu trúc run dự kiến:

```text
runs/<new-run>/
  data/source/                   # bản sao nguồn đã quản lý
  data/derived/                  # biến thể
  data/manifests/                # inventory, splits, regions, provenance
  private/                      # khóa và metadata phục hồi; không đóng gói
  models/                       # bundle được đối chiếu/hash
  results/
    config.json
    environment.json
    preflight.json
    verification.json
    locked_protocol.json
    exclusions.csv
    validation/
    test/
      samples.jsonl
      sample_truth.jsonl
      file_predictions.csv
      file_metrics.csv
      subgroup_metrics.csv
      paired_comparisons.csv
      confidence_intervals.csv
      benchmark_protocol.json
      figures/
    RESULTS.md
    progress.json
```

`progress.json` lưu từng stage với trạng thái, config/input hashes, output paths và thời điểm. Ghi kết quả stage bằng file tạm rồi hoàn tất atomically nếu khả thi. Resume chỉ tái sử dụng stage đã đạt và khớp hash; không append nhân đôi predictions. Stage dang dở phải chạy lại trong phạm vi riêng, không phá artifact cũ.

## 10. Các nhiệm vụ triển khai theo thứ tự

### T01 Kiểm tra hiện trạng và lập protocol

Phụ thuộc: không.

- Kiểm tra Python/venv, dependencies, tests, model và dữ liệu thực có trên máy.
- Chạy test suite hiện có và pipeline smoke bằng tên mới.
- Lưu baseline hiện trạng, thông tin môi trường và những khác biệt so với STATUS cũ.
- Tạo `partial_encryption_protocol.md`, ghi mặc định mục 5–8 và các quyết định còn cần pilot.

Nghiệm thu: tests và smoke đạt hoặc lỗi đã được phân tích/sửa có bằng chứng; protocol phân biệt rõ exploratory/validation/test. Không sửa số liệu lịch sử thành số liệu mới.

### T02 Hợp đồng dữ liệu và bộ sinh

Phụ thuộc: T01.

- Triển khai schema, inventory/split trước biến thể, regions, AES-GCM và round-trip.
- Tạo fixture nhỏ bao phủ 0/partial/100%, các layout, rounding và trường hợp không đủ byte.
- Ghi exclusions/provenance, kiểm tra nguyên vẹn nguồn và path confinement.

Nghiệm thu: round-trip khớp nguồn, đúng số byte vùng, ngoài vùng không đổi, không nonce reuse, không source/group/hash leakage. Metadata chứa nhãn không vào classifier.

### T03 Inference cấp tệp và baseline

Phụ thuộc: T02.

- Tách hàm suy luận tái sử dụng feature/model bundle; kiểm tra schema, model checksum và segment size.
- Xây aggregation `any_positive`, trạng thái thiếu dữ liệu và trace từng lần đọc.
- Chạy baseline trên validation, phân tích coverage và lỗi model; không dùng test để điều chỉnh.

Nghiệm thu: input model cùng bytes/features cho score tương thích luồng cũ; denominator/abstention đúng; toàn bộ byte phục vụ quyết định được tính.

### T04 Các sampler cố định

Phụ thuộc: T03.

- Thêm head sequential/uniform/random, giữ adapter legacy.
- Cố định seed và miền hợp lệ; ngăn đoạn trùng/chồng lấn theo contract; xử lý cuối tệp và budget.
- So sánh trên cùng variant IDs và model bundle trong validation.

Nghiệm thu: vị trí hợp lệ, tái lập, không vượt budget; test từ chối truy cập truth; legacy vẫn giữ semantics cũ.

### T05 Lấy mẫu thích ứng và khóa lựa chọn

Phụ thuộc: T04.

- Thêm adaptive stopping theo mục 6; không tính trước feature của đoạn chưa được yêu cầu.
- So sánh fixed/adaptive cùng thứ tự vị trí và quy tắc aggregation trước, sau đó mới thử grid mở rộng.
- Chọn tham số bằng validation, lưu toàn bộ ứng viên và tạo lock.

Nghiệm thu: early stop thật sự không đọc đoạn sau; fixed/adaptive dùng cùng rule cho cùng bằng chứng cho kết quả nhất quán; không truy cập ground truth. Báo rõ nếu không có lợi ích.

### T06 CLI và smoke tích hợp

Phụ thuộc: T02–T05; có thể xây skeleton CLI từ T02 nhưng chưa coi stage đầy đủ trước khi tích hợp.

- Thêm các stage dự kiến: `prepare`, `derive`, `validate`, `select`, `evaluate`, `benchmark`, `report`, `pipeline`.
- `prepare` xây inventory/splits và baseline model khi cần; `select` chỉ validation; `evaluate` yêu cầu lock rồi mới test.
- Nếu load model có sẵn, bắt buộc kiểm tra provenance/split và size; không nhận model joblib tải tùy ý.
- Pipeline mặc định smoke, không tự tải dataset lớn. Đầu vào config sai/mismatch phải dừng rõ ràng.
- Thêm resume theo hash và cơ chế từ chối ghi đè kết quả test khác protocol.

Nghiệm thu: một lệnh smoke tạo đủ artifact từ nguồn đến báo cáo; resume không nhân đôi; test cũ vẫn đạt. Pipeline full yêu cầu config/profile chỉ định rõ.

### T07 Pilot và nguồn thực

Phụ thuộc: T06.

- Chạy pilot, đo thời gian/dung lượng và phân bố nhóm/lớp theo split.
- Thu thập/import nguồn thực có provenance, hash, license/access date và nhóm độc lập; tải theo danh sách chọn, không tự tải toàn bộ raw Zenodo 6.3 GB.
- Nếu nguồn thực chưa có, hoàn thành kiểm thử tổng hợp và ghi research evaluation đang chờ; không đổi tên synthetic thành public/real.
- Chốt full config và protocol trước test; bổ sung test holdout độc lập nếu pilot đã xem nhãn/kết quả của nguồn dự định làm test.

Nghiệm thu: dry-run tài nguyên, inventory kiểm tra được, split có đủ nhóm/lớp; config full hợp lệ. Thiếu nguồn đủ đại diện phải được ghi thành giới hạn/khoản còn thiếu.

### T08 Chạy test và benchmark chính thức

Phụ thuộc: T07 và lock đầy đủ.

- Chạy 64 KiB trước, rồi các size mở rộng đủ điều kiện; 3 seed theo config.
- Ghi mọi lỗi/exclusion, checksum đầu vào và config; không đổi config sau khi thấy kết quả test.
- Benchmark đọc byte thật; warm-up, số lần lặp, thread count, OS cache và thứ tự chạy được công bố. Dùng thứ tự xen kẽ hoặc shuffle có seed để hạn chế ưu thế cache.
- Báo riêng end-to-end latency và classifier prediction time; không lấy thời gian từ feature CSV làm tốc độ inference.

Nghiệm thu: các phương pháp có cùng test IDs trong cohort so sánh, metrics truy ngược được từng prediction, benchmark không bỏ chi phí adaptive.

### T09 Phân tích và báo cáo

Phụ thuộc: T08.

- Tạo recall theo ratio/layout, FPR theo loại đối chứng, chất lượng theo budget, latency/byte saved và error cases.
- Bootstrap theo nhóm, paired comparisons; chỉ kết luận trong phạm vi dữ liệu đã đo.
- Báo ablation bỏ adaptive stopping; tách lợi ích tăng số đoạn khỏi lợi ích dừng sớm.
- Viết báo cáo câu hỏi, dữ liệu, phương pháp, kết quả, trade-off, hạn chế và khả năng tái lập.

Nghiệm thu: mọi số liệu/hình có nguồn artifact; bảng không lẫn level segment/file, F1/accuracy, SD/CI; không tuyên bố hơn paper khi khác corpus/protocol.

### T10 Bàn giao và xác minh tái lập

Phụ thuộc: T09.

- Hoàn thiện README/hướng dẫn CLI mới, protocol, result summary, config, dependencies lock nếu thay đổi.
- Chạy tests và smoke từ môi trường sạch phù hợp; replay một run từ corpus/hash đã lưu.
- Kiểm tra gói bàn giao loại khóa/private data/model không rõ nguồn và dữ liệu bên thứ ba không được phân phối.
- Cập nhật STATUS bằng số đo mới có dẫn artifact; phân biệt baseline cũ và nghiên cứu mới.

Nghiệm thu: người/agent khác có thể làm theo lệnh tài liệu, tái tạo smoke và đọc đúng kết quả; các giới hạn và việc chưa xong được liệt kê.

## 11. Lệnh kiểm tra và CLI dự kiến

Chạy từ root repository. Các lệnh hiện có:

```powershell
git status --short
.\.venv\Scripts\python.exe -X utf8 -m pytest -q
.\.venv\Scripts\python.exe -X utf8 scripts/run.py pipeline --config configs/smoke.json --run baseline-before-partial-01
```

Nếu tên run đã tồn tại, chọn hậu tố mới. Kiểm tra `.venv` trước khi dùng; nếu thiếu, làm theo README và lock hiện tại. Không ghi đè run để làm lệnh mẫu chạy được.

Các lệnh sau **chỉ có sau khi T06 được triển khai**; đây là contract CLI dự kiến:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_smoke.json --run partial-smoke-01
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_pilot.json --run partial-pilot-01 --dry-run
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_pilot.json --run partial-pilot-01
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_full.json --run partial-full-01 --dry-run
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_full.json --run partial-full-01
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_full.json --run partial-full-01 --resume
```

`--dry-run` không tạo corpus/model hay mở test; chỉ kiểm kê và ước lượng từ đầu vào/pilot có sẵn. Nếu thiếu số đo thì báo chưa ước lượng được thay vì tự điền. Agent có thể thay tên stage/file khi có lý do kỹ thuật nhưng phải cập nhật đồng thời tài liệu và CLI tests.

## 12. Bảng tiến độ và điều kiện bàn giao

Trạng thái hợp lệ: `TODO`, `DOING`, `DONE`, `BLOCKED`. Chỉ dùng BLOCKED khi có trở ngại cụ thể; ghi cách gỡ và nhiệm vụ độc lập vẫn làm được. Đây là trạng thái nhiệm vụ trong tài liệu, không phải lệnh điều khiển goal tự động.

| ID | Nhiệm vụ | Phụ thuộc | Trạng thái | Bằng chứng / bước tiếp theo |
| --- | --- | --- | --- | --- |
| T01 | Hiện trạng và protocol | Không | DONE | 28 tests cũ; baseline-before-partial-01, audit đạt; docs/partial_encryption_protocol.md |
| T02 | Bộ sinh và hợp đồng dữ liệu | T01 | DONE | partial_corpus.py; partial-smoke-03/results/verification.json: 60 nguồn, 300 biến thể, 420 nonce; tests invariant đạt |
| T03 | Inference và baseline cấp tệp | T02 | DONE | file_inference.py; bundle huấn luyện lại trên split mới, checksum/provenance; validation predictions và byte traces |
| T04 | Sampler cố định | T03 | DONE | sampling.py; legacy adapter, head/uniform/random; tests vị trí/budget/seed đạt; pilot so sánh đủ sampler |
| T05 | Adaptive và khóa lựa chọn | T04 | DONE | Early stop >=2 reads, grid 1/2 positives từ validation; locked_protocol.json; test xác nhận không đọc đoạn sau |
| T06 | CLI và smoke tích hợp | T02–T05 | DONE | partial-smoke-03 đủ 7 stage; resume không đổi predictions; test interruption/retry workspace và model tampering đạt |
| T07 | Pilot và nguồn thực | T06 | DONE | 150 nguồn/150 nhóm/5 định dạng (image/document/audio/video); pilot độc lập 25, full 125; partition contract, full_admission.json và resource summaries; giới hạn HTTP 429 đã vượt qua bằng chờ đúng Retry-After |
| T08 | Test và benchmark | T07 | DONE | partial-real-full-01 đủ 7 stage, seed 42/123/2026, 64 KiB/256 KiB budget; 50400 predictions, 159176 reads, 100800 benchmark jobs, same cohorts; audit hashes/model/protocol đạt. Size/budget mở rộng hoãn trước test |
| T09 | Phân tích và báo cáo | T08 | DONE | docs/partial_final_report.md; final_review/FINAL_REPORT.md, CSV bảng/nguồn hashes, hình ratio/FPR, subgroup/errors/paired group CI 1000 reps/seed, stopping ablation; kết luận recall/FPR còn hạn chế |
| T10 | Tái lập và bàn giao | T09 | DONE | 86 tests đạt cả hai venv; smoke fresh/resume/replay và replay pilot 3360 predictions đạt; full final_review/verification.json kiểm tra metrics/CI/crypto/budget/benchmark; source snapshot, hướng dẫn tái lập, ZIP verification và loại khóa/byte bên thứ ba |

Checklist cuối:

- [x] Tất cả T01–T10 có bằng chứng trong phạm vi 64 KiB/256 KiB budget đã chốt; phần mở rộng chưa đo được nêu rõ.
- [x] Pipeline và kiểm thử cũ còn hoạt động.
- [x] Nguồn nguyên vẹn, round-trip đúng, không observed group/hash leakage, nhãn/truth không vào sampler/model.
- [x] Quyết định cấp tệp và abstention có mẫu số rõ ràng.
- [x] Config/model/protocol khóa trước test, cùng cohort và budget khi so sánh.
- [x] Kết quả synthetic và nguồn thực được tách; ghi nhóm theo heuristic và giới hạn tính độc lập.
- [x] Byte, thời gian, CI và phân tích lỗi có artifact kiểm tra được.
- [x] Không có web/app/monitoring ngoài phạm vi; không có khóa trong gói bàn giao.
- [x] Hướng dẫn chạy và báo cáo khớp CLI, schema và kết quả thực tế.

## 13. Mẫu nhật ký để agent tiếp tục

Sau mỗi phiên triển khai, thêm một mục theo mẫu, không ghi đè lịch sử:

```text
Ngày giờ:
Nhiệm vụ đang làm:
Trạng thái trước -> sau:
File đã tạo/sửa:
Lệnh kiểm tra đã chạy và exit code:
Run ID / artifact bằng chứng:
Quyết định kỹ thuật và lý do:
Sai khác so với kế hoạch:
Trở ngại còn lại:
Bước tiếp theo cụ thể:
```

Nhật ký khởi tạo ngày 2026-11-29: đã soạn kế hoạch dựa trên code và tài liệu hiện có. Chưa chạy tests hoặc thí nghiệm mới trong tác vụ soạn kế hoạch. Bước triển khai tiếp theo là T01.

### Phiên triển khai 2026-11-29, khoảng 23:06–23:24 (+07:00)

- T01–T06: TODO → DONE trong phạm vi synthetic smoke; T07/T09/T10 → DOING, T08 chưa chạy chính thức.
- File mới: partial_corpus.py, sampling.py, file_inference.py, partial_evaluation.py, partial_reporting.py, partial_cli.py; run_partial.py, summarize_partial.py, replay_partial.py, audit_partial_segments.py; ba config partial; sáu file test mới; protocol/results. Sửa README, STATUS và bộ đóng gói để loại private/key/recovery/secret và chỉ lấy partial run đủ stage.
- Tests: baseline 28 passed; toàn suite mới 80 passed trong cả .venv và .venv-repro, exit 0, JUnit results/tests-partial.xml và tests-partial-fresh.xml. git diff --check đạt (chỉ cảnh báo LF/CRLF).
- Baseline pipeline ban đầu bị sandbox chặn khi train; tiếp tục train/benchmark/report sau khi quyền thay đổi, audit baseline-before-partial-01 đạt. Không sửa runs/full.
- partial-smoke-01: run phát triển bị lock từ chối sau khi code thay đổi trong lúc chạy; giữ nguyên bằng chứng, không dùng làm kết quả hoàn chỉnh. partial-smoke-02 chạy đủ trước cải tiến transaction; run chuẩn bàn giao là partial-smoke-03.
- partial-smoke-03: pipeline/--resume/replay/audit nguồn và đoạn đều exit 0; 60 nguồn, 12 groups, 300 variants, 300 predictions/678 reads. Replay score tolerance 1e-12; nguồn và byte ngoài vùng nguyên vẹn.
- partial-pilot-01: pipeline/--resume exit 0; 50 nguồn tổng hợp, 10 groups, 1400 variants; test 280 file/model/sampler, 2 groups; 4 model × 6 sampler. Span 390.29s, derived bytes 347409832, không phải detection latency.
- Audit hậu kiểm: smoke 1789 và pilot 32222 segment rows quan sát; không hash giao train/validation/test. Xem segment_leakage_audit.json.
- Full dry-run exit 0, 725760 jobs upper bound cho ma trận synthetic dự kiến; thời gian/dung lượng chưa ước lượng cho nguồn/size chưa đo, full_ready=false. Không mở test full.
- Quyết định: baseline mới train trên compressed/encrypted của split mới, không đổi nhãn cũ sang partial; selection 1/2 positive từ uniform validation, chung rule cho mọi sampler. Stage cô lập + journal PREPARED phục vụ resume; kiểm tra checksum/code/config trước tái dùng.
- Kết quả: pilot adaptive giữ recall 0.2192–0.2346 như uniform và tiết kiệm 16.1–16.8% byte trung bình; FPR quan sát 0/20, 40% inconclusive. Chỉ exploratory synthetic; 2 test groups không đủ kết luận tổng quát.
- Còn thiếu: importer provenance/license cho nguồn thực, gộp duplicate/near-duplicate, tích hợp audit đoạn vào stage bắt buộc trước full, corpus thực >=100 nguồn/4 nhóm định dạng và holdout mới, cohort chung nhiều size, 3-seed full, báo cáo chính thức. Không đánh dấu toàn kế hoạch hoàn thành.
- Bước tiếp theo: xây importer chỉ sao chép nguồn được manifest cho phép vào run, kiểm tra hash/provenance và gộp nhóm duplicate trước split; thu thập danh sách nguồn thực có license; chạy validation/pilot trên nguồn đó rồi khóa full/holdout độc lập.

### Phiên tiếp tục 2026-11-30, khoảng 09:00–09:26 (+07:00)

- T07: DOING → BLOCKED do dịch vụ tải giới hạn tốc độ; phần code importer/collector và kiểm tra nguồn đã triển khai, chưa coi toàn T07 hoàn thành.
- Thêm source_import.py: manifest allowlist/provenance/license/access date, kiểm tra size/SHA/magic, chỉ sao chép vào run, loại known_encrypted, exact dedup và gộp group/work/image dHash/chunk 64 KiB trước split. Không gán synthetic thành real.
- Thêm collect_commons.py/continue_real_study.py, ba config real/inventory và config import-check, docs/real_source_acquisition.md. Metadata plan có 150 file (30 JPEG/PNG/PDF/OGG/WebM), 98,758,674 planned bytes. Tất cả acquisition nằm trong managed run, byte bên thứ ba không đóng gói.
- Tải được 16 JPEG, 11,471,567 bytes đã đối chiếu size/server SHA1/local SHA256. prepare partial-real-import-check-01 exit 0: 16 nguồn, 16 nhóm; đây chỉ kiểm chứng nhập, không phải pilot/model test hay corpus đủ 4 họ định dạng.
- HTTP 429 xuất hiện lặp lại dù đã chờ 600 giây và giảm nhịp request. Đã dừng tiến trình tải để không retry dồn; thời điểm sớm nhất cho lần thử tiếp theo ghi 09:33 ngày 2026-11-30 (+07:00). Không đổi endpoint/tài khoản để vượt giới hạn.
- Sửa partial CLI: nhận imported source, audit mọi observed baseline/partial validation/test hash bắt buộc; checksum lock decision rules và đối chiếu dependency versions. Full gate >=100 nguồn/nhóm, >=4 họ định dạng, pilot hoàn tất và disjoint source/group/work/hash; size phải có matching pilot. Full source config mới ưu tiên 64 KiB/256 KiB budget, 3 seed; không mở test khi gate chưa đạt.
- Bootstrap group dùng tổng thống kê nhóm để giữ nguyên phép resample nhưng giảm chi phí; metrics đổi n_compressed/n_encrypted kế thừa thành n_negative/n_positive. Báo cáo nhận diện đúng synthetic/imported, mean/SD seed riêng, biểu đồ chia panel theo model. Thêm analyze_partial.py cho cohort capacity 1/2+, FPR controls, timing từ benchmark thật và stopping ablation.
- Kiểm thử: 86 passed trong .venv (152.17s) và .venv-repro (172.94s), exit 0; JUnit results/tests-real-import.xml và tests-real-import-fresh.xml. Importer pipeline có integration test riêng, source tampering/path escape/exact and near duplicate/natural encryption exclusion/full admission/collector plan integrity và resume được kiểm tra.
- Smoke mới partial-smoke-20261130-01 đủ 7 stage, resume và replay exit 0; 300 predictions/678 reads cùng semantic outputs và score tolerance 1e-12. Audit bắt buộc 1789 observed rows/361 seed-hash pairs, không giao split. Span 158.64s ở môi trường hiện tại, không dùng làm cam kết latency. Đã sinh 16 cohort rows, 4 benchmark summaries và 2 stopping ablations.
- Một lần tests đang chạy khi code thay đổi bị resume code-hash từ chối đúng thiết kế; đã chạy lại đầy đủ trên code ổn định đạt 86/86, không sửa lock lịch sử.
- File đã sửa thêm: partial_corpus/CLI/evaluation/reporting, summarize_partial/package_submission, README/STATUS/protocol/results/plan/.gitignore; thêm test_source_import.py và test_commons_collector.py. Không commit/push, không sửa dữ liệu full cũ.
- Bước tiếp: sau Retry-After, chạy fetch để kiểm tra lại file đã có và tải phần thiếu; chỉ khi đủ 150 bản kiểm chứng mới prepare toàn inventory → partition theo whole group → pilot thực → dry-run tài nguyên → full 64 KiB/3 seed → phân tích/bàn giao. Nếu tiếp tục HTTP 429, giữ BLOCKED và dùng nguồn thay thế có provenance hoặc bản sao hợp lệ do người dùng cung cấp; không báo T07–T10 DONE.
- Bàn giao phiên này: import_verification.json xác nhận 16 nguồn thực không đổi hash; gói ZIP đã kiểm tra CRC, loại private/khóa và byte bên thứ ba. Đã sửa đóng gói qua file tạm rồi replace để tránh đọc archive đang ghi; lần kiểm tra sớm khi archive chưa ghi xong đã được chạy lại sau completion và đạt.

### Hoàn tất T07–T10, 2026-11-30 (chiều, +07:00)

- T07 BLOCKED → DONE: downloader tiếp tục nền và chờ Retry-After; tải đủ 150/150 files, 98,758,674 bytes, không download errors, hoàn tất khoảng 13:56. Pilot 25 nguồn/nhóm, full 125 nguồn/nhóm, không source/group/work/hash overlap; 5 định dạng/4 họ. Tình trạng 16/150 ở nhật ký trước là lịch sử, đã được giải quyết.
- Pilot thực partial-real-pilot-01 đủ stage khoảng 14:06. Full partial-real-full-01 đủ stage 16:06:25; prepare 10.49s, derive 136.06s, validate 168.52s, select 4659.77s, evaluate 566.61s, benchmark 1062.81s, report 2.52s; span 7205.99s. Dự báo từ pilot thấp hơn thực tế, báo cả hai thay vì sửa dự báo.
- T08 TODO → DONE trong scope configs/partial_real_full.json đã tạo trước test: 64 KiB, 256 KiB budget, 3 seeds, 4 models, 6 samplers, original/GZIP, 0/5/10/25/50/100%. Chưa có thí nghiệm 128/256 KiB hoặc budget khác; ghi là mở rộng sau, không tuyên bố đã chạy.
- T09 DOING → DONE: docs/partial_final_report.md; scripts/write_partial_final_report.py tạo bảng/figures/report từ artifact đã khóa. Mean±sample SD qua seeds tách CI theo group/seed, FPR original/GZIP, ratio/layout/source metrics, error IDs, cohort 1 đoạn/2+, latency từ benchmark đọc thật và stopping ablation. Hình đã mở kiểm tra trực quan.
- T10 DOING → DONE: tests cuối 86 passed trong .venv (72.59s) và .venv-repro (73.56s), JUnit tests-final*.xml; dependency lock/isolation đạt results/final_environment.json. Fresh smoke partial-handoff-fresh-20261130 đủ 7 stages, resume/replay 300 predictions/678 reads đạt. Pilot thực replay từ .venv-repro: 3360 predictions/10721 reads, scores tolerance 1e-12. Full resume đạt; không tuyên bố đã replay inference toàn full.
- Final review full (scripts/final_review_partial.py): source/model/protocol/stage outputs hashes, 3500 whole-file round-trips, clear bytes/AAD/6250 unique nonces, metric/CI recomputation, cohort/budget/trace counts; 50400 predictions/159176 sample reads/100800 benchmark jobs; benchmark decisions/bytes trùng evaluation. Source snapshot và hash manifest dưới results/final_review để giữ revision tái lập.
- Kết quả uniform: recall mean 0.5021–0.5887, FPR 0.1267–0.2333, prevalence 0.9286. Adaptive có 0 prediction disagreements với uniform ở mọi model/seed, giảm mean read bytes 21.93–26.15%; CI riêng từng seed, không pool quan sát trùng source. Không đủ để kết luận phát hiện ransomware thực hoặc vượt paper.
- Bàn giao: docs/partial_handoff.md, README/STATUS/protocol/results cập nhật; scripts/verify_submission.py kiểm CRC/checksum tất cả entries/required deliverables/partial model provenance và loại private/key/corpus bytes. Kết quả cuối tại results/submission_verification.json; ZIP/SHA tại results/DT083_submission.zip và submission_sha256.txt. Không commit/push.
- Giới hạn còn lại: mẫu tiện lợi Commons/300–1024 KiB, heuristic grouping/unknown natural encryption, chỉ một size/budget, cache/tải nền không kiểm soát và RSS before/after. Các hướng mở rộng cần nguồn/holdout mới nếu thiết kế lại sau khi đã xem test; không còn bước bắt buộc chưa làm trong ma trận 64 KiB đã nghiệm thu.
