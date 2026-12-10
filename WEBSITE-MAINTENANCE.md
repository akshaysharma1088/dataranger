# Website maintenance

Install `pip install -r requirements-docs.txt`, preview with `mkdocs serve`, and build with `mkdocs build`. Enable Settings > Pages > GitHub Actions before merging the website PR. The workflow builds on pull requests and deploys main. The playground is educational and never runs the engine. Existing README and benchmark pages remain unchanged.

After a version bump, run `python docs/assets/make_demo_gif.py` so the animation shows the new version.

Ask Ranger Zero (`docs/javascripts/ask-ranger.js`) answers from the search index that `mkdocs build` writes, so new pages are covered without any change. It uses no language model and no server. If people ask something in words the docs do not use, add a line to the FAQ first; add an entry to `INTENTS` or `SYNONYMS` in the script only when the answer is already on a page but is not being found. If a page or heading named in `INTENTS` is renamed, update it there too. The line he says on each page is in `GREETINGS` in the same script, keyed by page path; a new page gets the default line until one is added, and every line must be true of its page. The helper's Ranger Zero is an inline drawing (`RANGER` in the script) with one group per moving part; the pictures in `docs/assets` are not used by it.
