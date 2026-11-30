# Website maintenance

Install `pip install -r requirements-docs.txt`, preview with `mkdocs serve`, and build with `mkdocs build`. Enable Settings > Pages > GitHub Actions before merging the website PR. The workflow builds on pull requests and deploys main. The playground is educational and never runs the engine. Existing README and benchmark pages remain unchanged.

After a version bump, run `python docs/assets/make_demo_gif.py` so the animation shows the new version.
