<!-- tezca-quality:start (managed by the add-validators skill; edits inside this block are replaced) -->
## Quality gates (Tezca iOS)

- Before you say a change is done, run `./quality check` and fix what it reports. `./quality quick` is the fast subset (format, lint, architecture, policy).
- Findings carry rule IDs (`IOS-ARCH-006`, `IOS-TEST-001`…). The catalog with fixes is `.tezca-quality/rules.json`; the full report is `quality-reports/summary.json`.
- Fix the implementation or the tests. Don't edit `.tezca-quality/`, `.swiftlint.yml`, `.swiftformat`, `.github/workflows/`, `__Snapshots__/` or add `swiftlint:disable` to get green: those are protected policy and need a human (IOS-POLICY-001).
- Don't delete, skip or weaken tests, and don't re-record snapshot references to hide a regression.
- After two rounds of fixes that still fail, stop and report the blockers instead of claiming success.
- Local hooks help, but CI (`quality` workflow, `quality-gate` check) is the gate that counts.
<!-- tezca-quality:end -->
