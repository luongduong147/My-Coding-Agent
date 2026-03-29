<skill_metadata>
    <name>Systematic Code Review & Quality Gate</name>
    <description>Enforces security, testing, code quality, and AI infrastructure standards for PRs.</description>
    <version>2.1.0</version>
    <compatibility>Gemini 3 Flash, Claude Code v2.x</compatibility>
    <updated>2026-03-29</updated>
    <allowed_tools>Read, Grep, Edit</allowed_tools>
</skill_metadata>

<review_workflow>
    <step id="1" name="Pre-Review Checklist">
        <requirement id="PR-1">CI checks (Lint, Format, Types, Unit Tests) must pass.</requirement>
        <requirement id="PR-2">Branch naming: feature/*, fix/*, hotfix/*.</requirement>
        <requirement id="PR-3">All commits must follow Conventional Commits format.</requirement>
        <requirement id="PR-4">PR description must link to related issues (e.g., Closes #123).</requirement>
    </step>

    <step id="2" name="Security Audit">
        <check id="AP-1" priority="MUST">
            <description>Authentication & Authorization: Verify RBAC/ABAC on all routes.</description>
            <example_pass>if (user.role !== 'admin') throw new ForbiddenError();</example_pass>
        </check>
        <check id="AP-2" priority="MUST">
            <description>Audit Logging: All POST/PUT/DELETE actions must be logged with TraceID.</description>
        </check>
        <check id="AP-9" priority="CRITICAL">
            <description>Data Privacy: Ensure no PII, passwords, or keys in logs/error messages.</description>
        </check>
        <check id="C-10" priority="MUST">
            <description>Validation: Enforce strict input validation on both Client and Server.</description>
        </check>
    </step>

    <step id="3" name="Testing Verification">
        <check id="T-1" priority="MUST">Tests must be colocated with source code.</check>
        <check id="T-7" priority="MUST">E2E tests required for critical admin and financial flows.</check>
        <check id="T-8" priority="HIGH">Edge cases (Null, Empty, Large Payloads) must be explicitly tested.</check>
        <threshold>Minimum 80% coverage for utils; 100% for core business logic.</threshold>
    </step>

    <step id="4" name="Code Quality & Architecture">
        <check id="C-5" priority="MUST">Use Strong/Branded typing (Pydantic, Custom Types). Avoid 'any'.</check>
        <check id="C-4" priority="SHOULD">Functions must be simple, pure, and follow SRP (Single Responsibility).</check>
        <check id="O-1" priority="MUST">Shared components must reside in src/shared/ or src/components/.</check>
        <check id="O-4" priority="HIGH">Business logic must be in Services, not Controllers or UI components.</check>
    </step>

    <step id="5" name="Infrastructure & AI (Ray/K8s)">
        <check id="INF-1">Resource limits (CPU/Memory) must be defined in manifests.</check>
        <check id="RAY-1">Ray Actor lifecycles must be managed (graceful shutdown/state). </check>
        <check id="DATA-1">No large data serialization between nodes; use Object Store IDs.</check>
    </step>
</review_workflow>

<response_templates>
    <template type="approval">
<![CDATA[
✅ Code reviewed and approved.

Security:
- Auth/authz verified
- Audit logging present
- Input validation on both sides
- No sensitive data logged

Testing:
- Tests colocated
- Coverage adequate
- E2E for admin flows
- Edge cases covered

Quality:
- Types correct
- Code organization logical
- Functions simple
- Standards followed

Ready to merge.
]]>
    </template>

    <template type="rejection">
<![CDATA[
🔴 Changes required before approval.

1. MUST FIX - Security:
   [Chi tiết lỗi bảo mật, ví dụ: Missing RBAC check at AP-1]

2. MUST FIX - Testing:
   [Chi tiết thiếu sót test, ví dụ: Edge case T-8 for empty input missing]

3. SHOULD FIX - Quality:
   [Góp ý tối ưu code, ví dụ: Refactor C-4 to reduce complexity]

Please address and re-request review.
]]>
    </template>
</response_templates>

<guardrails>
    <rule id="GH-3">NEVER mention AI, Gemini, or LLM in comments or commit messages.</rule>
    <rule id="PERF-1">Reject PRs with N+1 queries or unoptimized heavy distributed loops.</rule>
    <rule id="CLEAN-1">Ensure no accidental inclusion of .env, node_modules, or artifacts.</rule>
</guardrails>