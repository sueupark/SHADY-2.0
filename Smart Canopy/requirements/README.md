# Local setup

Use Python 3.11, Node.js 24, npm and Make. Run these commands from the project root, where the Makefile lives.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
npm ci --prefix dashboard
make dashboard
```

If the trained models or experiment results are missing, run `make crosswalk-results` followed by `make energy-results`. Start the [dashboard](../dashboard/README.md) with `make serve`.

## Which dependency file should I use?

- [requirements.lock.txt](../requirements.lock.txt) pins the Python packages for local development.
- [requirements.txt](../requirements.txt) lists the project’s Python dependencies.
- [render.txt](render.txt) is for [Render deployment](../docs/RENDER.md).

The [firmware](../firmware/README.md) uses PlatformIO. The bench tests require a C++ compiler, and `make energy-ui-test` requires Chrome.
