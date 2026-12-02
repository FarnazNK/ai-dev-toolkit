# Working in this repo

- Package code: `src/promptlib/`. Prompts: `prompts/<area>/<name>.vX.Y.Z.yaml`. Evals: `evals/<area>/<name>.yaml`.
- Never edit a released prompt version in place; add a new version file (see `skills/new-prompt/SKILL.md`).
- Before finishing any change run:
  - `ruff check . && ruff format --check .`
  - `pytest -q`
  - `PYTHONPATH=src python -m promptlib.cli lint` and `PYTHONPATH=src python -m promptlib.cli eval`
- Reusable workflows in `.github/workflows/` are a public interface: keep input names backward compatible
  within a major tag (`v1`).
