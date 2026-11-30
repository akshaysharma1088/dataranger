---
hide:
  - toc
---
# Interactive repair playground

Explore how upstream evidence changes a repair decision. This is an educational browser simulation with illustrative data, not the DataRanger Python engine or a live warehouse connection.

<div id="dr-simulator" class="dr-simulator">
<label for="dr-case">Incident scenario</label>
<select id="dr-case"><option value="duplicate">Duplicate transaction</option><option value="scale">Unit conversion error</option><option value="missing">Missing records</option><option value="ambiguous">Ambiguous duplicate</option><option value="clean">Clean partition</option></select>
<label for="dr-evidence">Upstream evidence</label>
<select id="dr-evidence"><option value="independent">Independent control totals</option><option value="missing">Unavailable / untrusted evidence</option></select>
<button id="dr-run" type="button">Run verification</button>
<div id="dr-output" aria-live="polite">Select a scenario and run verification.</div>
</div>

[Run the actual engine locally](getting-started.md){ .md-button .md-button--primary }
[Open actual demo in Colab](https://colab.research.google.com/github/akshaysharma1088/dataranger/blob/main/examples/try_dataranger.ipynb){ .md-button }
