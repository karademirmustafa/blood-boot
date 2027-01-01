# Maintaining Blood Boot

## Pick one useful change

Read the latest CI report, benchmark trends and any outstanding review first. Reserve one eligible issue with an assignee and in-progress label. Recheck the claim before editing. If another run is active, exit. Resume interrupted work before claiming new work. Coordinate local and cloud sessions through GitHub. A scheduled run handles one issue. An interactive session continues with the next issue.

## Keep 27 open engineering issues

The target is 27 open GitHub issues, including genuine new reports and excluding pull requests. Top up after closure and reconcile hourly. The default-branch queue workflow requires the repository variable BLOOD_BOOT_QUEUE_ENABLED=true. Only enable after checking the repository, existing open and closed issues, aliases and permission to write. Run python3 tools/queue.py --preview with GH_TOKEN and GITHUB_REPOSITORY supplied by the trusted environment. Never print tokens. Use the workflow to apply changes. For the initial empty repo, run the same script with --apply once under an exclusive lock with BLOOD_BOOT_QUEUE_ENABLED=true in the local process before enabling the repository variable.

The first 27 entries cover setup and feasibility. The remaining entries are a reserve, not permission to implement before the feasibility decision. Each record is a stable work key, not a GitHub number. Add missing labels, milestone, dependencies, test plan and scope during triage. Refine before coding. When fewer than eight viable reserve tickets remain, replenish tools/backlog.json in a reviewed PR from actual risks, feedback and the next milestone. Keep keys unique across closed records and rename aliases deliberately. Put superseded tickets on hold or remove unused candidates. Never recycle completed tickets.

New production regressions or contributor reports have priority. When already at 27, prefer tracking subwork in an existing relevant issue. For a genuinely new issue preserve the report. Stop seeding until normal closures restore the target. Never manufacture work, delete reports or close unfinished issues to manipulate the count. Report drift, exhaustion, API failures and access issues. Avoid extra reporting issues by using job summaries and milestone reports.

## Review every change

Use CodeRabbit if the repository already has an authorized installation and private-code access. Verify coverage of the exact head. Do not install external services or send private source elsewhere without permission. Otherwise run an independent review with [the review rubric](REVIEW.md) in a fresh session of any agent. Claude Code provides it as the blood-reviewer agent. Provide a sanitized diff, requirements and real test evidence. If unavailable, leave review pending. Do not invent an approval.

Keep one updated review summary per PR with the head SHA, change walkthrough, key findings, regression risk and measured deltas. Verify suggestions against code. Resolve P0/P1 before merge, justify or track P2 and leave P3 optional. Re-run tests and request another review after changes. Observe rulesets and human approval requirements. Do not let automation review itself into a merge. Check final squash title and body for attribution trailers. Only merge a reviewed head with passing required checks.

## Gates

Before framework expansion, compare a pinned raw Blood implementation and Moskito against an isolated prototype. Measure successful requests/s, latency, memory, tokens per accepted task, success rate and developer time separately. Hypotheses are 95% raw throughput, 50% fewer tokens and 50% less human time. Do not claim unmeasured improvements. Record a go, conditional go or no-go decision. Publish only verified examples and reproducible measurements.

Collect before/after evidence per change, run smoke checks per PR and maintain history on main. Schedule nightly runtime runs at 02:00 UTC and weekly agent comparisons Monday at 04:00 UTC when authorized. Recheck anomalies in a matched environment and update one issue per confirmed regression. No funded model access means pending, never zero tokens. Use GitHub summaries for feedback. Implement real product CI beyond the starter checks.

Use release PRs, SemVer, a maintained changelog and verified artifacts. Keep release publishing and public visibility under explicit maintainer control. Local state is disposable. Resume from the latest reviewed commit, issue, CI evidence and ADRs.
