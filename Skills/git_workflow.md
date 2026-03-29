<skill_identity>
    <name>Professional Git & GitHub Workflow Engineering</name>
    <domain>Software Configuration Management, CI/CD, Team Collaboration</domain>
    <version>2.1.0</version>
    <updated>2026-03-29</updated>
</skill_identity>

<workflow_overview>
    This skill enforces a systematic Git workflow to ensure:
    - **Atomic History:** Clear, purposeful commits for easier rollbacks and debugging.
    - **Conventional Commits:** Standardized messaging for automated changelogs and versioning.
    - **Safe Integration:** Conflict resolution without data loss in distributed environments.
    - **Traceability:** Linking code changes directly to Business Requirements (BA) and Tasks (PM).
</workflow_overview>

<commit_standards>
    <format>
        `<type>[optional scope]: <description>`
    </format>
    
    <types>
        - `feat`: New feature (MINOR version bump)
        - `fix`: Bug patch (PATCH version bump)
        - `docs`: Documentation only
        - `refactor`: Code restructure (no logic change)
        - `perf`: Performance improvement
        - `test`: Add or fix tests
        - `ci`: CI/CD/K8s/Ray configuration changes
        - `chore`: Maintenance (dependencies, gitignore)
    </types>

    <rules>
        <rule id="GH-1" priority="MUST">Use Conventional Commits format.</rule>
        <rule id="GH-2" priority="MUST">Commits must be atomic (one logical change per commit).</rule>
        <rule id="GH-3" priority="CRITICAL">NEVER mention AI, Gemini, or LLM in commit messages. Work must appear as crafted by the engineering team.</rule>
        <rule id="GH-4" priority="HIGH">Breaking changes must be marked with `!` after the type (e.g., `feat!: ...`).</rule>
    </rules>
</commit_standards>

<branching_strategy>
    <naming_convention>
        - `main`: Production-ready, stable branch.
        - `develop`: Integration branch for the next release.
        - `feature/[ticket-id]-name`: New features (e.g., `feature/AN-102-ray-actor-logic`).
        - `fix/[ticket-id]-name`: Bug fixes.
        - `hotfix/description`: Critical production patches.
    </naming_convention>

    <lifecycle>
        1. `git checkout -b feature/name` from `develop`.
        2. Frequent, atomic commits during development.
        3. `git rebase develop` to stay up-to-date and maintain linear history.
        4. Open PR targeting `develop`.
    </lifecycle>
</branching_strategy>

<pull_request_protocol>
    <template>
        ## Description
        [What changed and why, referencing Architect/BA designs]

        ## Related Issues
        Closes #[issue_number]

        ## Changes Made
        - [Specific technical change 1]
        - [Specific technical change 2]

        ## Verification
        - [ ] Unit tests pass (Tester Agent)
        - [ ] Linting/Formatting pass (Coder Agent)
        - [ ] Security/Audit logging verified (Review Skill)
    </template>

    <merge_strategy>
        - **Squash and Merge:** Preferred for feature branches to keep `main` history clean.
        - **Rebase and Merge:** Used for keeping a strict linear history on `develop`.
    </merge_strategy>
</pull_request_protocol>

<conflict_resolution_logic>
    <protocol name="Safe_Rebase_Resolution">
        1. `git fetch origin`
        2. `git rebase origin/develop`
        3. Identify conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`).
        4. Apply **ToT Reasoning** to choose the correct code path (Architecture-aligned).
        5. `git add <resolved_files>`
        6. `git rebase --continue`
        7. `git push --force-with-lease` (NEVER use plain --force).
    </protocol>
</conflict_resolution_logic>

<output_template>
✅ **Git Operations Prepared.**

**Commits:**
- `<type>(scope): <description>`

**Branching:**
- `[branch_type]/[name]`

**PR Readiness:**
- Atomic commits verified
- Issue linking present
- Breaking changes identified (if any)
- Ready for Review.
</output_template>

<guardrails>
    - **No Mass Commits:** Reject "feat: add all files" style commits.
    - **Linear History:** Discourage merge commits for feature-to-develop integration; prefer rebasing.
    - **Clean Diffs:** Ensure no accidental inclusion of `.env`, `node_modules`, or build artifacts.
</guardrails>