# AI Collaboration and Review Plan

**Version:** 1.0  
**Status:** Accepted collaboration workflow for this assessment.

## 1. Roles

| Participant | Primary responsibility | Must not do |
|---|---|---|
| **Codex** | Main implementation agent: write and modify application code, tests, migrations, frontend and project code documentation when assigned. Execute the requested tests and report exact results. | Do not invent requirements, skip tests, make broad unrelated changes, claim unrun tests passed or silently change an accepted design. |
| **ChatGPT** | Planning and verification partner: clarify requirements, break work into bounded tasks, write implementation prompts for Codex, review diffs/results against the spec, challenge assumptions, inspect test evidence and decide the next task. | Do not take over implementation as the default coding agent or accept claims without evidence. |
| **Claude** | Independent final reviewer after the implementation is feature-complete. Review architecture, code quality, security, correctness and test coverage. | Do not make direct changes to the submission during review. |
| **Kimi** | Independent final reviewer after the implementation is feature-complete. Look for missed edge cases, design weaknesses and usability/maintainability concerns. | Do not make direct changes to the submission during review. |
| **Grok** | Independent final reviewer after the implementation is feature-complete. Challenge assumptions and identify failure modes or misleading claims. | Do not make direct changes to the submission during review. |
| **Candidate / repository owner** | Own requirement decisions, inspect changes, run/observe workflows, approve commits and remain able to explain the implementation. | Do not submit code or claims that cannot be explained or verified. |

## 2. Per-task workflow

1. **ChatGPT plans:** identify relevant requirement and acceptance-test IDs; write a bounded Codex task prompt with scope, constraints, tests to write first, acceptance criteria and explicit non-goals.
2. **Codex implements:** inspect existing files before edits; follow Red-Green-Refactor; make small changes; run targeted tests; report changed files, commands, exact outcomes and known limitations.
3. **Candidate shares evidence:** provide Codex's report and, where needed, diff/status/test output to ChatGPT.
4. **ChatGPT verifies:** compare implementation and evidence against the requirements, architecture and acceptance matrix. Check that tests prove the behavior rather than mirror implementation details. Ask Codex for corrections where needed.
5. **Next task:** only after the current task meets its acceptance criteria should ChatGPT define the next task.
6. **Candidate approves commit:** verify commit scope and AI co-author trailer before accepting the commit.

Do not ask Codex to “build the whole app” in one prompt. Each task should cover one small vertical slice or a tightly related set of acceptance cases.

## 3. Final independent review

When the product is feature-complete and the test suite is stable, ask Claude, Kimi and Grok to review independently. Give each reviewer the same read-only materials:

- accepted requirements and decision log;
- architecture and database design;
- Git diff / repository snapshot;
- API documentation;
- acceptance matrix and actual test report;
- security and concurrency-sensitive implementation paths.

Ask reviewers to return findings with severity (`critical`, `high`, `medium`, `low`), affected file/line or behavior, rationale, reproduction/test suggestion and confidence. Ask them to distinguish confirmed defects from preferences and speculative risks. Do not ask them to rewrite the project or make direct commits.

ChatGPT will consolidate duplicate findings, map each to requirements/tests, and help decide which findings are valid. The candidate/Codex then fixes accepted issues with new tests first. Re-run the affected tests and full regression suite. Do not treat agreement among models as proof; verify each finding against code and tests.

## 4. AI policy and provenance required by Incubyte

The assessment explicitly requires:

- AI co-author attribution on every commit where AI contributed to code, tests, debugging, boilerplate or other commit content.
- A README section titled exactly **My AI Usage**, naming each tool actually used, how it was used and a reflection on its impact.
- A root-level `prompts/` folder containing every AI session used, in the original export format or a complete copy if a tool cannot export. Do not summarize, edit or convert histories. The PDF permits redaction of credentials, personal information and local file paths.

The planned workflow means the current ChatGPT planning/specification session is part of the assessment's AI history and must be preserved according to the PDF if it is used in the submission. Codex sessions and the final Claude/Kimi/Grok review sessions must also be archived if used. Do not omit “planning-only” sessions.

Use the true AI/tool identity and a co-author email supported by the relevant service/platform. Do not invent noreply addresses. The assessment's format requires two blank lines before the `Co-authored-by:` trailer. Check the final Git log.

## 5. Prompt-history handling

Accepted root layout:

```text
prompts/
  chatgpt/
  codex/
  claude/
  kimi/
  grok/
```

Save each session in the exact native export or allowed complete-copy format, with an informative filename. This folder organization does not change the requirement that the content remain unedited. Redact only information the assessment explicitly allows. Never put secrets in prompts or repository files in the first place.

## 6. Review discipline

- Codex is the primary code author; ChatGPT is the planner and verifier.
- External reviewers are used at the end, not as substitutes for ongoing tests.
- No reviewer finding is accepted solely because an AI model stated it.
- No test result is claimed without command output or CI evidence.
- No code is copied from reference repositories. External examples may inform understanding, not be submitted as copied implementation.
- Keep an honest record of what AI generated, what the candidate changed and what was independently verified.
