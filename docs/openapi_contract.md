# HSK Master Webapp — OpenAPI & Architecture Contract (v1.0)

> **Owner**: `@curriculum-arch` (Wave 1, ADLC 2.0 Swarm Run `hsk-swarm-prod-01`)  
> **Consumers**: `@backend-dev` (Python server + SQLite), `@frontend-dev` (SPA client), `@qa-sec` (Verification & Security Tests)  
> **Base URL**: `/api` (JSON UTF-8, Unicode **NFC** normalized)

---

## 1. Global Conventions, Security & Injected Gotcha Mandates

### 1.1 Authentication & Per-User Isolation (`GOTCHA-19`)
- **Header**: `Authorization: Bearer <token>` (opaque cryptographically random 32-byte hex/urlsafe session token stored hashed or bound to `user_id` in SQLite `sessions` table).
- **Strict Isolation (Zero IDOR)**: Every authenticated endpoint derives `user_id` strictly from the validated Bearer token. Never accept `user_id` from request bodies or query strings to access another user's records.
- **Password Hashing**: `hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)` with unique 16-byte random salt per user. Constant-time comparison via `hmac.compare_digest`.
- **Phone Masking (NĐ 13/2023)**:
  - Overview & auth responses MUST NEVER return raw `phone`. Always return `phone_masked` (and `has_phone: bool`).
  - Masking rule: For digits-only phone of length `>= 7` (e.g., `0912345678`), mask as `<first 4>***<last 3>` -> `0912***678`. For shorter strings (4..6 chars), `<first 2>***<last 1>`. If no phone set, `phone_masked: null`.
  - Raw phone reveal is ONLY allowed via `POST /api/privacy/reveal-phone` with a non-empty `reason`, which appends an immutable audit row in `pii_audit`.

### 1.2 Payload Size & Upload Restrictions (`GOTCHA-04`)
- **Max Request Body Size**: `1,048,576` bytes (1 MB). Any request with `Content-Length > 1048576` or streamed body exceeding 1 MB MUST be immediately rejected with **HTTP `413 Payload Too Large`**:
  ```json
  {
    "error": "Payload exceeds maximum allowed size of 1MB",
    "code": "PAYLOAD_TOO_LARGE",
    "max_bytes": 1048576
  }
  ```
- **No Raw PDF Uploads in MVP**: Reject `application/pdf` and `multipart/form-data` uploads with **HTTP `415 Unsupported Media Type`** (`code: "UNSUPPORTED_MEDIA_TYPE"`).

### 1.3 XSS Defense-in-Depth (`GOTCHA-XSS-CV`)
- All user-supplied text (`display_name`, `note` / `learner_note`, `reason`, `q`) is **untrusted input**.
- **Backend**: Strip null/control bytes, trim whitespace, enforce max lengths, and HTML-escape (`html.escape(value, quote=True)`) before storing or returning user-supplied text (e.g., `<script>alert(1)</script>` becomes `&lt;script&gt;alert(1)&lt;/script&gt;`).
- **Frontend**: Render all dynamic strings strictly via `textContent` / safe DOM node creation; NEVER pass user-supplied fields (`display_name`, `note`, `phone_masked`, etc.) into `innerHTML` or unescaped HTML templates.
- **Security Headers**: Backend SHOULD set `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and a restrictive `Content-Security-Policy`.

### 1.4 Pinyin Conversion Rules (`GOTCHA-HSK-PINYIN`)
Applied in `POST /api/pinyin/convert` and validated across `src/server/curriculum_data.py`:
1. Normalize `v` and `u:` (and uppercase `V`, `U:`) to `ü` (`Ü`).
2. Tone numbers `1`, `2`, `3`, `4` place diacritics (macron `¯`, acute `´`, caron `ˇ`, grave `` ` ``). Tone `5` (or `0` / no digit) is neutral tone (no mark; digit stripped).
3. Vowel placement priority within each syllable:
   - Priority order: **`a` > `o` > `e`** (whichever appears takes the tone mark).
   - Special medial combinations: **`iu` -> mark on `u`** (`liu2` -> `liú`, `jiu3` -> `jiǔ`); **`ui` -> mark on `i`** (`dui4` -> `duì`, `shui3` -> `shuǐ`, `hui4` -> `huì`).
   - Otherwise, mark the sole remaining vowel (`i`, `u`, `ü`).
4. Normalize output string to **Unicode NFC** (`unicodedata.normalize("NFC", result)`).

### 1.5 Standard Error Envelope
All non-2xx responses use a consistent JSON object:
```json
{
  "error": "Human-readable message",
  "code": "MACHINE_READABLE_CODE"
}
```
Common status codes: `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `413 Payload Too Large`, `415 Unsupported Media Type`, `422 Unprocessable Entity`, `500 Internal Server Error`.

### 1.6 Shared Data Objects

#### `UserProfile`
```json
{
  "id": "usr_a1b2c3d4",
  "email": "learner@example.com",
  "display_name": "Minh Nguyen",
  "phone_masked": "0912***678",
  "has_phone": true,
  "is_demo": false,
  "created_at": "2026-12-04T05:20:00Z"
}
```

#### `VocabItem` (enriched with user state when authenticated)
```json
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
  "grammar_tip_vi": "Khi hai thanh 3 đi liền nhau, thanh 3 đầu đọc thành thanh 2 (ní hǎo).",
  "tone_pattern": [3, 3],
  "in_srs": true,
  "learned": false,
  "note": "Dùng cho chào hỏi thường ngày"
}
```
- `learned`: `true` if the user has an SRS record for this `vocab_id` with `repetitions >= 1` (or `interval_days >= 1` after a successful review `quality >= 3`), else `false`.
- `in_srs`: `true` if enrolled in user's `srs_cards` table, else `false`.
- `note`: Sanitized string (empty string `""` if no note saved).

#### `SrsCard`
```json
{
  "vocab_id": "hsk1-01",
  "hsk_level": 1,
  "hanzi": "你好",
  "pinyin": "nǐ hǎo",
  "pinyin_numbered": "ni3 hao3",
  "meaning_vi": "Xin chào",
  "example_zh": "你好，很高兴认识你！",
  "example_pinyin": "Nǐ hǎo, hěn gāoxìng rènshi nǐ!",
  "example_vi": "Xin chào, rất vui được làm quen với bạn!",
  "grammar_tip_vi": "Khi hai thanh 3 đi liền nhau, thanh 3 đầu đọc thành thanh 2 (ní hǎo).",
  "tone_pattern": [3, 3],
  "note": "",
  "repetitions": 1,
  "interval_days": 1,
  "ease_factor": 2.5,
  "last_quality": 4,
  "due_at": "2026-12-05T05:20:00Z",
  "last_reviewed_at": "2026-12-04T05:20:00Z"
}
```

#### SM-2 Algorithm Contract (`POST /api/srs/review`)
Given current `(repetitions, interval_days, ease_factor)` (defaults for newly enrolled card: `repetitions=0, interval_days=0, ease_factor=2.5, due_at=now`) and `quality` in `0..5`:
- If `quality < 3`:
  - `repetitions = 0`
  - `interval_days = 1`
- Else (`quality >= 3`):
  - If `repetitions == 0`: `interval_days = 1`
  - Else if `repetitions == 1`: `interval_days = 6`
  - Else: `interval_days = round(interval_days * ease_factor)`
  - `repetitions += 1`
- Update ease factor (for all qualities `0..5`):
  - `ease_factor = ease_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))`
  - `ease_factor = round(max(1.3, ease_factor), 4)`
- `last_reviewed_at = now_utc`
- `due_at = now_utc + timedelta(days=interval_days)` (ISO-8601 UTC with `Z` suffix).

---

## 2. REST API Endpoints

### 2.1 System Health

#### `GET /api/health`
- **Auth**: Public
- **Response `200 OK`**:
  ```json
  {
    "status": "ok",
    "service": "hsk-master-webapp",
    "version": "1.0.0",
    "db_backend": "sqlite",
    "curriculum": {
      "levels": 6,
      "vocab_count": 60,
      "grammar_count": 12,
      "quiz_count": 30
    },
    "timestamp": "2026-12-04T05:20:00Z"
  }
  ```

---

### 2.2 Authentication & Session Management

#### `POST /api/auth/register`
- **Auth**: Public
- **Request Body**:
  ```json
  {
    "email": "learner@example.com",
    "password": "StrongPassword123!",
    "display_name": "Minh Nguyen",
    "phone": "0912345678"
  }
  ```
  - `email` (required, string, valid email format, lowercased/trimmed, unique)
  - `password` (required, string, min 8 chars, max 128 chars)
  - `display_name` (required, string, 1..80 chars, sanitized/escaped per `GOTCHA-XSS-CV`)
  - `phone` (optional, string or `null`, 7..20 chars, digits/`+`/`-`/space)
- **Responses**:
  - `201 Created`: `{ "token": "<bearer_token>", "user": <UserProfile> }`
  - `400 Bad Request`: Invalid email, weak/short password, missing fields (`code: "VALIDATION_ERROR"`)
  - `409 Conflict`: Email already registered (`code: "EMAIL_EXISTS"`)
  - `413 Payload Too Large`: Body > 1 MB

#### `POST /api/auth/login`
- **Auth**: Public
- **Request Body**:
  ```json
  {
    "email": "learner@example.com",
    "password": "StrongPassword123!"
  }
  ```
- **Responses**:
  - `200 OK`: `{ "token": "<bearer_token>", "user": <UserProfile> }`
  - `400 Bad Request`: Missing email or password
  - `401 Unauthorized`: Invalid credentials (`code: "INVALID_CREDENTIALS"`)

#### `POST /api/auth/demo`
- **Auth**: Public
- **Request Body**: Optional `{}` (empty body allowed)
- **Behavior**: Creates (or reuses/seeds) a demo learner account (`is_demo: true`, masked phone `0912***678`, pre-enrolled starter HSK 1 SRS cards so due flashcards are immediately reviewable) and issues a fresh Bearer token.
- **Responses**:
  - `200 OK`: `{ "token": "<bearer_token>", "user": <UserProfile> }`

#### `GET /api/auth/me`
- **Auth**: Bearer Token Required
- **Responses**:
  - `200 OK`: `{ "user": <UserProfile> }` (contains `phone_masked`, NEVER raw `phone`)
  - `401 Unauthorized`: Missing, malformed, or revoked token

---

### 2.3 Curriculum & Learner Notes

#### `GET /api/curriculum/levels`
- **Auth**: Bearer Token Required (or Optional: if unauthenticated, `learned_count=0`, `in_srs_count=0`, `due_count=0`; if Bearer token provided, computes live per-user counts; invalid token returns `401`).
- **Response `200 OK`**:
  ```json
  {
    "levels": [
      {
        "level": 1,
        "title": "HSK 1 — Nhập môn",
        "cefr": "A1",
        "official_target_words": 150,
        "description_vi": "Giao tiếp cơ bản hàng ngày, chào hỏi, giới thiệu bản thân và câu đơn giản.",
        "vocab_count": 10,
        "grammar_count": 2,
        "quiz_count": 5,
        "in_srs_count": 4,
        "learned_count": 2,
        "due_count": 2
      }
    ]
  }
  ```

#### `GET /api/curriculum/vocab`
- **Auth**: Bearer Token Required (to populate per-user `in_srs`, `learned`, `note`; if omitted, defaults to `false`/`""`; invalid token -> `401`).
- **Query Params**:
  - `level` (optional, int `1..6`): Filter by HSK level. If omitted, returns all 60 items ordered by `(hsk_level, id)`. Invalid level -> `400`.
  - `q` (optional, string, max 100 chars): Case-insensitive substring search across `hanzi`, `pinyin`, `pinyin_numbered`, and `meaning_vi`.
- **Response `200 OK`**:
  ```json
  {
    "level": 1,
    "query": "",
    "total": 10,
    "items": [ <VocabItem>, ... ]
  }
  ```

#### `GET /api/curriculum/grammar`
- **Auth**: Optional (Public / Bearer)
- **Query Params**:
  - `level` (optional, int `1..6`): Filter by HSK level. If omitted, returns all 12 grammar points. Invalid level -> `400`.
- **Response `200 OK`**:
  ```json
  {
    "level": 1,
    "total": 2,
    "items": [
      {
        "id": "gram-hsk1-01",
        "hsk_level": 1,
        "pattern": "S + 是 + O",
        "title_vi": "Câu phán đoán với 是 (shì)",
        "explanation_vi": "Dùng 是 để nối chủ ngữ và danh từ vị ngữ...",
        "example_zh": "我是越南学生。",
        "example_pinyin": "Wǒ shì Yuènán xuésheng.",
        "example_vi": "Tôi là học sinh Việt Nam."
      }
    ]
  }
  ```

#### `POST /api/notes/{vocab_id}`
- **Auth**: Bearer Token Required
- **Path Param**: `vocab_id` (must exist in `VOCAB_DATA`, else `404 Not Found`)
- **Request Body**:
  ```json
  {
    "note": "Lưu ý biến điệu thanh 3 khi đọc nhanh"
  }
  ```
  - `note` (required, string, max 1000 chars; empty string clears/updates note; sanitized & HTML-escaped per `GOTCHA-XSS-CV`).
- **Responses**:
  - `200 OK`:
    ```json
    {
      "vocab_id": "hsk1-01",
      "note": "Lưu ý biến điệu thanh 3 khi đọc nhanh",
      "updated_at": "2026-12-04T05:25:00Z"
    }
    ```
  - `400 Bad Request`: Missing `note` field or exceeds 1000 chars
  - `401 Unauthorized`
  - `404 Not Found`: Unknown `vocab_id`

---

### 2.4 Spaced Repetition System (SM-2)

#### `GET /api/srs/due`
- **Auth**: Bearer Token Required
- **Query Params**:
  - `level` (optional, int `1..6`): Filter due cards to a specific HSK level.
- **Behavior**: Returns all cards in current user's `srs_cards` where `due_at <= now_utc`, ordered by **`due_at ASC`**.
- **Response `200 OK`**:
  ```json
  {
    "level": null,
    "due_count": 3,
    "cards": [ <SrsCard>, ... ]
  }
  ```

#### `POST /api/srs/enroll`
- **Auth**: Bearer Token Required
- **Request Body**:
  ```json
  {
    "vocab_id": "hsk1-01"
  }
  ```
- **Behavior**: Idempotently enrolls `vocab_id` into the current user's SM-2 deck (`UNIQUE(user_id, vocab_id)`). If already enrolled, does NOT create a duplicate and returns `already_enrolled: true` with existing card state. Newly enrolled cards have `due_at = now_utc` (immediately due for first study).
- **Responses**:
  - `200 OK` (or `201 Created` on first enroll — clients SHOULD accept both `200` and `201`):
    ```json
    {
      "already_enrolled": false,
      "card": <SrsCard>
    }
    ```
  - `400 Bad Request`: Missing `vocab_id`
  - `401 Unauthorized`
  - `404 Not Found`: Unknown `vocab_id`

#### `POST /api/srs/review`
- **Auth**: Bearer Token Required
- **Request Body**:
  ```json
  {
    "vocab_id": "hsk1-01",
    "quality": 4
  }
  ```
  - `vocab_id` (required, string, exists in `VOCAB_DATA`)
  - `quality` (required, integer `0..5`: `0`=blackout, `1`=wrong, `2`=hard-wrong, `3`=hard-pass, `4`=good, `5`=easy)
- **Behavior**: Auto-enrolls card if not yet enrolled (or updates existing enrolled card), applies SM-2 formula (Section 1.6), records a review event in `review_logs` (for streak/total review analytics), and returns the updated `SrsCard`.
- **Responses**:
  - `200 OK`:
    ```json
    {
      "card": <SrsCard>
    }
    ```
  - `400 Bad Request`: `quality` not an int in `0..5` or missing `vocab_id`
  - `401 Unauthorized`
  - `404 Not Found`: Unknown `vocab_id`

---

### 2.5 Pinyin Tone Utility

#### `POST /api/pinyin/convert`
- **Auth**: Public (or Bearer)
- **Request Body**:
  ```json
  {
    "text": "ni3 hao3 lv4 cha2 liu2 shui3 ma5"
  }
  ```
  - `text` (required, string, max 2000 chars)
- **Behavior**: Converts numbered pinyin to Unicode NFC tone-marked pinyin following `GOTCHA-HSK-PINYIN` (`a > o > e`, `iu -> u`, `ui -> i`, `v`/`u:` -> `ü`, tone `5` neutral) and extracts detected tone numbers per syllable (`tones: list[int]`).
- **Response `200 OK`**:
  ```json
  {
    "input": "ni3 hao3 lv4 cha2 liu2 shui3 ma5",
    "tone_marked": "nǐ hǎo lǜ chá liú shuǐ ma",
    "tones": [3, 3, 4, 2, 2, 3, 5]
  }
  ```
- **Error Responses**: `400 Bad Request` (missing/non-string `text`), `413 Payload Too Large`

---

### 2.6 Quiz & Auto-SRS Remediation

#### `GET /api/quiz`
- **Auth**: Bearer Token Required (or Public; Bearer recommended)
- **Query Params**:
  - `level` (required, int `1..6`)
  - `limit` (optional, int `1..10`, default `5`)
- **Behavior**: Returns quiz questions for the requested HSK level **WITHOUT `correct_index` and WITHOUT `explanation_vi`** (prevents answer leakage on client).
- **Response `200 OK`**:
  ```json
  {
    "level": 1,
    "total": 5,
    "questions": [
      {
        "id": "quiz-hsk1-01",
        "hsk_level": 1,
        "vocab_id": "hsk1-01",
        "question_type": "meaning",
        "prompt_vi": "Từ 「你好」 (nǐ hǎo) có nghĩa là gì?",
        "prompt_zh": "你好",
        "options": ["Tạm biệt", "Xin chào", "Cảm ơn", "Xin lỗi"]
      }
    ]
  }
  ```
- **Error Responses**: `400 Bad Request` (invalid `level` or `limit`)

#### `POST /api/quiz/submit`
- **Auth**: Bearer Token Required
- **Request Body**:
  ```json
  {
    "level": 1,
    "answers": [
      { "question_id": "quiz-hsk1-01", "selected_index": 1 },
      { "question_id": "quiz-hsk1-02", "selected_index": 0 }
    ]
  }
  ```
  - `level` (required, int `1..6`)
  - `answers` (required, non-empty list of `{question_id: str, selected_index: int (0..3)}`)
- **Behavior**:
  1. Grades each submitted answer against server-side `QUIZ_DATA`.
  2. Persists attempt in `quiz_attempts` for the current user.
  3. **Auto-SRS Enrollment**: For every **missed** question (`is_correct == false`), idempotently enrolls its `vocab_id` into the user's `srs_cards` deck with `due_at = now_utc` (if already enrolled, resets `due_at = now_utc` or keeps enrolled without creating duplicates) and includes `vocab_id` in `auto_enrolled_srs_ids` (deduplicated list).
- **Response `200 OK`**:
  ```json
  {
    "attempt_id": "att_9f8e7d6c",
    "level": 1,
    "score": 4,
    "total": 5,
    "pct": 80.0,
    "details": [
      {
        "question_id": "quiz-hsk1-01",
        "vocab_id": "hsk1-01",
        "selected_index": 1,
        "correct_index": 1,
        "is_correct": true,
        "explanation_vi": "「你好」 (nǐ hǎo) là lời chào cơ bản nghĩa là 'Xin chào'."
      }
    ],
    "auto_enrolled_srs_ids": ["hsk1-04"]
  }
  ```
- **Error Responses**: `400 Bad Request` (invalid level, empty answers, unknown `question_id`, `selected_index` outside `0..3`), `401 Unauthorized`

---

### 2.7 Progress Analytics

#### `GET /api/progress`
- **Auth**: Bearer Token Required
- **Response `200 OK`**:
  ```json
  {
    "total_vocab": 60,
    "total_enrolled": 12,
    "total_learned": 8,
    "due_count": 4,
    "total_reviews": 25,
    "quiz_attempts_count": 3,
    "quiz_avg_score": 86.7,
    "streak_days": 2,
    "levels": [
      {
        "level": 1,
        "title": "HSK 1 — Nhập môn",
        "vocab_count": 10,
        "enrolled_count": 6,
        "learned_count": 5,
        "due_count": 1,
        "mastery_pct": 50.0
      }
    ]
  }
  ```
- **Definitions**:
  - `mastery_pct`: `round((learned_count / vocab_count) * 100, 1)` per level.
  - `quiz_avg_score`: Average of `pct` across all user's `quiz_attempts` (`0.0` if none).
  - `streak_days`: Consecutive UTC calendar days (ending today or yesterday) with at least one SRS review or quiz attempt (`0` if none).

---

### 2.8 Privacy & NĐ 13/2023 Compliance (`GOTCHA-19`)

#### `POST /api/privacy/reveal-phone`
- **Auth**: Bearer Token Required
- **Request Body**:
  ```json
  {
    "reason": "Kiểm tra số điện thoại nhận thông báo ôn tập"
  }
  ```
  - `reason` (required, non-empty string, 3..300 chars, sanitized/escaped per `GOTCHA-XSS-CV`)
- **Behavior**: Writes an audit record `(id, user_id, action="reveal_phone", reason, created_at)` into `pii_audit` and returns the user's unmasked `phone`.
- **Responses**:
  - `200 OK`:
    ```json
    {
      "phone": "0912345678",
      "phone_masked": "0912***678",
      "audit_id": "aud_1234abcd",
      "recorded_at": "2026-12-04T05:30:00Z"
    }
    ```
  - `400 Bad Request`: Missing or too-short `reason`
  - `404 Not Found`: User has no phone number on file (`code: "NO_PHONE_ON_FILE"`)
  - `401 Unauthorized`

#### `GET /api/privacy/export`
- **Auth**: Bearer Token Required
- **Behavior**: Exports all personal data owned by the authenticated user in portable JSON format (per Decree 13/2023/NĐ-CP). Password hash/salt MUST NEVER be exported.
- **Response `200 OK`** (`Content-Type: application/json; charset=utf-8`):
  ```json
  {
    "exported_at": "2026-12-04T05:31:00Z",
    "schema_version": "1.0",
    "profile": {
      "id": "usr_a1b2c3d4",
      "email": "learner@example.com",
      "display_name": "Minh Nguyen",
      "phone_masked": "0912***678",
      "is_demo": false,
      "created_at": "2026-12-04T05:20:00Z"
    },
    "srs_cards": [ ... ],
    "notes": [
      { "vocab_id": "hsk1-01", "note": "...", "updated_at": "..." }
    ],
    "quiz_history": [
      { "attempt_id": "att_...", "level": 1, "score": 4, "total": 5, "pct": 80.0, "created_at": "..." }
    ],
    "pii_audit": [
      { "audit_id": "aud_...", "action": "reveal_phone", "reason": "...", "created_at": "..." }
    ]
  }
  ```

#### `DELETE /api/privacy/account`
- **Auth**: Bearer Token Required
- **Behavior**: Atomically deletes ALL records belonging to `user_id` across `users`, `sessions`, `srs_cards`, `review_logs`, `learner_notes`, `quiz_attempts`, and `pii_audit`, immediately revoking the Bearer token. Subsequent calls with the old token MUST return `401 Unauthorized`.
- **Response `200 OK`**:
  ```json
  {
    "deleted": true,
    "user_id": "usr_a1b2c3d4",
    "deleted_at": "2026-12-04T05:35:00Z"
  }
  ```

---

### 2.9 Session Revocation, Mock Exam Engine & 0-Token Validator (Endpoints 20–24 — ADLC 2.1.1 / 2.2)

#### `POST /api/auth/logout-all`
- **Auth**: Bearer Token Required
- **Behavior**: Immediately revokes ALL active sessions belonging to the authenticated user across all devices. Subsequent calls using any previously issued Bearer token return `401 Unauthorized`.
- **Response `200 OK`**:
  ```json
  {
    "revoked": true,
    "revoked_sessions": 2
  }
  ```

#### `GET /api/curriculum/validate`
- **Auth**: Public
- **Behavior**: Runs deterministic 0-token anti-hallucination audit across all HSK 1–6 vocabulary (`60` items) and quizzes (`30` items), checking Unicode NFC Pinyin normalization, `to_tone_marks()` parity, duplicate IDs, and foreign-key integrity.
- **Response `200 OK`**:
  ```json
  {
    "vocab_checked": 60,
    "quiz_checked": 30,
    "hard_errors_count": 0,
    "hard_errors": [],
    "pinyin_mismatches_count": 0,
    "pinyin_mismatches": [],
    "valid": true
  }
  ```

#### `POST /api/exam/start`
- **Auth**: Bearer Token Required
- **Request Body**: `{ "hsk_level": 4, "duration_sec": 2400 }` (`hsk_level` in `1..6`, `duration_sec` in `60..7200`).
- **Behavior**: Creates a timed HSK Mock Exam session with server-authoritative `deadline_at` (Listening 100 pts, Reading 120 pts, Writing 80 pts) and strips `answer_index` before returning questions.
- **Response `201 Created`**: `{ "session_id": "exam_...", "hsk_level": 4, "status": "IN_PROGRESS", "started_at": "...", "deadline_at": "...", "questions": [...] }`

#### `POST /api/exam/{session_id}/checkpoint`
- **Auth**: Bearer Token Required (strict zero-IDOR ownership check)
- **Request Body**: `{ "checkpoint_seq": 1, "answers": { "L1-quiz-hsk4-01": 1 } }`
- **Behavior**: Move-37 idempotent batch checkpoint save. Rejects stale/duplicate `checkpoint_seq <= last_checkpoint_seq` cleanly (`idempotent_skip: true`), sanitizes free-text writing answers per `GOTCHA-XSS-CV`, and rejects saves past server `deadline_at` (`EXAM_DEADLINE_EXPIRED`).
- **Response `200 OK`**: `{ "session_id": "exam_...", "applied": true, "idempotent_skip": false, "last_checkpoint_seq": 1, "saved_answers_count": 1 }`

#### `POST /api/exam/{session_id}/submit`
- **Auth**: Bearer Token Required (strict zero-IDOR ownership check)
- **Request Body**: `{ "answers": { ... } }` (optional final answers merge)
- **Behavior**: Enforces server `deadline_at + 5s` network grace (anti-cheat), grades Listening/Reading/Writing on standard HSK 300-point scale (`>= 180` pass), computes 3-skill breakdown percentages, and returns `recommended_srs_vocab_ids` plus enriched `recommended_srs_items` (`hanzi`, `pinyin`, `meaning_vi`, `hsk_level`) for 1-click SRS remediation.
- **Response `200 OK`**: `{ "session_id": "exam_...", "status": "SUBMITTED", "score_total": 260, "passed": true, "skill_breakdown_pct": {...}, "weak_skills": [], "recommended_srs_vocab_ids": [...], "recommended_srs_items": [...] }`

#### `GET /api/exam/history`
- **Auth**: Bearer Token Required (strict zero-IDOR per-user scoping)
- **Query Params**: `limit` (optional integer `1..50`, default `20`)
- **Behavior**: Returns the authenticated learner's Mock Exam history (newest first) across SQLite & PostgreSQL 16 backends, including score/300, pass/fail status, and Listening/Reading/Writing skill breakdowns. Also included in `GET /api/privacy/export` under `exam_history` for NĐ 13/2023 portability.
- **Response `200 OK`**: `{ "total": 1, "items": [{ "session_id": "exam_...", "hsk_level": 4, "status": "SUBMITTED", "started_at": "...", "submitted_at": "...", "score_total": 260, "passed": true, "skill_breakdown_pct": {...} }] }`

### 2.10 Production Security Hardening (ADLC 2.2)
- **Rate Limiting (`HTTP 429 RATE_LIMITED` + `Retry-After`)**: Sliding-window per-client throttling enforced on `POST /api/auth/login`, `POST /api/auth/register`, `POST /api/privacy/reveal-phone`, and `POST /api/roleplay/answer`.
- **Session TTL**: Sessions default to **24 hours** (`HSK_SESSION_TTL_HOURS=24`); expired tokens return `401 SESSION_EXPIRED`.
- **Defensive Headers**: `Strict-Transport-Security`, `Permissions-Policy`, `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`.

### 2.11 Closed-Loop Learner Onboarding & Hybrid AI Roleplay Coach (HSK v1.5 — Move 37)

#### `GET /api/profile`
- **Auth**: Bearer Token Required
- **Behavior**: Returns the authenticated learner's structured onboarding/goal profile (`current_hsk`, `target_hsk`, `goal_track`, `industry_context`, `onboarding_completed`, `llm_opt_in`) plus daily LLM quota (`10` turns/day, `$0.05/user/day`). Lazily initializes sensible skippable defaults (`current_hsk=1`, `target_hsk=3`, `goal_track="daily"`, `llm_opt_in=false`).
- **Response `200 OK`**: `{ "user_id": "...", "current_hsk": 1, "target_hsk": 3, "goal_track": "daily", "industry_context": "general", "onboarding_completed": false, "llm_opt_in": false, "quota": {...} }`

#### `PUT /api/profile`
- **Auth**: Bearer Token Required
- **Request Body**: `{ "current_hsk": 3, "target_hsk": 5, "goal_track": "tech_interview", "industry_context": "software_it", "onboarding_completed": true, "llm_opt_in": true }`
- **Behavior**: Updates validated allowlisted profile & coaching preferences.

#### `POST /api/roleplay/next`
- **Auth**: Bearer Token Required
- **Request Body**: `{ "goal_track": "tech_interview" }` (optional override)
- **Behavior**: Aggregates learner profile + weak SRS cards (`last_quality <= 3` / low repetitions) to select a targeted scenario and inject 3–4 weak/curriculum target vocabulary items.
- **Response `200 OK`**: `{ "scenario_id": "rp-interview-hsk5", "title_vi": "...", "prompt_zh": "...", "prompt_pinyin": "...", "prompt_vi": "...", "target_words": [...], "quota": {...} }`

#### `POST /api/roleplay/answer`
- **Auth**: Bearer Token Required (rate-limited 30 req/60s)
- **Request Body**: `{ "scenario_id": "rp-interview-hsk5", "user_reply": "...", "use_llm": false }`
- **Behavior**: Scores learner reply via Deterministic 0-token rubric (`mode="deterministic"`) or optional server-side CLIProxyAPI (`mode="cliproxy_live"`) when `llm_opt_in=true` and daily quota (`10` turns / `$0.05`) permits, with automatic `deterministic_fallback` on timeout/quota cap. **Zero raw chat transcripts are persisted** (Decree 13/2023/ND-CP compliance); only score, matched target words, and structured feedback are saved.
- **Response `200 OK`**: `{ "attempt_id": "rp_...", "mode": "deterministic", "score": 85, "matched_words": [...], "missing_words": [...], "feedback_vi": "...", "transcript_stored": false, "quota": {...} }`

#### `GET /api/roleplay/history`
- **Auth**: Bearer Token Required
- **Query Params**: `limit` (optional integer `1..50`, default `20`)
- **Behavior**: Returns recent roleplay coaching attempts (scores & feedback only, newest first). Also included in `GET /api/privacy/export` under `roleplay_history`.

---

## 3. Architecture Decision Record: Pronunciation Audio Strategy

- **Topic**: Chinese Pronunciation Audio Delivery (HSK 1–6 Flashcards & Vocabulary)
- **Evaluated Options**:
  1. **Option A (Selected) — Hybrid Browser Web Speech API (`zh-CN`) + Pre-cached Static Audio Fallback**:
     - Primary playback uses browser-native `window.speechSynthesis` with `lang = "zh-CN"` (zero per-tap cloud API cost, `<50ms` local latency, offline-capable, zero PII sent to third-party TTS vendors).
     - Graceful fallback to pre-cached static audio clips or visual tone-contour guide when `speechSynthesis` or `zh-CN` voice is unavailable.
  2. **Option B (Rejected) — Synchronous Cloud TTS API per Tap**:
     - High marginal API cost per review tap, 400–1200ms network latency, API key management risk, and external network dependency that degrades SRS review flow.
- **Layer A Decision Control Plane**: Logged under `run_id="hsk-swarm-prod-01"` via `POST /decision/evaluate`.

---

## 9. HSK Master v2.0 Exam Studio Endpoints (Dual-Standard HSK 3.0 & 2.0, Levels 1–6)

### `GET /api/v2/catalog/stats`
Returns real dataset metrics (`7,419` HSK 3.0+2.0 words, `100%` Unihan Hán-Việt coverage, `2,639` MakeMeAHanzi SVG stroke characters, Vietnamese enrichment counts, and `THIRD_PARTY_LICENSES.md` notice).

### `GET /api/v2/catalog/vocab`
Paginated Dual-Standard vocabulary search (`?standard=hsk30|hsk20&level=1..6&q=...&page=1&page_size=24`).

### `GET /api/v2/strokes/{char}`
Returns MakeMeAHanzi SVG `strokes`, `medians`, `radical`, `decomposition`, `pinyin`, and `han_viet` for any HSK 1–6 character.

### `GET /api/v2/blueprints`
Returns official CTI exam blueprints (`?standard=hsk30|hsk20`) for HSK Levels 1–6 and HSK Speaking Levels 3–6.

### `GET /api/v2/placement/test`
Returns the 12-item calibrated HSK 1–6 adaptive placement diagnostic.

### `POST /api/v2/placement/submit`
Requires Bearer auth. Evaluates placement answers (`{ "answers": { "PL-1A": 0, ... } }`), estimates current level & weakest skill, and persists summary in `placement_results_v2`.

### `GET /api/v2/study-plan`
Requires Bearer auth. Returns persisted personalized exam study plan (or generates a default plan from latest placement).

### `POST /api/v2/study-plan`
Requires Bearer auth. Generates and persists a personalized HSK study plan to target `exam_date`, `standard`, `target_level`, `daily_minutes`, and `weak_skill`.

### `POST /api/v2/exam/generate`
Requires Bearer auth. Generates a Dual-Standard CTI timed exam paper (`standard`, `level`, `mode: sprint|full`) with Listening audio scripts & replay lock (`2` plays L1–3, `1` play L4–6), Reading parts, and Writing prompts.

### `POST /api/v2/exam/submit`
Requires Bearer auth. Grades objective Listening/Reading & Tier-1 Writing on official CTI 200/300 scale and persists summary in `exam_v2_sessions`.

### `GET /api/v2/exam/history`
Requires Bearer auth. Lists recent Dual-Standard v2.0 exam sessions.

### `POST /api/v2/writing/grade`
Requires Bearer auth. Grades HSK 2–6 Writing on CTI 4-pillar rubric (0–25 × 4 = 100) with prompt-injection delimiter defense, 0-token Tier-1 checks, CLIProxyAPI AI rubric feedback, and deterministic fallback.

### `GET /api/v2/speaking/tasks`
Returns official HSK Speaking 3–6 tasks (`?level=3..6`) and NĐ 13/2023/NĐ-CP zero-raw-audio privacy notice.

### `POST /api/v2/speaking/evaluate`
Requires Bearer auth and `consent_accepted: true` (NĐ 13/2023/NĐ-CP). Evaluates HSK Speaking 3–6 attempt from ephemeral transcript/metadata ONLY (zero raw audio stored on server).

### `GET /api/v2/evaluations/history`
Requires Bearer auth. Lists recent Writing and Speaking rubric evaluations (`?kind=writing|speaking`).
