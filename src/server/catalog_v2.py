"""HSK Master v2.0 — Real 7,419-Word Dual-Standard (HSK 3.0 & 2.0) Catalog,
2,639-Character MakeMeAHanzi SVG Stroke Loader, Official CTI Blueprints,
Adaptive Placement Diagnostic, and Personalized Exam Study Plan Engine.
"""

from __future__ import annotations

import gzip
import json
import math
from datetime import UTC, date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from .curriculum_data import VOCAB_DATA as LEGACY_CURATED_VOCAB

DATA_DIR = Path(__file__).resolve().parent / "data"
CATALOG_GZ = DATA_DIR / "hsk_catalog_v2.json.gz"
STROKES_GZ = DATA_DIR / "hanzi_strokes_v2.json.gz"
VI_ENRICHED_JSON = DATA_DIR / "hsk_vi_enriched.json"

# Official CTI Exam Blueprints (HSK 3.0 effective Dec 13, 2026 & HSK 2.0 transition standard)
OFFICIAL_EXAM_BLUEPRINTS: dict[str, dict[int, dict[str, Any]]] = {
    "hsk30": {
        1: {
            "standard": "hsk30",
            "level": 1,
            "title": "HSK 1 (Chuẩn HSK 3.0 Mới)",
            "vocab_target": 300,
            "show_pinyin": True,
            "max_audio_replays": 2,
            "duration_minutes": 35,
            "total_questions": 40,
            "max_score": 200,
            "pass_score": 120,
            "has_writing": False,
            "mandatory_speaking": False,
            "sections": [
                {"key": "listening", "label": "Nghe hiểu (听力)", "questions": 20, "minutes": 15, "parts": ["Nghe chọn Đúng/Sai", "Nghe câu chọn tranh", "Nghe hội thoại ngắn", "Nghe hỏi đáp"], "max_score": 100},
                {"key": "reading", "label": "Đọc hiểu (阅读)", "questions": 20, "minutes": 20, "parts": ["Đọc từ chọn tranh", "Đọc câu ghép tranh", "Ghép câu hỏi–trả lời", "Điền từ vào chỗ trống"], "max_score": 100},
            ],
        },
        2: {
            "standard": "hsk30",
            "level": 2,
            "title": "HSK 2 (Chuẩn HSK 3.0 Mới — Có Viết)",
            "vocab_target": 500,
            "show_pinyin": True,
            "max_audio_replays": 2,
            "duration_minutes": 55,
            "total_questions": 60,
            "max_score": 300,
            "pass_score": 180,
            "has_writing": True,
            "mandatory_speaking": False,
            "sections": [
                {"key": "listening", "label": "Nghe hiểu (听力)", "questions": 25, "minutes": 20, "parts": ["Nghe Đúng/Sai", "Hội thoại ngắn", "Hội thoại dài"], "max_score": 100},
                {"key": "reading", "label": "Đọc hiểu (阅读)", "questions": 25, "minutes": 25, "parts": ["Ghép câu–tranh", "Điền từ", "Đúng/Sai theo câu", "Ghép đối thoại"], "max_score": 100},
                {"key": "writing", "label": "Viết (书写 — Mới ở HSK 3.0)", "questions": 10, "minutes": 10, "parts": ["5 câu chọn thành phần/bộ thủ chữ Hán", "5 câu viết chữ Hán từ Pinyin"], "max_score": 100},
            ],
        },
        3: {
            "standard": "hsk30",
            "level": 3,
            "title": "HSK 3 (Chuẩn HSK 3.0 Mới + HSK Speaking 3)",
            "vocab_target": 1000,
            "show_pinyin": False,
            "max_audio_replays": 2,
            "duration_minutes": 78,
            "total_questions": 70,
            "max_score": 300,
            "pass_score": 180,
            "has_writing": True,
            "mandatory_speaking": True,
            "sections": [
                {"key": "listening", "label": "Nghe hiểu (听力)", "questions": 30, "minutes": 28, "parts": ["Nghe chọn tranh/ngữ cảnh", "Nghe Đúng/Sai", "Hội thoại chọn đáp án"], "max_score": 100},
                {"key": "reading", "label": "Đọc hiểu (阅读)", "questions": 30, "minutes": 30, "parts": ["Ghép ngữ cảnh", "Điền từ thích hợp", "Đọc đoạn ngắn chọn ý"], "max_score": 100},
                {"key": "writing", "label": "Viết (书写)", "questions": 10, "minutes": 20, "parts": ["5 câu điền chữ Hán từ Pinyin", "5 câu đặt câu với từ cho sẵn"], "max_score": 100},
            ],
        },
        4: {
            "standard": "hsk30",
            "level": 4,
            "title": "HSK 4 (Chuẩn HSK 3.0 — Nghe 1 Lần + Đoạn 80 Chữ)",
            "vocab_target": 2000,
            "show_pinyin": False,
            "max_audio_replays": 1,
            "duration_minutes": 80,
            "total_questions": 70,
            "max_score": 300,
            "pass_score": 180,
            "has_writing": True,
            "mandatory_speaking": True,
            "sections": [
                {"key": "listening", "label": "Nghe hiểu (听力 — Phát 1 lần)", "questions": 32, "minutes": 25, "parts": ["Hội thoại 2 lượt (14 câu)", "Đoạn hội thoại & độc thoại (18 câu)"], "max_score": 100},
                {"key": "reading", "label": "Đọc hiểu (阅读)", "questions": 32, "minutes": 30, "parts": ["Điền từ (10 câu)", "Sắp xếp trật tự câu (15 câu)", "Đọc hiểu đoạn văn (7 câu)"], "max_score": 100},
                {"key": "writing", "label": "Viết (书写)", "questions": 6, "minutes": 25, "parts": ["5 câu đặt câu theo tranh & từ khóa", "1 đoạn văn tối thiểu 80 chữ Hán"], "max_score": 100},
            ],
        },
        5: {
            "standard": "hsk30",
            "level": 5,
            "title": "HSK 5 (Chuẩn HSK 3.0 — Truyện 4 Tranh + Luận 200 Chữ)",
            "vocab_target": 3600,
            "show_pinyin": False,
            "max_audio_replays": 1,
            "duration_minutes": 105,
            "total_questions": 72,
            "max_score": 300,
            "pass_score": 180,
            "has_writing": True,
            "mandatory_speaking": True,
            "sections": [
                {"key": "listening", "label": "Nghe hiểu (听力 — Phát 1 lần)", "questions": 35, "minutes": 30, "parts": ["Hội thoại ngắn (19 câu)", "Hội thoại dài & bài giảng (16 câu)"], "max_score": 100},
                {"key": "reading", "label": "Đọc hiểu (阅读)", "questions": 35, "minutes": 35, "parts": ["Điền từ vào đoạn (10 câu)", "Tìm ý chính (10 câu)", "Đọc hiểu sâu (15 câu)"], "max_score": 100},
                {"key": "writing", "label": "Viết (书写)", "questions": 2, "minutes": 40, "parts": ["Kể chuyện theo 4 tranh (≥ 100 chữ)", "Bài luận theo chủ đề (≥ 200 chữ)"], "max_score": 100},
            ],
        },
        6: {
            "standard": "hsk30",
            "level": 6,
            "title": "HSK 6 (Chuẩn HSK 3.0 — Văn Bản Ứng Dụng + Nghị Luận 300 Chữ)",
            "vocab_target": 5400,
            "show_pinyin": False,
            "max_audio_replays": 1,
            "duration_minutes": 120,
            "total_questions": 82,
            "max_score": 300,
            "pass_score": 180,
            "has_writing": True,
            "mandatory_speaking": True,
            "sections": [
                {"key": "listening", "label": "Nghe hiểu (听力 — Phát 1 lần)", "questions": 40, "minutes": 35, "parts": ["Đoạn tin ngắn (8 câu)", "Phỏng vấn (20 câu)", "Bài phát biểu dài (12 câu)"], "max_score": 100},
                {"key": "reading", "label": "Đọc hiểu (阅读)", "questions": 40, "minutes": 40, "parts": ["Tìm câu sai ngữ pháp 病句 (10 câu)", "Điền từ học thuật (10 câu)", "Đọc hiểu chuyên sâu (20 câu)"], "max_score": 100},
                {"key": "writing", "label": "Viết (书写)", "questions": 2, "minutes": 45, "parts": ["Văn bản ứng dụng thực tế (≥ 150 chữ)", "Bài nghị luận phân tích (≥ 300 chữ)"], "max_score": 100},
            ],
        },
    },
    "hsk20": {
        1: {
            "standard": "hsk20",
            "level": 1,
            "title": "HSK 1 (Chuẩn HSK 2.0 Chuyển Tiếp)",
            "vocab_target": 150,
            "show_pinyin": True,
            "max_audio_replays": 2,
            "duration_minutes": 40,
            "total_questions": 40,
            "max_score": 200,
            "pass_score": 120,
            "has_writing": False,
            "mandatory_speaking": False,
            "sections": [
                {"key": "listening", "label": "Nghe hiểu (听力)", "questions": 20, "minutes": 15, "parts": ["4 phần × 5 câu (phát 2 lần)"], "max_score": 100},
                {"key": "reading", "label": "Đọc hiểu (阅读)", "questions": 20, "minutes": 17, "parts": ["4 phần × 5 câu (kèm Pinyin)"], "max_score": 100},
            ],
        },
        2: {
            "standard": "hsk20",
            "level": 2,
            "title": "HSK 2 (Chuẩn HSK 2.0 — Không Viết)",
            "vocab_target": 300,
            "show_pinyin": True,
            "max_audio_replays": 2,
            "duration_minutes": 55,
            "total_questions": 60,
            "max_score": 200,
            "pass_score": 120,
            "has_writing": False,
            "mandatory_speaking": False,
            "sections": [
                {"key": "listening", "label": "Nghe hiểu (听力)", "questions": 35, "minutes": 25, "parts": ["4 phần (phát 2 lần)"], "max_score": 100},
                {"key": "reading", "label": "Đọc hiểu (阅读)", "questions": 25, "minutes": 22, "parts": ["4 phần (kèm Pinyin)"], "max_score": 100},
            ],
        },
        3: {
            "standard": "hsk20",
            "level": 3,
            "title": "HSK 3 (Chuẩn HSK 2.0 + HSKK Sơ Cấp)",
            "vocab_target": 600,
            "show_pinyin": False,
            "max_audio_replays": 2,
            "duration_minutes": 90,
            "total_questions": 80,
            "max_score": 300,
            "pass_score": 180,
            "has_writing": True,
            "mandatory_speaking": True,
            "sections": [
                {"key": "listening", "label": "Nghe hiểu (听力)", "questions": 40, "minutes": 35, "parts": ["4 phần × 10 câu (phát 2 lần)"], "max_score": 100},
                {"key": "reading", "label": "Đọc hiểu (阅读)", "questions": 30, "minutes": 30, "parts": ["3 phần × 10 câu"], "max_score": 100},
                {"key": "writing", "label": "Viết (书写)", "questions": 10, "minutes": 15, "parts": ["5 câu sắp xếp từ thành câu", "5 câu điền chữ Hán từ Pinyin"], "max_score": 100},
            ],
        },
        4: {
            "standard": "hsk20",
            "level": 4,
            "title": "HSK 4 (Chuẩn HSK 2.0 + HSKK Trung Cấp)",
            "vocab_target": 1200,
            "show_pinyin": False,
            "max_audio_replays": 1,
            "duration_minutes": 105,
            "total_questions": 100,
            "max_score": 300,
            "pass_score": 180,
            "has_writing": True,
            "mandatory_speaking": True,
            "sections": [
                {"key": "listening", "label": "Nghe hiểu (听力 — Phát 1 lần)", "questions": 45, "minutes": 30, "parts": ["Đúng/Sai + Hội thoại ngắn + Hội thoại dài"], "max_score": 100},
                {"key": "reading", "label": "Đọc hiểu (阅读)", "questions": 40, "minutes": 40, "parts": ["Điền từ + Sắp xếp câu + Đọc hiểu"], "max_score": 100},
                {"key": "writing", "label": "Viết (书写)", "questions": 15, "minutes": 25, "parts": ["10 câu sắp xếp từ", "5 câu đặt câu theo tranh & từ"], "max_score": 100},
            ],
        },
        5: {
            "standard": "hsk20",
            "level": 5,
            "title": "HSK 5 (Chuẩn HSK 2.0 + HSKK Cao Cấp)",
            "vocab_target": 2500,
            "show_pinyin": False,
            "max_audio_replays": 1,
            "duration_minutes": 125,
            "total_questions": 100,
            "max_score": 300,
            "pass_score": 180,
            "has_writing": True,
            "mandatory_speaking": True,
            "sections": [
                {"key": "listening", "label": "Nghe hiểu (听力 — Phát 1 lần)", "questions": 45, "minutes": 30, "parts": ["Hội thoại ngắn + Đoạn dài"], "max_score": 100},
                {"key": "reading", "label": "Đọc hiểu (阅读)", "questions": 45, "minutes": 45, "parts": ["Điền từ + Đoạn ngắn + Bài đọc dài"], "max_score": 100},
                {"key": "writing", "label": "Viết (书写)", "questions": 10, "minutes": 40, "parts": ["8 câu sắp xếp từ", "1 đoạn 80 chữ từ 5 từ khóa + 1 đoạn 80 chữ theo tranh"], "max_score": 100},
            ],
        },
        6: {
            "standard": "hsk20",
            "level": 6,
            "title": "HSK 6 (Chuẩn HSK 2.0 — Tóm Tắt 缩写 1000→400 Chữ)",
            "vocab_target": 5000,
            "show_pinyin": False,
            "max_audio_replays": 1,
            "duration_minutes": 135,
            "total_questions": 101,
            "max_score": 300,
            "pass_score": 180,
            "has_writing": True,
            "mandatory_speaking": True,
            "sections": [
                {"key": "listening", "label": "Nghe hiểu (听力 — Phát 1 lần)", "questions": 50, "minutes": 35, "parts": ["Đoạn tin + Phỏng vấn + Bài nói dài"], "max_score": 100},
                {"key": "reading", "label": "Đọc hiểu (阅读)", "questions": 50, "minutes": 50, "parts": ["Tìm câu sai 病句 + Điền từ + Điền câu + Đọc dài"], "max_score": 100},
                {"key": "writing", "label": "Viết tóm tắt (缩写)", "questions": 1, "minutes": 45, "parts": ["Đọc 1.000 chữ trong 10p → ẩn văn bản → tóm tắt ~400 chữ trong 35p"], "max_score": 100},
            ],
        },
    },
}

OFFICIAL_SPEAKING_BLUEPRINTS: dict[int, dict[str, Any]] = {
    3: {
        "level": 3,
        "title": "HSK Speaking 3 / HSKK Sơ Cấp",
        "duration_minutes": 15,
        "prep_minutes": 6,
        "max_score": 100,
        "pass_score": 60,
        "parts": [
            {"part": 1, "type": "listen_repeat", "label": "听后重复 — Nghe và lặp lại", "count": 8, "prep_sec": 0, "speak_sec": 12},
            {"part": 2, "type": "picture_desc", "label": "看图说话 — Miêu tả tình huống/tranh", "count": 5, "prep_sec": 30, "speak_sec": 45},
            {"part": 3, "type": "answer_question", "label": "回答问题 — Trả lời câu hỏi mở (≥5 câu)", "count": 2, "prep_sec": 60, "speak_sec": 90},
        ],
    },
    4: {
        "level": 4,
        "title": "HSK Speaking 4 / HSKK Trung Cấp",
        "duration_minutes": 20,
        "prep_minutes": 10,
        "max_score": 100,
        "pass_score": 60,
        "parts": [
            {"part": 1, "type": "listen_retell", "label": "听后复述 — Nghe đoạn ngắn và kể lại", "count": 2, "prep_sec": 20, "speak_sec": 60},
            {"part": 2, "type": "picture_desc", "label": "看图说话 — Nói 1 đoạn mạch lạc theo tranh", "count": 1, "prep_sec": 120, "speak_sec": 120},
            {"part": 3, "type": "answer_question", "label": "回答问题 — Trình bày quan điểm", "count": 2, "prep_sec": 120, "speak_sec": 120},
        ],
    },
    5: {
        "level": 5,
        "title": "HSK Speaking 5 / HSKK Cao Cấp (Bậc 5)",
        "duration_minutes": 23,
        "prep_minutes": 10,
        "max_score": 100,
        "pass_score": 60,
        "parts": [
            {"part": 1, "type": "listen_retell", "label": "听后复述 — Nghe đoạn văn và tóm thuật", "count": 2, "prep_sec": 30, "speak_sec": 90},
            {"part": 2, "type": "picture_desc", "label": "看图说话 — Phân tích tình huống xã hội qua tranh", "count": 1, "prep_sec": 120, "speak_sec": 120},
            {"part": 3, "type": "answer_question", "label": "回答问题 — Lập luận 2 chiều có dẫn chứng", "count": 2, "prep_sec": 150, "speak_sec": 150},
        ],
    },
    6: {
        "level": 6,
        "title": "HSK Speaking 6 / HSKK Cao Cấp (Bậc 6)",
        "duration_minutes": 23,
        "prep_minutes": 10,
        "max_score": 100,
        "pass_score": 60,
        "parts": [
            {"part": 1, "type": "listen_retell", "label": "听后复述 — Nghe bài bình luận & tường thuật học thuật", "count": 2, "prep_sec": 30, "speak_sec": 120},
            {"part": 2, "type": "picture_desc", "label": "看图说话 — Bình luận sâu hiện tượng xã hội", "count": 1, "prep_sec": 120, "speak_sec": 150},
            {"part": 3, "type": "answer_question", "label": "回答问题 — Biện luận chuyên sâu chuẩn HSK 6", "count": 2, "prep_sec": 180, "speak_sec": 150},
        ],
    },
}

# Calibrated 12-item Placement Diagnostic spanning HSK 1 -> HSK 6 (2 items/level)
PLACEMENT_DIAGNOSTIC_ITEMS: list[dict[str, Any]] = [
    {
        "id": "PL-1A",
        "level": 1,
        "skill": "listening",
        "prompt_vi": "HSK 1 · Nghe/Pinyin: Nghĩa của câu 「我现在去学校学习汉语。」 là gì?",
        "prompt_zh": "我现在去学校学习汉语。",
        "pinyin": "Wǒ xiànzài qù xuéxiào xuéxí Hànyǔ.",
        "options": ["Bây giờ tôi đến trường học tiếng Hán.", "Hôm qua tôi ở nhà đọc sách.", "Ngày mai tôi đi Bắc Kinh du lịch.", "Tôi rất thích uống trà Trung Quốc."],
        "correct_index": 0,
        "explanation_vi": "现在 (hiện tại) + 去学校 (đến trường) + 学习汉语 (học tiếng Hán).",
    },
    {
        "id": "PL-1B",
        "level": 1,
        "skill": "reading",
        "prompt_vi": "HSK 1 · Từ vựng: Chọn lượng từ đúng điền vào chỗ trống: 「我买了三___苹果。」",
        "prompt_zh": "我买了三___苹果。",
        "pinyin": "Wǒ mǎi le sān ___ píngguǒ.",
        "options": ["个 (gè)", "本 (běn)", "条 (tiáo)", "张 (zhāng)"],
        "correct_index": 0,
        "explanation_vi": "个 (cá) dùng cho trái cây thông thường như 苹果 (táo); 本 dùng cho sách.",
    },
    {
        "id": "PL-2A",
        "level": 2,
        "skill": "reading",
        "prompt_vi": "HSK 2 · Ngữ pháp so sánh: Câu nào diễn đạt đúng 'Hôm nay lạnh hơn hôm qua một chút'?",
        "prompt_zh": "Chọn câu chuẩn cấu trúc 比 (bǐ):",
        "pinyin": "Chú ý vị trí 比较 / 一点儿 trong câu so sánh.",
        "options": ["今天比昨天冷一点儿。", "今天比昨天很冷一点儿。", "今天冷比昨天一点儿。", "昨天比今天冷一点儿。"],
        "correct_index": 0,
        "explanation_vi": "Cấu trúc A + 比 + B + Tính từ + 一点儿 (tuyệt đối KHÔNG dùng 很 trong câu 比).",
    },
    {
        "id": "PL-2B",
        "level": 2,
        "skill": "writing",
        "prompt_vi": "HSK 2 (HSK 3.0 Viết mới) · Chữ Hán: Chọn chữ Hán ứng với Pinyin 「zhǔnbèi」 (chuẩn bị):",
        "prompt_zh": "我已经 zhǔnbèi 好参加考试了。",
        "pinyin": "Wǒ yǐjīng zhǔnbèi hǎo cānjiā kǎoshì le.",
        "options": ["准备", "准被", "住备", "专备"],
        "correct_index": 0,
        "explanation_vi": "准备 (CHUẨN BỊ): bộ 冫 (băng) + 隹, và 备 (bị).",
    },
    {
        "id": "PL-3A",
        "level": 3,
        "skill": "reading",
        "prompt_vi": "HSK 3 · Câu chữ 把 (bǎ): Chọn câu sắp xếp đúng thứ tự ngữ pháp:",
        "prompt_zh": "我 / 作业 / 把 / 写完了 / 今天的",
        "pinyin": "",
        "options": ["我把今天的作业写完了。", "我今天的作业把写完了。", "把今天的作业我写完了。", "我写完了把今天的作业。"],
        "correct_index": 0,
        "explanation_vi": "Cấu trúc câu chữ 把: Chủ ngữ + 把 + Tân ngữ xác định + Động từ + Thành phần khác (完 + 了).",
    },
    {
        "id": "PL-3B",
        "level": 3,
        "skill": "listening",
        "prompt_vi": "HSK 3 · Hội thoại: A: 「你为什么迟到了？」 B: 「路上太堵车了，我差点儿没赶上会议。」 → B có kịp dự họp không?",
        "prompt_zh": "路上太堵车了，我差点儿没赶上会议。",
        "pinyin": "",
        "options": ["Kịp dự họp (suýt nữa thì trễ).", "Không kịp dự họp.", "Cuộc họp đã bị hủy.", "B không đi làm hôm nay."],
        "correct_index": 0,
        "explanation_vi": "差点儿没 + động từ tích cực (赶上 - kịp) mang nghĩa 'suýt nữa không kịp' = thực tế ĐÃ KỊP.",
    },
    {
        "id": "PL-4A",
        "level": 4,
        "skill": "reading",
        "prompt_vi": "HSK 4 · Phân biệt từ đồng nghĩa: 「这次实习让我积累了很多宝贵的___。」",
        "prompt_zh": "这次实习让我积累了很多宝贵的___。",
        "pinyin": "",
        "options": ["经验 (kinh nghiệm thực tiễn)", "经历 (trải nghiệm đã qua)", "经过 (quá trình)", "经常 (thường xuyên)"],
        "correct_index": 0,
        "explanation_vi": "积累 (tích lũy) luôn đi kèm 经验 (KINH NGHIỆM rút ra); 经历 (KINH LỊCH) dùng cho sự việc từng trải qua.",
    },
    {
        "id": "PL-4B",
        "level": 4,
        "skill": "writing",
        "prompt_vi": "HSK 4 · Liên từ: 「___遇到再大的困难，我们___不应该轻易放弃。」",
        "prompt_zh": "___遇到再大的困难，我们___不应该轻易放弃。",
        "pinyin": "",
        "options": ["无论……都……", "因为……所以……", "虽然……但是……", "不但……而且……"],
        "correct_index": 0,
        "explanation_vi": "无论 (VÔ LUẬN - bất kể) đi cặp với 都/也 để chỉ điều kiện không thay đổi kết quả.",
    },
    {
        "id": "PL-5A",
        "level": 5,
        "skill": "reading",
        "prompt_vi": "HSK 5 · Từ học thuật: 「面对市场变化，企业必须及时___战略，才能保持竞争力。」",
        "prompt_zh": "面对市场变化，企业必须及时___战略，才能保持竞争力。",
        "pinyin": "",
        "options": ["调整 (điều chỉnh)", "调动 (điều động nhân sự)", "调查 (điều tra)", "调度 (điều phối giao thông)"],
        "correct_index": 0,
        "explanation_vi": "调整战略 (ĐIỀU CHỈNH CHIẾN LƯỢC) là kết hợp cố định chuẩn HSK 5.",
    },
    {
        "id": "PL-5B",
        "level": 5,
        "skill": "listening",
        "prompt_vi": "HSK 5 · Hàm ý: 「与其花时间抱怨环境，不如静下心来提升自己的能力。」 Tác giả khuyên điều gì?",
        "prompt_zh": "与其花时间抱怨环境，不如静下心来提升自己的能力。",
        "pinyin": "",
        "options": ["Thay vì than phiền hoàn cảnh, hãy tập trung nâng cao năng lực bản thân.", "Nên thay đổi môi trường làm việc ngay lập tức.", "Than phiền giúp giảm áp lực tốt hơn tự học.", "Không cần nâng cao năng lực nếu môi trường tốt."],
        "correct_index": 0,
        "explanation_vi": "Cấu trúc 与其 A 不如 B = 'Thay vì làm A, thà làm B còn hơn'.",
    },
    {
        "id": "PL-6A",
        "level": 6,
        "skill": "reading",
        "prompt_vi": "HSK 6 · Tìm câu sai ngữ pháp (病句): Câu nào mắc lỗi thừa/lẫn cấu trúc?",
        "prompt_zh": "Chọn câu SAI ngữ pháp chuẩn đề HSK 6:",
        "pinyin": "",
        "options": [
            "通过这次培训，使我的汉语写作水平有了明显提高。",
            "这次培训使我的汉语写作水平有了明显提高。",
            "通过这次培训，我的汉语写作水平有了明显提高。",
            "经过半年系统复习，她顺利通过了HSK六级考试。",
        ],
        "correct_index": 0,
        "explanation_vi": "Bẫy kinh điển HSK 6 病句: dùng đồng thời 通过…… và 使…… làm câu bị KHUYẾT CHỦ NGỮ (phải bỏ 通过 hoặc bỏ 使).",
    },
    {
        "id": "PL-6B",
        "level": 6,
        "skill": "writing",
        "prompt_vi": "HSK 6 · Thành ngữ (成语): Chọn thành ngữ phù hợp nhất: 「学习语言贵在坚持，不可能___。」",
        "prompt_zh": "学习语言贵在坚持，不可能___。",
        "pinyin": "",
        "options": ["一蹴而就 (nhất xúc nhi tựu — một bước thành công ngay)", "循序渐进 (tuần tự tiệm tiến)", "精益求精 (tinh ích cầu tinh)", "实事求是 (thực sự cầu thị)"],
        "correct_index": 0,
        "explanation_vi": "一蹴而就 (NHẤT XÚC NHI TỰU) nghĩa là làm một bước là xong ngay, hay dùng phủ định 不可能一蹴而就.",
    },
]


@lru_cache(maxsize=1)
def _load_vi_enrichment() -> dict[str, dict[str, str]]:
    enriched: dict[str, dict[str, str]] = {}
    for item in LEGACY_CURATED_VOCAB:
        hz = str(item.get("hanzi", "")).strip()
        if hz:
            enriched[hz] = {
                "meaning_vi": str(item.get("meaning_vi", "")),
                "example_zh": str(item.get("example_zh", "")),
                "example_vi": str(item.get("example_vi", "")),
            }
    if VI_ENRICHED_JSON.exists():
        try:
            raw = json.loads(VI_ENRICHED_JSON.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for hz, payload in raw.items():
                    if isinstance(payload, dict) and hz:
                        existing = enriched.get(hz, {})
                        enriched[hz] = {
                            "meaning_vi": str(payload.get("meaning_vi") or existing.get("meaning_vi") or ""),
                            "example_zh": str(payload.get("example_zh") or existing.get("example_zh") or ""),
                            "example_vi": str(payload.get("example_vi") or existing.get("example_vi") or ""),
                        }
        except (OSError, ValueError):
            pass
    return enriched


@lru_cache(maxsize=1)
def load_full_hsk_catalog() -> list[dict[str, Any]]:
    """Load the full 7,419-word Dual-Standard HSK 3.0 + 2.0 catalog with Han-Viet & Vietnamese enrichment."""
    vi_map = _load_vi_enrichment()
    if not CATALOG_GZ.exists():
        return list(LEGACY_CURATED_VOCAB)
    with gzip.open(CATALOG_GZ, "rt", encoding="utf-8") as fh:
        rows: list[dict[str, Any]] = json.load(fh)
    out: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        extra = vi_map.get(item["hanzi"])
        if extra:
            if extra.get("meaning_vi"):
                item["meaning_vi"] = extra["meaning_vi"]
            if extra.get("example_zh"):
                item["example_zh"] = extra["example_zh"]
            if extra.get("example_vi"):
                item["example_vi"] = extra["example_vi"]
        if not item.get("meaning_vi"):
            hv = item.get("han_viet") or ""
            en = item.get("meaning_en") or ""
            item["meaning_vi"] = f"{en} (Hán-Việt: {hv})" if hv and en else (en or hv)
        out.append(item)
    return out


@lru_cache(maxsize=1)
def load_hanzi_strokes_index() -> dict[str, dict[str, Any]]:
    """Load all 2,639 MakeMeAHanzi SVG stroke definitions for HSK 1-6 characters."""
    if not STROKES_GZ.exists():
        return {}
    with gzip.open(STROKES_GZ, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def get_catalog_stats() -> dict[str, Any]:
    rows = load_full_hsk_catalog()
    strokes = load_hanzi_strokes_index()
    by_hsk30 = {lv: 0 for lv in range(1, 7)}
    by_hsk20 = {lv: 0 for lv in range(1, 7)}
    hv_count = 0
    vi_curated_count = 0
    for r in rows:
        l3 = r.get("hsk30_level")
        l2 = r.get("hsk20_level")
        if l3 in by_hsk30:
            by_hsk30[l3] += 1
        if l2 in by_hsk20:
            by_hsk20[l2] += 1
        if r.get("han_viet"):
            hv_count += 1
        if r.get("meaning_vi") and "(Hán-Việt:" not in r.get("meaning_vi", ""):
            vi_curated_count += 1
    return {
        "total_unique_words": len(rows),
        "hsk30_total_l1_l6": sum(by_hsk30.values()),
        "hsk20_total_l1_l6": sum(by_hsk20.values()),
        "hsk30_by_level": by_hsk30,
        "hsk20_by_level": by_hsk20,
        "han_viet_covered": hv_count,
        "vi_enriched_count": vi_curated_count,
        "stroke_characters_available": len(strokes),
        "licenses_notice": "THIRD_PARTY_LICENSES.md (MIT + Apache-2.0 + CC-BY-SA-4.0 + Arphic Public License)",
    }


def search_catalog_v2(
    *,
    standard: str = "hsk30",
    level: int | None = None,
    query: str = "",
    page: int = 1,
    page_size: int = 24,
) -> dict[str, Any]:
    rows = load_full_hsk_catalog()
    std_key = "hsk20_level" if standard.strip().lower() == "hsk20" else "hsk30_level"
    q = query.strip().lower()

    filtered: list[dict[str, Any]] = []
    for r in rows:
        lvl_val = r.get(std_key)
        if level is not None:
            if lvl_val != level:
                continue
        elif lvl_val is None:
            continue
        if q:
            hay = " ".join(
                [
                    str(r.get("hanzi", "")),
                    str(r.get("traditional", "")),
                    str(r.get("pinyin", "")),
                    str(r.get("pinyin_numeric", "")),
                    str(r.get("han_viet", "")),
                    str(r.get("meaning_vi", "")),
                    str(r.get("meaning_en", "")),
                ]
            ).lower()
            if q not in hay:
                continue
        filtered.append(r)

    total = len(filtered)
    safe_size = max(1, min(100, int(page_size)))
    total_pages = max(1, math.ceil(total / safe_size))
    safe_page = max(1, min(total_pages, int(page)))
    start = (safe_page - 1) * safe_size
    items = filtered[start : start + safe_size]

    strokes_idx = load_hanzi_strokes_index()
    enriched_items = []
    for it in items:
        copy = dict(it)
        copy["has_strokes"] = any(ch in strokes_idx for ch in copy["hanzi"])
        enriched_items.append(copy)

    return {
        "standard": "hsk20" if std_key == "hsk20_level" else "hsk30",
        "level": level,
        "query": query,
        "page": safe_page,
        "page_size": safe_size,
        "total": total,
        "total_pages": total_pages,
        "items": enriched_items,
    }


def get_hanzi_stroke_data(char: str) -> dict[str, Any] | None:
    cleaned = (char or "").strip()
    if not cleaned:
        return None
    target = cleaned[0]
    return load_hanzi_strokes_index().get(target)


def get_exam_blueprint(standard: str, level: int) -> dict[str, Any]:
    std = "hsk20" if (standard or "").strip().lower() == "hsk20" else "hsk30"
    lvl = max(1, min(6, int(level)))
    return dict(OFFICIAL_EXAM_BLUEPRINTS[std][lvl])


def get_speaking_blueprint(level: int) -> dict[str, Any]:
    lvl = max(3, min(6, int(level)))
    return dict(OFFICIAL_SPEAKING_BLUEPRINTS[lvl])


def get_placement_test() -> dict[str, Any]:
    public_items = [
        {
            "id": item["id"],
            "level": item["level"],
            "skill": item["skill"],
            "prompt_vi": item["prompt_vi"],
            "prompt_zh": item["prompt_zh"],
            "pinyin": item["pinyin"],
            "options": item["options"],
        }
        for item in PLACEMENT_DIAGNOSTIC_ITEMS
    ]
    return {
        "title": "Bài kiểm tra định vị trình độ HSK 1–6 (10 phút)",
        "total_questions": len(public_items),
        "estimated_minutes": 10,
        "items": public_items,
    }


def evaluate_placement_answers(answers: dict[str, int]) -> dict[str, Any]:
    by_level: dict[int, dict[str, int]] = {lv: {"correct": 0, "total": 0} for lv in range(1, 7)}
    by_skill: dict[str, dict[str, int]] = {}
    details: list[dict[str, Any]] = []
    total_correct = 0

    for item in PLACEMENT_DIAGNOSTIC_ITEMS:
        lv = int(item["level"])
        sk = str(item["skill"])
        by_level[lv]["total"] += 1
        by_skill.setdefault(sk, {"correct": 0, "total": 0})["total"] += 1

        chosen = answers.get(item["id"])
        is_ok = chosen == item["correct_index"]
        if is_ok:
            total_correct += 1
            by_level[lv]["correct"] += 1
            by_skill[sk]["correct"] += 1
        details.append(
            {
                "id": item["id"],
                "level": lv,
                "skill": sk,
                "chosen_index": chosen,
                "correct_index": item["correct_index"],
                "is_correct": is_ok,
                "explanation_vi": item["explanation_vi"],
            }
        )

    # Determine highest mastered level (sequentially passing >=50% up to that level)
    mastered = 0
    for lv in range(1, 7):
        if by_level[lv]["total"] > 0 and (by_level[lv]["correct"] / by_level[lv]["total"]) >= 0.5:
            mastered = lv
        else:
            break
    recommended_target = min(6, max(1, mastered + 1 if mastered < 6 else 6))

    skill_scores = {
        sk: round((v["correct"] / max(1, v["total"])) * 100.0, 1)
        for sk, v in by_skill.items()
    }
    weakest_skill = min(skill_scores, key=lambda k: skill_scores[k]) if skill_scores else "listening"

    return {
        "total_questions": len(PLACEMENT_DIAGNOSTIC_ITEMS),
        "total_correct": total_correct,
        "accuracy_pct": round((total_correct / len(PLACEMENT_DIAGNOSTIC_ITEMS)) * 100.0, 1),
        "estimated_current_level": mastered,
        "recommended_target_level": recommended_target,
        "level_breakdown": by_level,
        "skill_scores": skill_scores,
        "weakest_skill": weakest_skill,
        "details": details,
        "recommendation_vi": (
            f"Trình độ hiện tại ước tính: HSK {mastered if mastered > 0 else '0 (Mới bắt đầu)'}. "
            f"Mục tiêu tối ưu tiếp theo: ôn thi HSK {recommended_target} (ưu tiên củng cố kỹ năng {weakest_skill})."
        ),
    }


def generate_personalized_study_plan(
    *,
    standard: str = "hsk30",
    current_level: int = 0,
    target_level: int = 3,
    exam_date_str: str | None = None,
    daily_minutes: int = 45,
    weak_skill: str = "listening",
) -> dict[str, Any]:
    std = "hsk20" if (standard or "").strip().lower() == "hsk20" else "hsk30"
    cur = max(0, min(5, int(current_level)))
    tgt = max(1, min(6, int(target_level)))
    bp = OFFICIAL_EXAM_BLUEPRINTS[std][tgt]
    cur_vocab = OFFICIAL_EXAM_BLUEPRINTS[std][cur]["vocab_target"] if cur >= 1 else 0
    words_to_master = max(150, bp["vocab_target"] - cur_vocab)

    today = datetime.now(UTC).date()
    days_left = 60
    parsed_date = ""
    if exam_date_str:
        try:
            d = date.fromisoformat(exam_date_str.strip()[:10])
            days_left = max(14, (d - today).days)
            parsed_date = d.isoformat()
        except ValueError:
            parsed_date = ""
    if not parsed_date:
        parsed_date = date.fromordinal(today.toordinal() + days_left).isoformat()

    study_days = max(10, int(days_left * 0.85))
    daily_new_words = max(8, min(60, math.ceil(words_to_master / study_days)))
    daily_srs_reviews = min(150, daily_new_words * 3)
    weeks_left = max(2, math.ceil(days_left / 7))
    weekly_mocks = 2 if days_left <= 30 else 1

    phase1_days = max(5, int(days_left * 0.5))
    phase2_days = max(5, int(days_left * 0.3))
    phase3_days = max(4, days_left - phase1_days - phase2_days)

    milestones = [
        {
            "phase": "Giai đoạn 1 — Xây nền từ vựng & Nét chữ",
            "days": phase1_days,
            "focus": f"Học {daily_new_words} từ mới/ngày ({std.upper()} HSK {tgt}) kèm Âm Hán-Việt + luyện viết nét SVG + FSRS.",
        },
        {
            "phase": "Giai đoạn 2 — Chuyên sâu kỹ năng yếu & Rubric Viết/Nói",
            "days": phase2_days,
            "focus": (
                f"Ưu tiên vá kỹ năng yếu ({weak_skill}), luyện Nghe chuẩn lượt phát "
                f"({bp['max_audio_replays']} lần) và nộp bài Viết/Speaking chấm AI 4 trụ cột."
            ),
        },
        {
            "phase": "Giai đoạn 3 — Tăng tốc Phòng thi bấm giờ CTI",
            "days": phase3_days,
            "focus": (
                f"Làm tối thiểu {weekly_mocks * 2} đề full bấm giờ {bp['duration_minutes']} phút "
                f"(mục tiêu ổn định ≥ {bp['pass_score'] + 30}/{bp['max_score']} điểm trước ngày thi {parsed_date})."
            ),
        },
    ]

    return {
        "standard": std,
        "current_level": cur,
        "target_level": tgt,
        "exam_date": parsed_date,
        "days_remaining": days_left,
        "weeks_remaining": weeks_left,
        "daily_minutes": max(15, min(240, int(daily_minutes))),
        "words_to_master": words_to_master,
        "daily_new_words": daily_new_words,
        "daily_srs_reviews": daily_srs_reviews,
        "weekly_mock_exams": weekly_mocks,
        "mandatory_speaking": bp["mandatory_speaking"],
        "weak_skill": weak_skill,
        "exam_blueprint": bp,
        "milestones": milestones,
    }
