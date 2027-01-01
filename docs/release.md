# Release process

Referenced from `CONTRIBUTING.md`. Everything here is what
`.github/workflows/release.yml` actually does — if the two disagree, the
workflow is authoritative and this file is the bug.

## What triggers a release

A pushed tag matching `v*`. Nothing else. There is no manual publish step and
no way to release from a branch.

```bash
# 1. Version must agree in all four places before tagging
grep '^version' pyproject.toml          # source of truth
grep 'version' CITATION.cff
head -20 CHANGELOG.md                   # promote [Unreleased] to the new version
devrepro --version

# 2. Tag and push
git tag -a v0.1.0 -m "v0.1.0"
git push origin v0.1.0
```

## What the workflow produces

| Job | Output |
| --- | --- |
| `build` | sdist + wheel via `python -m build`, checked with `twine check`, uploaded as the `dist` artifact |
| `provenance` | Build provenance for the sdist and wheel, kept by GitHub as an attestation |
| `sbom` | SPDX JSON SBOM via `anchore/sbom-action`, kept as the run's artifact `devrepro-doctor-sbom.spdx.json` |
| `checksums` | `SHA256SUMS` for the sdist and wheel |
| `github-release` | The GitHub release: sdist, wheel, `SHA256SUMS`, and one `.sigstore.json` signature bundle for each |
| `publish` | Uploads to PyPI, but only when the repository variable `PUBLISH_ENABLED` is `true`. Otherwise it prints a notice and ends green |

To check a downloaded file:

```bash
gh attestation verify devrepro_doctor-0.3.0-py3-none-any.whl --repo webdevsamran/devrepro-doctor

cosign verify-blob devrepro_doctor-0.3.0-py3-none-any.whl \
  --bundle devrepro_doctor-0.3.0-py3-none-any.whl.sigstore.json \
  --certificate-identity https://github.com/webdevsamran/devrepro-doctor/.github/workflows/release.yml@refs/tags/v0.3.0 \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

## Prerequisite: Trusted Publishing

The `publish` job authenticates with PyPI via OIDC rather than a stored token.
That requires a Trusted Publisher registered on pypi.org for this project
(owner `webdevsamran`, repository `devrepro-doctor`, workflow `release.yml`,
environment `pypi`). This is configured in the PyPI web interface and cannot
be set from this repository. Once it exists, set the repository variable
`PUBLISH_ENABLED=true`. Until then the upload is skipped and the rest of the
release is complete.

## After tagging

Check the run, then confirm the package is installable from a clean environment —
a green workflow is not by itself evidence that the release is usable. Until the
package is on PyPI, install it from the repository at the released version:

```bash
python -m venv /tmp/verify && /tmp/verify/bin/pip install git+https://github.com/webdevsamran/devrepro-doctor@v0.3.0
/tmp/verify/bin/devrepro --version
```
