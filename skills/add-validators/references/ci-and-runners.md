# CI, runners, Sonar and protection

## Workflows

| File | Trigger | Jobs |
|---|---|---|
| `quality.yml` | pull_request (opened, synchronize, reopened), push to main, workflow_dispatch | `policy-and-dependencies` on the Linux runner, `build-test-and-architecture` on the Mac runner, `quality-gate` (the required check) |
| `quality-weekly.yml` | Sunday, staggered per repo between 07:00 and 08:59 UTC (01:00–02:59 CDMX), workflow_dispatch | `./quality weekly` on main: all tests, global coverage (informative), full mutation, all snapshots, dependencies |
| `release-gate.yml` | `workflow_call` from release/dev workflows | checks that the exact SHA is on main and its `quality-gate` check succeeded |

All of them: `permissions: contents: read` (the gate adds `checks: read`), `persist-credentials: false`, actions pinned to commit SHAs (checkout v7.0.1, upload-artifact v7.0.2), `timeout-minutes`, a concurrency group that cancels superseded PR runs, artifacts uploaded even on failure, never `pull_request_target`. `quality-gate` fails unless both jobs report `success`, so an unexpected skip or cancellation also fails.

CI doesn't trust local caches and never fixes code. The PR base is `pull_request.base.sha`; on main it's the previous head. Checkout uses `fetch-depth: 0` so the merge-base exists.

## Runners

- **Linux:** `[self-hosted, linux, x64, tezca-quality]`, the TezcaCode organization runner on Dokploy (currently homelab-01). It runs Python and git only (policy, dependencies, the aggregate gate). Needs `python3` ≥ 3.9 and `git` in the image. No Docker inside the runner.
- **Apple:** `[self-hosted, macOS, tezca-apple]`, the Mac with the pinned Xcode, SwiftLint, SwiftFormat and (for mutation) Muter. Pending registration. Check free disk before enabling: DerivedData and result bundles grow quickly.
- One job at a time per runner. Weekly audits are staggered by cron minute.
- A persistent runner is not a sandbox. Use it only for private repositories and trusted workflows, restrict the runner group to the authorized repositories and limit its network access. The Simplarix runner's PAT is not a job secret; keep it protected and rotated, and accept the residual risk of the container.
- CD (build, signing, TestFlight) stays on GitHub-hosted macOS/Ubuntu, calls `release-gate.yml` first and doesn't repeat the test battery. Signing secrets never reach the Apple quality runner.

## SonarQube

SonarQube Community (`https://sonar.home.tezcacode.com`, 26.12.0.136340) has no native Swift analyzer. For iOS repositories:

- Don't present Sonar as Swift coverage, and don't create an empty Sonar project that would show a misleading PASS. `config.json` has `sonar.enabled: false` with that note.
- The gate is this repository's own checks: lint, format, architecture, tests, differential coverage (70%), mutation, snapshots.
- Importing external issues or coverage into Sonar is only worth doing after proving the server indexes Swift files and accepts the reports without an analyzer. If that's ever enabled, the token lives in `SONAR_TOKEN` per project, the URL in `SONAR_HOST_URL`, `sonar.qualitygate.wait=true` with a timeout, `main` after merge and weekly only (Community has no PR analysis).

## Protection

The workflow alone doesn't stop a merge. On GitHub:

1. A ruleset on `main`: require the `quality-gate` check and a PR review; no bypass for agent accounts or tokens.
2. CODEOWNERS (`.github/CODEOWNERS`) owns the protected quality paths. CODEOWNERS only blocks when "require review from code owners" is on, and for private repositories that depends on the organization's plan. If the plan doesn't allow it, say so and keep merges manual; don't claim enforcement.
3. Only humans may apply the `quality-policy-approved` label (it turns `TEZCA_POLICY_APPROVED=1` in CI). Agents with write tokens can add labels, so this is the residual risk CODEOWNERS and the ruleset cover. How the label works:
   - CI reads it from the GitHub API at run time, not from the event, so after labeling a pull request you **re-run the failed jobs** (only `policy-and-dependencies` and `quality-gate` run again; the Mac job keeps its result).
   - It approves the commits a human looked at. The first run after new commits removes it, and it has to be applied again (re-runs of that same run don't remove it).
   - On `main`, a push made by merging a labeled pull request counts as approved, so an approved policy change doesn't turn `main` red.
   - Fork pull requests get a read-only token and can't have the stale label removed; CI warns. This template targets private repositories without forks.
4. Policy runs twice in the Linux job: once with the validator code from the **base commit** (a change can't weaken the check by editing `.tezca-quality/bin/`, `quality` or the hooks), and once from the change itself for the full Linux report. The change that first introduces the validators has no base copy and passes as bootstrap; review it through CODEOWNERS.
5. Keep analysis, agent and release tokens separate.

## Dependabot

Weekly version updates for the `swift` ecosystem (`/Packages`, reading `Package.swift`/`Package.resolved`) and `github-actions`. Enable Dependabot alerts and security updates in the repository settings; those arrive as soon as an advisory is published. Nothing auto-merges: updates go through `quality.yml` like any PR. Dependencies Dependabot can't see (Xcode itself, the KMP SDK binary, tools on the runner) are pinned in `config.json` and reviewed by hand.
