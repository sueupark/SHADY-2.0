# Dependencies

Phase 0 has no third-party install. Tests use the standard library. The `cv` conda env is only required as the interpreter `make` calls.

Optional groups live in `pyproject.toml` under `[project.optional-dependencies]`:

| Extra | When |
| --- | --- |
| `perception` | Phase 1, after the disk check. NumPy, OpenCV, Matplotlib, pandas. |
| `decision` | Phase 4. scikit-learn and joblib. |
| `api` | Phase 6. FastAPI, uvicorn, SQLAlchemy, pydantic. |

PyTorch and Ultralytics are not listed yet. Add them in Phase 1 with the versions that import on the interpreter you actually use, and record those versions in `reports/metrics/`.

Do not run `pip install` against `/usr/bin/python3`.
