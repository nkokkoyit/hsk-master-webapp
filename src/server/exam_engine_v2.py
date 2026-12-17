"""HSK Master v2.0 — Dual-Standard (HSK 3.0 & 2.0) CTI Timed Exam Engine (Levels 1–6).

Provides authentic section structures, audio listening scripts with replay locks
(2 plays for HSK 1–3, locked 1 play for HSK 4–6), Pinyin visibility rules,
reading parts (incl. HSK 6 病句 error detection), writing prompts (starting at HSK 2
in HSK 3.0), and official 200/300-point scaled grading.
"""

from __future__ import annotations

import random
import re
from typing import Any

from .catalog_v2 import get_exam_blueprint, load_full_hsk_catalog

# Curated high-authenticity Listening, Reading & Writing exam banks per level (HSK 1-6)
CURATED_LISTENING_BANK: dict[int, list[dict[str, Any]]] = {
    1: [
        {
            "part_label": "Phần 1 · Nghe Đúng/Sai",
            "audio_script": "男：请问，现在几点了？女：现在上午九点半。",
            "speakers": [{"voice": "male", "text": "请问，现在几点了？"}, {"voice": "female", "text": "现在上午九点半。"}],
            "pinyin": "Nán: Qǐngwèn, xiànzài jǐ diǎn le? Nǚ: Xiànzài shàngwǔ jiǔ diǎn bàn.",
            "question_vi": "Bây giờ là mấy giờ theo đoạn hội thoại?",
            "options": ["9 giờ 30 sáng", "9 giờ tối", "10 giờ 30 sáng", "8 giờ 30 sáng"],
            "correct_index": 0,
            "explanation_vi": "上午九点半 (shàngwǔ jiǔ diǎn bàn) = 9 giờ 30 phút sáng.",
        },
        {
            "part_label": "Phần 2 · Hội thoại ngắn",
            "audio_script": "女：你是老师吗？男：我不是老师，我是医生，在医院工作。",
            "speakers": [{"voice": "female", "text": "你是老师吗？"}, {"voice": "male", "text": "我不是老师，我是医生，在医院工作。"}],
            "pinyin": "Nǚ: Nǐ shì lǎoshī ma? Nán: Wǒ bú shì lǎoshī, wǒ shì yīshēng, zài yīyuàn gōngzuò.",
            "question_vi": "Người nam làm nghề gì?",
            "options": ["Bác sĩ", "Giáo viên", "Học sinh", "Tài xế"],
            "correct_index": 0,
            "explanation_vi": "医生 (yīshēng — Y SINH) = bác sĩ, làm việc ở 医院 (yīyuàn — Y VIỆN).",
        },
        {
            "part_label": "Phần 3 · Nghe hỏi đáp",
            "audio_script": "男：明天天气怎么样？女：明天会下雨，有点儿冷。",
            "speakers": [{"voice": "male", "text": "明天天气怎么样？"}, {"voice": "female", "text": "明天会下雨，有点儿冷。"}],
            "pinyin": "Nán: Míngtiān tiānqì zěnmeyàng? Nǚ: Míngtiān huì xiàyǔ, yǒudiǎnr lěng.",
            "question_vi": "Thời tiết ngày mai thế nào?",
            "options": ["Có mưa và hơi lạnh", "Nắng nóng", "Nhiều gió nhưng ấm", "Có tuyết rơi"],
            "correct_index": 0,
            "explanation_vi": "会下雨 (sẽ mưa) + 有点儿冷 (hơi lạnh).",
        },
    ],
    2: [
        {
            "part_label": "Phần 1 · Hội thoại sinh hoạt",
            "audio_script": "女：你每天怎么去公司？男：我家离公司很近，所以我每天骑自行车去，只要十分钟。",
            "speakers": [{"voice": "female", "text": "你每天怎么去公司？"}, {"voice": "male", "text": "我家离公司很近，所以我每天骑自行车去，只要十分钟。"}],
            "pinyin": "Nǚ: Nǐ měitiān zěnme qù gōngsī? Nán: Wǒ jiā lí gōngsī hěn jìn, suǒyǐ wǒ měitiān qí zìxíngchē qù, zhǐyào shí fēnzhōng.",
            "question_vi": "Người nam đi làm bằng phương tiện gì?",
            "options": ["Xe đạp", "Tàu điện ngầm", "Xe buýt", "Đi bộ"],
            "correct_index": 0,
            "explanation_vi": "骑自行车 (qí zìxíngchē) = đi xe đạp, mất 10 phút vì nhà gần công ty (离公司很近).",
        },
        {
            "part_label": "Phần 2 · Hội thoại mua sắm",
            "audio_script": "男：这件红色的衣服多少钱？女：二百块，但是今天打八折，只要一百六十块。",
            "speakers": [{"voice": "male", "text": "这件红色的衣服多少钱？"}, {"voice": "female", "text": "二百块，但是今天打八折，只要一百六十块。"}],
            "pinyin": "Nán: Zhè jiàn hóngsè de yīfu duōshao qián? Nǚ: Èrbǎi kuài, dànshì jīntiān dǎ bā zhé, zhǐyào yìbǎi liùshí kuài.",
            "question_vi": "Hôm nay chiếc áo đỏ có giá bao nhiêu?",
            "options": ["160 tệ", "200 tệ", "80 tệ", "180 tệ"],
            "correct_index": 0,
            "explanation_vi": "打八折 (giảm 20%, tức còn 80% giá gốc): 200 × 0.8 = 160 tệ (一百六十块).",
        },
        {
            "part_label": "Phần 3 · Kế hoạch cuối tuần",
            "audio_script": "女：周末你打算做什么？男：我准备先去图书馆复习，晚上和朋友一起看电影。",
            "speakers": [{"voice": "female", "text": "周末你打算做什么？"}, {"voice": "male", "text": "我准备先去图书馆复习，晚上和朋友一起看电影。"}],
            "pinyin": "Nǚ: Zhōumò nǐ dǎsuàn zuò shénme? Nán: Wǒ zhǔnbèi xiān qù túshūguǎn fùxí, wǎnshang hé péngyou yìqǐ kàn diànyǐng.",
            "question_vi": "Người nam dự định làm gì trước vào cuối tuần?",
            "options": ["Đến thư viện ôn bài", "Đi xem phim ngay buổi sáng", "Đi bơi cùng bạn", "Ở nhà ngủ cả ngày"],
            "correct_index": 0,
            "explanation_vi": "先去图书馆复习 (trước tiên đến thư viện ôn tập), tối mới đi xem phim.",
        },
    ],
    3: [
        {
            "part_label": "Phần 1 · Hội thoại công việc",
            "audio_script": "女：小王，经理刚才找你，让你把昨天的报告发到他的邮箱。男：好的，我马上发，刚才电脑有点儿问题。",
            "speakers": [{"voice": "female", "text": "小王，经理刚才找你，让你把昨天的报告发到他的邮箱。"}, {"voice": "male", "text": "好的，我马上发，刚才电脑有点儿问题。"}],
            "pinyin": "",
            "question_vi": "Giám đốc yêu cầu Tiểu Vương làm gì?",
            "options": ["Gửi báo cáo hôm qua vào email giám đốc", "Sửa máy tính cho đồng nghiệp", "Viết lại báo cáo mới hoàn toàn", "Gọi điện cho khách hàng"],
            "correct_index": 0,
            "explanation_vi": "把昨天的报告发到他的邮箱 = gửi báo cáo hôm qua tới hộp thư điện tử của giám đốc.",
        },
        {
            "part_label": "Phần 2 · Tình huống đời sống",
            "audio_script": "男：外边刮大风了，别忘了把窗户关上。女：我已经关好了，顺便把阳台的衣服也收进来了。",
            "speakers": [{"voice": "male", "text": "外边刮大风了，别忘了把窗户关上。"}, {"voice": "female", "text": "我已经关好了，顺便把阳台的衣服也收进来了。"}],
            "pinyin": "",
            "question_vi": "Người nữ đã làm những việc gì?",
            "options": ["Đóng cửa sổ và cất quần áo ngoài ban công", "Mới đóng cửa sổ, quên cất quần áo", "Đi ra ngoài mua áo khoác", "Mở cửa sổ cho thoáng gió"],
            "correct_index": 0,
            "explanation_vi": "关好了 (đã đóng xong) + 顺便把阳台的衣服也收进来了 (tiện tay cất luôn quần áo ở ban công).",
        },
        {
            "part_label": "Phần 3 · So sánh thói quen",
            "audio_script": "女：你来北京以后，习惯这里的饮食了吗？男：刚开始觉得北方菜有点儿咸，现在已经完全习惯了，特别喜欢吃饺子。",
            "speakers": [{"voice": "female", "text": "你来北京以后，习惯这里的饮食了吗？"}, {"voice": "male", "text": "刚开始觉得北方菜有点儿咸，现在已经完全习惯了，特别喜欢吃饺子。"}],
            "pinyin": "",
            "question_vi": "Hiện tại người nam cảm thấy thế nào về đồ ăn ở Bắc Kinh?",
            "options": ["Đã hoàn toàn quen và rất thích sủi cảo", "Vẫn thấy quá mặn không ăn được", "Chỉ ăn đồ ăn phương Nam", "Chưa từng thử ăn sủi cảo"],
            "correct_index": 0,
            "explanation_vi": "现在已经完全习惯了，特别喜欢吃饺子 = hiện giờ đã hoàn toàn quen, đặc biệt thích sủi cảo.",
        },
    ],
    4: [
        {
            "part_label": "Phần 1 · Hội thoại 1 lần phát (HSK 4)",
            "audio_script": "男：这次面试感觉怎么样？女：虽然有几个专业问题比较难，但总体发挥还不错，面试官说下周三之前给通知。",
            "speakers": [{"voice": "male", "text": "这次面试感觉怎么样？"}, {"voice": "female", "text": "虽然有几个专业问题比较难，但总体发挥还不错，面试官说下周三之前给通知。"}],
            "pinyin": "",
            "question_vi": "Thông tin nào ĐÚNG về buổi phỏng vấn của người nữ?",
            "options": ["Thể hiện tổng thể khá tốt, sẽ có kết quả trước thứ Tư tuần sau", "Bị loại ngay tại chỗ vì câu hỏi chuyên môn", "Phải phỏng vấn lại vào thứ Ba", "Chưa đi phỏng vấn"],
            "correct_index": 0,
            "explanation_vi": "总体发挥还不错 (thể hiện tổng thể khá tốt) + 下周三之前给通知 (thông báo trước thứ Tư tuần sau).",
        },
        {
            "part_label": "Phần 2 · Đoạn độc thoại ngắn (1 lần phát)",
            "audio_script": "很多人在学习外语时，总是害怕说错而不敢开口。其实，语言最重要的功能是交流。只要勇敢表达，把每一次错误当成进步的机会，口语能力就会提高得非常快。",
            "speakers": [{"voice": "female", "text": "很多人在学习外语时，总是害怕说错而不敢开口。其实，语言最重要的功能是交流。只要勇敢表达，把每一次错误当成进步的机会，口语能力就会提高得非常快。"}],
            "pinyin": "",
            "question_vi": "Đoạn văn nhấn mạnh điều gì khi học ngoại ngữ?",
            "options": ["Hãy dũng cảm mở miệng giao tiếp và coi lỗi sai là cơ hội tiến bộ", "Chỉ nên nói khi chắc chắn đúng 100% ngữ pháp", "Học ngữ pháp quan trọng hơn giao tiếp", "Không nên học nói ở giai đoạn đầu"],
            "correct_index": 0,
            "explanation_vi": "语言最重要的功能是交流 + 把每一次错误当成进步的机会.",
        },
    ],
    5: [
        {
            "part_label": "Phần 1 · Hội thoại nâng cao (1 lần phát)",
            "audio_script": "女：听说你们公司今年全面推行了远程办公制度，效率受影响了吗？男：一开始大家确实有点不适应，沟通成本偏高，但规范了每日同步机制后，项目进度反而比以前更快了。",
            "speakers": [{"voice": "female", "text": "听说你们公司今年全面推行了远程办公制度，效率受影响了吗？"}, {"voice": "male", "text": "一开始大家确实有点不适应，沟通成本偏高，但规范了每日同步机制后，项目进度反而比以前更快了。"}],
            "pinyin": "",
            "question_vi": "Sau khi chuẩn hóa cơ chế đồng bộ hằng ngày, làm việc từ xa có kết quả ra sao?",
            "options": ["Tiến độ dự án ngược lại còn nhanh hơn trước", "Hiệu suất giảm mạnh nên phải hủy bỏ", "Chi phí giao tiếp tiếp tục tăng cao", "Nhân viên xin nghỉ việc hàng loạt"],
            "correct_index": 0,
            "explanation_vi": "反而比以前更快了 (PHẢN NHI — ngược lại còn nhanh hơn trước).",
        },
        {
            "part_label": "Phần 2 · Bài nói ngắn học thuật (1 lần phát)",
            "audio_script": "近年来，绿色出行逐渐成为大城市居民的新选择。相比私家车，地铁和共享单车不仅能有效缓解早晚高峰的交通拥堵，还能大幅减少碳排放，对改善城市空气质量起到了积极作用。",
            "speakers": [{"voice": "male", "text": "近年来，绿色出行逐渐成为大城市居民的新选择。相比私家车，地铁和共享单车不仅能有效缓解早晚高峰的交通拥堵，还能大幅减少碳排放，对改善城市空气质量起到了积极作用。"}],
            "pinyin": "",
            "question_vi": "Lợi ích nào KHÔNG được nhắc đến về 'di chuyển xanh' (绿色出行)?",
            "options": ["Miễn phí hoàn toàn cho mọi người dân", "Giảm tắc nghẽn giờ cao điểm", "Giảm đáng kể lượng phát thải carbon", "Cải thiện chất lượng không khí đô thị"],
            "correct_index": 0,
            "explanation_vi": "Đoạn văn nêu 缓解交通拥堵, 减少碳排放, 改善空气质量 — không hề nói miễn phí hoàn toàn.",
        },
    ],
    6: [
        {
            "part_label": "Phần 1 · Tin tức & Bình luận (1 lần phát — HSK 6)",
            "audio_script": "人工智能在医疗影像诊断领域的突破令人瞩目，它能在几秒钟内筛查数千张片子并标注微小的异常区域。然而，业内专家普遍强调，AI的作用在于辅助医生提升准确率与效率，而非取代医生的临床判断与人文关怀。",
            "speakers": [{"voice": "female", "text": "人工智能在医疗影像诊断领域的突破令人瞩目，它能在几秒钟内筛查数千张片子并标注微小的异常区域。然而，业内专家普遍强调，AI的作用在于辅助医生提升准确率与效率，而非取代医生的临床判断与人文关怀。"}],
            "pinyin": "",
            "question_vi": "Quan điểm cốt lõi của các chuyên gia trong đoạn tin là gì?",
            "options": ["AI hỗ trợ bác sĩ nâng độ chính xác và hiệu suất chứ không thay thế phán đoán lâm sàng & sự thấu cảm", "AI sẽ thay thế hoàn toàn bác sĩ chẩn đoán hình ảnh trong 2 năm tới", "AI chưa thể phát hiện bất thường nhỏ trên phim y tế", "Bác sĩ không cần dùng AI trong bệnh viện"],
            "correct_index": 0,
            "explanation_vi": "辅助医生提升准确率与效率，而非取代医生的临床判断与人文关怀 (PHỤ TRỢ chứ không THAY THẾ).",
        },
        {
            "part_label": "Phần 2 · Phỏng vấn chuyên gia (1 lần phát — HSK 6)",
            "audio_script": "主持人：有人认为数字化阅读会导致深度思考能力退化，您怎么看？专家：工具本身并无好坏之分。碎片化信息确实容易分散注意力，但只要读者有意识地筛选优质内容并坚持做读书笔记，数字化同样可以成为深度阅读的助力。",
            "speakers": [{"voice": "female", "text": "有人认为数字化阅读会导致深度思考能力退化，您怎么看？"}, {"voice": "male", "text": "工具本身并无好坏之分。碎片化信息确实容易分散注意力，但只要读者有意识地筛选优质内容并坚持做读书笔记，数字化同样可以成为深度阅读的助力。"}],
            "pinyin": "",
            "question_vi": "Chuyên gia cho rằng điều kiện để đọc số trở thành trợ lực cho đọc sâu là gì?",
            "options": ["Chủ động sàng lọc nội dung chất lượng và kiên trì ghi chép", "Cấm hoàn toàn điện thoại thông minh", "Chỉ đọc sách giấy cổ điển", "Đọc càng nhiều tin ngắn càng tốt"],
            "correct_index": 0,
            "explanation_vi": "有意识地筛选优质内容并坚持做读书笔记 (SÀNG LỌC nội dung chất lượng + ghi chép đọc sách).",
        },
    ],
}

CURATED_READING_BANK: dict[int, list[dict[str, Any]]] = {
    1: [
        {
            "part_label": "Đọc hiểu · Điền từ",
            "passage_zh": "我妈妈很喜欢喝___，每天早上都喝一杯。",
            "pinyin": "Wǒ māma hěn xǐhuan hē ___, měitiān zǎoshang dōu hē yì bēi.",
            "question_vi": "Chọn từ phù hợp nhất điền vào chỗ trống:",
            "options": ["茶 (chá — trà)", "书 (shū — sách)", "猫 (māo — mèo)", "衣 (yī — áo)"],
            "correct_index": 0,
            "explanation_vi": "喝 (uống) + 一杯 (một tách) đi với 茶 (trà).",
        },
        {
            "part_label": "Đọc hiểu · Ghép hỏi đáp",
            "passage_zh": "问：请问，火车站在哪儿？",
            "pinyin": "Wèn: Qǐngwèn, huǒchēzhàn zài nǎr?",
            "question_vi": "Chọn câu trả lời phù hợp nhất:",
            "options": ["就在前面，走五分钟就到了。", "我今年二十岁。", "这个苹果五块钱。", "谢谢你，不客气。"],
            "correct_index": 0,
            "explanation_vi": "Câu hỏi địa điểm 在哪儿 phải trả lời bằng phương hướng/vị trí 就在前面.",
        },
    ],
    2: [
        {
            "part_label": "Đọc hiểu · Điền từ đúng ngữ cảnh",
            "passage_zh": "因为昨晚睡得太晚了，今天早上我差点儿___迟到。",
            "pinyin": "Yīnwèi zuówǎn shuì de tài wǎn le, jīntiān zǎoshang wǒ chàdiǎnr ___ chídào.",
            "question_vi": "Chọn từ thích hợp để hoàn thiện câu:",
            "options": ["上班 (shàngbān — đi làm)", "唱歌 (chànggē — hát)", "游泳 (yóuyǒng — bơi)", "跳舞 (tiàowǔ — nhảy)"],
            "correct_index": 0,
            "explanation_vi": "上班迟到 (đi làm muộn) là cụm cố định tự nhiên nhất.",
        },
        {
            "part_label": "Đọc hiểu · Đúng/Sai theo câu",
            "passage_zh": "他已经学了两年汉语了，现在不仅能看懂中文报纸，还能用汉语写邮件。",
            "pinyin": "Tā yǐjīng xué le liǎng nián Hànyǔ le, xiànzài bùjǐn néng kàndǒng Zhōngwén bàozhǐ, hái néng yòng Hànyǔ xiě yóujiàn.",
            "question_vi": "Nhận định: 「他现在会用汉语写邮件。」 — Đúng hay Sai?",
            "options": ["Đúng (✓)", "Sai (✗)"],
            "correct_index": 0,
            "explanation_vi": "不仅……还…… (không những... mà còn...): anh ấy viết được email bằng tiếng Trung → ĐÚNG.",
        },
    ],
    3: [
        {
            "part_label": "Đọc hiểu · Ghép câu liền mạch",
            "passage_zh": "虽然这家餐厅的地方不大，___，所以每天晚上都需要排队。",
            "pinyin": "",
            "question_vi": "Chọn vế câu nối hợp lý nhất:",
            "options": ["但是菜的味道非常地道，价格也很公道", "而且服务员态度很差", "所以我以后再也不去了", "因为没有人知道这里"],
            "correct_index": 0,
            "explanation_vi": "虽然……但是…… (tuy... nhưng...) + 所以每天需要排队 (nên tối nào cũng phải xếp hàng).",
        },
        {
            "part_label": "Đọc hiểu · Đoạn ngắn",
            "passage_zh": "很多人喜欢在旅游前做详细的攻略，把每天的交通、景点和餐厅都安排好；但也有人更喜欢随性而行，走到哪儿算哪儿，认为这样更容易发现意想不到的惊喜。",
            "pinyin": "",
            "question_vi": "Nhóm người thứ hai thích đi du lịch theo cách nào?",
            "options": ["Đi tùy hứng, không lên lịch trình cứng nhắc", "Luôn đặt tour trọn gói đắt tiền", "Chỉ đi lại các điểm nổi tiếng trên mạng", "Không thích đi du lịch"],
            "correct_index": 0,
            "explanation_vi": "随性而行，走到哪儿算哪儿 = đi theo cảm hứng, đến đâu hay đến đó.",
        },
    ],
    4: [
        {
            "part_label": "Đọc hiểu · Sắp xếp trật tự câu (HSK 4)",
            "passage_zh": "A. 只要坚持每天积累一点点\nB. 学习任何一门技能都不可能一夜之间成功\nC. 时间久了自然能看到巨大的变化",
            "pinyin": "",
            "question_vi": "Chọn thứ tự câu logic nhất:",
            "options": ["B → A → C", "A → B → C", "C → A → B", "B → C → A"],
            "correct_index": 0,
            "explanation_vi": "Mở đầu nêu nguyên lý (B) → đưa giải pháp điều kiện (A: 只要) → kết quả (C: 自然能看到).",
        },
        {
            "part_label": "Đọc hiểu · Đoạn văn ngắn",
            "passage_zh": "心理学研究表明，适当的压力能激发人的潜能，让人保持专注；但长期处于过度焦虑的状态，不仅会降低工作效率，还会损害身体健康。因此，学会调节情绪与合理休息同样是一种核心竞争力。",
            "pinyin": "",
            "question_vi": "Kết luận chính của đoạn văn là gì?",
            "options": ["Biết điều tiết cảm xúc và nghỉ ngơi hợp lý là một năng lực cạnh tranh cốt lõi", "Áp lực càng cao thì hiệu suất làm việc càng lớn", "Cần tránh hoàn toàn mọi loại áp lực", "Nghỉ ngơi nhiều làm giảm năng lực cạnh tranh"],
            "correct_index": 0,
            "explanation_vi": "Câu chốt sau 因此 nêu rõ: 学会调节情绪与合理休息同样是一种核心竞争力.",
        },
    ],
    5: [
        {
            "part_label": "Đọc hiểu · Phân biệt từ học thuật (HSK 5)",
            "passage_zh": "经过多轮协商，双方终于在合作细节上达成了___，并签署了正式协议。",
            "pinyin": "",
            "question_vi": "Chọn danh từ kết hợp chuẩn nhất với 达成:",
            "options": ["共识 (gòngshí — đồng thuận/nhận thức chung)", "共同 (gòngtóng — cùng chung, tính từ)", "公共 (gōnggòng — công cộng)", "共享 (gòngxiǎng — chia sẻ, động từ)"],
            "correct_index": 0,
            "explanation_vi": "达成共识 (ĐẠT THÀNH CỘNG THỨC = đạt được sự đồng thuận) là collocation kinh điển HSK 5.",
        },
        {
            "part_label": "Đọc hiểu · Tìm ý chính đoạn văn",
            "passage_zh": "传统手工艺之所以历经数百年仍具生命力，不仅因为它们承载着深厚的历史记忆，更因为当代匠人敢于将传统技法与现代审美结合，让古老的器物重新融入年轻人的日常生活。",
            "pinyin": "",
            "question_vi": "Đâu là yếu tố quan trọng giúp nghề thủ công truyền thống tiếp tục sống động ngày nay?",
            "options": ["Kết hợp kỹ nghệ truyền thống với thẩm mỹ hiện đại để đi vào đời sống giới trẻ", "Giữ nguyên 100% mẫu mã cổ xưa và trưng bày trong bảo tàng", "Chuyển sang sản xuất hoàn toàn bằng máy móc công nghiệp", "Chỉ bán cho khách du lịch nước ngoài"],
            "correct_index": 0,
            "explanation_vi": "Cấu trúc 不仅……更因为…… nhấn mạnh vế sau: 将传统技法与现代审美结合.",
        },
    ],
    6: [
        {
            "part_label": "Đọc hiểu · Tìm câu SAI ngữ pháp 病句 (HSK 6)",
            "passage_zh": "Chọn 1 câu mắc lỗi ngữ pháp trong 4 phương án sau:",
            "pinyin": "",
            "question_vi": "Câu nào bị SAI ngữ pháp (病句)?",
            "options": [
                "能否保持持续的创新能力，是决定这家科技企业赢得未来市场的关键。",
                "能否保持持续的创新能力，决定着这家科技企业能否赢得未来市场。",
                "保持持续的创新能力，是这家科技企业赢得未来市场的关键。",
                "这家科技企业之所以能赢得市场，归功于其持续的创新能力。",
            ],
            "correct_index": 0,
            "explanation_vi": "Lỗi kinh điển HSK 6 一面对两面 (1 mặt không khớp 2 mặt): vế đầu có 能否 (có thể hay không — 2 mặt), vế sau lại chỉ nói 赢得 (thắng — 1 mặt).",
        },
        {
            "part_label": "Đọc hiểu · Phân tích chiều sâu (HSK 6)",
            "passage_zh": "在全球供应链深度重构的背景下，单纯依靠低成本优势的制造模式已难以为继。唯有加大研发投入、掌握核心技术并建立灵活的抗风险机制，企业才能在不确定性中化危为机，实现高质量发展。",
            "pinyin": "",
            "question_vi": "Cụm từ 「化危为机」 trong đoạn văn có nghĩa sát nhất là gì?",
            "options": ["Biến nguy cơ thành cơ hội (HÓA NGUY VI CƠ)", "Chuyển giao rủi ro cho đối tác", "Cắt giảm toàn bộ chi phí nghiên cứu", "Rút lui khỏi chuỗi cung ứng toàn cầu"],
            "correct_index": 0,
            "explanation_vi": "化危为机 (HÓA NGUY VI CƠ) = chuyển hóa khủng hoảng/nguy cơ thành thời cơ phát triển.",
        },
    ],
}

CURATED_WRITING_PROMPTS: dict[int, list[dict[str, Any]]] = {
    2: [
        {
            "task_id": "W2-P1",
            "task_type": "pinyin_to_hanzi",
            "standard_note": "Mới ở HSK 3.0 bậc 2 (0-token chấm chính xác)",
            "prompt_vi": "Viết chữ Hán đúng cho Pinyin trong ngoặc: 「我每天早上都 (hē) 水。」",
            "prompt_zh": "我每天早上都 (hē) 水。",
            "target_keywords": ["喝"],
            "expected_exact": "喝",
            "min_chars": 1,
            "max_chars": 10,
            "sample_answer": "喝",
        },
        {
            "task_id": "W2-P2",
            "task_type": "pinyin_to_hanzi",
            "standard_note": "Mới ở HSK 3.0 bậc 2",
            "prompt_vi": "Viết từ chữ Hán cho Pinyin (zhǔnbèi — chuẩn bị): 「我 (zhǔnbèi) 去北京。」",
            "prompt_zh": "我 (zhǔnbèi) 去北京。",
            "target_keywords": ["准备"],
            "expected_exact": "准备",
            "min_chars": 2,
            "max_chars": 10,
            "sample_answer": "准备",
        },
    ],
    3: [
        {
            "task_id": "W3-P1",
            "task_type": "pinyin_to_hanzi",
            "standard_note": "HSK 3 Viết Phần 1 · Điền chữ Hán từ Pinyin",
            "prompt_vi": "Điền từ chữ Hán phù hợp với Pinyin 「xíguàn」 (thói quen): 「我已经 (xíguàn) 早起了。」",
            "prompt_zh": "我已经 (xíguàn) 早起了。",
            "target_keywords": ["习惯"],
            "expected_exact": "习惯",
            "min_chars": 2,
            "max_chars": 12,
            "sample_answer": "习惯",
        },
        {
            "task_id": "W3-P2",
            "task_type": "sentence_with_word",
            "standard_note": "HSK 3 Viết Phần 2 · Đặt câu với từ cho sẵn",
            "prompt_vi": "Đặt một câu tiếng Trung hoàn chỉnh có sử dụng từ 「决定」(juédìng — quyết định, tối thiểu 8 chữ Hán).",
            "prompt_zh": "请用「决定」造一个完整的句子。",
            "target_keywords": ["决定"],
            "expected_exact": None,
            "min_chars": 8,
            "max_chars": 60,
            "sample_answer": "经过认真考虑，我决定今年参加HSK三级考试。",
        },
    ],
    4: [
        {
            "task_id": "W4-P1",
            "task_type": "sentence_with_word",
            "standard_note": "HSK 4 Viết Phần 1 · Đặt câu theo ngữ cảnh tranh & từ khóa",
            "prompt_vi": "Ngữ cảnh tranh: Hai bạn trẻ cùng ôn bài trong thư viện. Hãy viết 1 câu hoàn chỉnh dùng từ 「认真」(rènzhēn — nghiêm túc, chăm chỉ).",
            "prompt_zh": "看图用「认真」造句（场景：两个学生在图书馆一起复习）。",
            "target_keywords": ["认真"],
            "expected_exact": None,
            "min_chars": 10,
            "max_chars": 80,
            "sample_answer": "为了顺利通过考试，他们正在图书馆里非常认真地复习。",
        },
        {
            "task_id": "W4-P2",
            "task_type": "short_passage",
            "standard_note": "HSK 3.0 Bậc 4 Phần 2 · Viết đoạn văn tối thiểu 80 chữ Hán",
            "prompt_vi": "Viết 1 đoạn văn (tối thiểu 80 chữ Hán) kể về kế hoạch và phương pháp học tiếng Trung của bạn, có dùng ít nhất 2 từ: 「坚持」「方法」「提高」.",
            "prompt_zh": "请以《我的汉语学习计划》为题，写一篇不少于80字的短文（建议包含：坚持、方法、提高）。",
            "target_keywords": ["坚持", "提高"],
            "expected_exact": None,
            "min_chars": 80,
            "max_chars": 300,
            "sample_answer": "我学习汉语已经一年多了，今年计划参加HSK四级考试。为了提高听力和阅读水平，我给自己制定了详细的学习方法：每天早上背二十个新词并复习生词，晚上听一段中文新闻，周末练习写短文。虽然工作很忙，但我相信只要每天坚持学习，不轻易放弃，我的汉语水平一定会越来越高。",
        },
    ],
    5: [
        {
            "task_id": "W5-P1",
            "task_type": "essay",
            "standard_note": "HSK 3.0 Bậc 5 · Kể chuyện / Bài luận tối thiểu 100 chữ Hán",
            "prompt_vi": "Viết một đoạn văn tối thiểu 100 chữ Hán sử dụng đủ 4 từ khóa: 「经验」「压力」「调整」「收获」 (chủ đề: một thử thách giúp bạn trưởng thành).",
            "prompt_zh": "请结合以下词语写一篇不少于100字的短文：经验、压力、调整、收获。",
            "target_keywords": ["经验", "压力", "调整", "收获"],
            "expected_exact": None,
            "min_chars": 100,
            "max_chars": 450,
            "sample_answer": "去年我第一次负责公司的重要项目，由于缺乏经验，一开始感到压力非常大，经常加班到很晚。后来在同事的建议下，我及时调整了工作节奏，把大任务拆分成每天可执行的小目标，并主动向有经验的前辈请教。三个月后，项目不仅按时交付，还获得了客户的好评。这段经历让我收获满满，也让我明白了面对困难时冷静调整比盲目焦虑更有效。",
        },
    ],
    6: [
        {
            "task_id": "W6-P1",
            "task_type": "argumentative_essay",
            "standard_note": "HSK 3.0 Bậc 6 · Nghị luận / Văn bản ứng dụng tối thiểu 150 chữ Hán",
            "prompt_vi": "Viết bài nghị luận ngắn (tối thiểu 150 chữ Hán) bàn về quan điểm: 「人工智能时代，学习外语还有必要吗？」 (Trong kỷ nguyên AI, học ngoại ngữ còn cần thiết không?).",
            "prompt_zh": "请就“人工智能时代，学习外语还有必要吗？”发表你的看法，写一篇不少于150字的议论文。",
            "target_keywords": ["人工智能", "语言"],
            "expected_exact": None,
            "min_chars": 150,
            "max_chars": 650,
            "sample_answer": "随着人工智能翻译技术的迅猛发展，不少人认为学习外语已不再必要。然而，我认为在AI时代，掌握一门外语不仅依然必要，反而更具深层价值。首先，语言不仅是信息转换的工具，更是文化、思维方式与情感的载体。机器翻译可以解决字面沟通，却难以精准传达语境中的微妙分寸与人文共鸣。其次，在跨国合作与深度交流中，直接用对方母语对话能迅速建立信任，这是任何翻译软件无法替代的。因此，我们应当将AI视为辅助语言学习的利器，而非放弃学习的借口，在善用科技的同时继续拓展自己的语言边界。",
        },
    ],
}


def _generate_catalog_vocab_questions(standard: str, level: int, count: int, seed: int) -> list[dict[str, Any]]:
    """Build deterministic real-catalog vocabulary/context questions for the target standard & level."""
    rng = random.Random(seed)  # nosec B311 - deterministic exam question sampler
    rows = load_full_hsk_catalog()
    std_key = "hsk20_level" if standard == "hsk20" else "hsk30_level"
    pool = [r for r in rows if r.get(std_key) == level and r.get("meaning_vi")]
    if len(pool) < 8:
        pool = [r for r in rows if r.get("hsk30_level") == level]
    if len(pool) < 4:
        return []

    chosen = rng.sample(pool, min(count, len(pool)))
    show_pinyin = level <= 2
    items: list[dict[str, Any]] = []
    for idx, word in enumerate(chosen):
        distractors = [w for w in pool if w["hanzi"] != word["hanzi"]]
        sampled = rng.sample(distractors, min(3, len(distractors)))
        option_objs = [word, *sampled]
        rng.shuffle(option_objs)
        correct_idx = next(i for i, o in enumerate(option_objs) if o["hanzi"] == word["hanzi"])

        items.append(
            {
                "part_label": f"Đọc hiểu · Từ vựng chuẩn {standard.upper()} Bậc {level}",
                "passage_zh": f"「{word['hanzi']}」" + (f" ({word['pinyin']})" if show_pinyin else ""),
                "pinyin": word["pinyin"] if show_pinyin else "",
                "question_vi": f"Chọn nghĩa đúng của từ 「{word['hanzi']}」 (Hán-Việt: {word.get('han_viet') or '—'}):",
                "options": [o["meaning_vi"][:90] for o in option_objs],
                "correct_index": correct_idx,
                "vocab_id": word["id"],
                "hanzi": word["hanzi"],
                "explanation_vi": f"{word['hanzi']} ({word['pinyin']}, Hán-Việt: {word.get('han_viet', '')}) = {word['meaning_vi']}.",
            }
        )
    return items


def generate_dual_standard_exam(
    *,
    standard: str = "hsk30",
    level: int = 3,
    mode: str = "sprint",
    seed: int | None = None,
) -> dict[str, Any]:
    """Generate a timed CTI-aligned exam paper (Listening + Reading + Writing) for HSK 1-6."""
    std = "hsk20" if (standard or "").strip().lower() == "hsk20" else "hsk30"
    lvl = max(1, min(6, int(level)))
    bp = get_exam_blueprint(std, lvl)
    rng_seed = seed if seed is not None else (lvl * 1009 + (20 if std == "hsk20" else 30))

    listening_items: list[dict[str, Any]] = []
    for idx, item in enumerate(CURATED_LISTENING_BANK.get(lvl, [])):
        listening_items.append(
            {
                "item_id": f"L{lvl}-{idx + 1}",
                "section": "listening",
                "part_label": item["part_label"],
                "audio_script": item["audio_script"],
                "speakers": item["speakers"],
                "max_replays": bp["max_audio_replays"],
                "pinyin": item["pinyin"] if bp["show_pinyin"] else "",
                "question_vi": item["question_vi"],
                "options": item["options"],
                "correct_index": item["correct_index"],
                "explanation_vi": item["explanation_vi"],
            }
        )

    reading_items: list[dict[str, Any]] = []
    for idx, item in enumerate(CURATED_READING_BANK.get(lvl, [])):
        reading_items.append(
            {
                "item_id": f"R{lvl}-{idx + 1}",
                "section": "reading",
                "part_label": item["part_label"],
                "passage_zh": item["passage_zh"],
                "pinyin": item["pinyin"] if bp["show_pinyin"] else "",
                "question_vi": item["question_vi"],
                "options": item["options"],
                "correct_index": item["correct_index"],
                "explanation_vi": item["explanation_vi"],
            }
        )

    extra_vocab_n = 8 if mode == "full" else 4
    for idx, item in enumerate(_generate_catalog_vocab_questions(std, lvl, extra_vocab_n, rng_seed)):
        reading_items.append(
            {
                "item_id": f"RV{lvl}-{idx + 1}",
                "section": "reading",
                **item,
            }
        )

    writing_items: list[dict[str, Any]] = []
    if bp["has_writing"]:
        for item in CURATED_WRITING_PROMPTS.get(lvl, []):
            writing_items.append({"item_id": item["task_id"], "section": "writing", **item})

    duration_min = bp["duration_minutes"] if mode == "full" else max(10, round(bp["duration_minutes"] * 0.3))
    return {
        "standard": std,
        "level": lvl,
        "mode": mode,
        "blueprint": bp,
        "duration_minutes": duration_min,
        "listening_items": listening_items,
        "reading_items": reading_items,
        "writing_items": writing_items,
        "total_items": len(listening_items) + len(reading_items) + len(writing_items),
    }


def _count_hanzi(text: str) -> int:
    return sum(1 for ch in (text or "") if "\u4e00" <= ch <= "\u9fff")


def grade_dual_standard_exam(
    *,
    paper: dict[str, Any],
    objective_answers: dict[str, int],
    writing_responses: dict[str, str],
) -> dict[str, Any]:
    """Deterministically grade Listening, Reading & Tier-1 Writing on official CTI 200/300 scale."""
    bp = paper["blueprint"]
    weak_vocab_ids: list[str] = []

    def _grade_section(items: list[dict[str, Any]]) -> tuple[int, int, float, list[dict[str, Any]]]:
        correct = 0
        details: list[dict[str, Any]] = []
        for it in items:
            chosen = objective_answers.get(it["item_id"])
            ok = chosen == it["correct_index"]
            if ok:
                correct += 1
            elif it.get("vocab_id"):
                weak_vocab_ids.append(str(it["vocab_id"]))
            details.append(
                {
                    "item_id": it["item_id"],
                    "part_label": it["part_label"],
                    "chosen_index": chosen,
                    "correct_index": it["correct_index"],
                    "is_correct": ok,
                    "explanation_vi": it["explanation_vi"],
                }
            )
        total = len(items)
        scaled = round((correct / total) * 100.0, 1) if total > 0 else 0.0
        return correct, total, scaled, details

    l_ok, l_tot, l_score, l_details = _grade_section(paper["listening_items"])
    r_ok, r_tot, r_score, r_details = _grade_section(paper["reading_items"])

    w_score: float | None = None
    w_details: list[dict[str, Any]] = []
    if bp["has_writing"] and paper["writing_items"]:
        per_scores: list[float] = []
        for wt in paper["writing_items"]:
            ans = (writing_responses.get(wt["item_id"]) or "").strip()
            hz_count = _count_hanzi(ans)
            expected_exact = wt.get("expected_exact")
            if expected_exact:
                exact_ok = expected_exact in ans
                sc = 100.0 if exact_ok else 0.0
                fb = (
                    f"Chính xác chữ Hán 「{expected_exact}」!"
                    if exact_ok
                    else f"Chưa đúng. Đáp án chuẩn là 「{expected_exact}」."
                )
            else:
                min_c = int(wt.get("min_chars", 8))
                kws = list(wt.get("target_keywords") or [])
                kw_hits = sum(1 for kw in kws if kw in ans)
                length_ratio = min(1.0, hz_count / max(1, min_c))
                kw_ratio = (kw_hits / len(kws)) if kws else 1.0
                has_punct = bool(re.search(r"[。！？，]", ans))
                sc = round((length_ratio * 55.0) + (kw_ratio * 35.0) + (10.0 if has_punct and hz_count >= 5 else 0.0), 1)
                if hz_count == 0:
                    sc = 0.0
                    fb = "Bạn chưa nhập chữ Hán nào cho bài viết."
                else:
                    fb = (
                        f"Đã viết {hz_count}/{min_c} chữ Hán, dùng {kw_hits}/{len(kws)} từ khóa yêu cầu. "
                        "Bạn có thể bấm 'Chấm AI Chi Tiết (Rubric CTI)' để nhận sửa lỗi từng câu."
                    )
            per_scores.append(sc)
            w_details.append(
                {
                    "item_id": wt["item_id"],
                    "task_type": wt["task_type"],
                    "hanzi_count": hz_count,
                    "min_chars": wt.get("min_chars", 1),
                    "score_100": sc,
                    "feedback_vi": fb,
                    "sample_answer": wt.get("sample_answer", ""),
                }
            )
        w_score = round(sum(per_scores) / max(1, len(per_scores)), 1)

    total_score = round(l_score + r_score + (w_score if w_score is not None else 0.0), 1)
    max_score = int(bp["max_score"])
    pass_score = int(bp["pass_score"])
    passed = total_score >= pass_score

    return {
        "standard": paper["standard"],
        "level": paper["level"],
        "max_score": max_score,
        "pass_score": pass_score,
        "total_score": total_score,
        "passed": passed,
        "listening": {"correct": l_ok, "total": l_tot, "score_100": l_score, "details": l_details},
        "reading": {"correct": r_ok, "total": r_tot, "score_100": r_score, "details": r_details},
        "writing": {"score_100": w_score, "details": w_details} if bp["has_writing"] else None,
        "weak_vocab_ids": sorted(set(weak_vocab_ids)),
        "verdict_vi": (
            f"ĐẠT CHUẨN {paper['standard'].upper()} HSK {paper['level']} ({total_score}/{max_score} điểm, ngưỡng đỗ {pass_score})."
            if passed
            else f"CHƯA ĐẠT ({total_score}/{max_score} điểm — cần thêm {round(pass_score - total_score, 1)} điểm để đạt ngưỡng {pass_score})."
        ),
    }
