"""Authentic HSK 1-6 curriculum dataset for Vietnamese learners.

Contains:
- HSK_LEVEL_META: Metadata for HSK levels 1 through 6.
- VOCAB_DATA: 60 authentic vocabulary items (10 per HSK level) with Unicode NFC pinyin.
- GRAMMAR_DATA: 12 grammar structures (2 per HSK level).
- QUIZ_DATA: 30 quiz questions (5 per HSK level) mapped to valid VOCAB_DATA IDs.
"""

from __future__ import annotations

from typing import Any

HSK_LEVEL_META: dict[int, dict[str, Any]] = {
    1: {
        "level": 1,
        "title": "HSK 1 — Nhập môn",
        "cefr": "A1",
        "target_word_count": 150,
        "description_vi": (
            "Giao tiếp cơ bản hàng ngày: chào hỏi, giới thiệu bản thân, "
            "thời gian và các câu đơn giản."
        ),
    },
    2: {
        "level": 2,
        "title": "HSK 2 — Sơ cấp",
        "cefr": "A2",
        "target_word_count": 300,
        "description_vi": (
            "Trao đổi trực tiếp về các chủ đề quen thuộc như du lịch, "
            "mua sắm, học tập và kế hoạch cá nhân."
        ),
    },
    3: {
        "level": 3,
        "title": "HSK 3 — Sơ trung cấp",
        "cefr": "B1",
        "target_word_count": 600,
        "description_vi": (
            "Xử lý hiệu quả các tình huống trong sinh hoạt, học tập, "
            "công việc và diễn đạt suy nghĩ rõ ràng."
        ),
    },
    4: {
        "level": 4,
        "title": "HSK 4 — Trung cấp",
        "cefr": "B2",
        "target_word_count": 1200,
        "description_vi": (
            "Thảo luận trôi chảy về nhiều lĩnh vực nghề nghiệp, văn hóa "
            "và giao tiếp tự tin với người bản xứ."
        ),
    },
    5: {
        "level": 5,
        "title": "HSK 5 — Trung cao cấp",
        "cefr": "C1",
        "target_word_count": 2500,
        "description_vi": (
            "Đọc hiểu báo chí, thưởng thức phim ảnh tiếng Trung và trình bày "
            "bài diễn thuyết hoàn chỉnh."
        ),
    },
    6: {
        "level": 6,
        "title": "HSK 6 — Cao cấp",
        "cefr": "C2",
        "target_word_count": 5000,
        "description_vi": (
            "Nắm bắt tinh tế thông tin học thuật, văn bản chuyên sâu, "
            "thành ngữ và diễn đạt lưu loát như người bản ngữ."
        ),
    },
}

VOCAB_DATA: list[dict[str, Any]] = [
    # ========================= HSK 1 =========================
    {
        "id": "hsk1-01",
        "hsk_level": 1,
        "hanzi": "你好",
        "pinyin_numbered": "ni3 hao3",
        "pinyin": "nǐ hǎo",
        "meaning_vi": "Xin chào",
        "part_of_speech": "thán từ",
        "example_zh": "你好，很高兴认识你！",
        "example_pinyin": "Nǐ hǎo, hěn gāoxìng rènshi nǐ!",
        "example_vi": "Xin chào, rất vui được làm quen với bạn!",
        "grammar_tip_vi": (
            "Khi hai thanh 3 đi liền nhau, âm tiết đầu biến điệu đọc thành "
            "thanh 2 (ní hǎo), nhưng vẫn viết dấu thanh 3."
        ),
        "tone_pattern": [3, 3],
    },
    {
        "id": "hsk1-02",
        "hsk_level": 1,
        "hanzi": "谢谢",
        "pinyin_numbered": "xie4 xie5",
        "pinyin": "xiè xie",
        "meaning_vi": "Cảm ơn",
        "part_of_speech": "động từ",
        "example_zh": "谢谢你的帮助！",
        "example_pinyin": "Xièxie nǐ de bāngzhù!",
        "example_vi": "Cảm ơn sự giúp đỡ của bạn!",
        "grammar_tip_vi": (
            "Âm tiết thứ hai mang thanh nhẹ (thanh 5), đọc ngắn và nhẹ. "
            "Đáp lại thường dùng 不客气 (bú kèqi)."
        ),
        "tone_pattern": [4, 5],
    },
    {
        "id": "hsk1-03",
        "hsk_level": 1,
        "hanzi": "学习",
        "pinyin_numbered": "xue2 xi2",
        "pinyin": "xué xí",
        "meaning_vi": "Học tập",
        "part_of_speech": "động từ",
        "example_zh": "我每天学习一个小时汉语。",
        "example_pinyin": "Wǒ měitiān xuéxí yí ge xiǎoshí Hànyǔ.",
        "example_vi": "Tôi học tiếng Trung một tiếng mỗi ngày.",
        "grammar_tip_vi": (
            "Có thể mang trực tiếp tân ngữ phía sau như 学习汉语 (học tiếng Trung) "
            "hoặc đứng độc lập."
        ),
        "tone_pattern": [2, 2],
    },
    {
        "id": "hsk1-04",
        "hsk_level": 1,
        "hanzi": "朋友",
        "pinyin_numbered": "peng2 you5",
        "pinyin": "péng you",
        "meaning_vi": "Bạn bè",
        "part_of_speech": "danh từ",
        "example_zh": "她是我的好朋友。",
        "example_pinyin": "Tā shì wǒ de hǎo péngyou.",
        "example_vi": "Cô ấy là bạn tốt của tôi.",
        "grammar_tip_vi": (
            "Thường kết hợp với lượng từ 个 (gè) hoặc 位 (wèi) để chỉ một người bạn."
        ),
        "tone_pattern": [2, 5],
    },
    {
        "id": "hsk1-05",
        "hsk_level": 1,
        "hanzi": "水果",
        "pinyin_numbered": "shui3 guo3",
        "pinyin": "shuǐ guǒ",
        "meaning_vi": "Hoa quả, trái cây",
        "part_of_speech": "danh từ",
        "example_zh": "多吃水果对身体很好。",
        "example_pinyin": "Duō chī shuǐguǒ duì shēntǐ hěn hǎo.",
        "example_vi": "Ăn nhiều trái cây rất tốt cho sức khỏe.",
        "grammar_tip_vi": (
            "Trong vần 'ui', dấu thanh luôn đặt trên chữ 'i' (shuǐ). "
            "Hai thanh 3 đi liền nên đọc là shuíguǒ."
        ),
        "tone_pattern": [3, 3],
    },
    {
        "id": "hsk1-06",
        "hsk_level": 1,
        "hanzi": "老师",
        "pinyin_numbered": "lao3 shi1",
        "pinyin": "lǎo shī",
        "meaning_vi": "Giáo viên, thầy/cô giáo",
        "part_of_speech": "danh từ",
        "example_zh": "王老师教我们中文。",
        "example_pinyin": "Wáng lǎoshī jiāo wǒmen Zhōngwén.",
        "example_vi": "Thầy/Cô Vương dạy chúng tôi tiếng Trung.",
        "grammar_tip_vi": (
            "Khi gọi kèm họ trong tiếng Trung, họ luôn đứng trước chức danh: "
            "王老师 (Thầy/Cô Vương)."
        ),
        "tone_pattern": [3, 1],
    },
    {
        "id": "hsk1-07",
        "hsk_level": 1,
        "hanzi": "高兴",
        "pinyin_numbered": "gao1 xing4",
        "pinyin": "gāo xìng",
        "meaning_vi": "Vui vẻ, phấn khởi",
        "part_of_speech": "tính từ",
        "example_zh": "今天见到大家，我非常高兴。",
        "example_pinyin": "Jīntiān jiàndào dàjiā, wǒ fēicháng gāoxìng.",
        "example_vi": "Hôm nay gặp mọi người, tôi vô cùng vui mừng.",
        "grammar_tip_vi": (
            "Trong câu khẳng định đơn giản, thường thêm phó từ mức độ như 很 hoặc 非常 "
            "trước tính từ 高兴."
        ),
        "tone_pattern": [1, 4],
    },
    {
        "id": "hsk1-08",
        "hsk_level": 1,
        "hanzi": "喝茶",
        "pinyin_numbered": "he1 cha2",
        "pinyin": "hē chá",
        "meaning_vi": "Uống trà",
        "part_of_speech": "động từ",
        "example_zh": "爷爷喜欢在早上喝茶。",
        "example_pinyin": "Yéye xǐhuan zài zǎoshang hē chá.",
        "example_vi": "Ông nội thích uống trà vào buổi sáng.",
        "grammar_tip_vi": (
            "Cụm động-tân (喝 + 茶); có thể chèn bổ ngữ hoặc định ngữ ở giữa "
            "như 喝一杯绿茶 (uống một tách trà xanh)."
        ),
        "tone_pattern": [1, 2],
    },
    {
        "id": "hsk1-09",
        "hsk_level": 1,
        "hanzi": "明天",
        "pinyin_numbered": "ming2 tian1",
        "pinyin": "míng tiān",
        "meaning_vi": "Ngày mai",
        "part_of_speech": "danh từ",
        "example_zh": "明天上午九点我们开会。",
        "example_pinyin": "Míngtiān shàngwǔ jiǔ diǎn wǒmen kāihuì.",
        "example_vi": "9 giờ sáng mai chúng ta họp.",
        "grammar_tip_vi": (
            "Từ chỉ thời gian trong tiếng Trung đặt trước chủ ngữ hoặc ngay sau chủ ngữ "
            "và luôn đứng trước động từ."
        ),
        "tone_pattern": [2, 1],
    },
    {
        "id": "hsk1-10",
        "hsk_level": 1,
        "hanzi": "认识",
        "pinyin_numbered": "ren4 shi5",
        "pinyin": "rèn shi",
        "meaning_vi": "Quen biết, nhận biết",
        "part_of_speech": "động từ",
        "example_zh": "你认识这个汉字吗？",
        "example_pinyin": "Nǐ rènshi zhège Hànzì ma?",
        "example_vi": "Bạn có nhận ra chữ Hán này không?",
        "grammar_tip_vi": (
            "Dùng cho cả người (quen biết ai) lẫn chữ viết/đường sá (nhận biết)."
        ),
        "tone_pattern": [4, 5],
    },
    # ========================= HSK 2 =========================
    {
        "id": "hsk2-01",
        "hsk_level": 2,
        "hanzi": "旅游",
        "pinyin_numbered": "lv3 you2",
        "pinyin": "lǚ yóu",
        "meaning_vi": "Du lịch",
        "part_of_speech": "động từ",
        "example_zh": "今年夏天我想去云南旅游。",
        "example_pinyin": "Jīnnián xiàtiān wǒ xiǎng qù Yúnnán lǚyóu.",
        "example_vi": "Mùa hè năm nay tôi muốn đi Vân Nam du lịch.",
        "grammar_tip_vi": (
            "Âm tiết 'lǚ' giữ nguyên dấu hai chấm trên chữ 'ü' để phân biệt với 'lǔ'. "
            "Cấu trúc hay gặp: 去 + Địa điểm + 旅游."
        ),
        "tone_pattern": [3, 2],
    },
    {
        "id": "hsk2-02",
        "hsk_level": 2,
        "hanzi": "准备",
        "pinyin_numbered": "zhun3 bei4",
        "pinyin": "zhǔn bèi",
        "meaning_vi": "Chuẩn bị, dự định",
        "part_of_speech": "động từ",
        "example_zh": "我已经准备好参加考试了。",
        "example_pinyin": "Wǒ yǐjīng zhǔnbèi hǎo cānjiā kǎoshì le.",
        "example_vi": "Tôi đã chuẩn bị sẵn sàng tham gia kỳ thi rồi.",
        "grammar_tip_vi": (
            "Dùng trước động từ mang nghĩa 'dự định làm gì' (准备去北京) "
            "hoặc kèm bổ ngữ kết quả 准备好 (chuẩn bị xong)."
        ),
        "tone_pattern": [3, 4],
    },
    {
        "id": "hsk2-03",
        "hsk_level": 2,
        "hanzi": "知道",
        "pinyin_numbered": "zhi1 dao5",
        "pinyin": "zhī dao",
        "meaning_vi": "Biết",
        "part_of_speech": "động từ",
        "example_zh": "你知道图书馆怎么走吗？",
        "example_pinyin": "Nǐ zhīdao túshūguǎn zěnme zǒu ma?",
        "example_vi": "Bạn có biết thư viện đi như thế nào không?",
        "grammar_tip_vi": (
            "Khác với 认识 (quen biết người/mặt chữ), 知道 dùng để chỉ việc nắm bắt "
            "thông tin, sự việc."
        ),
        "tone_pattern": [1, 5],
    },
    {
        "id": "hsk2-04",
        "hsk_level": 2,
        "hanzi": "帮助",
        "pinyin_numbered": "bang1 zhu4",
        "pinyin": "bāng zhù",
        "meaning_vi": "Giúp đỡ, sự giúp đỡ",
        "part_of_speech": "động từ",
        "example_zh": "同学们互相帮助，进步很快。",
        "example_pinyin": "Tóngxuémen hùxiāng bāngzhù, jìnbù hěn kuài.",
        "example_vi": "Các bạn học giúp đỡ lẫn nhau nên tiến bộ rất nhanh.",
        "grammar_tip_vi": (
            "Vừa là động từ (帮助我) vừa là danh từ (提供帮助 - cung cấp sự giúp đỡ)."
        ),
        "tone_pattern": [1, 4],
    },
    {
        "id": "hsk2-05",
        "hsk_level": 2,
        "hanzi": "便宜",
        "pinyin_numbered": "pian2 yi5",
        "pinyin": "pián yi",
        "meaning_vi": "Rẻ",
        "part_of_speech": "tính từ",
        "example_zh": "这家店的苹果比那家便宜得多。",
        "example_pinyin": "Zhè jiā diàn de píngguǒ bǐ nà jiā piányi de duō.",
        "example_vi": "Táo của cửa hàng này rẻ hơn cửa hàng kia nhiều.",
        "grammar_tip_vi": (
            "Chữ 便 ở đây đọc là 'pián' (không đọc biàn). Phản nghĩa là 贵 (guì - đắt)."
        ),
        "tone_pattern": [2, 5],
    },
    {
        "id": "hsk2-06",
        "hsk_level": 2,
        "hanzi": "介绍",
        "pinyin_numbered": "jie4 shao4",
        "pinyin": "jiè shào",
        "meaning_vi": "Giới thiệu",
        "part_of_speech": "động từ",
        "example_zh": "请先用中文介绍一下自己。",
        "example_pinyin": "Qǐng xiān yòng Zhōngwén jièshào yíxià zìjǐ.",
        "example_vi": "Xin hãy giới thiệu bản thân bằng tiếng Trung trước.",
        "grammar_tip_vi": (
            "Thường đi với 一下 (yíxià) để giọng điệu lịch sự, tự nhiên hơn: 介绍一下."
        ),
        "tone_pattern": [4, 4],
    },
    {
        "id": "hsk2-07",
        "hsk_level": 2,
        "hanzi": "休息",
        "pinyin_numbered": "xiu1 xi5",
        "pinyin": "xiū xi",
        "meaning_vi": "Nghỉ ngơi",
        "part_of_speech": "động từ",
        "example_zh": "你工作太累了，休息一会儿吧。",
        "example_pinyin": "Nǐ gōngzuò tài lèi le, xiūxi yíhuìr ba.",
        "example_vi": "Bạn làm việc mệt quá rồi, nghỉ ngơi một lát đi.",
        "grammar_tip_vi": (
            "Trong vần 'iu', dấu thanh luôn đặt trên nguyên âm 'u' (xiū). "
            "Không mang tân ngữ trực tiếp phía sau."
        ),
        "tone_pattern": [1, 5],
    },
    {
        "id": "hsk2-08",
        "hsk_level": 2,
        "hanzi": "问题",
        "pinyin_numbered": "wen4 ti2",
        "pinyin": "wèn tí",
        "meaning_vi": "Câu hỏi, vấn đề",
        "part_of_speech": "danh từ",
        "example_zh": "如果大家有问题，请举手。",
        "example_pinyin": "Rúguǒ dàjiā yǒu wèntí, qǐng jǔshǒu.",
        "example_vi": "Nếu mọi người có câu hỏi, xin hãy giơ tay.",
        "grammar_tip_vi": (
            "Cụm từ cố định: 提出问题 (đặt câu hỏi), 解决问题 (giải quyết vấn đề), "
            "没问题 (không vấn đề gì)."
        ),
        "tone_pattern": [4, 2],
    },
    {
        "id": "hsk2-09",
        "hsk_level": 2,
        "hanzi": "因为",
        "pinyin_numbered": "yin1 wei4",
        "pinyin": "yīn wèi",
        "meaning_vi": "Bởi vì",
        "part_of_speech": "liên từ",
        "example_zh": "因为下大雨，所以我们没去公园。",
        "example_pinyin": "Yīnwèi xià dàyǔ, suǒyǐ wǒmen méi qù gōngyuán.",
        "example_vi": "Bởi vì trời mưa to nên chúng tôi không đi công viên.",
        "grammar_tip_vi": (
            "Thường cặp đôi với 所以 (suǒyǐ - cho nên) trong câu phức nguyên nhân - kết quả."
        ),
        "tone_pattern": [1, 4],
    },
    {
        "id": "hsk2-10",
        "hsk_level": 2,
        "hanzi": "希望",
        "pinyin_numbered": "xi1 wang4",
        "pinyin": "xī wàng",
        "meaning_vi": "Hy vọng, niềm hy vọng",
        "part_of_speech": "động từ",
        "example_zh": "我希望今年能通过HSK四级。",
        "example_pinyin": "Wǒ xīwàng jīnnián néng tōngguò HSK sì jí.",
        "example_vi": "Tôi hy vọng năm nay có thể thi đỗ HSK 4.",
        "grammar_tip_vi": (
            "Khác với 想 (muốn cho bản thân), 希望 có thể hướng tới hành động của người khác: "
            "我希望你开心."
        ),
        "tone_pattern": [1, 4],
    },
    # ========================= HSK 3 =========================
    {
        "id": "hsk3-01",
        "hsk_level": 3,
        "hanzi": "习惯",
        "pinyin_numbered": "xi2 guan4",
        "pinyin": "xí guàn",
        "meaning_vi": "Thói quen / Quen với",
        "part_of_speech": "danh từ",
        "example_zh": "他已经习惯了北京的冬天。",
        "example_pinyin": "Tā yǐjīng xíguàn le Běijīng de dōngtiān.",
        "example_vi": "Anh ấy đã quen với mùa đông ở Bắc Kinh rồi.",
        "grammar_tip_vi": (
            "Vừa làm danh từ (好习惯 - thói quen tốt), vừa làm động từ "
            "(习惯早起 - quen dậy sớm)."
        ),
        "tone_pattern": [2, 4],
    },
    {
        "id": "hsk3-02",
        "hsk_level": 3,
        "hanzi": "最近",
        "pinyin_numbered": "zui4 jin4",
        "pinyin": "zuì jìn",
        "meaning_vi": "Gần đây",
        "part_of_speech": "danh từ",
        "example_zh": "最近我的中文口语进步了不少。",
        "example_pinyin": "Zuìjìn wǒ de Zhōngwén kǒuyǔ jìnbù le bùshǎo.",
        "example_vi": "Gần đây khẩu ngữ tiếng Trung của tôi tiến bộ không ít.",
        "grammar_tip_vi": (
            "Trong vần 'ui', dấu thanh đặt trên 'i' (zuì). "
            "Dùng chỉ khoảng thời gian sát hiện tại (quá khứ gần hoặc sắp tới)."
        ),
        "tone_pattern": [4, 4],
    },
    {
        "id": "hsk3-03",
        "hsk_level": 3,
        "hanzi": "决定",
        "pinyin_numbered": "jue2 ding4",
        "pinyin": "jué dìng",
        "meaning_vi": "Quyết định",
        "part_of_speech": "động từ",
        "example_zh": "我们决定明天一早就出发。",
        "example_pinyin": "Wǒmen juédìng míngtiān yìzǎo jiù chūfā.",
        "example_vi": "Chúng tôi quyết định sáng sớm mai sẽ xuất phát.",
        "grammar_tip_vi": (
            "Có thể dùng làm danh từ: 做出决定 (đưa ra quyết định), "
            "一个重要的决定 (một quyết định quan trọng)."
        ),
        "tone_pattern": [2, 4],
    },
    {
        "id": "hsk3-04",
        "hsk_level": 3,
        "hanzi": "担心",
        "pinyin_numbered": "dan1 xin1",
        "pinyin": "dān xīn",
        "meaning_vi": "Lo lắng",
        "part_of_speech": "động từ",
        "example_zh": "别担心，这次考试你一定没问题。",
        "example_pinyin": "Bié dānxīn, zhè cì kǎoshì nǐ yídìng méi wèntí.",
        "example_vi": "Đừng lo lắng, kỳ thi lần này bạn chắc chắn không sao đâu.",
        "grammar_tip_vi": (
            "Có thể theo sau bởi mệnh đề hoặc danh từ: 担心孩子的健康 "
            "(lo lắng cho sức khỏe của con)."
        ),
        "tone_pattern": [1, 1],
    },
    {
        "id": "hsk3-05",
        "hsk_level": 3,
        "hanzi": "绿色",
        "pinyin_numbered": "lv4 se4",
        "pinyin": "lǜ sè",
        "meaning_vi": "Màu xanh lá cây; xanh (thân thiện môi trường)",
        "part_of_speech": "danh từ",
        "example_zh": "春天来了，公园里一片绿色。",
        "example_pinyin": "Chūntiān lái le, gōngyuán lǐ yí piàn lǜsè.",
        "example_vi": "Mùa xuân đến rồi, trong công viên một màu xanh mướt.",
        "grammar_tip_vi": (
            "Chữ 'lv4' chuyển thành 'lǜ' theo chuẩn Unicode NFC. "
            "Cũng mang nghĩa ẩn dụ 'bền vững': 绿色能源 (năng lượng xanh)."
        ),
        "tone_pattern": [4, 4],
    },
    {
        "id": "hsk3-06",
        "hsk_level": 3,
        "hanzi": "提高",
        "pinyin_numbered": "ti2 gao1",
        "pinyin": "tí gāo",
        "meaning_vi": "Nâng cao, cải thiện",
        "part_of_speech": "động từ",
        "example_zh": "每天复习卡片能明显提高记忆力。",
        "example_pinyin": "Měitiān fùxí kǎpiàn néng míngxiǎn tígāo jìyìlì.",
        "example_vi": "Ôn tập thẻ từ mỗi ngày giúp nâng cao trí nhớ rõ rệt.",
        "grammar_tip_vi": (
            "Thường đi với các danh từ trừu tượng như 水平 (trình độ), "
            "效率 (hiệu suất), 成绩 (thành tích)."
        ),
        "tone_pattern": [2, 1],
    },
    {
        "id": "hsk3-07",
        "hsk_level": 3,
        "hanzi": "环境",
        "pinyin_numbered": "huan2 jing4",
        "pinyin": "huán jìng",
        "meaning_vi": "Môi trường, hoàn cảnh",
        "part_of_speech": "danh từ",
        "example_zh": "保护自然环境是每个人的责任。",
        "example_pinyin": "Bǎohù zìrán huánjìng shì měi ge rén de zérèn.",
        "example_vi": "Bảo vệ môi trường tự nhiên là trách nhiệm của mỗi người.",
        "grammar_tip_vi": (
            "Kết hợp phổ biến: 保护环境 (bảo vệ môi trường), "
            "工作环境 (môi trường làm việc)."
        ),
        "tone_pattern": [2, 4],
    },
    {
        "id": "hsk3-08",
        "hsk_level": 3,
        "hanzi": "地方",
        "pinyin_numbered": "di4 fang5",
        "pinyin": "dì fang",
        "meaning_vi": "Nơi chốn, chỗ; điểm (mặt)",
        "part_of_speech": "danh từ",
        "example_zh": "河内是一个充满历史文化的地方。",
        "example_pinyin": "Hénèi shì yí ge chōngmǎn lìshǐ wénhuà de dìfang.",
        "example_vi": "Hà Nội là một nơi giàu lịch sử và văn hóa.",
        "grammar_tip_vi": (
            "Đọc thanh nhẹ 'dìfang' khi nghĩa là 'nơi chốn/điểm'; "
            "đọc 'dìfāng' (thanh 1) khi nghĩa là 'địa phương' (đối lập trung ương)."
        ),
        "tone_pattern": [4, 5],
    },
    {
        "id": "hsk3-09",
        "hsk_level": 3,
        "hanzi": "了解",
        "pinyin_numbered": "liao3 jie3",
        "pinyin": "liǎo jiě",
        "meaning_vi": "Hiểu rõ, tìm hiểu",
        "part_of_speech": "động từ",
        "example_zh": "我很想深入了解中国茶文化。",
        "example_pinyin": "Wǒ hěn xiǎng shēnrù liǎojiě Zhōngguó chá wénhuà.",
        "example_vi": "Tôi rất muốn tìm hiểu sâu về văn hóa trà Trung Quốc.",
        "grammar_tip_vi": (
            "Mức độ hiểu sâu hơn 知道. Cấu trúc hay dùng: 对 + O + 很了解 "
            "(rất am hiểu về O)."
        ),
        "tone_pattern": [3, 3],
    },
    {
        "id": "hsk3-10",
        "hsk_level": 3,
        "hanzi": "影响",
        "pinyin_numbered": "ying3 xiang3",
        "pinyin": "yǐng xiǎng",
        "meaning_vi": "Ảnh hưởng",
        "part_of_speech": "động từ",
        "example_zh": "熬夜会严重影响第二天的工作。",
        "example_pinyin": "Áoyè huì yánzhòng yǐngxiǎng dì-èr tiān de gōngzuò.",
        "example_vi": "Thức khuya sẽ ảnh hưởng nghiêm trọng đến công việc ngày hôm sau.",
        "grammar_tip_vi": (
            "Cấu trúc danh từ rất hay thi HSK 3-4: 对 + A + 有/产生 + 影响 "
            "(có ảnh hưởng đối với A)."
        ),
        "tone_pattern": [3, 3],
    },
    # ========================= HSK 4 =========================
    {
        "id": "hsk4-01",
        "hsk_level": 4,
        "hanzi": "坚持",
        "pinyin_numbered": "jian1 chi2",
        "pinyin": "jiān chí",
        "meaning_vi": "Kiên trì, giữ vững",
        "part_of_speech": "động từ",
        "example_zh": "只要坚持每天练习，你的汉语一定会进步。",
        "example_pinyin": "Zhǐyào jiānchí měitiān liànxí, nǐ de Hànyǔ yídìng huì jìnbù.",
        "example_vi": "Chỉ cần kiên trì luyện tập mỗi ngày, tiếng Trung của bạn chắc chắn sẽ tiến bộ.",
        "grammar_tip_vi": (
            "Hay kết hợp với bổ ngữ xu hướng 下去: 坚持下去 (kiên trì tiếp tục đến cùng)."
        ),
        "tone_pattern": [1, 2],
    },
    {
        "id": "hsk4-02",
        "hsk_level": 4,
        "hanzi": "流利",
        "pinyin_numbered": "liu2 li4",
        "pinyin": "liú lì",
        "meaning_vi": "Lưu loát, trôi chảy",
        "part_of_speech": "tính từ",
        "example_zh": "她能说一口非常流利的汉语。",
        "example_pinyin": "Tā néng shuō yì kǒu fēicháng liúlì de Hànyǔ.",
        "example_vi": "Cô ấy có thể nói tiếng Trung vô cùng lưu loát.",
        "grammar_tip_vi": (
            "Vần 'iu' đặt dấu thanh lên chữ 'u' (liú). "
            "Thường dùng miêu tả khả năng nói hoặc viết ngoại ngữ."
        ),
        "tone_pattern": [2, 4],
    },
    {
        "id": "hsk4-03",
        "hsk_level": 4,
        "hanzi": "机会",
        "pinyin_numbered": "ji1 hui4",
        "pinyin": "jī huì",
        "meaning_vi": "Cơ hội",
        "part_of_speech": "danh từ",
        "example_zh": "我们要好好珍惜这次学习的机会。",
        "example_pinyin": "Wǒmen yào hǎohāo zhēnxī zhè cì xuéxí de jīhuì.",
        "example_vi": "Chúng ta cần trân trọng thật tốt cơ hội học tập lần này.",
        "grammar_tip_vi": (
            "Vần 'ui' đặt dấu thanh trên chữ 'i' (huì). "
            "Động từ đi kèm phổ biến: 抓住机会 (nắm bắt cơ hội), 错过机会 (bỏ lỡ cơ hội)."
        ),
        "tone_pattern": [1, 4],
    },
    {
        "id": "hsk4-04",
        "hsk_level": 4,
        "hanzi": "经验",
        "pinyin_numbered": "jing1 yan4",
        "pinyin": "jīng yàn",
        "meaning_vi": "Kinh nghiệm",
        "part_of_speech": "danh từ",
        "example_zh": "他在软件开发方面有丰富的经验。",
        "example_pinyin": "Tā zài ruǎnjiàn kāifā fāngmiàn yǒu fēngfù de jīngyàn.",
        "example_vi": "Anh ấy có kinh nghiệm phong phú trong lĩnh vực phát triển phần mềm.",
        "grammar_tip_vi": (
            "Phân biệt với 经历 (jīnglì - trải nghiệm): 经验 là kiến thức, kỹ năng "
            "đúc kết được từ thực tiễn (积累经验, 丰富经验)."
        ),
        "tone_pattern": [1, 4],
    },
    {
        "id": "hsk4-05",
        "hsk_level": 4,
        "hanzi": "负责",
        "pinyin_numbered": "fu4 ze2",
        "pinyin": "fù zé",
        "meaning_vi": "Phụ trách; có trách nhiệm",
        "part_of_speech": "động từ",
        "example_zh": "她工作非常认真，对每个项目都很负责。",
        "example_pinyin": "Tā gōngzuò fēicháng rènzhēn, duì měi ge xiàngmù dōu hěn fùzé.",
        "example_vi": "Cô ấy làm việc rất nghiêm túc, rất có trách nhiệm với từng dự án.",
        "grammar_tip_vi": (
            "Làm động từ: 负责 + Công việc (phụ trách việc gì); "
            "làm tính từ: 对 + Đối tượng + 很负责 (rất có trách nhiệm với...)."
        ),
        "tone_pattern": [4, 2],
    },
    {
        "id": "hsk4-06",
        "hsk_level": 4,
        "hanzi": "鼓励",
        "pinyin_numbered": "gu3 li4",
        "pinyin": "gǔ lì",
        "meaning_vi": "Khích lệ, cổ vũ",
        "part_of_speech": "động từ",
        "example_zh": "老师的鼓励让我充满了信心。",
        "example_pinyin": "Lǎoshī de gǔlì ràng wǒ chōngmǎn le xìnxīn.",
        "example_vi": "Sự khích lệ của thầy/cô khiến tôi tràn đầy tự tin.",
        "grammar_tip_vi": (
            "Thường dùng trong câu kiêm ngữ: 鼓励 + Ai + Làm gì "
            "(鼓励学生勇敢发言)."
        ),
        "tone_pattern": [3, 4],
    },
    {
        "id": "hsk4-07",
        "hsk_level": 4,
        "hanzi": "适应",
        "pinyin_numbered": "shi4 ying4",
        "pinyin": "shì yìng",
        "meaning_vi": "Thích nghi, thích ứng",
        "part_of_speech": "động từ",
        "example_zh": "刚到新城市时，需要一段时间适应新生活。",
        "example_pinyin": "Gāng dào xīn chéngshì shí, xūyào yí duàn shíjiān shìyìng xīn shēnghuó.",
        "example_vi": "Khi mới đến thành phố mới, cần một khoảng thời gian để thích nghi với cuộc sống mới.",
        "grammar_tip_vi": (
            "Mang trực tiếp tân ngữ phía sau: 适应环境 (thích nghi môi trường), "
            "适应气候 (thích nghi khí hậu)."
        ),
        "tone_pattern": [4, 4],
    },
    {
        "id": "hsk4-08",
        "hsk_level": 4,
        "hanzi": "经济",
        "pinyin_numbered": "jing1 ji4",
        "pinyin": "jīng jì",
        "meaning_vi": "Kinh tế; tiết kiệm",
        "part_of_speech": "danh từ",
        "example_zh": "近年来，东南亚的数字经济发展十分迅速。",
        "example_pinyin": "Jìnniánlái, Dōngnányà de shùzì jīngjì fāzhǎn shífēn xùnsù.",
        "example_vi": "Những năm gần đây, kinh tế số ở Đông Nam Á phát triển vô cùng nhanh chóng.",
        "grammar_tip_vi": (
            "Ngoài nghĩa danh từ 'kinh tế', đôi khi dùng làm tính từ mang nghĩa "
            "'kinh tế, phải chăng' (经济实惠)."
        ),
        "tone_pattern": [1, 4],
    },
    {
        "id": "hsk4-09",
        "hsk_level": 4,
        "hanzi": "耐心",
        "pinyin_numbered": "nai4 xin1",
        "pinyin": "nài xīn",
        "meaning_vi": "Kiên nhẫn, sự kiên nhẫn",
        "part_of_speech": "tính từ",
        "example_zh": "老师总是耐心地解答我们的每一个问题。",
        "example_pinyin": "Lǎoshī zǒngshì nàixīn de jiědá wǒmen de měi yí ge wèntí.",
        "example_vi": "Thầy cô luôn kiên nhẫn giải đáp từng câu hỏi của chúng tôi.",
        "grammar_tip_vi": (
            "Làm trạng ngữ thường thêm 地 (de): 耐心地听 (kiên nhẫn lắng nghe); "
            "làm danh từ: 有耐心 (có kiên nhẫn)."
        ),
        "tone_pattern": [4, 1],
    },
    {
        "id": "hsk4-10",
        "hsk_level": 4,
        "hanzi": "优秀",
        "pinyin_numbered": "you1 xiu4",
        "pinyin": "yōu xiù",
        "meaning_vi": "Xuất sắc, ưu tú",
        "part_of_speech": "tính từ",
        "example_zh": "他不仅学习成绩优秀，而且乐于助人。",
        "example_pinyin": "Tā bùjǐn xuéxí chéngjì yōuxiù, érqiě lèyú zhùrén.",
        "example_vi": "Anh ấy không những có thành tích học tập xuất sắc mà còn thích giúp đỡ người khác.",
        "grammar_tip_vi": (
            "Âm 'xiù' đặt dấu thanh trên 'u' (quy tắc iu -> u). "
            "Dùng đánh giá con người, thành tích hoặc tác phẩm nổi bật."
        ),
        "tone_pattern": [1, 4],
    },
    # ========================= HSK 5 =========================
    {
        "id": "hsk5-01",
        "hsk_level": 5,
        "hanzi": "趋势",
        "pinyin_numbered": "qu1 shi4",
        "pinyin": "qū shì",
        "meaning_vi": "Xu hướng, xu thế",
        "part_of_speech": "danh từ",
        "example_zh": "人工智能与教育结合已成为大势所趋的发展趋势。",
        "example_pinyin": "Réngōng zhìnéng yǔ jiàoyù jiéhé yǐ chéngwéi dàshì suǒqū de fāzhǎn qūshì.",
        "example_vi": "Sự kết hợp giữa AI và giáo dục đã trở thành xu hướng phát triển tất yếu.",
        "grammar_tip_vi": (
            "Chữ 'u' sau q thực chất là 'ü' bỏ hai chấm theo chính tả Hanyu Pinyin. "
            "Thường đi với 发展 (phát triển), 必然 (tất yếu)."
        ),
        "tone_pattern": [1, 4],
    },
    {
        "id": "hsk5-02",
        "hsk_level": 5,
        "hanzi": "效率",
        "pinyin_numbered": "xiao4 lv4",
        "pinyin": "xiào lǜ",
        "meaning_vi": "Hiệu suất, hiệu quả",
        "part_of_speech": "danh từ",
        "example_zh": "间隔重复法可以大幅提高背单词的效率。",
        "example_pinyin": "Jiàngé chóngfù fǎ kěyǐ dàfú tígāo bèi dāncí de xiàolǜ.",
        "example_vi": "Phương pháp lặp lại ngắt quãng có thể nâng cao đáng kể hiệu suất học từ vựng.",
        "grammar_tip_vi": (
            "Phân biệt 效率 (tốc độ và năng suất công việc) với 效果 (kết quả đạt được). "
            "Chữ 率 đọc là lǜ khi chỉ tỷ lệ/hiệu suất."
        ),
        "tone_pattern": [4, 4],
    },
    {
        "id": "hsk5-03",
        "hsk_level": 5,
        "hanzi": "追求",
        "pinyin_numbered": "zhui1 qiu2",
        "pinyin": "zhuī qiú",
        "meaning_vi": "Theo đuổi",
        "part_of_speech": "động từ",
        "example_zh": "真正的成功在于不断追求卓越与自我成长。",
        "example_pinyin": "Zhēnzhèng de chénggōng zàiyú búduàn zhuīqiú zhuóyuè yǔ zìwǒ chéngzhǎng.",
        "example_vi": "Thành công thực sự nằm ở việc không ngừng theo đuổi sự xuất sắc và trưởng thành.",
        "grammar_tip_vi": (
            "Kết hợp cả hai quy tắc đặc biệt của Pinyin: 'ui' đặt dấu trên 'i' (zhuī) "
            "và 'iu' đặt dấu trên 'u' (qiú)."
        ),
        "tone_pattern": [1, 2],
    },
    {
        "id": "hsk5-04",
        "hsk_level": 5,
        "hanzi": "克服",
        "pinyin_numbered": "ke4 fu2",
        "pinyin": "kè fú",
        "meaning_vi": "Khắc phục, vượt qua",
        "part_of_speech": "động từ",
        "example_zh": "即使遇到再大的困难，我们也能一起克服。",
        "example_pinyin": "Jíshǐ yùdào zài dà de kùnnan, wǒmen yě néng yìqǐ kèfú.",
        "example_vi": "Cho dù gặp khó khăn lớn đến đâu, chúng ta cũng có thể cùng nhau khắc phục.",
        "grammar_tip_vi": (
            "Tân ngữ đi kèm luôn mang sắc thái tiêu cực hoặc trở ngại: "
            "克服困难 (khắc phục khó khăn), 克服缺点 (khắc phục khuyết điểm)."
        ),
        "tone_pattern": [4, 2],
    },
    {
        "id": "hsk5-05",
        "hsk_level": 5,
        "hanzi": "综合",
        "pinyin_numbered": "zong1 he2",
        "pinyin": "zōng hé",
        "meaning_vi": "Tổng hợp",
        "part_of_speech": "động từ",
        "example_zh": "HSK考试全面评估考生的听、说、读、写综合能力。",
        "example_pinyin": "HSK kǎoshì quánmiàn pínggū kǎoshēng de tīng, shuō, dú, xiě zōnghé nénglì.",
        "example_vi": "Kỳ thi HSK đánh giá toàn diện năng lực tổng hợp nghe, nói, đọc, viết của thí sinh.",
        "grammar_tip_vi": (
            "Làm định ngữ rất phổ biến: 综合能力 (năng lực tổng hợp), "
            "综合大学 (đại học tổng hợp)."
        ),
        "tone_pattern": [1, 2],
    },
    {
        "id": "hsk5-06",
        "hsk_level": 5,
        "hanzi": "发挥",
        "pinyin_numbered": "fa1 hui1",
        "pinyin": "fā huī",
        "meaning_vi": "Phát huy",
        "part_of_speech": "động từ",
        "example_zh": "团队合作能让每个成员充分发挥自己的优势。",
        "example_pinyin": "Tuánduì hézuò néng ràng měi ge chéngyuán chōngfèn fāhuī zìjǐ de yōushì.",
        "example_vi": "Làm việc nhóm giúp mỗi thành viên phát huy tối đa thế mạnh của mình.",
        "grammar_tip_vi": (
            "Cụm từ chuẩn hay gặp trong bài viết HSK 5: 发挥作用 (phát huy tác dụng), "
            "发挥优势 (phát huy ưu thế)."
        ),
        "tone_pattern": [1, 1],
    },
    {
        "id": "hsk5-07",
        "hsk_level": 5,
        "hanzi": "启发",
        "pinyin_numbered": "qi3 fa1",
        "pinyin": "qǐ fā",
        "meaning_vi": "Gợi mở, truyền cảm hứng",
        "part_of_speech": "động từ",
        "example_zh": "这本关于语言学习的书给了我很大的启发。",
        "example_pinyin": "Zhè běn guānyú yǔyán xuéxí de shū gěi le wǒ hěn dà de qǐfā.",
        "example_vi": "Cuốn sách về học ngôn ngữ này đã mang lại cho tôi rất nhiều gợi mở.",
        "grammar_tip_vi": (
            "Dùng như động từ (启发思维 - gợi mở tư duy) hoặc danh từ "
            "(受到启发 - nhận được cảm hứng/gợi mở)."
        ),
        "tone_pattern": [3, 1],
    },
    {
        "id": "hsk5-08",
        "hsk_level": 5,
        "hanzi": "平衡",
        "pinyin_numbered": "ping2 heng2",
        "pinyin": "píng héng",
        "meaning_vi": "Cân bằng",
        "part_of_speech": "danh từ",
        "example_zh": "现代人越来越重视工作与生活之间的平衡。",
        "example_pinyin": "Xiàndàirén yuèláiyuè zhòngshì gōngzuò yǔ shēnghuó zhījiān de pínghéng.",
        "example_vi": "Người hiện đại ngày càng coi trọng sự cân bằng giữa công việc và cuộc sống.",
        "grammar_tip_vi": (
            "Thường đi với 保持 (duy trì): 保持生态平衡 (duy trì cân bằng sinh thái), "
            "失去平衡 (mất cân bằng)."
        ),
        "tone_pattern": [2, 2],
    },
    {
        "id": "hsk5-09",
        "hsk_level": 5,
        "hanzi": "领域",
        "pinyin_numbered": "ling3 yu4",
        "pinyin": "lǐng yù",
        "meaning_vi": "Lĩnh vực",
        "part_of_speech": "danh từ",
        "example_zh": "他在语言学与教育科技领域颇有建树。",
        "example_pinyin": "Tā zài yǔyánxué yǔ jiàoyù kējì lǐngyù pō yǒu jiànshù.",
        "example_vi": "Ông ấy có nhiều thành tựu trong lĩnh vực ngôn ngữ học và công nghệ giáo dục.",
        "grammar_tip_vi": (
            "Sắc thái trang trọng hơn 方面; hay dùng với giới từ 在……领域 "
            "(trong lĩnh vực...)."
        ),
        "tone_pattern": [3, 4],
    },
    {
        "id": "hsk5-10",
        "hsk_level": 5,
        "hanzi": "体现",
        "pinyin_numbered": "ti3 xian4",
        "pinyin": "tǐ xiàn",
        "meaning_vi": "Thể hiện, phản ánh",
        "part_of_speech": "động từ",
        "example_zh": "细节往往最能体现一个产品的专业水准。",
        "example_pinyin": "Xìjié wǎngwǎng zuì néng tǐxiàn yí ge chǎnpǐn de zhuānyè shuǐzhǔn.",
        "example_vi": "Những chi tiết nhỏ thường thể hiện rõ nhất trình độ chuyên nghiệp của sản phẩm.",
        "grammar_tip_vi": (
            "Dùng cho giá trị, tinh thần, đặc trưng được bộc lộ qua hành động hay sự vật: "
            "体现在…… (được thể hiện ở...)."
        ),
        "tone_pattern": [3, 4],
    },
    # ========================= HSK 6 =========================
    {
        "id": "hsk6-01",
        "hsk_level": 6,
        "hanzi": "战略",
        "pinyin_numbered": "zhan4 lve4",
        "pinyin": "zhàn lüè",
        "meaning_vi": "Chiến lược",
        "part_of_speech": "danh từ",
        "example_zh": "企业制定了面向未来五年的数字化转型战略。",
        "example_pinyin": "Qǐyè zhìdìng le miànxiàng wèilái wǔ nián de shùzìhuà zhuǎnxíng zhànlüè.",
        "example_vi": "Doanh nghiệp đã xây dựng chiến lược chuyển đổi số hướng tới 5 năm tới.",
        "grammar_tip_vi": (
            "Trong 'lve4' -> 'lüè', 'v' chuyển thành 'ü' và theo quy tắc ưu tiên a > o > e, "
            "dấu thanh đặt trên chữ 'e'."
        ),
        "tone_pattern": [4, 4],
    },
    {
        "id": "hsk6-02",
        "hsk_level": 6,
        "hanzi": "阐述",
        "pinyin_numbered": "chan3 shu4",
        "pinyin": "chǎn shù",
        "meaning_vi": "Trình bày sâu sắc, luận giải",
        "part_of_speech": "động từ",
        "example_zh": "教授在论文中系统阐述了二语习得的核心机制。",
        "example_pinyin": "Jiàoshòu zài lùnwén zhōng xìtǒng chǎnshù le èryǔ xídé de héxīn jīzhì.",
        "example_vi": "Giáo sư đã trình bày có hệ thống cơ chế cốt lõi của việc thụ đắc ngôn ngữ thứ hai trong luận văn.",
        "grammar_tip_vi": (
            "Từ văn viết học thuật, trang trọng hơn 说明; thường đi với 观点 (quan điểm), "
            "原理 (nguyên lý), 理论 (lý luận)."
        ),
        "tone_pattern": [3, 4],
    },
    {
        "id": "hsk6-03",
        "hsk_level": 6,
        "hanzi": "潜移默化",
        "pinyin_numbered": "qian2 yi2 mo4 hua4",
        "pinyin": "qián yí mò huà",
        "meaning_vi": "Thấm nhuần dần dần một cách tự nhiên",
        "part_of_speech": "thành ngữ",
        "example_zh": "良好的阅读氛围对孩子有着潜移默化的影响。",
        "example_pinyin": "Liánghǎo de yuèdú fēnwéi duì háizi yǒuzhe qiányímòhuà de yǐngxiǎng.",
        "example_vi": "Bầu không khí đọc sách tốt đẹp có sức ảnh hưởng thấm nhuần tự nhiên đối với trẻ nhỏ.",
        "grammar_tip_vi": (
            "Thành ngữ 4 chữ dùng làm định ngữ (潜移默化的影响) hoặc trạng ngữ "
            "(潜移默化地改变)."
        ),
        "tone_pattern": [2, 2, 4, 4],
    },
    {
        "id": "hsk6-04",
        "hsk_level": 6,
        "hanzi": "瓶颈",
        "pinyin_numbered": "ping2 jing3",
        "pinyin": "píng jǐng",
        "meaning_vi": "Nút thắt cổ chai, điểm nghẽn",
        "part_of_speech": "danh từ",
        "example_zh": "突破听力瓶颈的关键在于坚持精听与泛听结合。",
        "example_pinyin": "Tūpò tīnglì píngjǐng de guānjiàn zàiyú jiānchí jīngtīng yǔ fàntīng jiéhé.",
        "example_vi": "Chìa khóa để vượt qua nút thắt kỹ năng nghe nằm ở việc kiên trì kết hợp nghe sâu và nghe rộng.",
        "grammar_tip_vi": (
            "Động từ kết hợp chuẩn xác nhất: 突破瓶颈 (đột phá điểm nghẽn), "
            "遇到瓶颈 (gặp nút thắt)."
        ),
        "tone_pattern": [2, 3],
    },
    {
        "id": "hsk6-05",
        "hsk_level": 6,
        "hanzi": "凝聚",
        "pinyin_numbered": "ning2 ju4",
        "pinyin": "níng jù",
        "meaning_vi": "Ngưng tụ, gắn kết",
        "part_of_speech": "động từ",
        "example_zh": "这部词典凝聚了多位语言学者十余年的心血。",
        "example_pinyin": "Zhè bù cídiǎn níngjù le duō wèi yǔyán xuézhě shí yú nián de xīnxuè.",
        "example_vi": "Bộ từ điển này kết tinh tâm huyết hơn mười năm của nhiều học giả ngôn ngữ.",
        "grammar_tip_vi": (
            "Hay dùng với danh từ trừu tượng giàu biểu cảm: 凝聚心血 (kết tinh tâm huyết), "
            "凝聚共识 (gắn kết đồng thuận), 凝聚力 (sức gắn kết)."
        ),
        "tone_pattern": [2, 4],
    },
    {
        "id": "hsk6-06",
        "hsk_level": 6,
        "hanzi": "统筹",
        "pinyin_numbered": "tong3 chou2",
        "pinyin": "tǒng chóu",
        "meaning_vi": "Quy hoạch tổng thể, điều phối chung",
        "part_of_speech": "động từ",
        "example_zh": "项目负责人需要统筹安排进度、质量与安全。",
        "example_pinyin": "Xiàngmù fùzérén xūyào tǒngchóu ānpái jìndù, zhìliàng yǔ ānquán.",
        "example_vi": "Người phụ trách dự án cần điều phối tổng thể tiến độ, chất lượng và an toàn.",
        "grammar_tip_vi": (
            "Thường đi trong cụm bốn chữ 统筹兼顾 (điều phối toàn diện, quan tâm mọi mặt) "
            "hoặc 统筹规划 (quy hoạch tổng thể)."
        ),
        "tone_pattern": [3, 2],
    },
    {
        "id": "hsk6-07",
        "hsk_level": 6,
        "hanzi": "循序渐进",
        "pinyin_numbered": "xun2 xu4 jian4 jin4",
        "pinyin": "xún xù jiàn jìn",
        "meaning_vi": "Tuần tự tiến từng bước",
        "part_of_speech": "thành ngữ",
        "example_zh": "学习中文应当循序渐进，切忌急于求成。",
        "example_pinyin": "Xuéxí Zhōngwén yīngdāng xúnxùjiànjìn, qièjì jíyú qiúchéng.",
        "example_vi": "Học tiếng Trung nên tuần tự từng bước, tuyệt đối tránh nóng vội cầu thành.",
        "grammar_tip_vi": (
            "Thành ngữ tích cực mô tả phương pháp học tập hoặc phát triển bài bản; "
            "thường đối lập với 急于求成 (nóng vội)."
        ),
        "tone_pattern": [2, 4, 4, 4],
    },
    {
        "id": "hsk6-08",
        "hsk_level": 6,
        "hanzi": "洞察",
        "pinyin_numbered": "dong4 cha2",
        "pinyin": "dòng chá",
        "meaning_vi": "Nhìn thấu, thấu hiểu sâu sắc",
        "part_of_speech": "động từ",
        "example_zh": "优秀的产品经理能够敏锐地洞察用户真实需求。",
        "example_pinyin": "Yōuxiù de chǎnpǐn jīnglǐ nénggòu mǐnruì de dòngchá yònghù zhēnshí xūqiú.",
        "example_vi": "Một quản lý sản phẩm xuất sắc có thể nhạy bén thấu hiểu nhu cầu thực sự của người dùng.",
        "grammar_tip_vi": (
            "Hay kết hợp thành danh từ 洞察力 (khả năng nhìn thấu/tầm nhìn sâu sắc)."
        ),
        "tone_pattern": [4, 2],
    },
    {
        "id": "hsk6-09",
        "hsk_level": 6,
        "hanzi": "斟酌",
        "pinyin_numbered": "zhen1 zhuo2",
        "pinyin": "zhēn zhuó",
        "meaning_vi": "Cân nhắc kỹ lưỡng, đắn đo",
        "part_of_speech": "động từ",
        "example_zh": "翻译古诗词时，每一个用词都需要反复斟酌。",
        "example_pinyin": "Fānyì gǔshīcí shí, měi yí ge yòngcí dōu xūyào fǎnfù zhēnzhuó.",
        "example_vi": "Khi dịch thơ cổ, từng từ ngữ đều cần cân nhắc lặp đi lặp lại.",
        "grammar_tip_vi": (
            "Sắc thái tinh tế, thường dùng khi lựa chọn câu chữ (斟酌字句) "
            "hoặc cân nhắc phương án quan trọng (再三斟酌)."
        ),
        "tone_pattern": [1, 2],
    },
    {
        "id": "hsk6-10",
        "hsk_level": 6,
        "hanzi": "兼顾",
        "pinyin_numbered": "jian1 gu4",
        "pinyin": "jiān gù",
        "meaning_vi": "Quan tâm cả hai mặt, kiêm cố",
        "part_of_speech": "động từ",
        "example_zh": "设计课程时要兼顾趣味性与学术严谨性。",
        "example_pinyin": "Shèjì kèchéng shí yào jiāngù qùwèixìng yǔ xuéshù yánjǐnxìng.",
        "example_vi": "Khi thiết kế giáo trình cần kết hợp hài hòa giữa tính thú vị và sự chặt chẽ học thuật.",
        "grammar_tip_vi": (
            "Phía sau luôn có từ hai đối tượng/khía cạnh trở lên: 兼顾A与B "
            "(đảm bảo cả A lẫn B)."
        ),
        "tone_pattern": [1, 4],
    },
]

GRAMMAR_DATA: list[dict[str, Any]] = [
    # ========================= HSK 1 =========================
    {
        "id": "gram-hsk1-01",
        "hsk_level": 1,
        "pattern": "S + 是 + O",
        "title_vi": "Câu phán đoán với động từ 是 (shì)",
        "explanation_vi": (
            "Dùng 是 để nối chủ ngữ với danh từ vị ngữ nhằm xác định danh tính, "
            "nghề nghiệp hoặc quốc tịch. Thể phủ định dùng 不是 (bú shì). "
            "Lưu ý không dùng 是 để nối trực tiếp chủ ngữ với tính từ đơn thuần."
        ),
        "example_zh": "我是越南学生，王老师是汉语老师。",
        "example_pinyin": "Wǒ shì Yuènán xuésheng, Wáng lǎoshī shì Hànyǔ lǎoshī.",
        "example_vi": "Tôi là học sinh Việt Nam, thầy Vương là giáo viên tiếng Trung.",
    },
    {
        "id": "gram-hsk1-02",
        "hsk_level": 1,
        "pattern": "S + 很 + Tính từ",
        "title_vi": "Câu vị ngữ tính từ với phó từ 很 (hěn)",
        "explanation_vi": (
            "Trong tiếng Trung, khi tính từ làm vị ngữ ở câu khẳng định không mang ý so sánh, "
            "thường đặt phó từ mức độ 很 (hoặc 非常, 真) trước tính từ thay vì dùng 是. "
            "Nếu lược bỏ 很, câu thường mang hàm ý so sánh ngầm."
        ),
        "example_zh": "今天见到好朋友，我很高兴。",
        "example_pinyin": "Jīntiān jiàndào hǎo péngyou, wǒ hěn gāoxìng.",
        "example_vi": "Hôm nay gặp bạn thân, tôi rất vui.",
    },
    # ========================= HSK 2 =========================
    {
        "id": "gram-hsk2-01",
        "hsk_level": 2,
        "pattern": "因为……，所以……",
        "title_vi": "Câu phức nguyên nhân — kết quả",
        "explanation_vi": (
            "因为 dẫn ra nguyên nhân, 所以 dẫn ra kết quả. Trong tiếng Trung chuẩn "
            "có thể dùng song song cả cặp từ này (khác với tiếng Anh không dùng "
            "đồng thời 'because... so...')."
        ),
        "example_zh": "因为她准备得很认真，所以考试成绩非常好。",
        "example_pinyin": "Yīnwèi tā zhǔnbèi de hěn rènzhēn, suǒyǐ kǎoshì chéngjì fēicháng hǎo.",
        "example_vi": "Vì cô ấy chuẩn bị rất nghiêm túc nên kết quả thi vô cùng tốt.",
    },
    {
        "id": "gram-hsk2-02",
        "hsk_level": 2,
        "pattern": "A + 比 + B + Tính từ (+ Mức độ)",
        "title_vi": "Câu so sánh hơn với giới từ 比 (bǐ)",
        "explanation_vi": (
            "Dùng để so sánh sự chênh lệch giữa A và B. Không đặt phó từ 很 trước tính từ; "
            "nếu muốn nhấn mạnh mức độ nhiều hơn, thêm 一点儿 / 得多 / 多了 phía sau tính từ."
        ),
        "example_zh": "这家水果店的苹果比那家便宜得多。",
        "example_pinyin": "Zhè jiā shuǐguǒdiàn de píngguǒ bǐ nà jiā piányi de duō.",
        "example_vi": "Táo ở tiệm trái cây này rẻ hơn tiệm kia rất nhiều.",
    },
    # ========================= HSK 3 =========================
    {
        "id": "gram-hsk3-01",
        "hsk_level": 3,
        "pattern": "S + 把 + O + Động từ + Thành phần khác",
        "title_vi": "Câu chữ 把 (bǎ) nhấn mạnh tác động xử lý",
        "explanation_vi": (
            "Đưa tân ngữ xác định O lên trước động từ bằng 把 để nhấn mạnh động tác "
            "làm thay đổi vị trí, trạng thái hoặc kết quả của O. Sau động từ bắt buộc "
            "có thành phần đi kèm như 了, bổ ngữ kết quả hoặc bổ ngữ xu hướng."
        ),
        "example_zh": "请把今天学的新词整理到笔记本里。",
        "example_pinyin": "Qǐng bǎ jīntiān xué de xīncí zhěnglǐ dào bǐjìběn lǐ.",
        "example_vi": "Xin hãy tổng hợp các từ mới học hôm nay vào trong sổ tay.",
    },
    {
        "id": "gram-hsk3-02",
        "hsk_level": 3,
        "pattern": "S + 越来越 + Tính từ / Động từ tâm lý",
        "title_vi": "Diễn tả mức độ tăng dần với 越来越",
        "explanation_vi": (
            "Biểu thị sự biến đổi về mức độ tăng dần theo thời gian ('ngày càng...'). "
            "Không dùng thêm các phó từ mức độ như 很 hay 非常 giữa 越来越 và tính từ."
        ),
        "example_zh": "最近这里的绿色环境越来越好了。",
        "example_pinyin": "Zuìjìn zhèlǐ de lǜsè huánjìng yuèláiyuè hǎo le.",
        "example_vi": "Gần đây môi trường xanh ở đây ngày càng tốt lên rồi.",
    },
    # ========================= HSK 4 =========================
    {
        "id": "gram-hsk4-01",
        "hsk_level": 4,
        "pattern": "不仅……，而且……",
        "title_vi": "Câu phức tăng tiến (Không những... mà còn...)",
        "explanation_vi": (
            "Vế sau bổ sung tầng nghĩa sâu hơn hoặc mạnh hơn vế trước. "
            "Nếu hai vế cùng chủ ngữ, chủ ngữ đặt trước 不仅; nếu khác chủ ngữ, "
            "chủ ngữ thứ nhất đặt sau 不仅."
        ),
        "example_zh": "他不仅汉语说得很流利，而且对中国历史非常了解。",
        "example_pinyin": "Tā bùjǐn Hànyǔ shuō de hěn liúlì, érqiě duì Zhōngguó lìshǐ fēicháng liǎojiě.",
        "example_vi": "Anh ấy không những nói tiếng Trung rất lưu loát mà còn hiểu sâu về lịch sử Trung Quốc.",
    },
    {
        "id": "gram-hsk4-02",
        "hsk_level": 4,
        "pattern": "只要……，就……",
        "title_vi": "Câu điều kiện đủ (Chỉ cần... thì...)",
        "explanation_vi": (
            "只要 nêu ra điều kiện đủ ở vế đầu, 就 dẫn ra kết quả tất yếu sẽ đạt được "
            "khi điều kiện đó được thỏa mãn. Khác với 只有……才…… (điều kiện cần duy nhất)."
        ),
        "example_zh": "只要你坚持每天复习，就一定能记住这些词汇。",
        "example_pinyin": "Zhǐyào nǐ jiānchí měitiān fùxí, jiù yídìng néng jìzhù zhèxiē cíhuì.",
        "example_vi": "Chỉ cần bạn kiên trì ôn tập mỗi ngày thì chắc chắn sẽ nhớ được các từ vựng này.",
    },
    # ========================= HSK 5 =========================
    {
        "id": "gram-hsk5-01",
        "hsk_level": 5,
        "pattern": "即使……，也……",
        "title_vi": "Câu giả thiết nhượng bộ (Cho dù... cũng...)",
        "explanation_vi": (
            "Nêu ra một giả thiết mang tính cực đoan hoặc chưa xảy ra ở vế 即使, "
            "khẳng định kết luận ở vế 也 vẫn không thay đổi."
        ),
        "example_zh": "即使在学习中遇到瓶颈，我们也绝不轻易放弃。",
        "example_pinyin": "Jíshǐ zài xuéxí zhōng yùdào píngjǐng, wǒmen yě jué bù qīngyì fàngqì.",
        "example_vi": "Cho dù gặp nút thắt trong học tập, chúng tôi cũng tuyệt đối không dễ dàng bỏ cuộc.",
    },
    {
        "id": "gram-hsk5-02",
        "hsk_level": 5,
        "pattern": "之所以……，是因为……",
        "title_vi": "Nhấn mạnh kết quả trước, nguyên nhân sau",
        "explanation_vi": (
            "Cấu trúc văn viết trang trọng dùng để nêu kết quả đã biết ở vế 之所以, "
            "sau đó giải thích nguyên nhân cốt lõi ở vế 是因为."
        ),
        "example_zh": "他的学习效率之所以这么高，是因为善于运用间隔重复。",
        "example_pinyin": "Tā de xuéxí xiàolǜ zhīsuǒyǐ zhème gāo, shì yīnwèi shànyú yùnyòng jiàngé chóngfù.",
        "example_vi": "Hiệu suất học tập của anh ấy cao như vậy chính là bởi vì biết vận dụng lặp lại ngắt quãng.",
    },
    # ========================= HSK 6 =========================
    {
        "id": "gram-hsk6-01",
        "hsk_level": 6,
        "pattern": "与其……，不如……",
        "title_vi": "Câu lựa chọn so sánh (Thà... còn hơn...)",
        "explanation_vi": (
            "So sánh hai phương án để bỏ phương án nêu sau 与其 và đề xuất chọn "
            "phương án tốt hơn nêu sau 不如."
        ),
        "example_zh": "与其临时死记硬背，不如平时循序渐进地积累。",
        "example_pinyin": "Yǔqí línshí sǐjìyìngbèi, bùrú píngshí xúnxùjiànjìn de jīlěi.",
        "example_vi": "Thà hàng ngày tích lũy tuần tự từng bước còn hơn đến lúc thi mới học vẹt.",
    },
    {
        "id": "gram-hsk6-02",
        "hsk_level": 6,
        "pattern": "一方面……，另一方面……",
        "title_vi": "Phân tích song song hai khía cạnh",
        "explanation_vi": (
            "Dùng trong văn nghị luận và thuyết trình cao cấp để trình bày cân bằng "
            "hai mặt bổ sung hoặc đối lập của cùng một vấn đề."
        ),
        "example_zh": "制定战略时，一方面要洞察长期趋势，另一方面要兼顾当前执行。",
        "example_pinyin": "Zhìdìng zhànlüè shí, yìfāngmiàn yào dòngchá chángqī qūshì, lìngyìfāngmiàn yào jiāngù dāngqián zhíxíng.",
        "example_vi": "Khi hoạch định chiến lược, một mặt phải nhìn thấu xu hướng dài hạn, mặt khác cần đảm bảo khả năng thực thi hiện tại.",
    },
]

QUIZ_DATA: list[dict[str, Any]] = [
    # ========================= HSK 1 (5) =========================
    {
        "id": "quiz-hsk1-01",
        "hsk_level": 1,
        "vocab_id": "hsk1-01",
        "question_type": "meaning",
        "prompt_vi": "Từ 「你好」 (nǐ hǎo) có nghĩa tiếng Việt là gì?",
        "prompt_zh": "你好",
        "options": ["Tạm biệt", "Xin chào", "Cảm ơn", "Xin lỗi"],
        "correct_index": 1,
        "explanation_vi": "「你好」 (nǐ hǎo) là lời chào phổ biến nhất trong tiếng Trung, nghĩa là 'Xin chào'.",
    },
    {
        "id": "quiz-hsk1-02",
        "hsk_level": 1,
        "vocab_id": "hsk1-05",
        "question_type": "pinyin_tone",
        "prompt_vi": "Chọn phiên âm Pinyin đặt dấu thanh đúng cho từ 「水果」:",
        "prompt_zh": "水果",
        "options": ["shǔi guǒ", "shuǐ guǒ", "shuì guó", "shūi guǒ"],
        "correct_index": 1,
        "explanation_vi": "Theo quy tắc Pinyin, trong vần 'ui', dấu thanh luôn đặt trên chữ 'i' -> shuǐ guǒ.",
    },
    {
        "id": "quiz-hsk1-03",
        "hsk_level": 1,
        "vocab_id": "hsk1-03",
        "question_type": "context_fill",
        "prompt_vi": "Chọn từ thích hợp điền vào chỗ trống: 「我每天___一个小时汉语。」",
        "prompt_zh": "我每天___一个小时汉语。",
        "options": ["喝茶", "高兴", "学习", "明天"],
        "correct_index": 2,
        "explanation_vi": "「学习汉语」 nghĩa là 'học tiếng Trung', phù hợp ngữ cảnh câu.",
    },
    {
        "id": "quiz-hsk1-04",
        "hsk_level": 1,
        "vocab_id": "hsk1-02",
        "question_type": "pinyin_tone",
        "prompt_vi": "Thanh điệu chuẩn của từ 「谢谢」 là cặp thanh nào?",
        "prompt_zh": "谢谢",
        "options": ["Thanh 4 + Thanh 4", "Thanh 4 + Thanh nhẹ (5)", "Thanh 2 + Thanh 4", "Thanh 3 + Thanh nhẹ (5)"],
        "correct_index": 1,
        "explanation_vi": "「谢谢」 đọc là xièxie (thanh 4 + thanh nhẹ 5).",
    },
    {
        "id": "quiz-hsk1-05",
        "hsk_level": 1,
        "vocab_id": "hsk1-07",
        "question_type": "grammar",
        "prompt_vi": "Câu nào diễn đạt tự nhiên nhất nghĩa 'Hôm nay tôi rất vui'?",
        "prompt_zh": "Hôm nay tôi rất vui",
        "options": ["今天我是高兴。", "今天我很高兴。", "今天高兴我很。", "我今天是很高的。"],
        "correct_index": 1,
        "explanation_vi": "Trong câu vị ngữ tính từ tiếng Trung, dùng phó từ mức độ 很 trước tính từ 高兴, không dùng 是.",
    },
    # ========================= HSK 2 (5) =========================
    {
        "id": "quiz-hsk2-01",
        "hsk_level": 2,
        "vocab_id": "hsk2-01",
        "question_type": "pinyin_tone",
        "prompt_vi": "Chọn phiên âm Pinyin chuẩn xác cho từ 「旅游」 (du lịch):",
        "prompt_zh": "旅游",
        "options": ["lǔ yóu", "lǚ yóu", "lǜ yǒu", "lǚ yoú"],
        "correct_index": 1,
        "explanation_vi": "Âm tiết lǚ giữ nguyên dấu hai chấm trên ü, và trong vần 'ou' dấu thanh ưu tiên chữ 'o' -> lǚ yóu.",
    },
    {
        "id": "quiz-hsk2-02",
        "hsk_level": 2,
        "vocab_id": "hsk2-07",
        "question_type": "pinyin_tone",
        "prompt_vi": "Chọn cách đặt dấu thanh đúng cho từ 「休息」 (nghỉ ngơi):",
        "prompt_zh": "休息",
        "options": ["xīu xi", "xiū xi", "xiú xī", "xíu xi"],
        "correct_index": 1,
        "explanation_vi": "Trong vần 'iu', dấu thanh luôn đặt trên nguyên âm 'u' -> xiū xi.",
    },
    {
        "id": "quiz-hsk2-03",
        "hsk_level": 2,
        "vocab_id": "hsk2-09",
        "question_type": "grammar",
        "prompt_vi": "Điền từ nối phù hợp: 「___下大雨，所以我们没去公园。」",
        "prompt_zh": "___下大雨，所以我们没去公园。",
        "options": ["因为", "希望", "准备", "帮助"],
        "correct_index": 0,
        "explanation_vi": "Cấu trúc nguyên nhân - kết quả chuẩn: 因为……，所以…… (Bởi vì... cho nên...).",
    },
    {
        "id": "quiz-hsk2-04",
        "hsk_level": 2,
        "vocab_id": "hsk2-05",
        "question_type": "context_fill",
        "prompt_vi": "Hoàn thành câu so sánh: 「这家店的苹果比那家___得多。」",
        "prompt_zh": "这家店的苹果比那家___得多。",
        "options": ["知道", "便宜", "问题", "介绍"],
        "correct_index": 1,
        "explanation_vi": "「便宜」 (piányi - rẻ) là tính từ phù hợp cấu trúc so sánh A 比 B + Tính từ + 得多.",
    },
    {
        "id": "quiz-hsk2-05",
        "hsk_level": 2,
        "vocab_id": "hsk2-06",
        "question_type": "meaning",
        "prompt_vi": "Từ 「介绍」 trong câu 「请介绍一下自己」 có nghĩa là gì?",
        "prompt_zh": "请介绍一下自己",
        "options": ["Chuẩn bị", "Giúp đỡ", "Giới thiệu", "Hy vọng"],
        "correct_index": 2,
        "explanation_vi": "「介绍一下自己」 nghĩa là 'giới thiệu một chút về bản thân'.",
    },
    # ========================= HSK 3 (5) =========================
    {
        "id": "quiz-hsk3-01",
        "hsk_level": 3,
        "vocab_id": "hsk3-05",
        "question_type": "pinyin_tone",
        "prompt_vi": "Chọn phiên âm Pinyin chuẩn (NFC) cho từ 「绿色」:",
        "prompt_zh": "绿色",
        "options": ["lù sè", "lǜ sè", "lǚ sè", "lv4 se4"],
        "correct_index": 1,
        "explanation_vi": "Chữ 绿 có vần 'ü' thanh 4 -> lǜ sè (màu xanh lá cây).",
    },
    {
        "id": "quiz-hsk3-02",
        "hsk_level": 3,
        "vocab_id": "hsk3-02",
        "question_type": "pinyin_tone",
        "prompt_vi": "Từ 「最近」 (gần đây) được ghi Pinyin đúng là:",
        "prompt_zh": "最近",
        "options": ["zùi jìn", "zuì jìn", "zuí jǐn", "zuì jīn"],
        "correct_index": 1,
        "explanation_vi": "Vần 'ui' đặt dấu thanh trên chữ 'i', cả hai âm tiết đều mang thanh 4 -> zuì jìn.",
    },
    {
        "id": "quiz-hsk3-03",
        "hsk_level": 3,
        "vocab_id": "hsk3-01",
        "question_type": "context_fill",
        "prompt_vi": "Điền từ thích hợp: 「他已经___了北京的冬天。」",
        "prompt_zh": "他已经___了北京的冬天。",
        "options": ["环境", "地方", "习惯", "绿色"],
        "correct_index": 2,
        "explanation_vi": "「习惯」 khi làm động từ có nghĩa là 'quen với (điều gì đó)'.",
    },
    {
        "id": "quiz-hsk3-04",
        "hsk_level": 3,
        "vocab_id": "hsk3-06",
        "question_type": "meaning",
        "prompt_vi": "Cụm từ 「提高记忆力」 có nghĩa là gì?",
        "prompt_zh": "提高记忆力",
        "options": ["Ảnh hưởng trí nhớ", "Nâng cao trí nhớ", "Lo lắng về trí nhớ", "Quyết định ghi nhớ"],
        "correct_index": 1,
        "explanation_vi": "「提高」 (tígāo) nghĩa là nâng cao, cải thiện.",
    },
    {
        "id": "quiz-hsk3-05",
        "hsk_level": 3,
        "vocab_id": "hsk3-07",
        "question_type": "grammar",
        "prompt_vi": "Câu nào sử dụng đúng cấu trúc 「越来越」?",
        "prompt_zh": "越来越",
        "options": [
            "这里的环境越来越很好。",
            "这里的环境越来越好了。",
            "这里越来越环境好了。",
            "这里的环境很越来越好。",
        ],
        "correct_index": 1,
        "explanation_vi": "Không dùng phó từ mức độ 很 cùng với 越来越; cấu trúc đúng là S + 越来越 + Tính từ + 了.",
    },
    # ========================= HSK 4 (5) =========================
    {
        "id": "quiz-hsk4-01",
        "hsk_level": 4,
        "vocab_id": "hsk4-02",
        "question_type": "pinyin_tone",
        "prompt_vi": "Chọn phiên âm Pinyin chuẩn cho từ 「流利」 (lưu loát):",
        "prompt_zh": "流利",
        "options": ["líu lì", "liú lì", "liū lì", "liǔ lí"],
        "correct_index": 1,
        "explanation_vi": "Theo quy tắc 'iu -> u', dấu thanh 2 đặt trên chữ 'u' -> liú lì.",
    },
    {
        "id": "quiz-hsk4-02",
        "hsk_level": 4,
        "vocab_id": "hsk4-03",
        "question_type": "context_fill",
        "prompt_vi": "Chọn từ thích hợp điền vào chỗ trống: 「我们要珍惜这次宝贵的___。」",
        "prompt_zh": "我们要珍惜这次宝贵的___。",
        "options": ["耐心", "流利", "机会", "适应"],
        "correct_index": 2,
        "explanation_vi": "「珍惜机会」 (trân trọng cơ hội) là kết hợp danh-động từ chuẩn xác.",
    },
    {
        "id": "quiz-hsk4-03",
        "hsk_level": 4,
        "vocab_id": "hsk4-01",
        "question_type": "grammar",
        "prompt_vi": "Hoàn thành câu điều kiện đủ: 「___坚持每天练习，你的汉语___一定会进步。」",
        "prompt_zh": "___坚持每天练习，你的汉语___一定会进步。",
        "options": ["只要……就……", "因为……而且……", "不仅……就……", "虽然……所以……"],
        "correct_index": 0,
        "explanation_vi": "「只要……，就……」 diễn tả điều kiện đủ: 'Chỉ cần... thì...'.",
    },
    {
        "id": "quiz-hsk4-04",
        "hsk_level": 4,
        "vocab_id": "hsk4-10",
        "question_type": "grammar",
        "prompt_vi": "Cấu trúc trong câu 「他不仅成绩优秀，而且乐于助人」 biểu thị quan hệ gì?",
        "prompt_zh": "他不仅成绩优秀，而且乐于助人。",
        "options": ["Quan hệ chuyển ngoặt", "Quan hệ tăng tiến", "Quan hệ lựa chọn", "Quan hệ giả thiết"],
        "correct_index": 1,
        "explanation_vi": "「不仅……，而且……」 (không những... mà còn...) là câu phức quan hệ tăng tiến.",
    },
    {
        "id": "quiz-hsk4-05",
        "hsk_level": 4,
        "vocab_id": "hsk4-05",
        "question_type": "meaning",
        "prompt_vi": "Từ 「负责」 trong câu 「他对每个项目都很负责」 mang nghĩa nào?",
        "prompt_zh": "他对每个项目都很负责",
        "options": ["Kinh nghiệm phong phú", "Rất có trách nhiệm", "Rất thích nghi", "Rất khích lệ"],
        "correct_index": 1,
        "explanation_vi": "Trong cấu trúc 对……很负责, từ 负责 làm tính từ mang nghĩa 'rất có trách nhiệm'.",
    },
    # ========================= HSK 5 (5) =========================
    {
        "id": "quiz-hsk5-01",
        "hsk_level": 5,
        "vocab_id": "hsk5-03",
        "question_type": "pinyin_tone",
        "prompt_vi": "Chọn phiên âm đúng quy tắc đặt dấu thanh cho từ 「追求」:",
        "prompt_zh": "追求",
        "options": ["zhūi qíu", "zhuī qiú", "zhuī qíu", "zhūi qiú"],
        "correct_index": 1,
        "explanation_vi": "Áp dụng đồng thời quy tắc 'ui -> i' (zhuī) và 'iu -> u' (qiú) -> zhuī qiú.",
    },
    {
        "id": "quiz-hsk5-02",
        "hsk_level": 5,
        "vocab_id": "hsk5-02",
        "question_type": "context_fill",
        "prompt_vi": "Điền từ chuẩn xác nhất: 「间隔重复法可以大幅提高背单词的___。」",
        "prompt_zh": "间隔重复法可以大幅提高背单词的___。",
        "options": ["效率", "领域", "平衡", "启发"],
        "correct_index": 0,
        "explanation_vi": "「提高效率」 (nâng cao hiệu suất) phù hợp nhất với phương pháp ôn tập ngắt quãng.",
    },
    {
        "id": "quiz-hsk5-03",
        "hsk_level": 5,
        "vocab_id": "hsk5-04",
        "question_type": "grammar",
        "prompt_vi": "Điền cặp liên từ nhượng bộ phù hợp: 「___遇到再大的困难，我们___能克服。」",
        "prompt_zh": "___遇到再大的困难，我们___能克服。",
        "options": ["即使……也……", "之所以……是因为……", "与其……不如……", "既然……就……"],
        "correct_index": 0,
        "explanation_vi": "「即使……，也……」 (cho dù... cũng...) diễn tả giả thiết nhượng bộ.",
    },
    {
        "id": "quiz-hsk5-04",
        "hsk_level": 5,
        "vocab_id": "hsk5-06",
        "question_type": "meaning",
        "prompt_vi": "Cụm từ 「充分发挥优势」 có nghĩa tiếng Việt là gì?",
        "prompt_zh": "充分发挥优势",
        "options": ["Tổng hợp ưu thế", "Phát huy tối đa ưu thế", "Khắc phục ưu thế", "Cân bằng ưu thế"],
        "correct_index": 1,
        "explanation_vi": "「发挥」 (fāhuī) nghĩa là phát huy; 「充分」 nghĩa là đầy đủ, tối đa.",
    },
    {
        "id": "quiz-hsk5-05",
        "hsk_level": 5,
        "vocab_id": "hsk5-10",
        "question_type": "context_fill",
        "prompt_vi": "Chọn động từ thích hợp: 「细节往往最能___一个产品的专业水准。」",
        "prompt_zh": "细节往往最能___一个产品的专业水准。",
        "options": ["克服", "追求", "体现", "平衡"],
        "correct_index": 2,
        "explanation_vi": "「体现水准」 (thể hiện trình độ/đẳng cấp) là kết hợp tự nhiên nhất.",
    },
    # ========================= HSK 6 (5) =========================
    {
        "id": "quiz-hsk6-01",
        "hsk_level": 6,
        "vocab_id": "hsk6-01",
        "question_type": "pinyin_tone",
        "prompt_vi": "Chọn phiên âm Pinyin chuẩn (NFC) cho từ 「战略」:",
        "prompt_zh": "战略",
        "options": ["zhàn luè", "zhàn lüè", "zhàn lǜe", "zhǎn lüè"],
        "correct_index": 1,
        "explanation_vi": "Âm tiết lve4 chuyển 'v' thành 'ü' và theo thứ tự ưu tiên a > o > e, dấu thanh đặt lên 'e' -> zhàn lüè.",
    },
    {
        "id": "quiz-hsk6-02",
        "hsk_level": 6,
        "vocab_id": "hsk6-04",
        "question_type": "context_fill",
        "prompt_vi": "Chọn từ thích hợp điền vào chỗ trống: 「如何突破听力___是高阶学习者的常见课题。」",
        "prompt_zh": "如何突破听力___是高阶学习者的常见课题。",
        "options": ["战略", "瓶颈", "统筹", "斟酌"],
        "correct_index": 1,
        "explanation_vi": "「突破瓶颈」 (đột phá nút thắt cổ chai) là cụm từ cố định chuẩn xác nhất.",
    },
    {
        "id": "quiz-hsk6-03",
        "hsk_level": 6,
        "vocab_id": "hsk6-07",
        "question_type": "grammar",
        "prompt_vi": "Điền cặp liên từ thích hợp: 「___临时死记硬背，___平时循序渐进地积累。」",
        "prompt_zh": "___临时死记硬背，___平时循序渐进地积累。",
        "options": ["与其……不如……", "即使……也……", "因为……所以……", "只要……就……"],
        "correct_index": 0,
        "explanation_vi": "「与其A，不如B」 (thà B còn hơn A) dùng để bác bỏ phương án học vẹt và khuyên tích lũy từng bước.",
    },
    {
        "id": "quiz-hsk6-04",
        "hsk_level": 6,
        "vocab_id": "hsk6-03",
        "question_type": "meaning",
        "prompt_vi": "Thành ngữ 「潜移默化」 có nghĩa là gì?",
        "prompt_zh": "潜移默化",
        "options": [
            "Tiến bộ tuần tự từng bước rõ ràng",
            "Ảnh hưởng và thay đổi dần dần một cách tự nhiên, không nhận ra",
            "Cân nhắc kỹ lưỡng trước khi quyết định",
            "Gắn kết sức mạnh của tập thể",
        ],
        "correct_index": 1,
        "explanation_vi": "「潜移默化」 (qiányímòhuà) chỉ sự tác động âm thầm, thấm nhuần tự nhiên theo thời gian.",
    },
    {
        "id": "quiz-hsk6-05",
        "hsk_level": 6,
        "vocab_id": "hsk6-10",
        "question_type": "context_fill",
        "prompt_vi": "Điền động từ thích hợp: 「设计课程时要___趣味性与学术严谨性。」",
        "prompt_zh": "设计课程时要___趣味性与学术严谨性。",
        "options": ["阐述", "洞察", "兼顾", "凝聚"],
        "correct_index": 2,
        "explanation_vi": "「兼顾」 (jiāngù) dùng khi cần đảm bảo đồng thời hai khía cạnh song song.",
    },
]

VOCAB_BY_ID: dict[str, dict[str, Any]] = {item["id"]: item for item in VOCAB_DATA}
GRAMMAR_BY_ID: dict[str, dict[str, Any]] = {item["id"]: item for item in GRAMMAR_DATA}
QUIZ_BY_ID: dict[str, dict[str, Any]] = {item["id"]: item for item in QUIZ_DATA}
