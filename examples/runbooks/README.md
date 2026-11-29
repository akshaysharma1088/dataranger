# Sample runbooks

A small, made-up set of fix procedures, the kind a data team keeps in a shared drive: Markdown, plain text and one Word file, plus a few documents that have nothing to do with data incidents.

Try it on the demo data, from the root of this repository:

```bash
dataranger demo --runbooks examples/runbooks
```

Open `dataranger-demo/dashboard.html` and select an incident that needs a person. Under "From your runbooks" you will see the sections that match it, as written.

On your own data, add `--runbooks <your folder>` to any `dataranger patrol` command.

`playbook.yml` holds three sample restrictions drawn from these documents, such as never fixing the last two days of the month automatically. Add `--playbook examples/runbooks/playbook.yml` to a `dataranger patrol` command to apply them.

`tests/test_runbooks.py` uses this folder: 20 incidents, each labelled with the document a person would want to see.
