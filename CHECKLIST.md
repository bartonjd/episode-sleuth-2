# Milestone status

| Milestone | Status | Evidence |
|---|---|---|
| M0 | Foundation submitted for review | Separate public repository, pinned code/test/packaging audit, independent state, CI, all 160 PRD IDs inventoried. |
| M1 | Harness exercised; owner verified the 13 identities | 13 neutral media copies, 190 SRT files, zero structural manifest flags, isolated 190-entry v1 control. Owner confirmation is recorded privately against the 13 media hashes. |
| M2 | Experiments run; matrix partial | Synthetic reproduction, two acquisition models on CPU, CUDA and two Vulkan GPU trials, two bitmap codec smoke tests, three retrieval channels, FTS5, WSL replay and two Windows UI prototypes. See limitations. |
| M3 | Proposed; awaiting explicit owner decision | [Methodology and architecture](adr/0001-methodology.md). No waiver recorded. |
| M4-M10 | Pending | Production work requires M3 approval. Release requires separate owner approval. |

Engineering evidence lives in [the benchmark report](benchmarks/RESULTS.md). Repeatable commands are in [the runbook](docs/experiments.md).
