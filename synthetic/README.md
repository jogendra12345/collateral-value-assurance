# Synthetic data generator
Makes all the demo data for `sim-external` from one seed (7319). Rules: specs/synthetic/spec.md. Settings: config/defaults/synthetic/.

The PDFs need the Pango library, so generate in the container. From the repository root (on Windows, in PowerShell):

```
docker build -t cva/synthetic:local synthetic
mkdir synthetic/out
docker run --rm --network none -v "${PWD}/config:/repo/config:ro" -v "${PWD}/synthetic/out:/out" cva/synthetic:local python -m synthetic --config /repo/config/defaults/synthetic --out /out/data
```

- `out/data/mx1`: 260 bulletins as JSON, CSV and PDF. `mx4`: properties, loans, borrower groups, valuations. `mx5`: firms and valuers.
- `out/data/manifest.json`: planted errors and the facts behind reports R1-R8. For tests and G1 only.
- If a rule is broken, nothing is saved and the broken rules are listed.
- Tests: `uv run pytest -m "not pdf"` here; all of them with the image's `test` stage (see the Dockerfile).
