# Repository Guidelines

## Project Structure & Module Organization

- `app.py` hosts the Flask service, graceful shutdown logic, and the embedded status UI template. Treat it as the single source of runtime behavior.
- `requirements.txt` lists pinned runtime dependencies. Update it whenever you add a new import.
- `Dockerfile` builds the production image and switches to the non-root `appuser`. Keep build-time changes here.
- `k8s/` stores deployment manifests (`deployment.yaml`, `service.yaml`, `ingress.yaml`). Mirror any environment-specific overrides in this directory.

## Build, Test, and Development Commands

- `python3 -m venv .venv && source .venv/bin/activate` – create and enter a local Python 3.11 virtualenv.
- `pip install -r requirements.txt` – install Flask and any future dependencies.
- `python app.py` – start the service on `http://localhost:8080`; useful for rapid iteration.
- `podman build -t hello-app .` followed by `podman run -p 8080:8080 hello-app` – validate the container image locally without Docker.
- `minikube kubectl -- apply -f k8s/` – roll out manifests to the Minikube cluster; use `minikube kubectl -- diff -f k8s/` first to inspect changes.

## Coding Style & Naming Conventions

- Follow PEP 8 with 4-space indentation and lines ≤ 100 characters to match the existing module.
- Use `snake_case` for functions and variables, `UPPER_CASE` for constants, and descriptive names for status values.
- Keep HTML templates inside triple-quoted strings unless they outgrow readability, then move them to `templates/`.
- Add inline comments only when logic is non-obvious, focusing on shutdown transitions and threading.

## Testing Guidelines

- No automated test suite exists yet; create a `tests/` package with `pytest` when adding coverage.
- Target at least smoke tests for `/status` and `/hello` endpoints plus shutdown sequencing.
- Run `pytest` locally once tests are in place, and use `curl http://localhost:8080/status` for quick manual checks.
- Document manual validation results in pull requests until automated coverage is enforced.

## Commit & Pull Request Guidelines

- Use imperative, scope-prefixed commit messages (e.g., `feat: add draining state metrics`) and keep commits focused.
- Reference related issues in the commit body, and include `minikube kubectl -- diff` output or screenshots for UI changes.
- PRs should summarize behavior changes, list test commands executed, and flag any risk to deployment manifests.
- Ensure containers build cleanly via Podman and manifests apply to Minikube without warnings before requesting review.

## Security & Deployment Notes

- Keep the container image lean and patch base images regularly; rebuild when Python security updates land.
- `/health` powers all probes; return `503` when draining so avoid overriding that behavior in future edits.
- Review `k8s/*.yaml` for namespace, resource limits, and ingress host updates per environment; adjust Minikube profiles accordingly.
