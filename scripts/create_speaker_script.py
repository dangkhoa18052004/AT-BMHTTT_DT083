"""Create the Vietnamese speaker script for the delivered 15-slide deck."""
from pathlib import Path
import json, re, zipfile
import xml.etree.ElementTree as ET
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/bao_cao_cuoi_ky/DT083_Loi_Thuyet_Trinh_15_Slide.docx'
BUILD=ROOT/'tmp/speaker_script_build'
BUILD.mkdir(parents=True,exist_ok=True)
PPT=ROOT/'output/bao_cao_cuoi_ky/DT083_Bao_Cao_Cuoi_Ky_15_Slide.pptx'
NS={'a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
with zipfile.ZipFile(PPT) as z:
    titles=[]
    for i in range(1,16):
        nodes=ET.fromstring(z.read(f'ppt/slides/slide{i}.xml')).findall('.//a:t',NS)
        titles.append('Mở đầu báo cáo cuối kỳ' if i==1 else nodes[0].text)

# Spoken prose and short visual cues. Cues are not part of the speech.
data=[
dict(cue='Nhìn về phía giảng viên. Giới thiệu ngắn rồi chuyển slide.',paras=[
'Em xin chào thầy và các bạn. Em là Đặng Văn Khoa. Hôm nay em trình bày báo cáo cuối kỳ đề tài DT083 về phân loại dữ liệu mã hóa và đánh giá mã hóa một phần.',
'Đề tài kế thừa ý tưởng của Casino và cộng sự: sử dụng các đặc trưng thống kê của đoạn tệp để phân biệt dữ liệu nén với dữ liệu mã hóa. Từ phần chạy lại Random Forest của tác giả, em phát triển thêm thí nghiệm ở cấp tệp, có nguồn dữ liệu công khai, giới hạn lượng byte được đọc và đánh giá trường hợp chỉ một phần tệp bị mã hóa.',
'Trong bài trình bày, em sẽ làm rõ phần đã kế thừa, phần em phát triển thêm, kết quả đo được và ý nghĩa của những kết quả đó.'
]),
dict(cue='Chỉ lần lượt các hàng trong bảng. Nhấn vào mục đích của từng công việc.',paras=[
'Đề tài có bốn mục tiêu chính. Trước hết, em chạy lại nhánh Random Forest của tác giả để có một mốc xuất phát và có bằng chứng kiểm chứng phương pháp.',
'Tiếp theo, em khảo sát mã hóa một phần. Nếu chỉ một vùng nhỏ trong tệp bị mã hóa, bộ phân loại có thể bỏ sót dù hoạt động tốt khi cả đoạn đã được mã hóa. Thí nghiệm này giúp tìm ra những tình huống khó của phương pháp.',
'Mục tiêu thứ ba là giảm chi phí đọc bằng cách lấy mẫu có giới hạn và dừng sớm. Kết quả v1 cho thấy lượng byte đọc giảm khoảng 22 đến 26 phần trăm mà vẫn giữ nguyên dự đoán trong thí nghiệm.',
'Cuối cùng, em thử giảm cảnh báo nhầm và xác nhận trên nguồn dữ liệu mới. Phần này cho thấy một đánh đổi rõ: giảm báo nhầm có thể đồng thời làm tăng bỏ sót. Để hiểu vì sao, em xin trình bày bài toán gốc của tác giả.'
]),
dict(cue='Chỉ sơ đồ từ trái sang phải. Giải thích entropy trước khi nói về mô hình.',paras=[
'Bài toán của tác giả bắt đầu từ đặc điểm: dữ liệu nén và dữ liệu mã hóa đều có thể có entropy cao. Có thể hiểu entropy ở đây là mức độ khó dự đoán của các giá trị byte. Khi phân bố byte gần đều, entropy có thể tiến gần 8 bit trên mỗi byte.',
'Một tệp được nén hợp pháp cũng có thể có đặc điểm này. Vì vậy, chỉ dựa vào entropy cao thì chưa đủ để phân biệt nén với mã hóa. Tác giả kết hợp thêm các đặc trưng thống kê, rồi dùng mô hình phân loại để nhận diện hai nhóm dữ liệu.',
'Luồng xử lý trên sơ đồ là lấy đoạn tệp, trích đặc trưng và phân loại. Em kế thừa cách tiếp cận này làm nền tảng cho dự án.',
'Tuy nhiên, kết quả giống dữ liệu mã hóa chưa đủ để kết luận đó là ransomware. Muốn đưa ra cảnh báo về hành vi mã độc, cần thêm ngữ cảnh như tiến trình và hoạt động ghi tệp. Phần đầu tiên em thực hiện là chạy lại nhánh phân loại của tác giả.'
]),
dict(cue='Chỉ các đường F1 theo kích thước. Không cần đọc hết từng điểm trên biểu đồ.',paras=[
'Em đã chạy lại nhánh Random Forest từ notebook của tác giả trên bộ CSV đặc trưng công khai. Nhánh này sử dụng 9 đặc trưng, Random Forest gồm 100 cây và độ sâu tối đa là 10.',
'Thí nghiệm có 5 kích thước đoạn từ 64 đến 1024 KiB và 6 loại nguồn. Mỗi tổ hợp dùng đánh giá chéo 10 phần, lặp 3 lần. Như vậy, tổng số lượt huấn luyện và đánh giá là 5 nhân 6 nhân 30, bằng 900 lượt.',
'Trục ngang của biểu đồ là kích thước đoạn, trục dọc là F1 trung bình. F1 kết hợp độ chính xác của các dự đoán dương tính với khả năng tìm được mẫu dương tính. Trong bộ CSV này, F1 nhìn chung tăng khi kích thước đoạn tăng.',
'Em có notebook đã chạy, log và các bảng kết quả để đối chiếu. Phạm vi tái lập mới là nhánh Random Forest từ CSV, chưa bao gồm toàn bộ bài báo, trích đặc trưng từ dữ liệu thô hay hệ thống giám sát ransomware. Từ mốc này, em phát triển pipeline nghiên cứu riêng.'
]),
dict(cue='Đi theo đường nối của sơ đồ. Nhấn mạnh sự tách biệt giữa chọn mô hình và đánh giá.',paras=[
'Pipeline riêng bắt đầu từ các tệp nguồn có thông tin truy nguyên. Em lưu danh sách tệp, nguồn tải và mã băm để kiểm tra tính toàn vẹn. Sau đó em chia dữ liệu theo nhóm nguồn và tạo các bản sao có biến đổi mã hóa mô phỏng.',
'Khi suy luận, chương trình lấy các đoạn theo chính sách đã chọn, tính đặc trưng từ byte thực đọc, chạy mô hình và tổng hợp thành quyết định ở cấp tệp. Kết quả đi kèm số liệu đánh giá và nhật ký các lần đọc.',
'Mô hình và ngưỡng được chọn bằng tập huấn luyện và tập validation. Tập test chỉ được dùng để đánh giá sau khi đã khóa cấu hình. Cách làm này hạn chế việc nhìn kết quả test rồi điều chỉnh để có số liệu đẹp hơn.',
'Thông tin về vị trí mã hóa chỉ phục vụ phân tích kết quả, không được đưa vào mô hình hoặc bộ lấy mẫu. Nhờ đó, chương trình phải đưa ra quyết định từ dữ liệu thực sự được phép đọc. Trong pipeline này, em so sánh bốn phương án.'
]),
dict(cue='Đọc B0 là B không, B1 là B một, M1 là M một và M2 là M hai.',paras=[
'Bốn phương án được sắp xếp từ đơn giản đến nhiều thông tin hơn. B0 chỉ so sánh entropy với một ngưỡng, nên đây là mốc có cách xử lý đơn giản và chi phí thấp.',
'B1 vẫn chỉ dùng entropy nhưng đưa giá trị đó vào Random Forest. So sánh B0 với B1 giúp xem việc dùng mô hình học có đem lại lợi ích so với một ngưỡng trực tiếp hay không.',
'M1 dùng năm thống kê: entropy, chi bình phương, tương quan giữa các byte liền kề, tỷ lệ bit 1 và thống kê runs. Các thống kê này mô tả những khía cạnh khác nhau của phân bố và thứ tự dữ liệu.',
'M2 bổ sung tỷ lệ nén lại bằng zlib vào bộ đặc trưng của M1. Mục đích là kiểm tra thông tin từ thao tác nén lại có giúp phân loại tốt hơn và có đáng với chi phí bổ sung hay không.',
'Bộ đặc trưng này do dự án tự triển khai, không phải bản sao đầy đủ của chín đặc trưng trong nhánh tác giả. Để so sánh có ý nghĩa, em cần quản lý và chia dữ liệu nguồn cẩn thận.'
]),
dict(cue='Phân biệt v1 với v2. Không cộng số biến thể thành số nguồn độc lập.',paras=[
'Ở vòng v1, em thu thập 150 tệp từ Wikimedia Commons, gồm JPEG, PNG, PDF, âm thanh OGG và video WebM. Trong đó, 25 nguồn được dành cho thử nghiệm pilot và 125 nguồn dùng cho nghiên cứu chính.',
'Với mỗi seed của nghiên cứu chính, 125 nhóm nguồn được chia thành 75 nhóm huấn luyện, 25 nhóm validation và 25 nhóm test. Seed là giá trị dùng để tái tạo cách chia có yếu tố ngẫu nhiên. Các biến thể cùng nguồn phải ở cùng một phần dữ liệu để hạn chế rò rỉ.',
'Ở vòng v2, sau kiểm tra định dạng, em có thêm 219 nhóm nguồn mới. Trong đó có 109 nhóm validation và 110 nhóm confirmation, tức tập xác nhận cuối. Phần huấn luyện sử dụng 75 nguồn cũ từ v1.',
'Tổng cộng có 369 nguồn qua hai vòng. Tuy nhiên, toàn bộ vẫn đến từ Commons, nên chưa thể xem đây là mẫu đại diện cho mọi dữ liệu thực tế. Từ các tệp nguồn này, em tạo những trường hợp mã hóa một phần có kiểm soát.'
]),
dict(cue='Phần có màu là vùng mã hóa. Đây là ví dụ thuật toán với tệp 1 MiB và tỷ lệ 25%.',paras=[
'Hình minh họa ba cách đặt vùng mã hóa: ở đầu tệp, giữa tệp và rải rác ở nhiều vị trí. Trong ví dụ trên hình, cùng một phần tư số byte được mã hóa nhưng vị trí của chúng khác nhau. Sự khác nhau này có thể làm bộ lấy mẫu dễ hoặc khó chạm vùng mã hóa hơn.',
'Thí nghiệm sử dụng sáu tỷ lệ: 0, 5, 10, 25, 50 và 100 phần trăm, trên cả tệp gốc và tệp GZIP. Mức 0 phần trăm là đối chứng không có biến đổi mã hóa mô phỏng. Các mức trung gian được thử ở ba bố trí vùng trên hình.',
'Em dùng AES 256 GCM để mã hóa trên các bản sao có quản lý. Chương trình kiểm tra khả năng giải mã khôi phục và xác nhận byte ngoài vùng mã hóa vẫn giữ nguyên. Khóa cùng thông tin phục hồi được lưu riêng, không đưa vào bộ phân loại.',
'Ích lợi của cách làm này là biết chính xác nhãn và vùng mã hóa để phân tích bỏ sót mà không cần chạy mã độc. Bước tiếp theo là quyết định đọc phần nào của tệp trong một ngân sách giới hạn.'
]),
dict(cue='Chỉ thứ tự đọc trong các ô màu. Dừng sớm dùng cùng vị trí với cách trải đều.',paras=[
'Trong nghiên cứu chính, mỗi đoạn có kích thước 64 KiB và ngân sách tối đa cho một tệp là 256 KiB. Nếu tệp đủ lớn, chương trình đọc nhiều nhất bốn đoạn. Em so sánh lấy ở đầu tệp, trải đều và chọn vị trí ngẫu nhiên.',
'Các số trên hình thể hiện thứ tự đọc trong một tệp ví dụ. Chính sách uniform đọc hết các vị trí trải đều đã chọn. Chính sách adaptive sử dụng cùng vị trí và cùng thứ tự, nhưng có thể kết thúc sớm.',
'Cụ thể ở v1, sau khi đọc ít nhất hai đoạn, chương trình dừng nếu đã đủ số đoạn dương tính theo luật quyết định. Nếu chưa đủ bằng chứng dương tính, chương trình tiếp tục đọc trong ngân sách. Cách này không dừng sớm để kết luận âm tính.',
'Vì vậy, adaptive ở đây thích ứng số đoạn đọc, chưa phải thuật toán tự tìm vùng mã hóa. Mục đích là giảm công việc khi đã đủ điều kiện đưa ra quyết định. Trước khi xem phần tiết kiệm, em trình bày khả năng phát hiện theo tỷ lệ mã hóa.'
]),
dict(cue='Chỉ điểm 5% ở bên trái rồi điểm 100% ở bên phải. Giải thích recall bằng lời.',paras=[
'Recall cho biết trong các tệp có mã hóa mô phỏng, chương trình tìm được bao nhiêu phần trăm. Recall càng thấp thì số trường hợp bị bỏ sót càng nhiều.',
'Trục ngang là tỷ lệ byte được mã hóa, trục dọc là recall cấp tệp. Kết quả trên hình dùng chính sách uniform và lấy trung bình qua ba seed. Khi chỉ mã hóa 5 phần trăm số byte, recall của các phương án chỉ khoảng 16,67 đến 26,67 phần trăm. Khi mã hóa toàn phần, recall đạt 100 phần trăm trong nhóm tệp thử nghiệm này.',
'Có hai khả năng góp phần gây bỏ sót: các đoạn đọc không chạm vùng mã hóa, hoặc đã chạm nhưng thông tin mã hóa trong đoạn chưa đủ để mô hình nhận ra.',
'Kết quả này cho thấy hiệu quả trên dữ liệu mã hóa toàn phần không đủ để dự báo hiệu quả ở tệp mã hóa một phần. Ngoài bỏ sót, em còn kiểm tra một vấn đề quan trọng khác là báo nhầm.'
]),
dict(cue='So sánh hai cột của cùng một mô hình. Dùng M1 làm ví dụ, không đọc mọi số.',paras=[
'FPR là tỷ lệ báo nhầm: trong các tệp đối chứng không có biến đổi mã hóa mô phỏng, bao nhiêu tệp bị chương trình gán là giống dữ liệu mã hóa.',
'Ở biểu đồ này, cột xanh là tệp gốc, cột đỏ là GZIP. Với cả bốn mô hình, GZIP đều có tỷ lệ báo nhầm cao hơn. Ví dụ, M1 có FPR khoảng 8 phần trăm trên tệp gốc và 17,33 phần trăm trên GZIP. Với B1, FPR trên GZIP lên tới 34,67 phần trăm.',
'Điều này phù hợp với khó khăn ban đầu: nén hợp pháp cũng có thể tạo dữ liệu entropy cao. Nếu dùng một bộ phân loại như vậy làm tín hiệu cảnh báo, báo nhầm nhiều sẽ khiến người vận hành mất thời gian kiểm tra các tệp hợp pháp.',
'Vì thế, em cần đánh giá riêng FPR, thay vì chỉ nhìn vào F1 hay precision. Đây cũng là lý do em thực hiện vòng quality-v2. Trước đó, em xin trình bày phần giảm chi phí đã đo được ở v1.'
]),
dict(cue='Chỉ biểu đồ byte đọc bên trái, sau đó biểu đồ thời gian bên phải.',paras=[
'Ở slide này, em so sánh đọc đủ các vị trí uniform với dừng sớm adaptive. Trên toàn bộ 12 tổ hợp mô hình và seed của v1, hai cách cho dự đoán giống nhau, không có trường hợp bất đồng.',
'Lượng byte đọc trung bình giảm từ 21,93 đến 26,15 phần trăm tùy mô hình. Ví dụ với M1, lượng đọc giảm từ khoảng 254,72 xuống 198,86 KiB trên mỗi tệp. Đây là ích lợi trực tiếp của việc không đọc thêm khi đã đủ điều kiện quyết định dương tính.',
'Biểu đồ bên phải cho thấy thời gian xử lý cũng giảm trong phép đo này. Với M1, trung bình các giá trị thời gian trung vị theo seed giảm từ khoảng 16 xuống 14,6 mili giây trên mỗi tệp. Kết quả thời gian còn chịu ảnh hưởng của máy chạy, bộ nhớ đệm và tải nền.',
'Điểm em muốn nhấn mạnh là dừng sớm giúp giảm chi phí đọc và xử lý, còn recall không tăng. Sau kết quả về chi phí, em thử cải thiện phần chất lượng bằng vòng quality-v2.'
]),
dict(cue='Đây là slide cần giải thích kỹ. So E1 với E2 và đọc “điểm phần trăm” cho chênh lệch.',paras=[
'Quality-v2 tập trung vào việc giảm báo nhầm và kiểm tra trên 110 nhóm nguồn xác nhận mới. E0 là mốc dùng mô hình và luật ban đầu. E1 giữ mô hình, chọn lại ngưỡng và luật cảnh báo trên validation. E2 huấn luyện lại, thử bổ sung dữ liệu đoạn chứa hỗn hợp phần mã hóa và chưa mã hóa.',
'Recall chính trong vòng này được tính bằng trung bình cân bằng ở hai mức mã hóa thấp là 5 và 10 phần trăm. Đây là một chỉ số có phạm vi riêng, không so trực tiếp với recall chung của v1 ở slide trước.',
'Trên cùng tập xác nhận, E1 có recall 8,33 phần trăm, còn E2 là 5,15 phần trăm. FPR trên tệp gốc và GZIP của E2 thấp hơn về giá trị quan sát, nhưng khả năng tìm ra các tệp mã hóa ở mức thấp cũng giảm.',
'Chênh lệch recall E2 trừ E1 là âm 3,18 điểm phần trăm. Khoảng tin cậy 95 phần trăm, tính bằng bootstrap theo nhóm, nằm từ âm 5,53 đến âm 1,06 điểm phần trăm. Toàn bộ khoảng này nằm dưới 0, nên kết quả không ủng hộ việc E2 cải thiện recall so với E1 trong phép so sánh đã định trước.',
'Vì vậy, kết luận của em là chưa xác nhận cải thiện chất lượng. FPR quan sát thấp hơn cũng chưa có nghĩa đã bảo đảm được mức báo nhầm đó trên dữ liệu ngoài thực tế. Kết quả này giúp em nhận diện giới hạn của hướng thử nghiệm, thay vì chỉ chọn một chỉ số thuận lợi để kết luận mô hình tốt hơn.'
]),
dict(cue='Liên hệ từng phần phát triển với một ích lợi cụ thể. Nhấn mạnh đóng góp ngoài chỉ số mô hình.',paras=[
'Từ các kết quả trên, giá trị của phần phát triển nằm ở cả phương pháp thực nghiệm và những điều đã kiểm chứng được.',
'Manifest, mã băm và cách chia theo nhóm giúp truy nguyên mỗi kết quả về dữ liệu nguồn, đồng thời hạn chế rò rỉ giữa huấn luyện và đánh giá. Khi có kết quả bất thường, em có cơ sở để kiểm tra lại.',
'Mô phỏng mã hóa một phần làm lộ ra những tình huống dễ bỏ sót mà thử nghiệm mã hóa toàn phần chưa thể hiện rõ. Ngân sách đọc và nhật ký xử lý giúp đo được chi phí thực, từ đó đánh giá ích lợi của dừng sớm.',
'Việc tách riêng FPR và dùng nguồn xác nhận mới giúp kiểm tra nghiêm túc giả thuyết cải tiến. Dù quality-v2 chưa tốt hơn, kết quả vẫn giúp xác định hướng nào chưa đủ hiệu quả và cần thay đổi ở nghiên cứu tiếp theo.',
'Như vậy, sản phẩm hiện tại có ích như một pipeline nghiên cứu có thể kiểm tra và tiếp tục mở rộng. Em xin tổng kết lại những nội dung chính.'
]),
dict(cue='Nói chậm ở phần kết luận. Dừng lại sau lời cảm ơn để nhận câu hỏi.',paras=[
'Qua đề tài này, em đã chạy lại được nhánh Random Forest của tác giả với 900 lượt đánh giá ở đủ năm kích thước đoạn. Từ nền tảng đó, em phát triển thí nghiệm cấp tệp trên dữ liệu có nguồn gốc, bổ sung mã hóa một phần, lấy mẫu có ngân sách và xác nhận trên nguồn mới.',
'Kết quả cho thấy mã hóa ít vẫn dễ bị bỏ sót và dữ liệu GZIP gây nhiều báo nhầm. Phần dừng sớm giảm khoảng 22 đến 26 phần trăm lượng byte đọc trong v1 mà giữ nguyên dự đoán. Vòng quality-v2 chưa chứng minh được chất lượng tốt hơn.',
'Hệ thống hiện chưa có giám sát tiến trình và chưa đánh giá ransomware thực. Nếu tiếp tục phát triển, em cần thêm nguồn ngoài Commons, khảo sát cách chọn vị trí đọc và kết hợp ngữ cảnh ghi tệp. Mọi điều chỉnh mới cũng cần một tập xác nhận mới để tránh đánh giá lại trên dữ liệu đã dùng phát triển.',
'Em xin kết thúc phần trình bày. Em cảm ơn thầy và các bạn đã lắng nghe. Em xin nhận câu hỏi và góp ý.'
])]
assert len(data)==len(titles)==15

doc=Document()
# Remove decorative borders inherited from the installed default Word template.
for node in list(doc.styles.element.iter(qn('w:pBdr'))):
    node.getparent().remove(node)
sec=doc.sections[0]
sec.page_width=Cm(21);sec.page_height=Cm(29.7)
sec.top_margin=Cm(1.8);sec.bottom_margin=Cm(1.8)
sec.left_margin=Cm(2);sec.right_margin=Cm(2)
sec.header_distance=Cm(.8);sec.footer_distance=Cm(.8)
for style in doc.styles:
    if style.type in (1,2):
        style.font.name='Times New Roman';style.font.color.rgb=RGBColor(0,0,0)
        rpr=style.element.get_or_add_rPr()
        fonts=rpr.find(qn('w:rFonts'))
        if fonts is None: fonts=OxmlElement('w:rFonts');rpr.insert(0,fonts)
        for k in ['ascii','hAnsi','eastAsia','cs']:fonts.set(qn('w:'+k),'Times New Roman')
        for k in list(fonts.attrib):
            if 'Theme' in k:del fonts.attrib[k]
normal=doc.styles['Normal'];normal.font.size=Pt(13)
normal.paragraph_format.line_spacing=1.12
normal.paragraph_format.space_after=Pt(6)
normal.paragraph_format.widow_control=True
for nm,sz in [('Title',20),('Heading 1',16)]:
    st=doc.styles[nm];st.font.size=Pt(sz);st.font.bold=True
    st.paragraph_format.space_before=Pt(10 if nm=='Heading 1' else 0)
    st.paragraph_format.space_after=Pt(7)
    st.paragraph_format.keep_with_next=True
header=sec.header.paragraphs[0]
header.text='DT083   Lời thuyết trình báo cáo cuối kỳ'
header.runs[0].font.size=Pt(10)
footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
run=footer.add_run();fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');run._r.addnext(fld)
footer.paragraph_format.space_after=Pt(0)
doc.core_properties.title='Lời thuyết trình báo cáo cuối kỳ DT083'
doc.core_properties.author='Đặng Văn Khoa'
doc.core_properties.subject='Kịch bản trình bày theo đúng 15 slide của báo cáo cuối kỳ'
doc.add_paragraph('Lời thuyết trình báo cáo cuối kỳ DT083',style='Title')
p=doc.add_paragraph('Đặng Văn Khoa\nAn toàn và bảo mật hệ thống thông tin')
p.paragraph_format.space_after=Pt(8)
p=doc.add_paragraph('Tài liệu đi theo đúng 15 slide của bản PowerPoint đã rút gọn. Các đoạn văn là lời trình bày gợi ý. Dòng in nghiêng là chỉ dẫn thao tác, không đọc thành lời. Có thể điều chỉnh tốc độ và lược bớt ví dụ khi tập nói.')
p.paragraph_format.space_after=Pt(8)
for r in p.runs:r.font.size=Pt(11)

# One or two related slides per page for easy use during rehearsal.
page_starts={3,5,7,9,11,13,14}
for i,(title,item) in enumerate(zip(titles,data),1):
    if i in page_starts:doc.add_page_break()
    title=re.sub(r'[:?]','',title).replace('Quality-v2','Quality v2')
    doc.add_paragraph(f'Slide {i}  {title}',style='Heading 1')
    p=doc.add_paragraph(item['cue'])
    p.paragraph_format.keep_with_next=True
    p.paragraph_format.space_after=Pt(7)
    for r in p.runs:r.italic=True;r.font.size=Pt(11)
    for text in item['paras']:
        p=doc.add_paragraph(text)
        p.paragraph_format.keep_together=True
    if i<15 and i+1 not in page_starts:
        doc.paragraphs[-1].paragraph_format.space_after=Pt(12)
for node in list(doc.element.iter(qn('w:pBdr'))):
    node.getparent().remove(node)
doc.save(OUT)
(BUILD/'script_content.json').write_text(json.dumps([dict(slide=i,title=t,**d) for i,(t,d) in enumerate(zip(titles,data),1)],ensure_ascii=False,indent=2),encoding='utf-8')
with zipfile.ZipFile(OUT) as z:
    assert z.testzip() is None
    root=ET.fromstring(z.read('word/document.xml'))
    text='\n'.join(t.text or '' for t in root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t'))
    assert len(re.findall(r'Slide \d+  ',text))==15
    assert '3,18 điểm phần trăm' in text and '21,93 đến 26,15' in text
print(json.dumps({'file':str(OUT),'slides':15,'spoken_tokens':sum(len(p.split()) for d in data for p in d['paras']),'bytes':OUT.stat().st_size},ensure_ascii=False))
