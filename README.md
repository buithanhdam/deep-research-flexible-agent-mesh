# 🤖 Deep Research Flexible Agent Mesh (DRF Agent Mesh)

**Flexible multi-agent deep research system** với multi-provider LLM (OpenRouter / ChatGPT / Gemini / Custom API), function calling, human-in-the-loop delivery gate, tier-based task routing, multi-round orchestration, và full memory management.

> ✅ **Status**: Production Ready | Multi-Provider LLM ✅ | Function Calling ✅ | Human-in-the-Loop ✅ | Chainlit UI ✅ | Memory System ✅

---

## ✨ Highlights

- 🎯 **7 Specialized Agents** with automatic tool selection
- 🧩 **Multi-Provider LLM**: OpenRouter / ChatGPT / Gemini / Custom API — chọn qua `LLM_PROVIDER` env hoặc override runtime, fallback tự động về Gemini
- 🛠️ **27 Production Tools**: Search, Research, Visualization, Document Gen, Google Drive, Media (STT/TTS/OCR/YouTube)
- 🧑‍💻 **Human-in-the-Loop Delivery Gate**: Research xong → đề xuất options → user confirm mới tạo tài liệu
- 📊 **Tier-Based Task Routing**: chat / quick_research / deep_research / multi_domain
- 🔄 **Multi-Round Orchestration**: Auto evaluate & continue
- 🧠 **3-Layer Memory**: Working/Short-term/Long-term with caching
- 💬 **Chainlit UI**: LLM-native chat interface with action buttons + step visibility
- 📊 **Google Drive**: Upload/download via OAuth2 (tài khoản Google cá nhân)
- 🔍 **Web Search**: Tavily → Exa AI → Gemini Grounding → DuckDuckGo fallback chain
- 🔎 **Gemini Native Tools**: Search Grounding (cited answers), URL Context (page extraction), Code Execution (sandbox Python)
- 📄 **Document Generation**: MD/PDF/DOCX/Diagrams/Charts/Mindmaps
- 🎬 **Media Tools**: YouTube Data API v3, Whisper STT (auto LLM summary), edge-tts TTS, RapidOCR + Gemini vision fallback
- 📅 **Daily Research Pipeline**: `/daily-research` (UI) hoặc `--daily-research` (CLI/cron) — news/webnews/platforms (n8n, Langflow, Dify, Lark...)/arxiv/github/HF/youtube → report → Drive
- 💾 **PostgreSQL Persistence**: Full workflow & chat history in schema `bingx_agent_mesh` (no extra tables)

---

## 🚀 Quick Start

```bash
# 1. Clone & Setup
git clone https://github.com/buithanhdam/deep-research-flexible-agent-mesh.git
cd deep-research-flexible-agent-mesh
python setup.py

# 2. Configure .env (see Configuration section)

# 3. Initialize Database
python scripts/init_database.py

# 4. Run CLI
python main.py --task "Research Python and create PDF guide" --session-id user123

# 5. Or run Chainlit UI (recommended for chat)
chainlit run chainlit_app.py
```

---

## 📦 Installation

### Step 1: Dependencies

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# Upgrade Pip
pip install --upgrade pip
# Install packages
pip install -r requirements.txt
```

### Step 2: External Dependencies

```bash
# For PDF generation (WeasyPrint)
# Linux:
sudo apt-get install python3-dev python3-pip python3-cffi libcairo2 libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf2.0-0 libffi-dev shared-mime-info

# Mac:
brew install cairo pango gdk-pixbuf libffi

# For DOCX generation
# Linux: sudo apt-get install pandoc
# Mac: brew install pandoc

# For Diagrams & Mindmaps
# Linux: sudo apt-get install graphviz
# Mac: brew install graphviz
```

### Step 3: Configuration

Create `.env` file:

```bash
cp .env.example .env
```

`.env` Config:

```env
# ============================================
# REQUIRED
# ============================================
# LLM provider chính: openrouter | chatgpt | gemini | custom
# Fail / thiếu key → tự fallback về Gemini
LLM_PROVIDER=gemini
GEMINI_API_KEY=AIza-xxx
GEMINI_MODEL=gemini-2.5-flash

# Search (Tavily key dùng cho fallback chính)
TAVILY_API_KEY=tvly-xxx
MAX_RETRIES=3
TIMEOUT_SECONDS=120
AGENT_LOOP_MAX_ROUNDS=5
# ==== Logging ====
LOG_LEVEL=INFO
APP_ENV=dev

# Database
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_password
POSTGRES_DB=multi_agent_db
POSTGRES_SCHEMA=bingx_agent_mesh  # Schema riêng, tránh conflict với app khác

# ============================================
# OPTIONAL — các provider khác (chọn qua LLM_PROVIDER)
# ============================================

# OpenRouter (optional — multi-model aggregator)
OPENROUTER_API_KEY=
OPENROUTER_MODEL=z-ai/glm-5.1

# ChatGPT / OpenAI (optional)
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini

# Custom OpenAI-compatible endpoint (optional — vLLM, Ollama, private API)
CUSTOM_LLM_BASE_URL=
CUSTOM_LLM_API_KEY=
CUSTOM_LLM_MODEL=

# Exa AI — neural search (optional, fallback thứ 2 sau Tavily)
EXA_API_KEY=

# YouTube Data API v3 (Google Cloud — enable "YouTube Data API v3")
YOUTUBE_API_KEY=

# Media tools (optional)
WHISPER_MODEL=base            # Whisper STT: tiny|base|small|medium|large-v3
TTS_VOICE=en-US-AriaNeural    # edge-tts voice (vi-VN-HoaiMyNeural cho tiếng Việt)

# GitHub API — tăng rate limit (optional, 60→5000 req/h)
GITHUB_TOKEN=ghp_xxx

# Google Drive (OAuth2 — tài khoản Google cá nhân)
GOOGLE_DRIVE_ENABLED=true
GOOGLE_DRIVE_OAUTH_CLIENT_JSON=credentials/client_secret.json
GOOGLE_DRIVE_TOKEN_FILE=credentials/token.json
GOOGLE_DRIVE_FOLDER_ID=your_folder_id

# Memory
CACHE_DEFAULT_TTL_HOURS=24
CHAT_HISTORY_MAX_MESSAGES=10
AUTO_CLEANUP_ENABLED=true
CHAT_HISTORY_RETENTION_DAYS=30
```

Set up Drive Credentials (OAuth2):

1. Google Cloud Console → enable **Google Drive API**
2. **OAuth consent screen** → External → thêm email của bạn vào *Test users* (khuyến nghị publish sang **Production** để refresh token không hết hạn 7 ngày/lần)
3. **Credentials** → Create OAuth Client ID → type **Desktop app** → tải `client_secret_*.json` vào `credentials/`
4. Xác thực 1 lần duy nhất:

```bash
python scripts/setup_drive_oauth.py
```

Browser mở → login tài khoản Google chính → consent → refresh token cache vào `credentials/token.json`. Từ đó upload/download chạy headless (cron/CLI/UI) tự động. Token bị revoke/hết hạn → chạy lại script trên.

### Step 4: Initialize Database

```bash
# If DB already initialized skip this cmd
python scripts/init_database.py
```

### Step 5: Verify

```bash
python tests/test_system.py
```

---

## 🎮 Usage

### CLI

```bash
# Simple chat (Tier 0 — trả lời trực tiếp)
python main.py --task "Hello"

# Research task (Tier 1/2 — trả findings + đề xuất options)
python main.py --task "How to build a REST API with FastAPI?" --session-id user123

# Explicit document request (auto-tạo, không cần confirm)
python main.py --task "Research multi-agent systems, create PDF guide, upload to Google Drive" --session-id project_001

# Daily research pipeline (cron/automation — collect → report → upload Drive)
python main.py --daily-research --session-id cron_001
```

### Chainlit UI (recommended)

```bash
chainlit run chainlit_app.py
```

UI mở tại `http://localhost:8000`. Hỗ trợ:
- Action buttons cho human-in-the-loop (click chọn deliverable)
- Step-by-step agent execution visibility
- Image inline (charts, mindmaps, diagrams)
- `/daily-research` — chạy daily research pipeline ngay trong chat (report hiển thị inline + link Drive)

### Management Scripts

```bash
# View statistics
python scripts/view_memory_stats.py

# View chat history
python scripts/view_session.py user123

# Cleanup old data
python scripts/cleanup_memory.py
```

---

## 🏗️ Architecture

```
User Message
    ↓
┌─────────────────────────┐
│   Precheck Agent        │  Classify: chat vs task
│   • task_tier           │  → chat / quick_research / deep_research / multi_domain
│   • delivery_intent     │  → none / document / diagram / notify / upload
└───────────┬─────────────┘
            ↓ (if task)
┌─────────────────────────┐
│ Orchestrator (Manager)  │
│  • Multi-round execution│
│  • Evaluate & Continue  │
└───────────┬─────────────┘
            ↓
┌───────┬────────┬────────┐
│Research│ Data   │ Notif. │
│ Agent  │ Agent  │ Agent  │
│14 tools│7 tools │0 tools │
└───────┴────────┴────────┘
            ↓
┌─────────────────────────┐
│  DELIVERY GATE           │  ← Human-in-the-loop
│  delivery_intent=none?   │
│  YES → proposed_actions  │  → user chọn → resume
│  NO  → auto Architect    │
└───────────┬─────────────┘
            ↓ (if document/diagram/upload)
┌─────────────────────────┐
│   Architect Agent       │
│ •Generate MD/PDF/DOCX   │
│ •Charts/Mindmaps        │
│ •Upload to Drive        │
└─────────────────────────┘
            ↓
      JSON Output → UI / CLI
```

---

## 🧑‍💻 Human-in-the-Loop Delivery Gate

Hệ thống **không tự động tạo tài liệu** mỗi lần có task research. Thay vào đó:

1. **Research xong** → trả findings (summary, sources, recommendations)
2. **Đề xuất options** qua `proposed_actions`:
   - 📄 Tạo tài liệu PDF
   - 📝 Tạo tài liệu DOCX
   - 📊 Tạo sơ đồ kiến trúc
   - ☁️ Tạo PDF & upload Google Drive *(nếu Drive configured)*
   - ✅ Chỉ giữ kết quả research
3. **User chọn** → pipeline **resume** workflow → tạo deliverable

**Ngoại lệ**: Nếu user yêu cầu RÕ (`delivery_intent != none`, vd: "tạo PDF báo cáo") → auto-tạo luôn, không cần confirm.

### Resume API

```python
from agent_flow import execute_confirmed_action

result = execute_confirmed_action(
    workflow_id="uuid-from-previous-research",
    action_id="create_pdf",  # or: create_docx, create_diagram, upload_drive, none
    session_id="user123",
)
```

Workflow state lưu trong `workflow_states.context` JSONB — **không thêm bảng mới**.

---

## 📊 Task Tier Classification

Precheck Agent phân loại mỗi message theo 4 tier:

| Tier | Khi nào | Hành vi |
|------|---------|---------|
| `chat` | Hỏi đáp nhanh, small talk | Trả lời trực tiếp, không qua pipeline |
| `quick_research` | Tra cứu, verify, so sánh 2-3 thứ | Research → trả findings + đề xuất options |
| `deep_research` | Nghiên cứu sâu, cần 3+ nguồn | Research sâu → đề xuất deliverables |
| `multi_domain` | Project nhiều chủ đề | (Task decomposition — planned) |

---

## 🛠️ Tools (27)

### Original Tools (15)

| Category | Tools |
|----------|-------|
| **Search** | WebSearchTool (Tavily → Exa → Gemini Grounding → DuckDuckGo), GeminiSearchTool, WebScrapeTool (Tavily → Gemini URL Context → BS4) |
| **Data** | JsonProcessorTool, FileExtractorTool (PDF/DOCX/TXT), GeminiCodeExecutionTool (sandbox Python) |
| **Documents** | Markdown, PDF (WeasyPrint), DOCX (pypandoc), Diagrams (Graphviz) |
| **Cloud** | Google Drive Upload/Download |

### New Research Tools (8) — all free, no API key

| Tool | Source | API Key |
|------|--------|---------|
| `arxiv_search` | arXiv API (official) | Không cần |
| `huggingface_search` | HuggingFace Hub API | Không cần |
| `github_search` | GitHub Search API | Optional `GITHUB_TOKEN` |
| `wikipedia_search` | MediaWiki REST API | Không cần |
| `news_search` | GDELT DOC API | Không cần |
| `stackoverflow_search` | Stack Exchange API | Không cần |
| `youtube_transcript` | youtube-transcript-api | **Không cần** (scrape trực tiếp) |
| `code_snippet` | Regex extraction | Không cần |

### Media Tools (4) — Task 3

| Tool | Engine | API Key | Notes |
|------|--------|---------|-------|
| `youtube_search` | YouTube Data API v3 | Optional `YOUTUBE_API_KEY` | Search video + stats (views/likes/duration), video & channel details. 10k units/day free |
| `speech_to_text` | faster-whisper (local) | Không cần | Transcribe audio/video; transcript dài → tự chunk + summarize bằng LLM (multi-provider) |
| `text_to_speech` | edge-tts (Microsoft voices) | Không cần | Text → MP3, 100+ voices (`TTS_VOICE` env), auto-split text dài |
| `ocr` | RapidOCR → Gemini vision fallback | Gemini (optional) | RapidOCR (local, detection+recognition) cho ảnh chữ; ảnh phi văn bản (sinh vật, diagram) → tự fallback Gemini vision |

### New Visualization Tools (3) — all free

| Tool | Library | Output |
|------|---------|--------|
| `data_chart` | matplotlib (Agg backend) | PNG (bar/line/pie/scatter) |
| `comparison_table` | Pure Python | Markdown / HTML table |
| `mindmap_generator` | graphviz | PNG concept map |

> **Charts/images on prod**: matplotlib dùng `Agg` backend (non-interactive) → sinh PNG → Chainlit `cl.Image` / Streamlit `st.image` hiển thị inline. Hoàn toàn OK cho prod.

---

## 🔎 Gemini Native Tools (Search Grounding + URL Context + Code Execution)

Gemini có 3 native tools **không có qua OpenRouter** — chỉ gọi được qua `google-genai` SDK. Tất cả được wrap trong `GeminiClient` (`src/llm/gemini_client.py`), mirror pattern `OpenRouterClient`.

### 1. Search Grounding (`google_search`)

Gemini tự search Google *trong lúc inference* và trả về:
- **Synthesized answer** — câu trả lời đã tổng hợp
- **Citations** — danh sách nguồn (title + url) từ Google Search
- **Search queries** — các query thực tế Gemini đã dùng

**Tool**: `GeminiSearchTool` → `GeminiClient.search_grounding()`

**Fallback chain** trong `WebSearchTool`:

| # | Provider | Khi nào | Trả về |
|---|----------|---------|-------|
| 1 | **Tavily** | `TAVILY_API_KEY` configured | Raw snippets |
| 2 | **Exa AI** | `EXA_API_KEY` configured | Neural search snippets |
| 3 | **Gemini Grounding** | `GEMINI_API_KEY` configured | Synthesized answer + citations |
| 4 | **DuckDuckGo** | Luôn (free, no key) | Raw snippets |

### 2. URL Context (`url_context`)

Gemini fetch & extract nội dung từ URL cụ thể — xử lý được **JS-rendered pages** mà Tavily/BeautifulSoup không cover được.

**Tool**: tích hợp vào `WebScrapeTool` → `GeminiClient.url_context()`

**Fallback chain** trong `WebScrapeTool`:

| # | Provider | Khi nào | Trả về |
|---|----------|---------|-------|
| 1 | **Tavily Extract** | `TAVILY_API_KEY` configured | Clean extracted content |
| 2 | **Gemini URL Context** | `GEMINI_API_KEY` configured | Extracted content (JS pages OK) |
| 3 | **BeautifulSoup** | Luôn (free) | Traditional HTML parsing |

### 3. Code Execution (`code_execution`)

Gemini auto-viết và thực thi Python code trong **sandbox an toàn của Google** — không cần local Python execution environment.

**Tool**: `GeminiCodeExecutionTool` → `GeminiClient.code_execution()`

Use cases:
- 📊 Tính toán, thống kê, phân tích dữ liệu
- 📈 Xử lý CSV, data transformations
- 🔢 Math operations phức tạp
- 🧪 Code prototyping / verification

Returns: `{answer, code, result}` — answer (giải thích), code (Python code Gemini viết), result (stdout output).

### Kiến trúc tích hợp

```
Agent (OpenRouter / Claude / GLM)
  → gọi tool (function call)
    ├─ "gemini_search"        → GeminiClient.search_grounding()
    ├─ "web_scrape"           → WebScrapeTool → GeminiClient.url_context() (fallback)
    └─ "gemini_code_execution" → GeminiClient.code_execution()
         ↓
    google-genai SDK (src/llm/gemini_client.py)
         ↓
    Gemini native tools (google_search / url_context / code_execution)
```

`GeminiClient` methods:
- `chat_completion()` — standard text generation (alternative LLM gateway)
- `search_grounding()` — Google Search grounding (cited answers)
- `url_context()` — extract content from specific URLs
- `code_execution()` — run Python in Google sandbox
- `analyze_image()` — vision: OCR/extract info từ ảnh (LLM fallback cho OCRTool)
- `get_gemini_client()` — singleton, returns `None` nếu chưa cấu hình `GEMINI_API_KEY`

### Setup

```bash
# 1. Lấy API key miễn phí tại https://aistudio.google.com/apikey
# 2. Thêm vào .env:
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-2.5-flash  # hoặc gemini-2.5-pro

# 3. Cài dependency:
pip install google-genai
```

Không cấu hình `GEMINI_API_KEY`? Hệ thống tự bỏ qua tất cả Gemini native tools → fallback thẳng Tavily/DuckDuckGo/BeautifulSoup. Không break gì.

---

## 🤖 Agents (7)

| Agent | Purpose | Tools |
|-------|---------|-------|
| **Precheck** | Classify chat/task + tier + delivery_intent | - |
| **Orchestrator** | Multi-round coordination | - |
| **Research** | Information gathering | WebSearch, WebScrape, FileExtract, Arxiv, HuggingFace, GitHub, Wikipedia, News, StackOverflow, YouTubeTranscript, YouTubeSearch, CodeSnippet, SpeechToText, OCR (14) |
| **Data** | Data processing + visualization | Json, FileExtract, DriveDownload, DataChart, ComparisonTable, Mindmap, GeminiCodeExecution (7) |
| **Architect** | Document generation + audio | Markdown, PDF, DOCX, Diagram, DriveUpload, TextToSpeech (6) |
| **DailyResearch** | Daily pipeline: collect → report → Drive | News, WebSearch, Arxiv, GitHub, HuggingFace, YouTubeSearch, DriveUpload (7) |

---

## 📤 Output Format

### Chat (Tier 0)

```json
{
  "workflow_id": "uuid",
  "status": "completed",
  "type": "chat",
  "response": "Direct answer..."
}
```

### Research with Options (awaiting user confirmation)

```json
{
  "workflow_id": "uuid",
  "status": "awaiting_confirmation",
  "type": "research_with_options",
  "task_tier": "quick_research",
  "confidence": 0.85,
  "result": {
    "summary": "...",
    "sources": ["https://..."]
  },
  "proposed_actions": [
    {"action_id": "create_pdf", "label": "📄 Tạo tài liệu PDF", "action_type": "create_document"},
    {"action_id": "none", "label": "✅ Chỉ giữ kết quả research", "action_type": "none"}
  ],
  "rounds": 2
}
```

### Completed Research (auto-delivered or after confirmation)

```json
{
  "workflow_id": "uuid",
  "status": "completed",
  "type": "research",
  "confidence": 0.85,
  "result": {
    "summary": "...",
    "sources": ["https://..."]
  },
  "documents": {
    "documents_created": [{"type": "pdf", "file_path": "/path/to/doc.pdf"}],
    "uploaded_files": [{"filename": "report.pdf", "link": "https://drive.google.com/..."}]
  },
  "rounds": 2
}
```

### Error

```json
{
  "workflow_id": "uuid",
  "status": "failed",
  "error": "Error description"
}
```

---

## 🧠 Memory System

### 3-Layer Architecture

1. **Working Memory** (runtime): Context sharing between agents in same workflow
2. **Short-term Memory** (database): Workflow states, execution history, resume support
3. **Long-term Memory** (database): Cached results, agent experiences, performance stats

### Features

- ✅ Session-based chat history
- ✅ High-confidence result caching (configurable TTL)
- ✅ Automatic cleanup
- ✅ Resume on error / awaiting confirmation
- ✅ Performance analytics
- ✅ Task state stored in `workflow_states.context` JSONB (no extra tables)
- ✅ All objects in schema `bingx_agent_mesh` (configurable via `POSTGRES_SCHEMA`)

---

## 🐛 Troubleshooting

### Common Issues

**`ModuleNotFoundError`**
```bash
source venv/bin/activate
pip install -r requirements.txt
```

**Missing new dependencies (chainlit, matplotlib, youtube-transcript-api)**
```bash
pip install chainlit matplotlib youtube-transcript-api
```

**Database connection failed**
```bash
python scripts/init_database.py
```

**Tool execution failed**
```bash
# Check external dependencies
which pandoc graphviz
```

**GitHub rate limited**
```bash
# Set GITHUB_TOKEN in .env for higher limits (5000 req/h)
```

---

## 📚 Documentation

- [MEMORY_USAGE.md](./MEMORY_USAGE.md) - Memory system details
- [CONTRIBUTING.md](./CONTRIBUTING.md) - How to contribute

---

## 🤝 Contributing

See [CONTRIBUTING.md](./CONTRIBUTING.md)

---

## 📄 License

MIT License - see [LICENSE](./LICENSE)

---

## 🎯 Use Cases

### 1. Research & Documentation
```bash
# Research → user chọn tạo PDF → upload Drive
chainlit run chainlit_app.py
# Chat: "Research FastAPI best practices"
# → Click "📄 Tạo tài liệu PDF"
```

### 2. Data Analysis with Visualization
```bash
python main.py --task "Download sales data from Drive, analyze trends, create bar chart visualization" --session-id project_001
```

### 3. Multi-source Research
```bash
# Uses arxiv, github, stackoverflow, wikipedia, news tools automatically
python main.py --task "Research latest multi-agent frameworks, compare LangGraph vs CrewAI vs AutoGen" --session-id research_001
```

### 4. Workflow Automation (headless)
```bash
# Kết quả trả về JSON (stdout / @@JSON_START@@ markers) — dùng cho webhook/automation
python main.py --task "Monitor tech news about AI agents, create weekly summary PDF" --session-id cron_001
```
