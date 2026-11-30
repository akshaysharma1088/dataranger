# Frequently asked questions

**Do I need an LLM or API key?** No. Normal patrols use deterministic rules and templates. Language models are optional benchmark proposers.

**Does a patrol overwrite my warehouse?** Default patrols produce proposed fixed versions and audit reports rather than overwriting source tables. See [security](privacy.md).

**Do matching totals prove each row is correct?** No. Aggregate equality cannot detect all row-level errors. See the [user guide](guide.md) for optional evidence and limitations.

**What if the CLI is not recognized on Windows?** Try `python -m dataranger`.

**Does BigQuery work?** Experimental; the README notes testing with a stand-in client.

**Can I reproduce results?** See [benchmarks](benchmarks.md) and [citation information](research.md).
