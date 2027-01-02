# Trợ lý chăm sóc khách hàng cho cửa hàng game

Dự án học tập trong chương trình AI Augmented Engineer (L2c lên L3a). Trợ lý đọc email khách, tra cứu, soạn thư trả lời và đề xuất cách xử lý. Nhân viên duyệt trước khi có việc gì xảy ra.

**Trạng thái:** đã xong 10 bài ôn mốc Prompting. Đang làm mốc Skill, xong S01 đến S07 (S03, S05 và bản phát hành còn chờ peer review). Đang làm mốc Tool Calling và MCP, xong T01, T02 và T03. Đang làm mốc Agent, xong A01 đến A08. Mốc Workflow đã xong W01 và W02. Ứng dụng hoàn chỉnh chưa được xây. Thiết kế và kế hoạch nằm ở [docs/design.md](docs/design.md).

Mọi email, đơn hàng và khách hàng trong repo đều là dữ liệu giả.

## Có gì trong repo

| Bài | Nội dung |
|---|---|
| [01](exercises/01-p01-prompt-design/summary.md) | Tách chỉ dẫn, ngữ cảnh và dữ liệu (P01) |
| [02](exercises/02-p02-few-shot/summary.md) | Few-shot và holdout (P02) |
| [03](exercises/03-p03-injection/summary.md) | Prompt injection và kiểm tra quyền bằng code (P03) |
| [04](exercises/04-schema-validation/summary.md) | Kiểm tra output bằng schema |
| [05](exercises/05-prompt-order/summary.md) | Thứ tự prompt và cache |
| [06](exercises/06-clear-constraints/summary.md) | Quy tắc rõ ràng, có lý do |
| [07](exercises/07-structured-outputs/summary.md) | Structured outputs, lối thoát, quy tắc hoàn tiền |
| [08](exercises/08-reduce-hallucination/summary.md) | Giảm bịa thông tin |
| [09](exercises/09-effort-sweep/summary.md) | Chọn mức suy nghĩ cho từng route |
| [10](exercises/10-prompt-templates/summary.md) | Quản lý phiên bản prompt và ghi log |
| [11](exercises/11-refund-skill/summary.md) | Skill đề xuất hoàn tiền: cấu tạo và trace (S01) |
| [12](exercises/12-skill-outcome-eval/summary.md) | Ba tầng nạp của skill (S02), so skill với baseline (S03, lần đo 1) |
| [13](exercises/13-skill-iterate/summary.md) | Sửa skill, để code điền field, đo trên holdout set (S03) |
| [14](exercises/14-skill-triggers/summary.md) | Description, trigger và confusion matrix (S04) |
| [15](exercises/15-skill-permissions/summary.md) | Quyền của skill và review script (S05) |
| [16](exercises/16-skill-workflow/summary.md) | Checklist, validator và vòng lặp có giới hạn (S06) |
| [17](exercises/17-skill-release/summary.md) | Version, changelog, registry và đánh giá phát hành (S07) |
| [18](exercises/18-tool-schemas/summary.md) | Tool schema, host và log gọi tool (T01) |
| [19](exercises/19-tool-selection/summary.md) | Đo tỉ lệ chọn đúng tool trên ba bộ holdout (T01) |
| [20](exercises/20-mcp-server/summary.md) | MCP server của cửa hàng, cấu hình và trace (T02) |
| [21](exercises/21-mcp-permissions/summary.md) | Quyền, threat model và log lần gọi bị từ chối (T03) |
| [22](exercises/22-agent-loop/summary.md) | Vòng lặp agent có giới hạn, trace và đo trên email khó (A01) |
| [23](exercises/23-agent-state/summary.md) | Lưu state, chạy tiếp sau khi bị tắt, plan có cửa kiểm tra (A02) |
| [24](exercises/24-agent-eval/summary.md) | Bộ đề, pass^k, LLM judge và sổ duyệt (A03) |
| [25](exercises/25-tool-belt/summary.md) | Mức rủi ro và quyền của từng tool, dừng chờ duyệt trước khi gửi thư (A04) |
| [26](exercises/26-context-memory/summary.md) | Context budget, compaction, progress file, memory về khách và replan (A05) |
| [27](exercises/27-guardrails/summary.md) | Hook bị lỗi, denied-call log, tra lại khi duyệt thư, thử tấn công (A06) |
| [28](exercises/28-subagents/summary.md) | Subagent đọc tài liệu sửa lỗi, so sánh token khi có và không có subagent (A07) |
| [29](exercises/29-observability/summary.md) | Trace trên LangSmith, nhóm lỗi và phân tích nguyên nhân gốc (A08) |
| [30](exercises/30-parallel-sessions/summary.md) | Ba session song song, gộp kết quả, và so sánh nhiều agent với một agent (M01 đến M03) |
| [31](exercises/31-orchestrator/summary.md) | Routing hay orchestrator: lý do chọn, giao việc song song, giới hạn worker và việc bị hỏng (O01) |
| [32](exercises/32-budgets/summary.md) | Budget chung cho cả email, fallback, gọi lại và circuit breaker (O02) |
| [33](exercises/33-evaluator/summary.md) | Rubric, evaluator chấm thư, và so với điểm người học tự chấm, vòng sửa thư có giới hạn (O03) |
| [34](exercises/34-comparison/summary.md) | So orchestrator với một agent trên email mới: chưa hơn đủ 10 điểm, nên giữ một agent (gate G6) |
| [35](exercises/35-gated-workflow/summary.md) | Workflow có gate và routing, so với agent trên email mới: đạt điều kiện cho email một yêu cầu (W01) |
| [36](exercises/36-voting/summary.md) | Voting ở bước đọc email: lỗi lọt qua giảm hơn một nửa, tốn gấp 3 tiền đọc (W02) |

`pdf-helper/` là bài thực hành riêng cho mốc Skill. Kết quả đo nằm ở `trigger-report.md` và `outcome-report.md`.

## Chạy test

Cần Python 3 (đã chạy với 3.14 trên Windows). Các test dưới đây không gọi model và không cần cài thêm thư viện.

```powershell
py exercises/03-p03-injection/test_gate.py
py exercises/04-schema-validation/test_pipeline.py
py exercises/07-structured-outputs/test_extract.py
py exercises/08-reduce-hallucination/test_check.py
py exercises/09-effort-sweep/test_checks.py
py exercises/10-prompt-templates/test_prompts.py
py exercises/11-refund-skill/test_check_refund.py
py exercises/15-skill-permissions/test_review.py
py exercises/16-skill-workflow/test_validate.py
py exercises/18-tool-schemas/test_tools.py
py exercises/18-tool-schemas/test_host.py
py exercises/19-tool-selection/test_scoring.py
py exercises/19-tool-selection/test_ask_staff.py
```

Test của bài 20 và 21 cần cài thư viện `mcp` trước:

```powershell
py -m pip install -r exercises/20-mcp-server/requirements.txt
py exercises/20-mcp-server/test_server.py
py exercises/21-mcp-permissions/test_permissions.py
```

Test của bài 22 cần thêm LangChain. Test dùng model giả nên không cần API key:

```powershell
py -m pip install -r exercises/22-agent-loop/requirements.txt
py exercises/22-agent-loop/test_agent.py
py exercises/22-agent-loop/test_tracing.py
py exercises/22-agent-loop/test_shop_server.py
```

Test của bài 23 đến 29 cần thêm phần lưu state của LangGraph, riêng bài 29 cần thêm LangSmith:

```powershell
py -m pip install -r exercises/23-agent-state/requirements.txt
py -m pip install -r exercises/29-observability/requirements.txt
py exercises/23-agent-state/test_resume.py
py exercises/23-agent-state/test_planning.py
py exercises/24-agent-eval/test_promises.py
py exercises/24-agent-eval/test_evaluate.py
py exercises/24-agent-eval/test_approval.py
py exercises/25-tool-belt/test_permissions.py
py exercises/25-tool-belt/test_send_reply.py
py exercises/26-context-memory/test_clearing.py
py exercises/26-context-memory/test_compaction.py
py exercises/26-context-memory/test_progress.py
py exercises/26-context-memory/test_memory.py
py exercises/26-context-memory/test_replan.py
py exercises/26-context-memory/test_prompt_cache.py
py exercises/27-guardrails/test_guardrails.py
py exercises/27-guardrails/test_recheck.py
py exercises/28-subagents/test_subagents.py
py exercises/29-observability/test_send_trace.py
py exercises/29-observability/test_call_limits.py
py exercises/29-observability/test_check_traces.py
py exercises/30-parallel-sessions/test_contract.py
py exercises/30-parallel-sessions/test_evidence.py
py exercises/30-parallel-sessions/test_reader.py
py exercises/30-parallel-sessions/test_main_agent.py
py exercises/30-parallel-sessions/test_integration.py
py exercises/30-parallel-sessions/test_comparison_cases.py
py exercises/30-parallel-sessions/test_comparison.py
py exercises/30-parallel-sessions/test_export_logs.py
py exercises/30-parallel-sessions/orders/test_orders.py
py exercises/30-parallel-sessions/stock/test_stock.py
py exercises/30-parallel-sessions/support/test_support.py
py exercises/31-orchestrator/test_orchestrator.py
py exercises/32-budgets/test_budget.py
py exercises/32-budgets/test_failures.py
py exercises/33-evaluator/test_evaluator.py
py exercises/33-evaluator/test_revise.py
py exercises/34-comparison/test_cases.py
py exercises/34-comparison/test_score.py
py exercises/35-gated-workflow/test_cases.py
py exercises/35-gated-workflow/test_compare.py
py exercises/35-gated-workflow/test_find_game.py
py exercises/35-gated-workflow/test_gate_reading.py
py exercises/35-gated-workflow/test_lookup.py
py exercises/35-gated-workflow/test_read_email.py
py exercises/35-gated-workflow/test_workflow.py
py exercises/36-voting/test_voting.py
```

File `.mcp.json` gắn server `game-shop` của bài 20 vào Claude Code khi mở repo này.

## Chạy phép đo với model thật

Cần cài Claude Code và đăng nhập, vì các script gọi model qua lệnh `claude`. Mỗi lần chạy có dùng hạn mức của tài khoản. Ví dụ:

```powershell
py -X utf8 exercises/08-reduce-hallucination/run.py
```

Lệnh này ghi đè `results.json` của bài. File `summary.md` của từng bài ghi rõ script và kết quả.

Riêng bài 18, 19 và 22 đến 36 gọi thẳng Claude API nên tính tiền riêng. Cách chạy ghi ở đầu file `exercises/18-tool-schemas/run.py`, `exercises/19-tool-selection/evaluate.py`, `exercises/22-agent-loop/run.py`, `exercises/23-agent-state/crash_demo.py`, `exercises/23-agent-state/measure_plan.py`, `exercises/24-agent-eval/evaluate.py`, `exercises/25-tool-belt/try_approval.py`, và các file `measure_*.py`, `resume_demo.py` trong `exercises/26-context-memory/`, `exercises/27-guardrails/run_attacks.py`, `exercises/28-subagents/measure.py`, `exercises/29-observability/first_trace.py`, và `integration.py`, `comparison.py`, `try_agent.py` trong `exercises/30-parallel-sessions/`, và `run_traces.py`, `run_failed_worker.py` trong `exercises/31-orchestrator/`, và `run_budgets.py`, `run_failures.py` trong `exercises/32-budgets/`, và `make_letters.py`, `calibrate.py`, `run_revisions.py` trong `exercises/33-evaluator/`, và `compare.py` trong `exercises/34-comparison/`, và `measure_reading.py`, `run_traces.py`, `compare.py` trong `exercises/35-gated-workflow/`, và `measure.py`, `run_traces.py` trong `exercises/36-voting/`.
