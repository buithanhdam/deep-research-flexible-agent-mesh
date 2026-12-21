# CONTRIBUTING.md — Trạng thái & Kế hoạch phát triển

File này dùng để **theo dõi tiến độ thực tế của project qua các version**. Cập nhật file này mỗi khi hoàn thành 1 bước — README.md không nhắc lại nội dung này, chỉ mô tả cách dùng hệ thống ở trạng thái hiện tại.

---

## 🔖 Trạng thái hiện tại

**Version**: 1.1.0 (Production Ready)
**Step**: Hệ thống chạy end-to-end với multi-provider LLM, 27 tools thật, human-in-the-loop delivery gate, Chainlit UI, và multi-agent routing đầy đủ.
**Cập nhật lần cuối**: 2026-11-12

### Đã implement

**Core — 7 Agents**
- `src/agents/precheck_agent.py` — classify chat/task, trả `task_tier` (chat / quick_research / deep_research / multi_domain) + `delivery_intent` (none / document / diagram / notify / upload)
- `src/agents/orchestrator_agent.py` — multi-round execution, evaluate & continue (max rounds qua `AGENT_LOOP_MAX_ROUNDS`)
- `src/agents/research_agent.py` (14 tools), `src/agents/data_agent.py` (7 tools), `src/agents/architect_agent.py` (6 tools), `src/agents/daily_research_agent.py` (7 tools — news GDELT, webnews qua Tavily topic=news + domain whitelist, platforms n8n/Langflow/Dify/Lark/Make/Zapier, arxiv, github, huggingface, youtube), `src/agents/notification_agent.py` (format message, chưa có channel thật)
- `src/agents/sub_agents/` — đang rỗng, chờ agent-as-tool pattern

**Multi-Provider LLM Layer (`src/llm/`)**
- `llm_manager.py` — chọn provider qua `LLM_PROVIDER`: openrouter / chatgpt / gemini / custom, fallback tự động về Gemini
- `openrouter_client.py`, `openai_client.py`, `custom_client.py`, `gemini_client.py` — retry, JSON mode
- Gemini native tools (chỉ có qua `gemini_client.py`): Search Grounding (cited answers), URL Context (JS-rendered pages), Code Execution (sandbox), Vision (analyze_image cho OCR fallback)

**Tools (27 tools thật — `src/tools/`)**
- Search: `web_search_tool` (Tavily → Exa → Gemini Grounding → DuckDuckGo), `web_scrape_tool` (Tavily Extract → Gemini URL Context → BS4), `gemini_search_tool`
- Research (free, no key): arxiv, huggingface, github, wikipedia, news (GDELT), stackoverflow, youtube_transcript, code_snippet
- Media: `youtube_search_tool` (Data API v3), `speech_to_text_tool` (faster-whisper + LLM summary), `text_to_speech_tool` (edge-tts), `ocr_tool` (RapidOCR → Gemini vision)
- Visualization: `data_chart_tool` (matplotlib Agg), `comparison_table_tool`, `mindmap_generator_tool` (graphviz)
- Documents: markdown, PDF (WeasyPrint), DOCX (pypandoc), diagram (Graphviz)
- Cloud: Google Drive Upload/Download (OAuth2 — tài khoản Google cá nhân, token cache `credentials/token.json`, setup 1 lần qua `scripts/setup_drive_oauth.py`)

**Human-in-the-Loop Delivery Gate**
- Research xong → `proposed_actions` (PDF / DOCX / Diagram / Upload Drive / giữ kết quả) → user confirm → `execute_confirmed_action()` resume workflow
- `delivery_intent != none` → auto-tạo luôn, không cần confirm
- Workflow state lưu trong `workflow_states.context` JSONB (không thêm bảng)

**Memory — 3 lớp (`src/memory/memory_manager.py`)**
- Working memory (runtime, share context giữa agents cùng `workflow_id`)
- Short-term (Postgres: `workflow_states`, `agent_executions`, resume khi lỗi / awaiting confirmation)
- Long-term (cache kết quả confidence ≥ 0.7, TTL cấu hình được; agent performance stats; chat history)
- Auto cleanup (`scripts/cleanup_memory.py`, `AUTO_CLEANUP_ENABLED`)

**Persistence (`src/db/postgres_client.py`)**
- Schema riêng `bingx_agent_mesh` (configurable qua `POSTGRES_SCHEMA`)
- Bảng: `workflow_states`, `agent_executions`, `chat_messages`, `cached_results`

**UI (`chainlit_app.py` + `ui/components.py`)**
- Chainlit chat: action buttons cho delivery gate, step-by-step visibility, inline images (chart/mindmap/diagram)
- `/daily-research` — chạy pipeline ngay trong chat
- Components hiện có: `render_chat_response`, `render_research_findings`, `render_documents`, `render_error`, `render_escalated`, `build_action_buttons`, `render_delivery_result`, `render_image_if_exists`

**CLI & Entry points**
- `main.py` — `--task`, `--daily-research`, `--session-id`; output JSON (stdout, có `@@JSON_START@@`/`@@JSON_END@@` markers cho parsing headless/cron)
- `agent_flow.py` — `process_message()`, `execute_confirmed_action()`

**Logging (nền tảng cho observability sau này)**
- `src/logger.py` — structlog: luôn ghi file JSON (rotate theo ngày, `logs/`), stderr colorized (dev) / JSON (prod), stdout giữ sạch cho JSON output
- Agent performance stats cơ bản nằm trong long-term memory

---

## 🗺️ Roadmap tiếp theo

Các mục dưới đây là cải tiến sau khi hệ thống đã production-ready. Thứ tự gợi ý: **1.1 → 1.6** (metrics trước, vì eval / guardrail / UI dashboard đều phụ thuộc dữ liệu usage). Các bản **1.7 trở đi hoán đổi vị trí được** tuỳ ưu tiên: dữ liệu/knowledge (1.7–1.8) hay mở rộng nguồn (1.9–1.10) trước.

### Version 1.1.1 — Usage Metrics (cost / latency / token)

**Mục tiêu**: Đo được mọi LLM call và tool call — nền móng cho eval, guardrail (budget cap) và UI dashboard.

- [ ] `src/observability/usage_tracker.py` — thu thập per LLM call: model, provider, prompt/completion/total tokens, latency, cost (tính từ bảng giá provider), success/error
- [ ] Track per tool call: tool name, agent, latency, success/fail, retry count
- [ ] Lưu vào Postgres — thêm bảng `llm_usage`, `tool_usage` trong schema `bingx_agent_mesh` (hoặc JSONB trong `agent_executions` nếu muốn không thêm bảng)
- [ ] Usage data lấy trực tiếp từ response của các client `src/llm/` (OpenRouter/OpenAI trả `usage` trong response; Gemini trả `usage_metadata` — wrap ở 1 chỗ trong mỗi client)
- [ ] Aggregation: per session / workflow / agent / model / ngày
- [ ] `scripts/view_usage_stats.py` — báo cáo cost & token theo khoảng thời gian
- [ ] Trả usage summary trong JSON output (per workflow)

### Version 1.1.2 — Observability / Tracing (Observer)

**Mục tiêu**: Trace được 1 request xuyên suốt precheck → orchestrator → agents → tools, xem timeline từng round.

- [ ] Propagate `trace_id` / `workflow_id` qua structlog contextvars (đã có sẵn `merge_contextvars` trong `logger.py` — cần dùng nhất quán)
- [ ] Span cho từng agent execution và tool call (start/end/duration/status)
- [ ] Tích hợp opt-in qua env: OpenTelemetry hoặc Langfuse (self-host) / Phoenix — ghi cả prompt/response để debug
- [ ] View trace 1 workflow: timeline các round, tool calls, LLM calls, token/cost mỗi span (dựa trên data của 1.1.0)

### Version 1.1.3 — Eval Framework

**Mục tiêu**: Đo chất lượng research một cách hệ thống thay vì đánh giá thủ công.

- [ ] `evals/` — dataset chuẩn: bộ task theo tier (chat / quick_research / deep_research) với expected outputs & nguồn mong đợi
- [ ] Metrics: relevance (đúng đề?), faithfulness / groundedness (kết luận có bám nguồn đã cite?), completeness (đủ khía cạnh?), citation accuracy (link có tồn tại & liên quan?)
- [ ] LLM-as-judge (dùng chính LLMManager, có thể chọn judge model khác model chạy task) + heuristic checks (số nguồn tối thiểu, JSON schema đúng)
- [ ] Runner: `python -m evals.run --dataset evals/datasets/research_basic.json --provider gemini`
- [ ] So sánh A/B giữa providers/models trên cùng dataset (chọn model tốt nhất cho từng tier)
- [ ] Lưu kết quả eval vào Postgres để so sánh theo thời gian

### Version 1.1.4 — Guardrails

**Mục tiêu**: Bảo vệ input/output/tool-calls trước khi ảnh hưởng tới user hoặc tốn tiền.

- [ ] Input guardrail: phát hiện prompt injection, PII filter, rate limit per session
- [ ] Output guardrail: chặt chẽ hoá pydantic validation (`src/prompt_templates/output_models.py`), safety check, verify citation thực sự trỏ tới nguồn đã scrape
- [ ] Tool-call policy: whitelist/blacklist domain, max rounds & max tool calls per workflow, **budget cap** (max tokens / max cost per workflow — dùng data từ 1.1.0)
- [ ] Hành vi khi vi phạm: block / redact / escalate — trả JSON status rõ ràng (`status: "blocked_by_guardrail"`)

### Version 1.1.5 — Notification Channels (Telegram bot)

**Mục tiêu**: NotificationAgent hiện chỉ format message — nối thêm channel thật, Telegram trước tiên.

- [ ] Telegram Bot API (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` trong `.env`) — dùng `httpx`/`aiogram`, không cần SDK nặng
- [ ] Channel adapter pattern: `src/notifications/` với `base_channel.py` → `telegram_channel.py` (sau: email, slack)
- [ ] Events: workflow completed (kèm link Drive), daily report ready, error/escalated, awaiting confirmation reminder
- [ ] Kết nối với `delivery_intent = notify` hiện có trong precheck
- [ ] (Tuỳ chọn) Bot nhận lệnh: `/status`, `/daily-research` — trigger pipeline từ xa

### Version 1.1.6 — UI nâng cấp (thêm components)

**Mục tiêu**: Mở rộng `ui/components.py` + `chainlit_app.py`.

- [ ] Settings panel: chọn LLM provider / model runtime (override `LLM_PROVIDER` per session)
- [ ] Usage dashboard component: cost / token / latency từ 1.1.0 (chart inline bằng `data_chart_tool` hoặc Plotly)
- [ ] File upload: PDF/DOCX/audio → `FileExtractorTool` / `speech_to_text_tool`
- [ ] Streaming output cho chat tier (tránh chờ cả pipeline)
- [ ] Cho phép load lại workflow `awaiting_confirmation` sau khi refresh (lấy từ `workflow_states`)
- [ ] Chainlit auth (OAuth/password) nếu expose ra ngoài

### Version 1.1.7 — Redis Cache & Distributed Memory

**Mục tiêu**: Nâng tầng cache/memory hiện tại (in-memory + Postgres) thành multi-layer với Redis — nhanh hơn, hỗ trợ multi-process và rate limiting.

- [ ] `src/memory/redis_client.py` — cache 3 tầng: in-memory (L1) → Redis (L2, TTL ngắn) → Postgres (L3, TTL dài), tái dùng TTL policy hiện có (tin tức 1h, docs 1 tuần, kiến thức chung 1 tháng)
- [ ] Working memory của `MemoryManager` viết sang Redis → share context giữa agents khi chạy multi-process / async song song
- [ ] Session store + chat history hot part
- [ ] Rate limiting (token bucket / sliding window) cho LLM calls + tool calls — chuyển từ mục hiệu năng cũ sang đây vì làm bằng Redis tự nhiên nhất
- [ ] Distributed lock cho daily-research cron (đảm bảo chỉ 1 instance chạy)
- [ ] Env: `REDIS_URL`, `REDIS_ENABLED` (opt-in — không có Redis hệ thống vẫn chạy như hiện tại)
- [ ] Cache hit/miss metrics nối vào usage tracker (1.1.0)

### Version 1.1.8 — RAG & VectorDB

**Mục tiêu**: Biến kết quả research/scraped docs thành knowledge base truy vấn được semantic — thay vì chỉ cache theo task description.

- [ ] Embedding provider qua `LLMManager` (OpenAI / Gemini / custom endpoint)
- [ ] VectorDB: **pgvector trước** (dùng đúng Postgres hiện có, không thêm infra), tuỳ chọn Qdrant khi cần scale
- [ ] Index research results + scraped docs: chunking strategies (semantic / recursive / fixed-size)
- [ ] RAG methods: hybrid search (BM25 + dense), reranking (cross-encoder), contextual retrieval (thêm context vào chunk trước khi embed), query decomposition cho tier `deep_research`
- [ ] Semantic cache — cache theo nghĩa (embedding similarity) thay vì khớp task description
- [ ] Tool mới `knowledge_base_search` đăng ký vào Research Agent
- [ ] Long-term memory nâng cấp: agent experiences + learned patterns lưu vector để học qua các run

### Version 1.1.9 — Advanced Scraping & Anti-bot Stack

**Mục tiêu**: Cào được các trang JS-heavy / có chống bot — nền tảng cho social sources (1.10.0).

- [ ] Browser simulation: **Camoufox** (anti-detect Firefox, API tương thích Playwright) — render trang JS mà BS4/Tavily không lấy được
- [ ] **Botasaurus** — framework scraping tích hợp sẵn Cloudflare bypass, browser fingerprint, google search scraping
- [ ] Captcha resolver: 2Captcha / Capsolver qua API (env: `CAPTCHA_PROVIDER`, `CAPTCHA_API_KEY`) — hỗ trợ reCAPTCHA / hCaptcha / Turnstile
- [ ] Nâng cấp fallback chain của `web_scrape_tool`: Tavily → Gemini URL Context → BS4 → **Camoufox/Botasaurus + captcha** (chỉ bước cuối, vì nặng)
- [ ] Opt-in qua env (`SCRAPE_BROWSER_ENABLED`) — headless, giới hạn số instance
- [ ] robots.txt / ToS check trong tool policy (nối với guardrails 1.4.0)

### Version 1.2.0 — Social Sources (X / Facebook / TikTok / ...)

**Mục tiêu**: Thêm social làm nguồn research, theo đúng pattern tool hiện có (mỗi nguồn 1 tool, đăng ký vào Research Agent).

- [ ] **Reddit**: Reddit API (OAuth, free tier) — dễ nhất, làm trước làm pilot
- [ ] **X (Twitter)**: ưu tiên X API (có paid tier); scrape qua stack 1.9.0 nếu chỉ cần public data
- [ ] **TikTok**: video info + transcript (nối với `speech_to_text_tool` có sẵn)
- [ ] **Facebook**: public pages/groups qua Camoufox/Botasaurus — rào cản chống bot lớn nhất
- [ ] **LinkedIn**: chỉ public posts — cân nhắc ToS kỹ trước khi làm
- [ ] Rate limit riêng per nguồn + cache TTL riêng (nội social ngắn: 15–60 phút)
- [ ] Ghi rõ hạn chế pháp lý/ToS ở docstring từng tool

### Version 1.2.1 — Hiệu năng & vận hành nâng cao

- [ ] Parallel task execution trong orchestrator (hiện chạy tuần tự) — kết hợp Redis working memory (1.7.0) khi chạy multi-process
- [ ] Task decomposition cho tier `multi_domain` (đã phân loại nhưng chưa có flow riêng)
- [ ] Sub-agents chuyên biệt (agent-as-tool pattern): `code_architect_agent`, research sub-agents (planner / critic)
- [ ] Phân loại lỗi chi tiết thay vì error dict đơn giản (error taxonomy + error codes)
- [ ] Authentication layer nếu expose qua HTTP API

---

## 🔬 Hướng nghiên cứu cùng nhau (open questions)

Các chủ đề đang cân nhắc, chưa xếp vào version — cần research thêm:

- **Streaming + async pipeline**: chuyển orchestrator sang async để research song song nhiều nguồn
- **Scheduler nội bộ**: APScheduler thay cho cron ngoài, quản lý daily-research trực tiếp từ UI
- **Model routing thông minh**: chọn model theo tier (chat → model rẻ, deep_research → model mạnh) dựa trên số liệu cost/quality từ eval
- **MCP (Model Context Protocol)**: expose tools của hệ thống như MCP server, hoặc consume MCP tools bên ngoài
- **Confidence calibration**: confidence hiện do LLM tự chấm — đo xem nó đáng tin đến đâu (đối chiếu với eval results)
- **Scraping stack comparison**: Camoufox vs Botasaurus vs Playwright + crawl4ai — benchmark success rate / tốc độ / resource trên các site đích thực tế trước khi chốt stack cho 1.9.0

---

## 🐛 Known issues

- Orchestrator chạy task tuần tự, chưa parallelize
- Chưa có rate limiting cho LLM calls → có thể hit giới hạn nếu gọi dồn dập
- Chưa đo cost/token/latency từng call (roadmap 1.1.0)
- Chưa có authentication layer (chỉ dùng qua CLI/UI nội bộ)
- Error handling còn ở mức cơ bản, chưa phân loại theo mức độ nghiêm trọng
- Notification agent mới chỉ format message, chưa có channel gửi thật (roadmap 1.5.0)
- Tier `multi_domain` được phân loại nhưng chưa có flow decomposition riêng

---

## ✅ Quy trình cập nhật file này

Khi hoàn thành 1 task trong roadmap:
1. Đánh dấu `- [x]` cho task đó
2. Nếu cả 1 version hoàn thành → chuyển mục đó lên phần **Trạng thái hiện tại**, đổi số version, xóa phần roadmap version đó
3. Ghi ngày cập nhật
4. Nếu thêm feature mới ngoài roadmap → mô tả ngắn trong **Trạng thái hiện tại** + thêm mục rỗng tương ứng vào roadmap nếu là bước đầu của chuỗi
