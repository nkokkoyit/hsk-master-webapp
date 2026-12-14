"use strict";

/**
 * HSK Master Studio — Frontend SPA Client
 * Strictly conforms to docs/openapi_contract.md
 * Security (GOTCHA-XSS-CV): All dynamic DOM is built strictly via
 * document.createElement and .textContent so XSS is structurally impossible.
 */

const STORAGE_TOKEN_KEY = "hsk_master_token";
const STORAGE_THEME_KEY = "hsk_master_theme";
const STORAGE_RATE_KEY = "hsk_master_speech_rate";

const TONE_META = {
  1: { short: "T1", name: "Thanh 1", contour: "55 · Ngang cao" },
  2: { short: "T2", name: "Thanh 2", contour: "35 · Lên cao" },
  3: { short: "T3", name: "Thanh 3", contour: "214 · Xuống rồi lên" },
  4: { short: "T4", name: "Thanh 4", contour: "51 · Xuống mạnh" },
  5: { short: "T5", name: "Thanh nhẹ", contour: "Nhẹ & ngắn" },
};

const TAB_TITLES = {
  overview: {
    title: "Tổng quan & Lộ trình HSK 1–6",
    subtitle: "Chuẩn giáo trình HSK từ A1 đến C2 · Giọng đọc zh-CN",
  },
  vocab: {
    title: "Học Từ vựng & Ngữ pháp",
    subtitle: "60 từ vựng cốt lõi & 12 cấu trúc ngữ pháp HSK 1–6 kèm ghi chú cá nhân",
  },
  srs: {
    title: "Ôn tập Flashcards SRS (SM-2)",
    subtitle: "Lặp lại ngắt quãng thông minh · Space lật thẻ · Phím 1–4 đánh giá",
  },
  pinyin: {
    title: "Luyện Pinyin & 4 Thanh điệu",
    subtitle: "Biểu đồ cao độ 5 mức, chuyển đổi Pinyin có dấu NFC & luyện nghe thanh điệu",
  },
  quiz: {
    title: "Làm Bài Quiz HSK",
    subtitle: "Kiểm tra nhanh theo cấp độ · Tự động thêm từ sai vào bộ ôn tập SRS",
  },
  exam: {
    title: "Thi thử HSK 1–6 (Move-37 Engine)",
    subtitle: "Đề thi 3 kỹ năng chuẩn 300 điểm · Move-37 Checkpoint · Kiểm định giáo trình 0-Token",
  },
  roleplay: {
    title: "Luyện Hội thoại Thực chiến & Phỏng vấn AI",
    subtitle: "Cá nhân hóa theo hồ sơ & từ SRS yếu · Hybrid 0-Token / CLIProxyAPI · Không lưu transcript",
  },
  progress: {
    title: "Tiến độ & Quyền riêng tư (NĐ 13/2023)",
    subtitle: "Biểu đồ thông thạo HSK 1–6 và toàn quyền kiểm soát dữ liệu cá nhân",
  },
};

const TONE_DRILL_BANK = [
  { hanzi: "妈", pinyin: "mā", tone: 1, meaning: "mẹ" },
  { hanzi: "麻", pinyin: "má", tone: 2, meaning: "cây gai / tê" },
  { hanzi: "马", pinyin: "mǎ", tone: 3, meaning: "con ngựa" },
  { hanzi: "骂", pinyin: "mà", tone: 4, meaning: "mắng" },
  { hanzi: "书", pinyin: "shū", tone: 1, meaning: "sách" },
  { hanzi: "茶", pinyin: "chá", tone: 2, meaning: "trà" },
  { hanzi: "水", pinyin: "shuǐ", tone: 3, meaning: "nước" },
  { hanzi: "对", pinyin: "duì", tone: 4, meaning: "đúng" },
  { hanzi: "天", pinyin: "tiān", tone: 1, meaning: "trời / ngày" },
  { hanzi: "流", pinyin: "liú", tone: 2, meaning: "chảy" },
  { hanzi: "好", pinyin: "hǎo", tone: 3, meaning: "tốt / khỏe" },
  { hanzi: "绿", pinyin: "lǜ", tone: 4, meaning: "màu xanh lá" },
];

const state = {
  activeTab: "overview",
  token: null,
  user: null,
  speechRate: 1.0,
  speechFallbackNotified: false,
  zhVoice: null,

  levels: [],
  progress: null,
  learnerProfile: null,

  vocabLevel: "1",
  vocabQuery: "",
  vocabItems: [],
  vocabById: new Map(),
  grammarItems: [],
  grammarExpanded: false,

  srsLevel: "",
  srsCards: [],
  srsInitialCount: 0,
  srsCompletedInSession: 0,
  srsIndex: 0,
  srsFlipped: false,
  srsSubmitting: false,

  pinyinLoaded: false,
  lastPinyinOutput: "",

  drillIndex: 0,
  drillCorrect: 0,
  drillTotal: 0,
  drillAnswered: false,

  quizLevel: 1,
  quizLimit: 5,
  quizQuestions: [],
  quizSelections: new Map(),
  quizSubmitted: false,
  quizLoadedOnce: false,

  examSession: null,
  examAnswers: {},
  examCheckpointSeq: 0,
  examTimerId: null,

  roleplayScenario: null,
  roleplayHistory: [],

  revealedPhone: null,
  lastFocusedBeforeModal: null,
};

/* ==========================================================================
   Safe DOM Construction Helpers (createElement + textContent only)
   ========================================================================== */

function el(tag, props, children) {
  const node = document.createElement(tag);
  if (props) {
    for (const [key, value] of Object.entries(props)) {
      if (value === undefined || value === null || value === false) continue;
      if (key === "className") {
        node.className = value;
      } else if (key === "textContent") {
        node.textContent = String(value);
      } else if (key === "dataset" && typeof value === "object") {
        for (const [dk, dv] of Object.entries(value)) {
          node.dataset[dk] = String(dv);
        }
      } else if (key === "on" && typeof value === "object") {
        for (const [ev, handler] of Object.entries(value)) {
          node.addEventListener(ev, handler);
        }
      } else if (key === "disabled" || key === "checked" || key === "hidden" || key === "required") {
        node[key] = Boolean(value);
      } else if (/^on[a-z]/i.test(key)) {
        throw new Error(`CSP Guard: use on:{event: fn} instead of inline attribute "${key}"`);
      } else {
        node.setAttribute(key, String(value));
      }
    }
  }
  if (children !== undefined && children !== null) {
    const list = Array.isArray(children) ? children : [children];
    for (const child of list) {
      if (child === undefined || child === null || child === false) continue;
      if (typeof child === "string" || typeof child === "number") {
        node.appendChild(document.createTextNode(String(child)));
      } else {
        node.appendChild(child);
      }
    }
  }
  return node;
}

function $(id) {
  return document.getElementById(id);
}

function showToast(message, isError) {
  const region = $("toast-region");
  if (!region) return;
  const toast = el("div", {
    className: isError ? "toast toast-error" : "toast",
    textContent: message,
  });
  region.appendChild(toast);
  window.setTimeout(() => {
    toast.remove();
  }, 4200);
}

/* ==========================================================================
   Accessible Tone & Pinyin Rendering (Color ALWAYS paired with T1..T5 text)
   ========================================================================== */

function normalizeToneNumber(t) {
  const n = Number(t);
  if (n >= 1 && n <= 4) return n;
  return 5;
}

function createToneBadge(toneNum, verbose) {
  const t = normalizeToneNumber(toneNum);
  const meta = TONE_META[t];
  const label = verbose ? `${meta.short} · ${meta.name}` : meta.short;
  return el("span", {
    className: `tone-badge tone-${t}`,
    title: `${meta.name} (${meta.contour})`,
    "aria-label": `${meta.name} (${meta.contour})`,
    textContent: label,
  });
}

function renderPinyinWithTones(container, pinyinText, tonesArray, pinyinNumbered) {
  container.replaceChildren();
  const wrapper = el("div", { className: "pinyin-row" });
  const text = (pinyinText || "").trim();
  const tones = Array.isArray(tonesArray) ? tonesArray.map(normalizeToneNumber) : [];
  const tokens = text ? text.split(/\s+/) : [];

  if (tokens.length > 0 && tokens.length === tones.length) {
    tokens.forEach((syl, idx) => {
      const tone = tones[idx];
      const group = el("span", { className: "pinyin-syllable-group" }, [
        el("span", {
          className: `pinyin-syllable tone-text-${tone}`,
          textContent: syl,
        }),
        createToneBadge(tone, false),
      ]);
      wrapper.appendChild(group);
    });
  } else {
    if (text) {
      wrapper.appendChild(
        el("span", { className: "pinyin-plain", textContent: text })
      );
    }
    tones.forEach((tone) => {
      wrapper.appendChild(createToneBadge(tone, false));
    });
  }

  if (pinyinNumbered) {
    wrapper.appendChild(
      el("span", {
        className: "pinyin-numbered-tag",
        textContent: `[${pinyinNumbered}]`,
      })
    );
  }

  container.appendChild(wrapper);
}

/* ==========================================================================
   Web Speech API Pronunciation (zh-CN) with Graceful Fallback
   ========================================================================== */

function initSpeechVoices() {
  if (!("speechSynthesis" in window)) return;
  const pickVoice = () => {
    const voices = window.speechSynthesis.getVoices() || [];
    state.zhVoice =
      voices.find((v) => v.lang && v.lang.toLowerCase() === "zh-cn") ||
      voices.find((v) => v.lang && v.lang.toLowerCase().startsWith("zh")) ||
      null;
  };
  pickVoice();
  if (typeof window.speechSynthesis.addEventListener === "function") {
    window.speechSynthesis.addEventListener("voiceschanged", pickVoice);
  } else {
    window.speechSynthesis.onvoiceschanged = pickVoice;
  }
}

function speakChinese(text) {
  const clean = (text || "").trim();
  if (!clean) return;
  if (!("speechSynthesis" in window) || typeof SpeechSynthesisUtterance === "undefined") {
    if (!state.speechFallbackNotified) {
      state.speechFallbackNotified = true;
      showToast(
        "Trình duyệt chưa hỗ trợ giọng đọc zh-CN — hãy tham khảo dấu thanh T1–T5 đi kèm.",
        false
      );
    }
    return;
  }
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(clean);
    utter.lang = "zh-CN";
    utter.rate = state.speechRate;
    if (state.zhVoice) {
      utter.voice = state.zhVoice;
    }
    utter.onerror = () => {
      if (!state.speechFallbackNotified) {
        state.speechFallbackNotified = true;
        showToast(
          "Không thể phát giọng đọc zh-CN trên thiết bị này — vui lòng xem ký hiệu thanh điệu T1–T5.",
          false
        );
      }
    };
    window.speechSynthesis.speak(utter);
  } catch (_err) {
    showToast("Không thể khởi động trình đọc Web Speech API.", true);
  }
}

/* ==========================================================================
   API Client (Bearer Token & Standard Error Envelope)
   ========================================================================== */

async function apiRequest(path, options) {
  const opts = options || {};
  const headers = {
    Accept: "application/json",
  };
  if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json; charset=utf-8";
  }
  if (state.token && !opts.skipAuth) {
    headers["Authorization"] = `Bearer ${state.token}`;
  }

  const response = await fetch(path, {
    method: opts.method || "GET",
    headers,
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
  });

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  } else {
    const raw = await response.text();
    try {
      data = JSON.parse(raw);
    } catch (_e) {
      data = { error: raw || `HTTP ${response.status}` };
    }
  }

  if (!response.ok) {
    if (response.status === 401 && state.token && !opts.ignoreAutoLogout) {
      clearSession(true);
    }
    const err = new Error((data && data.error) || `Lỗi máy chủ (${response.status})`);
    err.status = response.status;
    err.code = data && data.code;
    err.data = data;
    throw err;
  }

  return data;
}

/* ==========================================================================
   Authentication & Session State
   ========================================================================== */

function saveToken(token) {
  state.token = token;
  try {
    if (token) {
      localStorage.setItem(STORAGE_TOKEN_KEY, token);
    } else {
      localStorage.removeItem(STORAGE_TOKEN_KEY);
    }
  } catch (_err) {
    // Ignore storage quota errors in restricted browsers
  }
}

function clearSession(expiredNotice) {
  saveToken(null);
  state.user = null;
  state.progress = null;
  state.srsCards = [];
  state.revealedPhone = null;
  renderAuthUI();
  updateDueBadge(0);
  if (expiredNotice) {
    showToast("Phiên đăng nhập đã hết hạn hoặc đã bị thu hồi. Vui lòng đăng nhập lại.", true);
  }
  refreshActiveTabData();
}

function renderAuthUI() {
  const guestControls = $("auth-controls-guest");
  const userControls = $("auth-controls-user");
  const banner = $("onboarding-banner");
  const avatar = $("header-user-avatar");
  const nameEl = $("header-user-name");
  const subEl = $("header-user-sub");

  if (state.user) {
    guestControls.hidden = true;
    userControls.hidden = false;
    banner.hidden = true;

    const displayName = state.user.display_name || state.user.email || "Học viên";
    nameEl.textContent = displayName;
    avatar.textContent = displayName.trim().charAt(0).toUpperCase() || "H";

    const subParts = [];
    if (state.user.is_demo) subParts.push("Tài khoản Demo");
    if (state.user.phone_masked) subParts.push(state.user.phone_masked);
    else if (state.user.email) subParts.push(state.user.email);
    subEl.textContent = subParts.join(" · ");
  } else {
    guestControls.hidden = false;
    userControls.hidden = true;
    banner.hidden = false;
    nameEl.textContent = "";
    subEl.textContent = "";
  }
}

function updateDueBadge(count) {
  const badge = $("nav-due-badge");
  const num = Number(count) || 0;
  badge.textContent = String(num);
  badge.hidden = num <= 0;
}

async function handleDemoLogin() {
  try {
    const res = await apiRequest("/api/auth/demo", {
      method: "POST",
      body: {},
      skipAuth: true,
    });
    saveToken(res.token);
    state.user = res.user;
    state.revealedPhone = null;
    closeAuthModal();
    renderAuthUI();
    showToast(`Chào mừng ${state.user.display_name || "bạn"}! Đã kích hoạt Tài khoản Demo.`, false);
    await refreshAllAuthenticatedState();
  } catch (err) {
    showToast(`Không thể kích hoạt Demo: ${err.message}`, true);
  }
}

async function restoreSession() {
  let saved = null;
  try {
    saved = localStorage.getItem(STORAGE_TOKEN_KEY);
  } catch (_e) {
    saved = null;
  }
  if (!saved) {
    renderAuthUI();
    return;
  }
  state.token = saved;
  try {
    const res = await apiRequest("/api/auth/me", { ignoreAutoLogout: true });
    state.user = res.user;
    renderAuthUI();
  } catch (_err) {
    saveToken(null);
    state.user = null;
    renderAuthUI();
  }
}

async function refreshAllAuthenticatedState() {
  await Promise.all([loadOverviewData(), refreshDueBadgeQuiet()]);
  if (state.activeTab === "vocab") await loadVocabAndGrammar();
  if (state.activeTab === "srs") await loadSrsDue();
  if (state.activeTab === "progress") await loadProgressAndPrivacy();
}

async function refreshDueBadgeQuiet() {
  if (!state.token) {
    updateDueBadge(0);
    return;
  }
  try {
    const res = await apiRequest("/api/srs/due");
    updateDueBadge(res.due_count);
  } catch (_e) {
    // Non-blocking badge refresh
  }
}

/* ==========================================================================
   Auth Modal & Delete Modal
   ========================================================================== */

function openAuthModal(mode) {
  state.lastFocusedBeforeModal = document.activeElement;
  $("auth-form-error").hidden = true;
  setAuthModalMode(mode || "login");
  $("auth-modal-backdrop").hidden = false;
  const focusTarget = mode === "register" ? $("reg-name") : $("login-email");
  if (focusTarget) focusTarget.focus();
}

function closeAuthModal() {
  $("auth-modal-backdrop").hidden = true;
  if (state.lastFocusedBeforeModal && typeof state.lastFocusedBeforeModal.focus === "function") {
    state.lastFocusedBeforeModal.focus();
  }
}

function setAuthModalMode(mode) {
  const isReg = mode === "register";
  $("modal-tab-login").classList.toggle("active", !isReg);
  $("modal-tab-login").setAttribute("aria-selected", String(!isReg));
  $("modal-tab-register").classList.toggle("active", isReg);
  $("modal-tab-register").setAttribute("aria-selected", String(isReg));
  $("login-form").hidden = isReg;
  $("register-form").hidden = !isReg;
  $("auth-form-error").hidden = true;
}

function openDeleteModal() {
  state.lastFocusedBeforeModal = document.activeElement;
  $("delete-confirm-input").value = "";
  $("delete-form-error").hidden = true;
  $("delete-modal-backdrop").hidden = false;
  $("delete-confirm-input").focus();
}

function closeDeleteModal() {
  $("delete-modal-backdrop").hidden = true;
  if (state.lastFocusedBeforeModal && typeof state.lastFocusedBeforeModal.focus === "function") {
    state.lastFocusedBeforeModal.focus();
  }
}

/* ==========================================================================
   Navigation & Theme & Speed Controls
   ========================================================================== */

function switchTab(tabName) {
  if (!TAB_TITLES[tabName]) return;
  state.activeTab = tabName;

  document.querySelectorAll(".nav-item[data-tab]").forEach((btn) => {
    const active = btn.dataset.tab === tabName;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
  });

  document.querySelectorAll(".tab-panel").forEach((panel) => {
    const isTarget = panel.id === `panel-${tabName}`;
    panel.hidden = !isTarget;
    panel.classList.toggle("active", isTarget);
  });

  $("topbar-title").textContent = TAB_TITLES[tabName].title;
  $("topbar-subtitle").textContent = TAB_TITLES[tabName].subtitle;

  refreshActiveTabData();
}

function refreshActiveTabData() {
  if (state.activeTab === "overview") {
    loadOverviewData();
    loadOverviewProfile();
  } else if (state.activeTab === "vocab") {
    loadVocabAndGrammar();
  } else if (state.activeTab === "srs") {
    loadSrsDue();
  } else if (state.activeTab === "pinyin") {
    if (!state.pinyinLoaded) {
      state.pinyinLoaded = true;
      runPinyinConversion();
    }
  } else if (state.activeTab === "quiz") {
    if (!state.quizLoadedOnce) {
      loadQuiz();
    }
  } else if (state.activeTab === "exam") {
    renderExamTabState();
  } else if (state.activeTab === "roleplay") {
    loadRoleplayTab();
  } else if (state.activeTab === "progress") {
    loadProgressAndPrivacy();
  }
}

function initTheme() {
  let theme = "light";
  try {
    const saved = localStorage.getItem(STORAGE_THEME_KEY);
    if (saved === "dark" || saved === "light") {
      theme = saved;
    } else if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) {
      theme = "dark";
    }
  } catch (_e) {
    theme = "light";
  }
  applyTheme(theme);
}

function applyTheme(theme) {
  const isDark = theme === "dark";
  document.documentElement.setAttribute("data-theme", isDark ? "dark" : "light");
  const btn = $("btn-theme-toggle");
  btn.setAttribute("aria-pressed", String(isDark));
  $("theme-icon").textContent = isDark ? "☀" : "☾";
  $("theme-label").textContent = isDark ? "Chế độ sáng" : "Chế độ tối";
  try {
    localStorage.setItem(STORAGE_THEME_KEY, isDark ? "dark" : "light");
  } catch (_e) {
    // ignore
  }
}

function initSpeechRate() {
  let rate = 1.0;
  try {
    const saved = parseFloat(localStorage.getItem(STORAGE_RATE_KEY));
    if (saved === 0.75 || saved === 1.0) rate = saved;
  } catch (_e) {
    rate = 1.0;
  }
  setSpeechRate(rate);
}

function setSpeechRate(rate) {
  state.speechRate = rate;
  const slowBtn = $("btn-speed-slow");
  const normBtn = $("btn-speed-normal");
  slowBtn.classList.toggle("active", rate === 0.75);
  slowBtn.setAttribute("aria-pressed", String(rate === 0.75));
  normBtn.classList.toggle("active", rate === 1.0);
  normBtn.setAttribute("aria-pressed", String(rate === 1.0));
  try {
    localStorage.setItem(STORAGE_RATE_KEY, String(rate));
  } catch (_e) {
    // ignore
  }
}

/* ==========================================================================
   TAB 1: Overview & HSK 1-6 Roadmap
   ========================================================================== */

async function loadOverviewData() {
  try {
    const levelsRes = await apiRequest("/api/curriculum/levels");
    state.levels = Array.isArray(levelsRes.levels) ? levelsRes.levels : [];

    if (state.token) {
      try {
        state.progress = await apiRequest("/api/progress");
      } catch (_err) {
        state.progress = null;
      }
    } else {
      state.progress = null;
    }

    renderOverviewKpis();
    renderLevelCards();
  } catch (err) {
    showToast(`Không thể tải lộ trình HSK: ${err.message}`, true);
  }
}

function renderOverviewKpis() {
  const p = state.progress;
  if (p) {
    $("kpi-learned").textContent = `${p.total_learned} / ${p.total_vocab}`;
    $("kpi-enrolled-hint").textContent = `${p.total_enrolled} từ đang ôn trong SRS`;
    $("kpi-due").textContent = String(p.due_count);
    $("kpi-streak").textContent = `${p.streak_days} ngày`;
    $("kpi-reviews-hint").textContent = `${p.total_reviews} lượt ôn tập đã hoàn thành`;
    $("kpi-quiz-avg").textContent = `${Number(p.quiz_avg_score || 0).toFixed(1)}%`;
    $("kpi-quiz-count").textContent = `${p.quiz_attempts_count} lượt làm bài kiểm tra`;
    updateDueBadge(p.due_count);
  } else {
    const totalVocab = state.levels.reduce((sum, l) => sum + (l.vocab_count || 0), 0) || 60;
    $("kpi-learned").textContent = `0 / ${totalVocab}`;
    $("kpi-enrolled-hint").textContent = "Đăng nhập hoặc dùng Demo để lưu tiến độ";
    $("kpi-due").textContent = "0";
    $("kpi-streak").textContent = "0 ngày";
    $("kpi-reviews-hint").textContent = "Chưa có lượt ôn tập";
    $("kpi-quiz-avg").textContent = "0%";
    $("kpi-quiz-count").textContent = "0 lượt làm bài kiểm tra";
    updateDueBadge(0);
  }
}

function renderLevelCards() {
  const grid = $("levels-grid");
  grid.replaceChildren();

  if (!state.levels.length) {
    grid.appendChild(
      el("p", { className: "muted-text", textContent: "Chưa có dữ liệu lộ trình HSK." })
    );
    return;
  }

  state.levels.forEach((lvl) => {
    const total = Math.max(1, Number(lvl.vocab_count) || 10);
    const learned = Number(lvl.learned_count) || 0;
    const pct = Math.min(100, Math.round((learned / total) * 100));

    const fill = el("div", { className: "progress-fill" });
    fill.style.width = `${pct}%`;

    const card = el("article", { className: "level-card" }, [
      el("div", { className: "level-card-top" }, [
        el("div", null, [
          el("h3", { className: "level-title", textContent: lvl.title }),
          el("span", {
            className: "level-target",
            textContent: `Chuẩn chính thức: ${lvl.official_target_words} từ`,
          }),
        ]),
        el("span", { className: "badge badge-vermilion", textContent: lvl.cefr || `HSK ${lvl.level}` }),
      ]),
      el("p", { className: "level-desc", textContent: lvl.description_vi }),
      el("div", { className: "progress-bar-wrap" }, [
        el("div", { className: "progress-bar-label" }, [
          el("span", { textContent: `Đã thuộc: ${learned} / ${lvl.vocab_count} từ` }),
          el("span", { textContent: `${pct}%` }),
        ]),
        el(
          "div",
          {
            className: "progress-track",
            role: "progressbar",
            "aria-valuenow": pct,
            "aria-valuemin": 0,
            "aria-valuemax": 100,
            "aria-label": `Tiến độ ${lvl.title}`,
          },
          [fill]
        ),
      ]),
      el("div", { className: "level-stats-row" }, [
        el("span", {
          className: "badge badge-jade",
          textContent: `SRS: ${lvl.in_srs_count || 0}`,
        }),
        el("span", {
          className: lvl.due_count > 0 ? "badge badge-vermilion" : "badge badge-neutral",
          textContent: `Cần ôn: ${lvl.due_count || 0}`,
        }),
        el("span", {
          className: "badge badge-neutral",
          textContent: `${lvl.grammar_count || 0} ngữ pháp · ${lvl.quiz_count || 0} quiz`,
        }),
      ]),
      el("div", { className: "level-actions" }, [
        el("button", {
          type: "button",
          className: "btn btn-outline btn-sm",
          textContent: "Học từ",
          on: {
            click: () => {
              state.vocabLevel = String(lvl.level);
              syncVocabLevelPills();
              switchTab("vocab");
            },
          },
        }),
        el("button", {
          type: "button",
          className: "btn btn-outline btn-sm",
          textContent: "Ôn SRS",
          on: {
            click: () => {
              state.srsLevel = String(lvl.level);
              $("srs-level-select").value = String(lvl.level);
              switchTab("srs");
            },
          },
        }),
        el("button", {
          type: "button",
          className: "btn btn-primary btn-sm",
          textContent: "Quiz",
          on: {
            click: () => {
              state.quizLevel = Number(lvl.level);
              $("quiz-level-select").value = String(lvl.level);
              state.quizLoadedOnce = false;
              switchTab("quiz");
            },
          },
        }),
      ]),
    ]);

    grid.appendChild(card);
  });
}

/* ==========================================================================
   TAB 2: Vocabulary & Grammar
   ========================================================================== */

function syncVocabLevelPills() {
  document.querySelectorAll("#vocab-level-pills .pill-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.level === state.vocabLevel);
  });
}

async function loadVocabAndGrammar() {
  const params = new URLSearchParams();
  if (state.vocabLevel !== "all") {
    params.set("level", state.vocabLevel);
  }
  if (state.vocabQuery.trim()) {
    params.set("q", state.vocabQuery.trim());
  }

  const vocabUrl = `/api/curriculum/vocab${params.toString() ? `?${params.toString()}` : ""}`;
  const gramUrl =
    state.vocabLevel !== "all"
      ? `/api/curriculum/grammar?level=${encodeURIComponent(state.vocabLevel)}`
      : "/api/curriculum/grammar";

  try {
    const [vocabRes, gramRes] = await Promise.all([
      apiRequest(vocabUrl),
      apiRequest(gramUrl),
    ]);

    state.vocabItems = Array.isArray(vocabRes.items) ? vocabRes.items : [];
    state.vocabItems.forEach((item) => state.vocabById.set(item.id, item));
    state.grammarItems = Array.isArray(gramRes.items) ? gramRes.items : [];

    renderGrammarPanel();
    renderVocabGrid();
  } catch (err) {
    showToast(`Không thể tải từ vựng: ${err.message}`, true);
  }
}

function renderGrammarPanel() {
  const label = $("grammar-drawer-label");
  const list = $("grammar-list");
  const lvlLabel = state.vocabLevel === "all" ? "tất cả HSK 1–6" : `HSK ${state.vocabLevel}`;
  label.textContent = `Ngữ pháp trọng tâm ${lvlLabel} (${state.grammarItems.length} cấu trúc)`;

  list.replaceChildren();
  if (!state.grammarItems.length) {
    list.appendChild(el("p", { className: "muted-text", textContent: "Không có mục ngữ pháp nào." }));
    return;
  }

  state.grammarItems.forEach((g) => {
    const card = el("article", { className: "grammar-card" }, [
      el("div", { className: "vocab-card-head" }, [
        el("span", { className: "badge badge-vermilion", textContent: `HSK ${g.hsk_level}` }),
        el("button", {
          type: "button",
          className: "btn-mini-audio",
          "aria-label": `Nghe ví dụ ngữ pháp ${g.pattern}`,
          textContent: "🔊",
          on: { click: () => speakChinese(g.example_zh) },
        }),
      ]),
      el("div", { className: "grammar-pattern", lang: "zh-CN", textContent: g.pattern }),
      el("div", { className: "grammar-title", textContent: g.title_vi }),
      el("p", { className: "grammar-explanation", textContent: g.explanation_vi }),
      el("div", { className: "grammar-example" }, [
        el("div", { className: "example-zh", lang: "zh-CN", textContent: g.example_zh }),
        el("div", { className: "example-pinyin", textContent: g.example_pinyin }),
        el("div", { className: "example-vi", textContent: g.example_vi }),
      ]),
    ]);
    list.appendChild(card);
  });
}

function renderVocabGrid() {
  const grid = $("vocab-grid");
  const countEl = $("vocab-result-count");
  grid.replaceChildren();

  const lvlDesc = state.vocabLevel === "all" ? "HSK 1–6" : `HSK ${state.vocabLevel}`;
  countEl.textContent = `Hiển thị ${state.vocabItems.length} từ vựng (${lvlDesc})${
    state.vocabQuery.trim() ? ` khớp "${state.vocabQuery.trim()}"` : ""
  }`;

  if (!state.vocabItems.length) {
    grid.appendChild(
      el("div", { className: "empty-state-card" }, [
        el("h2", { textContent: "Không tìm thấy từ vựng phù hợp" }),
        el("p", { textContent: "Hãy thử đổi từ khóa tìm kiếm hoặc chọn cấp độ HSK khác." }),
      ])
    );
    return;
  }

  state.vocabItems.forEach((item) => {
    grid.appendChild(buildVocabCard(item));
  });
}

function buildVocabCard(item) {
  const pinyinHost = el("div");
  renderPinyinWithTones(pinyinHost, item.pinyin, item.tone_pattern, item.pinyin_numbered);

  const srsBtn = el("button", {
    type: "button",
    className: item.in_srs ? "btn btn-jade btn-sm" : "btn btn-primary btn-sm",
    textContent: item.in_srs ? "✓ Đã có trong SRS" : "+ Thêm vào SRS",
    on: {
      click: () => handleEnrollSrs(item, srsBtn),
    },
  });

  const notePreview = el("div", {
    className: "note-saved-preview",
    hidden: !item.note,
  });
  if (item.note) {
    notePreview.appendChild(el("strong", { textContent: "Ghi chú của bạn: " }));
    notePreview.appendChild(document.createTextNode(item.note));
  }

  const noteTextarea = el("textarea", {
    className: "note-textarea",
    maxlength: "1000",
    placeholder: "Viết mẹo nhớ, cách dùng hoặc lưu ý biến điệu thanh...",
    "aria-label": `Ghi chú cá nhân cho từ ${item.hanzi}`,
  });
  noteTextarea.value = item.note || "";

  const charCount = el("span", {
    className: "muted-text",
    textContent: `${noteTextarea.value.length} / 1000`,
  });
  noteTextarea.addEventListener("input", () => {
    charCount.textContent = `${noteTextarea.value.length} / 1000`;
  });

  const noteEditor = el("div", { className: "note-editor-box", hidden: true }, [
    noteTextarea,
    el("div", { className: "note-editor-footer" }, [
      charCount,
      el("div", { className: "vocab-badges-right" }, [
        el("button", {
          type: "button",
          className: "btn btn-ghost btn-xs",
          textContent: "Đóng",
          on: { click: () => { noteEditor.hidden = true; } },
        }),
        el("button", {
          type: "button",
          className: "btn btn-jade btn-xs",
          textContent: "Lưu ghi chú",
          on: {
            click: () => handleSaveNote(item, noteTextarea, notePreview, noteEditor),
          },
        }),
      ]),
    ]),
  ]);

  const toggleNoteBtn = el("button", {
    type: "button",
    className: "btn btn-outline btn-sm",
    textContent: item.note ? "✎ Sửa ghi chú" : "✎ Ghi chú cá nhân",
    on: {
      click: () => {
        if (!state.token) {
          showToast("Hãy đăng nhập hoặc bấm 'Vào học ngay (Demo)' để lưu ghi chú cá nhân.", false);
          openAuthModal("login");
          return;
        }
        noteEditor.hidden = !noteEditor.hidden;
        if (!noteEditor.hidden) noteTextarea.focus();
      },
    },
  });

  const rightBadges = [];
  if (item.learned) {
    rightBadges.push(el("span", { className: "badge badge-jade", textContent: "Đã thuộc" }));
  } else if (item.in_srs) {
    rightBadges.push(el("span", { className: "badge badge-gold", textContent: "Đang ôn SRS" }));
  }

  return el("article", { className: "vocab-card", dataset: { vocabId: item.id } }, [
    el("div", { className: "vocab-card-head" }, [
      el("div", { className: "vocab-badges-left" }, [
        el("span", { className: "badge badge-vermilion", textContent: `HSK ${item.hsk_level}` }),
        el("span", { className: "badge badge-neutral", textContent: item.part_of_speech }),
      ]),
      el("div", { className: "vocab-badges-right" }, rightBadges),
    ]),
    el("div", { className: "vocab-main-row" }, [
      el("div", { className: "hanzi-card", lang: "zh-CN", textContent: item.hanzi }),
      el("button", {
        type: "button",
        className: "btn-icon-audio",
        "aria-label": `Nghe phát âm từ ${item.hanzi}`,
        textContent: "🔊 Nghe",
        on: { click: () => speakChinese(item.hanzi) },
      }),
    ]),
    pinyinHost,
    el("div", { className: "vocab-meaning", textContent: item.meaning_vi }),
    el("div", { className: "vocab-example" }, [
      el("div", { className: "vocab-example-zh-row" }, [
        el("span", { className: "example-zh", lang: "zh-CN", textContent: item.example_zh }),
        el("button", {
          type: "button",
          className: "btn-mini-audio",
          "aria-label": `Nghe câu ví dụ: ${item.example_zh}`,
          textContent: "🔊",
          on: { click: () => speakChinese(item.example_zh) },
        }),
      ]),
      el("div", { className: "example-pinyin", textContent: item.example_pinyin }),
      el("div", { className: "example-vi", textContent: item.example_vi }),
    ]),
    item.grammar_tip_vi
      ? el("div", { className: "vocab-tip", textContent: `Mẹo: ${item.grammar_tip_vi}` })
      : null,
    notePreview,
    el("div", { className: "vocab-actions-row" }, [srsBtn, toggleNoteBtn]),
    noteEditor,
  ]);
}

async function handleEnrollSrs(item, button) {
  if (!state.token) {
    showToast("Vui lòng đăng nhập hoặc dùng Tài khoản Demo để thêm thẻ vào SRS.", false);
    openAuthModal("login");
    return;
  }
  button.disabled = true;
  try {
    const res = await apiRequest("/api/srs/enroll", {
      method: "POST",
      body: { vocab_id: item.id },
    });
    item.in_srs = true;
    button.className = "btn btn-jade btn-sm";
    button.textContent = "✓ Đã có trong SRS";
    showToast(
      res.already_enrolled
        ? `Từ "${item.hanzi}" đã có sẵn trong bộ SRS của bạn.`
        : `Đã thêm "${item.hanzi}" vào bộ ôn tập SRS!`,
      false
    );
    refreshDueBadgeQuiet();
  } catch (err) {
    showToast(`Không thể thêm vào SRS: ${err.message}`, true);
  } finally {
    button.disabled = false;
  }
}

async function handleSaveNote(item, textarea, previewEl, editorEl) {
  if (!state.token) {
    openAuthModal("login");
    return;
  }
  try {
    const res = await apiRequest(`/api/notes/${encodeURIComponent(item.id)}`, {
      method: "POST",
      body: { note: textarea.value },
    });
    item.note = res.note || "";
    textarea.value = item.note;
    previewEl.replaceChildren();
    if (item.note) {
      previewEl.hidden = false;
      previewEl.appendChild(el("strong", { textContent: "Ghi chú của bạn: " }));
      previewEl.appendChild(document.createTextNode(item.note));
    } else {
      previewEl.hidden = true;
    }
    editorEl.hidden = true;
    showToast(`Đã lưu ghi chú cho từ "${item.hanzi}".`, false);
  } catch (err) {
    showToast(`Không thể lưu ghi chú: ${err.message}`, true);
  }
}

/* ==========================================================================
   TAB 3: SRS Flashcards (SM-2)
   ========================================================================== */

async function loadSrsDue() {
  const emptyBox = $("srs-empty-state");
  const stage = $("srs-stage");
  const statusPill = $("srs-queue-status");
  $("srs-feedback-banner").hidden = true;

  if (!state.token) {
    stage.hidden = true;
    emptyBox.hidden = false;
    statusPill.textContent = "Cần đăng nhập";
    $("srs-empty-title").textContent = "Đăng nhập để bắt đầu ôn tập SRS (SM-2)";
    $("srs-empty-desc").textContent =
      "Tài khoản Demo đã được nạp sẵn thẻ HSK 1 để bạn trải nghiệm ngay thuật toán lặp lại ngắt quãng SM-2.";
    const actions = $("srs-empty-actions");
    actions.replaceChildren(
      el("button", {
        type: "button",
        className: "btn btn-primary",
        textContent: "Vào học ngay (Tài khoản Demo)",
        on: { click: handleDemoLogin },
      }),
      el("button", {
        type: "button",
        className: "btn btn-outline",
        textContent: "Đăng nhập / Đăng ký",
        on: { click: () => openAuthModal("login") },
      })
    );
    return;
  }

  const query = state.srsLevel ? `?level=${encodeURIComponent(state.srsLevel)}` : "";
  try {
    const res = await apiRequest(`/api/srs/due${query}`);
    state.srsCards = Array.isArray(res.cards) ? res.cards : [];
    state.srsInitialCount = state.srsCards.length;
    state.srsCompletedInSession = 0;
    state.srsIndex = 0;
    state.srsFlipped = false;

    if (!state.srsLevel) {
      updateDueBadge(res.due_count);
    }

    renderCurrentSrsCard();
  } catch (err) {
    showToast(`Không thể tải thẻ SRS: ${err.message}`, true);
  }
}

function renderCurrentSrsCard() {
  const emptyBox = $("srs-empty-state");
  const stage = $("srs-stage");
  const statusPill = $("srs-queue-status");

  const remaining = state.srsCards.length - state.srsIndex;
  if (remaining <= 0) {
    stage.hidden = true;
    emptyBox.hidden = false;
    statusPill.textContent = "0 thẻ cần ôn";
    $("srs-empty-title").textContent =
      state.srsCompletedInSession > 0
        ? `Tuyệt vời! Bạn đã hoàn thành ${state.srsCompletedInSession} thẻ ôn tập!`
        : "Không có thẻ nào đến hạn ôn tập";
    $("srs-empty-desc").textContent =
      "Bạn có thể thêm từ vựng mới vào SRS hoặc làm một bài Quiz HSK để tự động phát hiện từ cần ôn.";
    const actions = $("srs-empty-actions");
    actions.replaceChildren(
      el("button", {
        type: "button",
        className: "btn btn-primary",
        textContent: "Thêm từ vựng vào SRS",
        on: { click: () => switchTab("vocab") },
      }),
      el("button", {
        type: "button",
        className: "btn btn-outline",
        textContent: "Làm bài Quiz HSK",
        on: { click: () => switchTab("quiz") },
      })
    );
    return;
  }

  emptyBox.hidden = true;
  stage.hidden = false;

  const card = state.srsCards[state.srsIndex];
  state.srsFlipped = false;
  const fcEl = $("srs-flashcard");
  fcEl.classList.remove("is-flipped");
  fcEl.setAttribute("aria-pressed", "false");

  statusPill.textContent = `Thẻ ${state.srsIndex + 1} / ${state.srsCards.length} (Còn ${remaining})`;
  const pct = state.srsInitialCount > 0
    ? Math.round((state.srsCompletedInSession / state.srsInitialCount) * 100)
    : 0;
  $("srs-progress-fill").style.width = `${pct}%`;

  // Front
  $("fc-front-level").textContent = `HSK ${card.hsk_level}`;
  $("fc-front-hanzi").textContent = card.hanzi;
  const hintWrap = $("fc-front-pinyin-hint");
  renderPinyinWithTones(hintWrap, card.pinyin, card.tone_pattern, null);
  hintWrap.hidden = !$("srs-hint-pinyin").checked;

  // Back
  $("fc-back-level").textContent = `HSK ${card.hsk_level}`;
  $("fc-sm2-meta").textContent = `Lặp: ${card.repetitions} · Chu kỳ: ${card.interval_days} ngày · EF: ${Number(card.ease_factor).toFixed(2)}`;
  $("fc-back-hanzi").textContent = card.hanzi;
  renderPinyinWithTones($("fc-back-pinyin"), card.pinyin, card.tone_pattern, card.pinyin_numbered);
  $("fc-back-meaning").textContent = card.meaning_vi;
  $("fc-example-zh").textContent = card.example_zh || "";
  $("fc-example-pinyin").textContent = card.example_pinyin || "";
  $("fc-example-vi").textContent = card.example_vi || "";

  if (card.grammar_tip_vi) {
    $("fc-tip-box").hidden = false;
    $("fc-tip-text").textContent = card.grammar_tip_vi;
  } else {
    $("fc-tip-box").hidden = true;
  }

  if (card.note) {
    $("fc-note-box").hidden = false;
    $("fc-note-text").textContent = card.note;
  } else {
    $("fc-note-box").hidden = true;
  }
}

function toggleFlashcardFlip() {
  if ($("srs-stage").hidden) return;
  state.srsFlipped = !state.srsFlipped;
  const fcEl = $("srs-flashcard");
  fcEl.classList.toggle("is-flipped", state.srsFlipped);
  fcEl.setAttribute("aria-pressed", String(state.srsFlipped));
}

async function submitSrsRating(quality) {
  if (state.srsSubmitting || $("srs-stage").hidden) return;
  const card = state.srsCards[state.srsIndex];
  if (!card) return;

  state.srsSubmitting = true;
  document.querySelectorAll(".rate-btn").forEach((b) => { b.disabled = true; });

  try {
    const res = await apiRequest("/api/srs/review", {
      method: "POST",
      body: {
        vocab_id: card.vocab_id,
        quality: Number(quality),
      },
    });
    const updated = res.card;
    const banner = $("srs-feedback-banner");
    banner.hidden = false;
    banner.textContent = `Đã chấm "${updated.hanzi}" (q=${quality}) · Lịch ôn kế tiếp: sau ${updated.interval_days} ngày · Lần lặp: ${updated.repetitions} · Ease Factor: ${Number(updated.ease_factor).toFixed(2)}`;

    state.srsCompletedInSession += 1;
    state.srsIndex += 1;
    renderCurrentSrsCard();
    refreshDueBadgeQuiet();
  } catch (err) {
    showToast(`Lỗi cập nhật SRS: ${err.message}`, true);
  } finally {
    state.srsSubmitting = false;
    document.querySelectorAll(".rate-btn").forEach((b) => { b.disabled = false; });
  }
}

/* ==========================================================================
   TAB 4: Pinyin Converter & Tone Listening Mini-Drill
   ========================================================================== */

async function runPinyinConversion() {
  const inputVal = $("pinyin-input").value.trim();
  const display = $("pinyin-result-display");
  const badges = $("pinyin-result-badges");

  if (!inputVal) {
    display.textContent = "Hãy nhập Pinyin số (ví dụ: ni3 hao3)...";
    badges.replaceChildren();
    state.lastPinyinOutput = "";
    return;
  }

  try {
    const res = await apiRequest("/api/pinyin/convert", {
      method: "POST",
      body: { text: inputVal },
      skipAuth: true,
    });
    state.lastPinyinOutput = res.tone_marked || "";
    const tokens = (res.tone_marked || "").trim().split(/\s+/).filter(Boolean);
    const tones = Array.isArray(res.tones) ? res.tones.map(normalizeToneNumber) : [];

    display.replaceChildren();
    if (tokens.length > 0 && tokens.length === tones.length) {
      tokens.forEach((tok, idx) => {
        display.appendChild(
          el("span", {
            className: `tone-text-${tones[idx]}`,
            textContent: tok,
          })
        );
      });
    } else {
      display.textContent = res.tone_marked || "";
    }

    badges.replaceChildren();
    tones.forEach((t, idx) => {
      const sylLabel = tokens[idx] ? `${tokens[idx]} · ` : "";
      const meta = TONE_META[t];
      badges.appendChild(
        el("span", {
          className: `tone-badge tone-${t}`,
          "aria-label": `${sylLabel}${meta.name} (${meta.contour})`,
          textContent: `${sylLabel}${meta.short}`,
        })
      );
    });
  } catch (err) {
    showToast(`Lỗi chuyển đổi Pinyin: ${err.message}`, true);
  }
}

function renderDrillQuestion() {
  const item = TONE_DRILL_BANK[state.drillIndex % TONE_DRILL_BANK.length];
  state.drillAnswered = false;
  $("drill-clue").textContent = "Nhấn 'Nghe âm tiết' rồi chọn thanh điệu tương ứng (T1–T4).";
  const feedback = $("drill-feedback");
  feedback.hidden = true;
  feedback.className = "drill-feedback";
  $("drill-score-pill").textContent = `Đúng: ${state.drillCorrect} / ${state.drillTotal}`;
  document.querySelectorAll("#drill-options .drill-opt-btn").forEach((btn) => {
    btn.disabled = false;
  });
  return item;
}

function handleDrillAnswer(selectedTone) {
  if (state.drillAnswered) return;
  const item = TONE_DRILL_BANK[state.drillIndex % TONE_DRILL_BANK.length];
  state.drillAnswered = true;
  state.drillTotal += 1;
  const isCorrect = Number(selectedTone) === item.tone;
  if (isCorrect) state.drillCorrect += 1;

  $("drill-score-pill").textContent = `Đúng: ${state.drillCorrect} / ${state.drillTotal}`;
  const feedback = $("drill-feedback");
  feedback.hidden = false;
  feedback.className = `drill-feedback ${isCorrect ? "is-correct" : "is-wrong"}`;
  const meta = TONE_META[item.tone];
  feedback.textContent = isCorrect
    ? `Chính xác! 「${item.hanzi}」 (${item.pinyin}) là ${meta.short} · ${meta.name} (${meta.contour}) — nghĩa là "${item.meaning}".`
    : `Chưa đúng. Đáp án là ${meta.short} · ${meta.name}: 「${item.hanzi}」 (${item.pinyin} — ${item.meaning}).`;

  document.querySelectorAll("#drill-options .drill-opt-btn").forEach((btn) => {
    btn.disabled = true;
  });
}

/* ==========================================================================
   TAB 5: HSK Quiz & Auto-SRS Remediation
   ========================================================================== */

async function loadQuiz() {
  const level = Number($("quiz-level-select").value) || 1;
  const limit = Number($("quiz-limit-select").value) || 5;
  state.quizLevel = level;
  state.quizLimit = limit;
  state.quizSelections = new Map();
  state.quizSubmitted = false;
  state.quizLoadedOnce = true;

  $("quiz-results").hidden = true;
  $("quiz-results").replaceChildren();

  try {
    const res = await apiRequest(`/api/quiz?level=${level}&limit=${limit}`);
    state.quizQuestions = Array.isArray(res.questions) ? res.questions : [];
    renderQuizQuestions();
  } catch (err) {
    showToast(`Không thể tải đề Quiz: ${err.message}`, true);
  }
}

function renderQuizQuestions() {
  const container = $("quiz-container");
  const submitBar = $("quiz-submit-bar");
  const progressText = $("quiz-progress-text");
  container.replaceChildren();

  if (!state.quizQuestions.length) {
    submitBar.hidden = true;
    progressText.textContent = "";
    container.appendChild(
      el("div", { className: "empty-state-card" }, [
        el("h2", { textContent: "Chưa có câu hỏi Quiz cho cấp độ này" }),
      ])
    );
    return;
  }

  const list = el("div", { className: "quiz-questions-list" });
  const letters = ["A", "B", "C", "D"];

  state.quizQuestions.forEach((q, qIdx) => {
    const optGrid = el("div", {
      className: "quiz-options-grid",
      role: "radiogroup",
      "aria-label": `Câu ${qIdx + 1}`,
    });

    (q.options || []).forEach((optText, oIdx) => {
      const btn = el(
        "button",
        {
          type: "button",
          className: "quiz-option-btn",
          role: "radio",
          "aria-checked": "false",
          dataset: { qid: q.id, optIdx: oIdx },
          on: {
            click: () => {
              if (state.quizSubmitted) return;
              state.quizSelections.set(q.id, oIdx);
              optGrid.querySelectorAll(".quiz-option-btn").forEach((other) => {
                const chosen = Number(other.dataset.optIdx) === oIdx;
                other.classList.toggle("selected", chosen);
                other.setAttribute("aria-checked", String(chosen));
              });
              updateQuizSelectionStatus();
            },
          },
        },
        [
          el("span", { className: "quiz-opt-letter", textContent: letters[oIdx] || String(oIdx + 1) }),
          el("span", { textContent: optText }),
        ]
      );
      optGrid.appendChild(btn);
    });

    const card = el("article", { className: "quiz-card" }, [
      el("div", { className: "quiz-card-head" }, [
        el("span", { className: "badge badge-vermilion", textContent: `Câu ${qIdx + 1} / ${state.quizQuestions.length}` }),
        el("span", { className: "badge badge-neutral", textContent: `HSK ${q.hsk_level} · ${q.question_type || "trắc nghiệm"}` }),
      ]),
      el("p", { className: "quiz-prompt-vi", textContent: q.prompt_vi }),
      q.prompt_zh
        ? el("div", { className: "quiz-prompt-zh-row" }, [
            el("span", { className: "quiz-prompt-zh", lang: "zh-CN", textContent: q.prompt_zh }),
            el("button", {
              type: "button",
              className: "btn-mini-audio",
              "aria-label": `Nghe phát âm ${q.prompt_zh}`,
              textContent: "🔊",
              on: { click: () => speakChinese(q.prompt_zh) },
            }),
          ])
        : null,
      optGrid,
    ]);

    list.appendChild(card);
  });

  container.appendChild(list);
  submitBar.hidden = false;
  updateQuizSelectionStatus();
}

function updateQuizSelectionStatus() {
  const chosen = state.quizSelections.size;
  const total = state.quizQuestions.length;
  $("quiz-progress-text").textContent = `Đã chọn ${chosen} / ${total} câu`;
}

async function handleSubmitQuiz() {
  if (!state.token) {
    showToast("Hãy đăng nhập hoặc bật Tài khoản Demo để chấm điểm và lưu tiến độ Quiz!", false);
    openAuthModal("login");
    return;
  }

  if (state.quizSelections.size < state.quizQuestions.length) {
    showToast(
      `Bạn mới chọn ${state.quizSelections.size}/${state.quizQuestions.length} câu. Hãy hoàn thành tất cả các câu trước khi nộp bài.`,
      true
    );
    return;
  }

  const answers = state.quizQuestions.map((q) => ({
    question_id: q.id,
    selected_index: state.quizSelections.get(q.id),
  }));

  const submitBtn = $("btn-submit-quiz");
  submitBtn.disabled = true;

  try {
    const res = await apiRequest("/api/quiz/submit", {
      method: "POST",
      body: {
        level: state.quizLevel,
        answers,
      },
    });
    state.quizSubmitted = true;
    $("quiz-submit-bar").hidden = true;
    renderQuizResults(res);
    refreshDueBadgeQuiet();
  } catch (err) {
    showToast(`Không thể nộp bài Quiz: ${err.message}`, true);
  } finally {
    submitBtn.disabled = false;
  }
}

function renderQuizResults(res) {
  const resultsEl = $("quiz-results");
  resultsEl.replaceChildren();
  resultsEl.hidden = false;

  const pct = Number(res.pct || 0).toFixed(1);
  const verdict =
    res.pct >= 80
      ? "Xuất sắc! Bạn nắm rất vững kiến thức cấp độ này."
      : res.pct >= 60
      ? "Khá tốt! Hãy ôn lại các từ vừa nhầm để đạt 100%."
      : "Đừng nản nhé — các từ sai đã được tự động đưa vào bộ SRS để bạn ôn ngay!";

  resultsEl.appendChild(
    el("div", { className: "quiz-score-banner" }, [
      el("div", null, [
        el("span", { className: "badge badge-jade", textContent: `Kết quả Quiz HSK ${res.level}` }),
        el("div", { className: "quiz-score-big", textContent: `${res.score} / ${res.total} (${pct}%)` }),
        el("p", { className: "section-desc", textContent: verdict }),
      ]),
      el("div", { className: "onboarding-actions" }, [
        el("button", {
          type: "button",
          className: "btn btn-outline",
          textContent: "Làm lại đề mới",
          on: { click: loadQuiz },
        }),
      ]),
    ])
  );

  // Auto-SRS remediation callout for missed words
  const autoIds = Array.isArray(res.auto_enrolled_srs_ids) ? res.auto_enrolled_srs_ids : [];
  if (autoIds.length > 0) {
    const chips = autoIds.map((vid) => {
      const cached = state.vocabById.get(vid);
      const label = cached ? `${cached.hanzi} (${cached.pinyin}) [${vid}]` : vid;
      return el("span", { className: "badge badge-vermilion", textContent: label });
    });

    resultsEl.appendChild(
      el("div", { className: "auto-srs-callout" }, [
        el("div", null, [
          el("strong", {
            textContent: `Tự động thêm ${autoIds.length} từ sai vào Flashcards SRS để ôn ngay:`,
          }),
          el("div", { className: "level-stats-row" }, chips),
        ]),
        el("button", {
          type: "button",
          className: "btn btn-primary",
          textContent: "Ôn ngay trong SRS →",
          on: {
            click: () => {
              state.srsLevel = String(res.level);
              $("srs-level-select").value = String(res.level);
              switchTab("srs");
            },
          },
        }),
      ])
    );
  }

  // Per-question explanations
  const qMap = new Map(state.quizQuestions.map((q) => [q.id, q]));
  const details = Array.isArray(res.details) ? res.details : [];
  details.forEach((d, idx) => {
    const q = qMap.get(d.question_id);
    const chosenText = q && q.options ? q.options[d.selected_index] : `#${d.selected_index}`;
    const correctText = q && q.options ? q.options[d.correct_index] : `#${d.correct_index}`;

    resultsEl.appendChild(
      el("article", { className: `quiz-detail-card ${d.is_correct ? "correct" : "incorrect"}` }, [
        el("div", { className: "vocab-card-head" }, [
          el("strong", {
            textContent: `Câu ${idx + 1}: ${q ? q.prompt_vi : d.question_id}`,
          }),
          el("span", {
            className: d.is_correct ? "badge badge-jade" : "badge badge-vermilion",
            textContent: d.is_correct ? "✓ Chính xác" : "✕ Chưa đúng · Đã thêm vào SRS",
          }),
        ]),
        el("div", {
          className: "muted-text",
          textContent: `Bạn chọn: ${chosenText} | Đáp án đúng: ${correctText}`,
        }),
        el("div", { textContent: d.explanation_vi || "" }),
      ])
    );
  });

  resultsEl.scrollIntoView({ behavior: "smooth", block: "start" });
}

/* ==========================================================================
   TAB 6: Progress & Decree 13/2023 Privacy Controls
   ========================================================================== */

async function loadProgressAndPrivacy() {
  const guestCard = $("progress-guest-state");
  const authWrap = $("progress-authenticated");

  if (!state.token) {
    guestCard.hidden = false;
    authWrap.hidden = true;
    return;
  }

  guestCard.hidden = true;
  authWrap.hidden = false;

  try {
    const [progRes, meRes] = await Promise.all([
      apiRequest("/api/progress"),
      apiRequest("/api/auth/me"),
    ]);
    state.progress = progRes;
    state.user = meRes.user;
    renderAuthUI();
    renderProgressDashboard();
    renderPrivacyPanel();
  } catch (err) {
    showToast(`Không thể tải tiến độ & quyền riêng tư: ${err.message}`, true);
  }
}

function renderProgressDashboard() {
  const p = state.progress;
  const summary = $("progress-summary-grid");
  const bars = $("mastery-bars-container");
  summary.replaceChildren();
  bars.replaceChildren();
  if (!p) return;

  const cards = [
    { label: "Tổng từ đã thuộc", value: `${p.total_learned} / ${p.total_vocab}`, hint: `Đang học SRS: ${p.total_enrolled}` },
    { label: "Tổng lượt ôn SRS", value: String(p.total_reviews), hint: `Đang đến hạn: ${p.due_count} thẻ` },
    { label: "Chuỗi ngày học", value: `${p.streak_days} ngày`, hint: "Tính theo ngày UTC liên tiếp" },
    { label: "Điểm Quiz TB", value: `${Number(p.quiz_avg_score || 0).toFixed(1)}%`, hint: `${p.quiz_attempts_count} lượt làm bài` },
  ];

  cards.forEach((c) => {
    summary.appendChild(
      el("article", { className: "kpi-card" }, [
        el("span", { className: "kpi-label", textContent: c.label }),
        el("strong", { className: "kpi-value", textContent: c.value }),
        el("span", { className: "kpi-hint", textContent: c.hint }),
      ])
    );
  });

  (p.levels || []).forEach((lvl) => {
    const pct = Math.min(100, Math.max(0, Number(lvl.mastery_pct) || 0));
    const fill = el("div", { className: "progress-fill" });
    fill.style.width = `${pct}%`;

    bars.appendChild(
      el("div", { className: "mastery-row" }, [
        el("div", { className: "mastery-row-label" }, [
          document.createTextNode(lvl.title || `HSK ${lvl.level}`),
          el("span", {
            className: "mastery-row-sub",
            textContent: `Thuộc ${lvl.learned_count}/${lvl.vocab_count} · SRS ${lvl.enrolled_count} · Cần ôn ${lvl.due_count}`,
          }),
        ]),
        el(
          "div",
          {
            className: "progress-track",
            role: "progressbar",
            "aria-valuenow": pct,
            "aria-valuemin": 0,
            "aria-valuemax": 100,
            "aria-label": `${lvl.title}: ${pct}%`,
          },
          [fill]
        ),
        el("div", { className: "mastery-pct-col", textContent: `${pct.toFixed(1)}%` }),
      ])
    );
  });
}

function renderPrivacyPanel() {
  const u = state.user;
  const phoneEl = $("privacy-phone-display");
  const revealBtn = $("btn-reveal-phone");
  const hideBtn = $("btn-hide-phone");
  const receipt = $("privacy-audit-receipt");

  if (!u) return;

  if (state.revealedPhone) {
    phoneEl.textContent = state.revealedPhone.phone;
    hideBtn.hidden = false;
    receipt.hidden = false;
    receipt.textContent = `Đã ghi nhật ký kiểm toán NĐ 13/2023 · Audit ID: ${state.revealedPhone.audit_id} · Thời điểm: ${state.revealedPhone.recorded_at}`;
  } else {
    hideBtn.hidden = true;
    receipt.hidden = true;
    if (u.has_phone && u.phone_masked) {
      phoneEl.textContent = `${u.phone_masked} (đã che)`;
      revealBtn.disabled = false;
    } else {
      phoneEl.textContent = "Chưa cung cấp số điện thoại";
      revealBtn.disabled = true;
    }
  }
}

async function handleRevealPhone(event) {
  event.preventDefault();
  const reason = $("reveal-reason-input").value.trim();
  if (reason.length < 3) {
    showToast("Vui lòng nhập lý do xem SĐT (tối thiểu 3 ký tự) để ghi Audit Log.", true);
    return;
  }

  const btn = $("btn-reveal-phone");
  btn.disabled = true;
  try {
    const res = await apiRequest("/api/privacy/reveal-phone", {
      method: "POST",
      body: { reason },
    });
    state.revealedPhone = res;
    renderPrivacyPanel();
    showToast(`Đã hiển thị SĐT đầy đủ và ghi Audit Log (${res.audit_id}).`, false);
  } catch (err) {
    showToast(`Không thể hiển thị SĐT: ${err.message}`, true);
  } finally {
    btn.disabled = !(state.user && state.user.has_phone);
  }
}

async function handleExportData() {
  const status = $("export-status-text");
  const btn = $("btn-export-data");
  btn.disabled = true;
  status.textContent = "Đang tổng hợp dữ liệu cá nhân...";
  try {
    const data = await apiRequest("/api/privacy/export");
    const jsonBlob = new Blob([JSON.stringify(data, null, 2)], {
      type: "application/json;charset=utf-8",
    });
    const url = URL.createObjectURL(jsonBlob);
    const a = document.createElement("a");
    a.href = url;
    const uid = (data.profile && data.profile.id) || "learner";
    a.download = `hsk-master-export-${uid}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1500);

    const srsCount = Array.isArray(data.srs_cards) ? data.srs_cards.length : 0;
    const notesCount = Array.isArray(data.notes) ? data.notes.length : 0;
    const quizCount = Array.isArray(data.quiz_history) ? data.quiz_history.length : 0;
    const auditCount = Array.isArray(data.pii_audit) ? data.pii_audit.length : 0;
    status.textContent = `Đã tải xuống JSON (${srsCount} thẻ SRS, ${notesCount} ghi chú, ${quizCount} bài Quiz, ${auditCount} dòng Audit Log).`;
    showToast("Đã xuất toàn bộ dữ liệu cá nhân (.json) thành công!", false);
  } catch (err) {
    status.textContent = "";
    showToast(`Lỗi xuất dữ liệu: ${err.message}`, true);
  } finally {
    btn.disabled = false;
  }
}

async function handleDeleteAccountConfirm() {
  const errEl = $("delete-form-error");
  const confirmVal = $("delete-confirm-input").value.trim().toUpperCase();
  if (confirmVal !== "XOA") {
    errEl.textContent = 'Vui lòng nhập chính xác chữ "XOA" để xác nhận xóa vĩnh viễn.';
    errEl.hidden = false;
    return;
  }

  const btn = $("btn-confirm-delete");
  btn.disabled = true;
  errEl.hidden = true;
  try {
    const res = await apiRequest("/api/privacy/account", {
      method: "DELETE",
    });
    closeDeleteModal();
    clearSession(false);
    showToast(`Đã xóa vĩnh viễn tài khoản (${res.user_id}) và toàn bộ dữ liệu liên quan.`, false);
    switchTab("overview");
  } catch (err) {
    errEl.textContent = err.message;
    errEl.hidden = false;
  } finally {
    btn.disabled = false;
  }
}

/* ==========================================================================
   Tab 6: Mock Exam Engine (Move-37) & 0-Token Curriculum Validator (v1.2 Sync)
   ========================================================================== */

function stopExamTimer() {
  if (state.examTimerId) {
    window.clearInterval(state.examTimerId);
    state.examTimerId = null;
  }
}

function formatExamClock(totalSec) {
  const s = Math.max(0, Math.floor(totalSec));
  const mm = String(Math.floor(s / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}

function renderExamTabState() {
  const isAuthed = Boolean(state.token && state.user);
  $("exam-guest-state").hidden = isAuthed;
  const histCard = $("exam-history-card");
  if (histCard) histCard.hidden = !isAuthed;
  if (!isAuthed) {
    $("exam-setup-card").hidden = true;
    $("exam-active-stage").hidden = true;
    $("exam-result-card").hidden = true;
    return;
  }
  const hasActive = Boolean(state.examSession && state.examSession.status === "IN_PROGRESS");
  $("exam-setup-card").hidden = hasActive || !$("exam-result-card").hidden;
  $("exam-active-stage").hidden = !hasActive;
  loadExamHistory();
}

async function loadExamHistory() {
  if (!state.token) return;
  const list = $("exam-history-list");
  if (!list) return;
  try {
    const res = await apiRequest("/api/exam/history?limit=10");
    const items = Array.isArray(res.items) ? res.items : [];
    list.replaceChildren();
    if (!items.length) {
      list.appendChild(el("div", { className: "muted-text", textContent: "Chưa có lịch sử thi thử HSK." }));
      return;
    }
    items.forEach((item) => {
      const scoreLabel = item.score_total !== null && item.score_total !== undefined
        ? `${item.score_total}/300 (${item.passed ? "ĐẠT" : "CHƯA ĐẠT"})`
        : "Đang làm bài";
      const bd = item.skill_breakdown_pct || {};
      const detailText = item.skill_breakdown_pct
        ? `Nghe ${bd.listening ?? 0}% · Đọc ${bd.reading ?? 0}% · Viết ${bd.writing ?? 0}%`
        : `Hạn nộp: ${String(item.deadline_at || "").slice(0, 16).replace("T", " ")}`;
      const row = el("div", { className: "exam-history-row" }, [
        el("strong", { textContent: `HSK ${item.hsk_level} — ${scoreLabel}` }),
        el("div", { className: "muted-text", textContent: detailText }),
      ]);
      list.appendChild(row);
    });
  } catch (err) {
    list.textContent = `Không tải được lịch sử thi: ${err.message}`;
  }
}

async function enrollWeakExamVocabToSrs(vocabIds, triggerBtn) {
  if (!Array.isArray(vocabIds) || !vocabIds.length) return;
  if (triggerBtn) triggerBtn.disabled = true;
  let enrolledCount = 0;
  try {
    for (const vid of vocabIds) {
      await apiRequest("/api/srs/enroll", {
        method: "POST",
        body: { vocab_id: vid },
      });
      enrolledCount += 1;
    }
    showToast(`Đã nạp ${enrolledCount} từ yếu vào bộ Flashcards SRS SM-2!`, false);
    if (triggerBtn) triggerBtn.textContent = `✓ Đã nạp ${enrolledCount} từ vào SRS`;
    await loadOverviewData();
  } catch (err) {
    showToast(`Lỗi nạp SRS: ${err.message}`, true);
    if (triggerBtn) triggerBtn.disabled = false;
  }
}

async function runCurriculumValidator() {
  const out = $("exam-validator-output");
  out.textContent = "Đang kiểm định 0-Token...";
  try {
    const res = await apiRequest("/api/curriculum/validate", { skipAuth: true });
    out.replaceChildren();
    const lines = [
      `Trạng thái: ${res.valid ? "PASS (100% Toàn vẹn)" : "FAIL"}`,
      `Từ vựng NFC: ${res.vocab_checked}/60 · Quiz: ${res.quiz_checked}/30`,
      `Sai lệch Pinyin: ${res.pinyin_mismatches_count} · Lỗi cấu trúc: ${res.hard_errors_count}`,
      "Chi phí LLM: 0 tokens (Deterministic Gate)",
    ];
    lines.forEach((line) => out.appendChild(el("div", { textContent: line })));
  } catch (err) {
    out.textContent = `Lỗi kiểm định: ${err.message}`;
  }
}

async function saveExamCheckpoint(qid, value) {
  if (!state.examSession) return;
  state.examAnswers[qid] = value;
  const nextSeq = state.examCheckpointSeq + 1;
  try {
    const res = await apiRequest(`/api/exam/${encodeURIComponent(state.examSession.session_id)}/checkpoint`, {
      method: "POST",
      body: { checkpoint_seq: nextSeq, answers: { [qid]: value } },
    });
    if (res.applied) {
      state.examCheckpointSeq = res.last_checkpoint_seq;
      $("exam-checkpoint-status").textContent =
        `Move-37 Checkpoint: seq #${res.last_checkpoint_seq} · Đã lưu ${res.saved_answers_count}/${state.examSession.questions.length} câu`;
    }
  } catch (err) {
    $("exam-checkpoint-status").textContent = `⚠ Lưu nháp bị từ chối: ${err.message}`;
    showToast(err.message, true);
  }
}

function renderActiveExamQuestions() {
  const list = $("exam-questions-list");
  list.replaceChildren();
  if (!state.examSession) return;

  state.examSession.questions.forEach((q, idx) => {
    const card = el("article", { className: "studio-card exam-question-card" });
    const head = el("div", { className: "exam-q-head" }, [
      el("span", { className: "badge badge-jade", textContent: `${q.section.toUpperCase()} · ${q.points}đ` }),
      el("span", { className: "muted-text", textContent: q.qid }),
    ]);
    card.appendChild(head);
    card.appendChild(el("h4", { className: "exam-q-prompt", textContent: `Câu ${idx + 1}. ${q.prompt}` }));

    if (q.section === "listening" || q.section === "reading") {
      if (q.section === "listening") {
        const audioBtn = el("button", {
          type: "button",
          className: "btn btn-outline btn-sm",
          textContent: "🔊 Nghe đề tiếng Trung (zh-CN)",
          on: { click: () => speakChinese(q.prompt) },
        });
        card.appendChild(audioBtn);
      }
      const grid = el("div", { className: "quiz-options-grid" });
      (q.options || []).forEach((opt, oi) => {
        const btn = el("button", {
          type: "button",
          className: "quiz-opt-btn",
          textContent: `${String.fromCharCode(65 + oi)}. ${opt}`,
          on: {
            click: () => {
              Array.from(grid.children).forEach((child, ci) => {
                child.classList.toggle("selected", ci === oi);
              });
              saveExamCheckpoint(q.qid, oi);
            },
          },
        });
        grid.appendChild(btn);
      });
      card.appendChild(grid);
    } else {
      const ta = el("textarea", {
        className: "input-control",
        rows: 3,
        placeholder: `Nhập câu tiếng Trung có chứa 「${q.required_hanzi || ""}」...`,
      });
      ta.addEventListener("change", () => saveExamCheckpoint(q.qid, ta.value));
      card.appendChild(ta);
    }

    list.appendChild(card);
  });
}

async function handleStartExam() {
  if (!state.token) {
    openAuthModal("login");
    return;
  }
  const hskLevel = Number($("exam-level-select").value);
  const durationSec = Number($("exam-duration-select").value);
  const btn = $("btn-start-exam");
  btn.disabled = true;
  try {
    const session = await apiRequest("/api/exam/start", {
      method: "POST",
      body: { hsk_level: hskLevel, duration_sec: durationSec },
    });
    state.examSession = session;
    state.examAnswers = {};
    state.examCheckpointSeq = 0;

    $("exam-setup-card").hidden = true;
    $("exam-result-card").hidden = true;
    $("exam-active-stage").hidden = false;
    $("exam-hud-title").textContent = `Đề thi HSK ${session.hsk_level} (${session.session_id})`;
    $("exam-checkpoint-status").textContent = "Move-37 Checkpoint: seq #0 · Sẵn sàng lưu nháp";

    renderActiveExamQuestions();
    stopExamTimer();
    const deadlineMs = Date.parse(session.deadline_at);
    const updateClock = () => {
      const remain = Math.ceil((deadlineMs - Date.now()) / 1000);
      $("exam-timer-text").textContent = formatExamClock(remain);
      if (remain <= 0) stopExamTimer();
    };
    updateClock();
    state.examTimerId = window.setInterval(updateClock, 500);
  } catch (err) {
    showToast(err.message, true);
  } finally {
    btn.disabled = false;
  }
}

async function handleSubmitExam() {
  if (!state.examSession) return;
  const btn = $("btn-submit-exam");
  btn.disabled = true;
  stopExamTimer();
  try {
    const result = await apiRequest(`/api/exam/${encodeURIComponent(state.examSession.session_id)}/submit`, {
      method: "POST",
      body: { answers: state.examAnswers },
    });
    state.examSession = null;
    $("exam-active-stage").hidden = true;
    const card = $("exam-result-card");
    card.replaceChildren();
    card.hidden = false;

    card.appendChild(
      el("span", {
        className: result.passed ? "badge badge-jade" : "badge badge-vermilion",
        textContent: result.passed ? "ĐẠT CHUẨN HSK (≥ 180đ)" : "CHƯA ĐẠT (< 180đ)",
      })
    );
    card.appendChild(el("h2", { textContent: `Tổng điểm: ${result.score_total} / 300` }));

    const breakdown = result.skill_breakdown_pct || {};
    card.appendChild(
      el("p", {
        className: "card-desc",
        textContent: `Nghe: ${breakdown.listening ?? 0}% · Đọc: ${breakdown.reading ?? 0}% · Viết: ${breakdown.writing ?? 0}%`,
      })
    );

    const weakIds = result.recommended_srs_vocab_ids || [];
    const weakItems = result.recommended_srs_items || [];
    if (weakIds.length > 0) {
      const summaryText = weakItems.length > 0
        ? weakItems.map((it) => `${it.hanzi} (${it.pinyin} — ${it.meaning_vi})`).join(" · ")
        : weakIds.join(", ");
      card.appendChild(
        el("p", {
          className: "muted-text",
          textContent: `Từ yếu cần ôn bù SRS (${weakIds.length} từ): ${summaryText}`,
        })
      );
    }

    const actionButtons = [
      el("button", {
        type: "button",
        className: "btn btn-primary",
        textContent: "Làm đề thi mới",
        on: {
          click: () => {
            card.hidden = true;
            $("exam-setup-card").hidden = false;
          },
        },
      }),
    ];

    if (weakIds.length > 0) {
      const enrollBtn = el("button", {
        type: "button",
        className: "btn btn-outline",
        textContent: `Nạp ${weakIds.length} từ yếu vào SRS`,
      });
      enrollBtn.addEventListener("click", () => enrollWeakExamVocabToSrs(weakIds, enrollBtn));
      actionButtons.push(enrollBtn);
    }

    actionButtons.push(
      el("button", {
        type: "button",
        className: "btn btn-outline",
        textContent: "Mở Flashcards SRS",
        on: { click: () => switchTab("srs") },
      })
    );

    card.appendChild(el("div", { className: "exam-actions-row" }, actionButtons));
    showToast(`Đã chấm bài thi HSK: ${result.score_total}/300 điểm.`, false);
    await loadExamHistory();
  } catch (err) {
    showToast(err.message, true);
  } finally {
    btn.disabled = false;
  }
}

async function handleLogoutAll() {
  const btn = $("btn-logout-all");
  btn.disabled = true;
  try {
    const res = await apiRequest("/api/auth/logout-all", { method: "POST" });
    clearSession(false);
    showToast(`Đã thu hồi toàn bộ ${res.revoked_sessions} phiên đăng nhập trên mọi thiết bị.`, false);
    switchTab("overview");
  } catch (err) {
    showToast(err.message, true);
  } finally {
    btn.disabled = false;
  }
}

/* ==========================================================================
   Event Wiring & Keyboard Accessibility
   ========================================================================== */

function wireEvents() {
  // Sidebar navigation tabs
  document.querySelectorAll(".nav-item[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  // Theme toggle
  $("btn-theme-toggle").addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme");
    applyTheme(current === "dark" ? "light" : "dark");
  });

  // Pronunciation speed toggle
  $("btn-speed-slow").addEventListener("click", () => setSpeechRate(0.75));
  $("btn-speed-normal").addEventListener("click", () => setSpeechRate(1.0));

  // Demo & Auth triggers
  $("btn-header-demo").addEventListener("click", handleDemoLogin);
  $("btn-banner-demo").addEventListener("click", handleDemoLogin);
  $("btn-modal-demo").addEventListener("click", handleDemoLogin);
  $("btn-progress-demo").addEventListener("click", handleDemoLogin);
  $("btn-exam-demo").addEventListener("click", handleDemoLogin);

  $("btn-header-auth").addEventListener("click", () => openAuthModal("login"));
  $("btn-banner-auth").addEventListener("click", () => openAuthModal("register"));
  $("btn-progress-auth").addEventListener("click", () => openAuthModal("login"));
  $("btn-exam-auth").addEventListener("click", () => openAuthModal("login"));
  $("btn-logout").addEventListener("click", () => {
    clearSession(false);
    showToast("Đã đăng xuất khỏi tài khoản.", false);
  });

  // Tab 6: Mock Exam, History & 0-Token Validator
  $("btn-start-exam").addEventListener("click", handleStartExam);
  $("btn-submit-exam").addEventListener("click", handleSubmitExam);
  $("btn-run-validator").addEventListener("click", runCurriculumValidator);
  $("btn-refresh-exam-history").addEventListener("click", loadExamHistory);

  // Tab 7: Global Session Revocation
  $("btn-logout-all").addEventListener("click", handleLogoutAll);

  // Auth modal tabs & close
  $("modal-tab-login").addEventListener("click", () => setAuthModalMode("login"));
  $("modal-tab-register").addEventListener("click", () => setAuthModalMode("register"));
  $("btn-close-auth-modal").addEventListener("click", closeAuthModal);
  $("auth-modal-backdrop").addEventListener("click", (e) => {
    if (e.target === $("auth-modal-backdrop")) closeAuthModal();
  });

  // Login submit
  $("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = $("auth-form-error");
    errEl.hidden = true;
    const btn = $("btn-login-submit");
    btn.disabled = true;
    try {
      const res = await apiRequest("/api/auth/login", {
        method: "POST",
        skipAuth: true,
        body: {
          email: $("login-email").value.trim(),
          password: $("login-password").value,
        },
      });
      saveToken(res.token);
      state.user = res.user;
      state.revealedPhone = null;
      closeAuthModal();
      renderAuthUI();
      showToast(`Đăng nhập thành công! Chào ${state.user.display_name}.`, false);
      await refreshAllAuthenticatedState();
    } catch (err) {
      errEl.textContent = err.message;
      errEl.hidden = false;
    } finally {
      btn.disabled = false;
    }
  });

  // Register submit
  $("register-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = $("auth-form-error");
    errEl.hidden = true;
    const btn = $("btn-register-submit");
    btn.disabled = true;
    const rawPhone = $("reg-phone").value.trim();
    const payload = {
      display_name: $("reg-name").value.trim(),
      email: $("reg-email").value.trim(),
      password: $("reg-password").value,
      phone: rawPhone ? rawPhone : null,
    };
    try {
      const res = await apiRequest("/api/auth/register", {
        method: "POST",
        skipAuth: true,
        body: payload,
      });
      saveToken(res.token);
      state.user = res.user;
      state.revealedPhone = null;
      closeAuthModal();
      renderAuthUI();
      showToast(`Tạo tài khoản thành công! Chào mừng ${state.user.display_name}.`, false);
      await refreshAllAuthenticatedState();
    } catch (err) {
      errEl.textContent = err.message;
      errEl.hidden = false;
    } finally {
      btn.disabled = false;
    }
  });

  // Overview KPI shortcut
  $("btn-kpi-goto-srs").addEventListener("click", () => switchTab("srs"));

  // Tab 2: Vocab level pills, debounced search, collapsible grammar
  document.querySelectorAll("#vocab-level-pills .pill-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.vocabLevel = btn.dataset.level;
      syncVocabLevelPills();
      loadVocabAndGrammar();
    });
  });

  let searchTimer = null;
  $("vocab-search-input").addEventListener("input", (e) => {
    state.vocabQuery = e.target.value;
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(() => {
      loadVocabAndGrammar();
    }, 220);
  });

  $("btn-toggle-grammar").addEventListener("click", () => {
    state.grammarExpanded = !state.grammarExpanded;
    $("btn-toggle-grammar").setAttribute("aria-expanded", String(state.grammarExpanded));
    $("grammar-panel-body").hidden = !state.grammarExpanded;
  });

  // Tab 3: SRS Flashcards
  $("srs-level-select").addEventListener("change", (e) => {
    state.srsLevel = e.target.value;
    loadSrsDue();
  });

  $("srs-hint-pinyin").addEventListener("change", (e) => {
    $("fc-front-pinyin-hint").hidden = !e.target.checked;
  });

  $("srs-flashcard").addEventListener("click", () => toggleFlashcardFlip());
  $("srs-flashcard").addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      toggleFlashcardFlip();
    }
  });

  $("btn-srs-flip").addEventListener("click", toggleFlashcardFlip);

  $("btn-fc-audio-front").addEventListener("click", (e) => {
    e.stopPropagation();
    const card = state.srsCards[state.srsIndex];
    if (card) speakChinese(card.hanzi);
  });

  $("btn-fc-audio-back").addEventListener("click", (e) => {
    e.stopPropagation();
    const card = state.srsCards[state.srsIndex];
    if (card) speakChinese(card.hanzi);
  });

  $("btn-fc-audio-example").addEventListener("click", (e) => {
    e.stopPropagation();
    const card = state.srsCards[state.srsIndex];
    if (card && card.example_zh) speakChinese(card.example_zh);
  });

  document.querySelectorAll(".rate-btn[data-quality]").forEach((btn) => {
    btn.addEventListener("click", () => submitSrsRating(Number(btn.dataset.quality)));
  });

  // Tab 4: Pinyin & Tones
  document.querySelectorAll(".tone-card[data-tone-sample]").forEach((card) => {
    card.addEventListener("click", () => {
      speakChinese(card.dataset.toneSample);
    });
  });

  $("pinyin-converter-form").addEventListener("submit", (e) => {
    e.preventDefault();
    runPinyinConversion();
  });

  document.querySelectorAll(".chip-btn[data-preset]").forEach((chip) => {
    chip.addEventListener("click", () => {
      $("pinyin-input").value = chip.dataset.preset;
      runPinyinConversion();
    });
  });

  $("btn-copy-pinyin").addEventListener("click", async () => {
    if (!state.lastPinyinOutput) return;
    try {
      await navigator.clipboard.writeText(state.lastPinyinOutput);
      showToast("Đã sao chép Pinyin có dấu vào bộ nhớ tạm!", false);
    } catch (_e) {
      showToast("Không thể truy cập clipboard trên trình duyệt này.", true);
    }
  });

  // Tone listening drill
  $("btn-drill-play").addEventListener("click", () => {
    const item = TONE_DRILL_BANK[state.drillIndex % TONE_DRILL_BANK.length];
    speakChinese(item.hanzi);
  });

  $("btn-drill-reveal-hint").addEventListener("click", () => {
    const item = TONE_DRILL_BANK[state.drillIndex % TONE_DRILL_BANK.length];
    $("drill-clue").textContent = `Gợi ý chữ Hán: 「${item.hanzi}」 (nghĩa: ${item.meaning})`;
  });

  document.querySelectorAll("#drill-options .drill-opt-btn").forEach((btn) => {
    btn.addEventListener("click", () => handleDrillAnswer(Number(btn.dataset.tone)));
  });

  $("btn-drill-next").addEventListener("click", () => {
    state.drillIndex = (state.drillIndex + 1) % TONE_DRILL_BANK.length;
    const nextItem = renderDrillQuestion();
    speakChinese(nextItem.hanzi);
  });

  // Tab 5: Quiz
  $("btn-start-quiz").addEventListener("click", loadQuiz);
  $("btn-submit-quiz").addEventListener("click", handleSubmitQuiz);

  // Tab 6: Progress & Privacy
  $("btn-refresh-progress").addEventListener("click", loadProgressAndPrivacy);
  $("reveal-phone-form").addEventListener("submit", handleRevealPhone);
  $("btn-hide-phone").addEventListener("click", () => {
    state.revealedPhone = null;
    renderPrivacyPanel();
  });
  $("btn-export-data").addEventListener("click", handleExportData);
  $("btn-open-delete-modal").addEventListener("click", openDeleteModal);
  $("btn-close-delete-modal").addEventListener("click", closeDeleteModal);
  $("btn-cancel-delete").addEventListener("click", closeDeleteModal);
  $("delete-modal-backdrop").addEventListener("click", (e) => {
    if (e.target === $("delete-modal-backdrop")) closeDeleteModal();
  });
  $("btn-confirm-delete").addEventListener("click", handleDeleteAccountConfirm);

  // Tab 7: AI Roleplay & Onboarding Profile
  $("btn-goto-roleplay-from-overview").addEventListener("click", () => switchTab("roleplay"));
  $("overview-profile-form").addEventListener("submit", saveOverviewProfile);
  $("btn-roleplay-demo").addEventListener("click", loginAsDemo);
  $("btn-roleplay-auth").addEventListener("click", () => openAuthModal("login"));
  $("btn-roleplay-next").addEventListener("click", fetchNextRoleplayScenario);
  $("btn-rp-speak").addEventListener("click", () => {
    if (state.roleplayScenario && state.roleplayScenario.prompt_zh) {
      speakChinese(state.roleplayScenario.prompt_zh);
    }
  });
  $("roleplay-answer-form").addEventListener("submit", submitRoleplayAnswer);
  $("rp-use-llm-toggle").addEventListener("change", syncRoleplayLlmOptIn);

  // Global keyboard shortcuts (Escape for modals, SRS Space / 1-4 / A)
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (!$("auth-modal-backdrop").hidden) closeAuthModal();
      if (!$("delete-modal-backdrop").hidden) closeDeleteModal();
      return;
    }

    // Do not hijack keys when typing in form controls or when modal is open
    const modalOpen = !$("auth-modal-backdrop").hidden || !$("delete-modal-backdrop").hidden;
    if (modalOpen) return;

    const target = e.target;
    const tag = target && target.tagName ? target.tagName.toUpperCase() : "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (target && target.isContentEditable)) {
      return;
    }

    if (state.activeTab === "srs" && !$("srs-stage").hidden) {
      if (e.code === "Space" || e.key === " ") {
        // Avoid double trigger if focus is already on the flashcard itself
        if (target !== $("srs-flashcard")) {
          e.preventDefault();
          toggleFlashcardFlip();
        }
      } else if (e.key === "1") {
        e.preventDefault();
        submitSrsRating(1);
      } else if (e.key === "2") {
        e.preventDefault();
        submitSrsRating(3);
      } else if (e.key === "3") {
        e.preventDefault();
        submitSrsRating(4);
      } else if (e.key === "4") {
        e.preventDefault();
        submitSrsRating(5);
      } else if (e.key === "a" || e.key === "A") {
        e.preventDefault();
        const card = state.srsCards[state.srsIndex];
        if (card) speakChinese(card.hanzi);
      }
    }
  });
}

/* ==========================================================================
   HSK v1.5: Closed-Loop Onboarding Profile & Hybrid AI Roleplay Coach
   ========================================================================== */

function renderProfileControls(profile) {
  state.learnerProfile = profile;
  if (!profile) return;
  $("profile-current-hsk").value = String(profile.current_hsk || 1);
  $("profile-target-hsk").value = String(profile.target_hsk || 3);
  $("profile-goal-track").value = profile.goal_track || "daily";
  $("profile-industry").value = profile.industry_context || "general";
  $("roleplay-track-select").value = profile.goal_track || "daily";
  $("rp-use-llm-toggle").checked = Boolean(profile.llm_opt_in);
  $("profile-save-status").textContent = profile.onboarding_completed
    ? `Đã cá nhân hóa: HSK ${profile.current_hsk} → ${profile.target_hsk} (${profile.goal_track})`
    : "Đang dùng mặc định (có thể bỏ qua)";
  if (profile.quota) renderRoleplayQuota(profile.quota);
}

async function loadOverviewProfile() {
  const card = $("overview-profile-card");
  if (!state.token) {
    card.hidden = true;
    return;
  }
  card.hidden = false;
  try {
    const profile = await apiRequest("/api/profile");
    renderProfileControls(profile);
  } catch (_err) {
    // Non-blocking profile card
  }
}

async function saveOverviewProfile(e) {
  e.preventDefault();
  if (!state.token) return;
  try {
    const updated = await apiRequest("/api/profile", {
      method: "PUT",
      body: {
        current_hsk: Number($("profile-current-hsk").value) || 1,
        target_hsk: Number($("profile-target-hsk").value) || 3,
        goal_track: $("profile-goal-track").value,
        industry_context: $("profile-industry").value,
        onboarding_completed: true,
        llm_opt_in: Boolean($("rp-use-llm-toggle").checked),
      },
    });
    renderProfileControls(updated);
    showToast("Đã lưu mục tiêu học tập cá nhân!", false);
  } catch (err) {
    showToast(`Không thể lưu mục tiêu: ${err.message}`, true);
  }
}

function renderRoleplayQuota(quota) {
  if (!quota) return;
  const used = Number(quota.daily_turns_used || 0);
  const limit = Number(quota.daily_turns_limit || 10);
  const cost = Number(quota.daily_cost_usd || 0).toFixed(3);
  const cap = Number(quota.daily_cost_cap_usd || 0.05).toFixed(2);
  $("rp-quota-badge").textContent = `Quota LLM: ${used}/${limit} lượt · $${cost}/$${cap}`;
}

async function syncRoleplayLlmOptIn() {
  if (!state.token) return;
  try {
    const updated = await apiRequest("/api/profile", {
      method: "PUT",
      body: { llm_opt_in: Boolean($("rp-use-llm-toggle").checked), onboarding_completed: true },
    });
    renderProfileControls(updated);
  } catch (err) {
    showToast(`Không cập nhật được tùy chọn AI: ${err.message}`, true);
  }
}

function renderRoleplayScenario(sc) {
  state.roleplayScenario = sc;
  $("rp-scenario-role").textContent = sc.interlocutor_role || "Đối tác hội thoại";
  $("rp-scenario-title").textContent = sc.title_vi || "Tình huống luyện tập";
  $("rp-prompt-zh").textContent = sc.prompt_zh || "";
  $("rp-prompt-pinyin").textContent = sc.prompt_pinyin || "";
  $("rp-prompt-vi").textContent = sc.prompt_vi || "";
  $("rp-rubric-hint").textContent = sc.rubric_hint_vi ? `Tiêu chí: ${sc.rubric_hint_vi}` : "";
  if (sc.quota) renderRoleplayQuota(sc.quota);

  const pills = $("rp-target-pills");
  pills.replaceChildren();
  (sc.target_words || []).forEach((w) => {
    const tag = w.source === "weak_srs" ? "SRS yếu" : "Giáo trình";
    pills.appendChild(
      el("span", {
        className: w.source === "weak_srs" ? "badge badge-vermilion" : "badge badge-neutral",
        textContent: `${w.hanzi} (${w.pinyin}) · ${w.meaning_vi} [${tag}]`,
      })
    );
  });
}

async function fetchNextRoleplayScenario() {
  if (!state.token) return;
  try {
    const track = $("roleplay-track-select").value;
    const sc = await apiRequest("/api/roleplay/next", {
      method: "POST",
      body: { goal_track: track },
    });
    renderRoleplayScenario(sc);
  } catch (err) {
    showToast(`Lỗi tải tình huống: ${err.message}`, true);
  }
}

async function enrollMissingVocabToSrs(vocabId, btnEl) {
  if (!state.token || !vocabId) return;
  btnEl.disabled = true;
  try {
    await apiRequest("/api/srs/enroll", {
      method: "POST",
      body: { vocab_id: vocabId },
    });
    btnEl.textContent = "✓ Đã thêm SRS";
    refreshDueBadgeQuiet();
  } catch (err) {
    btnEl.disabled = false;
    showToast(`Lỗi thêm SRS: ${err.message}`, true);
  }
}

async function submitRoleplayAnswer(e) {
  e.preventDefault();
  if (!state.token || !state.roleplayScenario) return;
  const replyText = $("rp-reply-input").value.trim();
  if (!replyText) {
    showToast("Vui lòng nhập câu trả lời tiếng Trung trước khi chấm.", true);
    return;
  }

  const submitBtn = $("btn-rp-submit");
  submitBtn.disabled = true;
  try {
    const res = await apiRequest("/api/roleplay/answer", {
      method: "POST",
      body: {
        scenario_id: state.roleplayScenario.scenario_id,
        user_reply: replyText,
        use_llm: Boolean($("rp-use-llm-toggle").checked),
      },
    });
    $("rp-mode-badge").textContent = `Chế độ: ${res.mode}`;
    $("rp-score-banner").hidden = false;
    $("rp-score-value").textContent = `${res.score} / 100 điểm`;
    $("rp-feedback-text").textContent = res.feedback_vi || "";
    if (res.quota) renderRoleplayQuota(res.quota);

    const missingWrap = $("rp-missing-actions");
    missingWrap.replaceChildren();
    (res.missing_words || []).forEach((item) => {
      const btn = el("button", {
        type: "button",
        className: "btn btn-outline btn-xs",
        textContent: `+ Thêm 「${item.hanzi}」 vào SRS`,
      });
      btn.addEventListener("click", () => enrollMissingVocabToSrs(item.vocab_id, btn));
      missingWrap.appendChild(btn);
    });

    $("rp-reply-input").value = "";
    await loadRoleplayHistory();
  } catch (err) {
    showToast(`Lỗi chấm hội thoại: ${err.message}`, true);
  } finally {
    submitBtn.disabled = false;
  }
}

async function loadRoleplayHistory() {
  if (!state.token) return;
  const list = $("roleplay-history-list");
  try {
    const res = await apiRequest("/api/roleplay/history?limit=8");
    const items = res.items || [];
    state.roleplayHistory = items;
    list.replaceChildren();
    if (items.length === 0) {
      list.appendChild(el("p", { className: "muted-text", textContent: "Chưa có lượt luyện hội thoại nào." }));
      return;
    }
    items.forEach((it) => {
      const row = el("div", { className: "rp-history-item" }, [
        el("div", {
          textContent: `${it.scenario_title} · ${it.score}/100 (${it.mode})`,
        }),
        el("div", {
          className: "muted-text",
          textContent: it.feedback_vi,
        }),
      ]);
      list.appendChild(row);
    });
  } catch (_err) {
    // non-fatal
  }
}

async function loadRoleplayTab() {
  const guest = $("roleplay-guest-state");
  const authed = $("roleplay-authenticated");
  if (!state.token) {
    guest.hidden = false;
    authed.hidden = true;
    return;
  }
  guest.hidden = true;
  authed.hidden = false;
  await loadOverviewProfile();
  if (!state.roleplayScenario) {
    await fetchNextRoleplayScenario();
  }
  await loadRoleplayHistory();
}

/* ==========================================================================
   Bootstrap
   ========================================================================== */

async function bootstrap() {
  initTheme();
  initSpeechRate();
  initSpeechVoices();
  wireEvents();
  renderDrillQuestion();
  await restoreSession();
  await loadOverviewData();
  await loadOverviewProfile();
}

document.addEventListener("DOMContentLoaded", bootstrap);
