---
hide:
  - toc
---
<div class="dr-hero" markdown="1">

![DataRanger](assets/banner.svg)

<span class="dr-kicker">OPEN SOURCE · MIT · EVIDENCE FIRST</span>

# Your pipeline recovered. Is your data actually correct?

Detect data-quality incidents, test candidate repairs against upstream evidence, and escalate uncertainty rather than silently accepting a bad fix.

[Try interactive playground](playground.md){ .md-button .md-button--primary }
[Install DataRanger](getting-started.md){ .md-button }

</div>

<div class="dr-metrics">
<div><strong>0.56%</strong><span>Silent harm · calibrated policy</span></div>
<div><strong>23.8%</strong><span>Silent harm · monitor-checked baseline</span></div>
<div><strong>6,600</strong><span>Benchmark incidents</span></div>
</div>

Author-reported DQ-Repair benchmark results; not production guarantees. [Methods and limitations](benchmarks.md).

## Try it locally in a minute

```bash
pip install dataranger
dataranger demo
```

No account or API key required for the demo.

![Animated demo](assets/demo.gif)

## A patrol, not another alert

<div class="grid cards" markdown>

- **Detect** — identify anomalies, missing records, duplicates and reconciliation gaps.
- **Verify** — evaluate candidate repairs on a copy against upstream controls.
- **Gate** — propose supported repairs and escalate ambiguous or risky changes.
- **Report** — retain evidence, decisions and proposed fixed versions for review.

</div>

## Meet Ranger Zero

Ranger Zero is the DataRanger mascot. Each pose is one thing a patrol can be doing.

<div class="dr-zero">
<figure><img src="assets/ranger-zero-scanning.png" alt="Ranger Zero with a magnifying glass"><figcaption><strong>Scanning</strong>Patrol in progress</figcaption></figure>
<figure><img src="assets/ranger-zero-repairing.png" alt="Ranger Zero holding a wrench"><figcaption><strong>Repairing</strong>A candidate fix, tried on a copy</figcaption></figure>
<figure><img src="assets/ranger-zero-verified.png" alt="Ranger Zero with a check mark"><figcaption><strong>Verified</strong>The fix matches the source</figcaption></figure>
<figure><img src="assets/ranger-zero-needs-you.png" alt="Ranger Zero raising a flag"><figcaption><strong>Needs you</strong>Sent to a person, with the evidence</figcaption></figure>
</div>

## See the evidence

![Patrol console](patrol-console.png)

## Fits your existing stack

[Snowflake](snowflake.md) · [dbt](dbt.md) · [Airflow and GitHub Actions](automation.md) · [MCP and Docker](mcp.md)

[Evaluate DataRanger with your team](community.md){ .md-button .md-button--primary }
[View source on GitHub](https://github.com/akshaysharma1088/dataranger){ .md-button }
