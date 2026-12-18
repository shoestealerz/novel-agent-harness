# Repository cleanup

18 December 2026

## Problem and goal

The [OpenCode import](https://github.com/shoestealerz/novel-agent-harness/tree/1abc0c3f708e5fe866a1c149e547e6b147f88e27) left 21 localized OpenCode guides beside the Novel Agent Harness README. Some point readers to a different product's installation commands. A download report for OpenCode, a screenshot and an independent video project also remain from that import. Keep one clear entry point for this project and its current bilingual editing work.

## Scope and approach

Review each removal against the import, local changes, the workspace manifests, release workflows and tracked references. Remove only unchanged upstream material in the list below. The original commit keeps every file recoverable. Count the Windows path examples in the app tests as string fixtures. They never read a localized guide.

Preserve all package guides, corpora, experiment results, runtime documentation, licensing, security and release material. Keep the runtime, installer and build configuration in place. File age alone cannot identify unused code. Leave Git history intact.

## Interfaces and data

Remove the standalone script for collecting upstream OpenCode download counts with its report. No Novel Harness command, API, input format, stored novel, dependency or benchmark changes. Add a direct link to the bilingual guide in the repository map.

## Test plan

Verify the explicit list against the import commit and compare the staged paths with that list. Check the surviving README links, writer and benchmark package type checks and tests, and the app path examples if the package dependencies are available. Verify the remote default branch and both existing publication branches after pushing.

## Open questions

None for the listed files. Extracting the broader upstream runtime would require a separate dependency review.

## Diff plan

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| D1 | Record the removal criteria and checks | specs/repository-cleanup.md | None |
| D2 | Clean up the imported top-level material and update the project map | README.md, 21 root README.*.md guides, screenshot-uk.png, STATS.md, script/stats.ts, artifacts/glm52-rise-video/ | D1 |
