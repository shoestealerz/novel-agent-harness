# Check both ends of a recurring detail

[D8v](DESIGN.md#when-the-fault-lies-at-the-other-end) uses an existing [continuity report](CONTINUITY-REVIEW.md). The first warning may be attached to the place where a contradiction becomes apparent. An earlier paragraph can be the one that needs changing. This module never modifies a paragraph or regrades an existing comparison.

## How an option qualifies

1. Replay the full [reference audit](REFERENCE-AUDIT.md) and every original [alternative comparison](REFERENCE-CHOICE.md) offline. Require exact evidence and all prior attempts. Look only at confirmed pairs. Never edit a preceding chapter.
2. Check any other current endpoint where the six-stage wording differs. When two orders support the six-stage reading, verify that each cited **this same pair**, including both source paragraph numbers and the chapter of the other mention. Reject a win based on another issue in the same paragraph.
3. Offer a qualifying control paragraph first. Withhold overlapping targets or conflicting choices. When no existing alternative qualifies, ask a separate [bilingual editor](REFERENCE-PATCH.md) for one small substitution at either current endpoint. The editor sees the link and text. It receives no allegation, earlier decision, proposed fix or competing paragraph.
4. Drop a duplicate of an already tested alternative. Compare the new wording with the proposal using the same two-order judgment and location requirements. Other potential repairs remain invisible to those readers. Failure, a tie or a split gives no recommendation.

Different claims can share a pair of paragraph numbers, and even supported preferences can be mistaken. Inspect the exact wording and its context. Nothing in the result approves all the other text in the chapter.

## Interface and records

`resolve_links.run(edition, args)` returns a list of optional replacements and numeric counts. The edition has the chapter structure in the [reference audit](REFERENCE-AUDIT.md). Supply `args.report` for the private report, `args.out` for a separate private output directory, `workers`, `model`, `effort`, `retry_failed` and `offline`. Use the model and effort of the original report. Online runs send authorized text to the signed-in model. Each comparison is a separate request per order. A link without a satisfactory control can require an edit request and two more comparisons.

Keep the output private. The `opposite`, `patch` and `review` directories contain new endpoint comparisons, proposed changes and checks of those changes. `decisions.jsonl` accounts for every confirmed pair. An immutable seal covers the files. Offline replay verifies the original and all additional records before returning the same choices. Unverified changes and duplicates stay out of the result. `initial_control` and `extra_control` distinguish a supported original target from a supported choice at the other end. The command does not count an upstream result twice.

Run `python3.11 -B -m unittest test_resolve_links` on synthetic material.
