# Contributing to PaperDesk

PaperDesk is a Windows PDF editor distributed under AGPL-3.0. Contributions
must be compatible with that license and preserve third-party notices.

## Development

Use Windows 10/11 x64, CPython 3.14.7 and PowerShell 7. Follow the source setup in
[README.md](README.md). The optional offline OCR environment uses Python 3.13;
do not install its large dependencies into the application build environment.

Use synthetic documents for tests. Never commit API keys, personal PDFs,
screenshots of private documents, model weights, virtual environments or build
outputs. Bug reports should include the version, reproducible steps and a
non-sensitive minimal example. Remove credentials and document content from logs.

## Changes and verification

- Keep rendering, network requests, model loading and OCR off the GUI thread.
- Preserve original PDF formulas and fonts. Test changes on copies and keep
  failed edits transactional; preview changes must not submit editing drafts.
- Protect asynchronous results with document/revision/request identities.
  Exercise cancellation, timeout, worker exit and close-during-work behavior.
- Keep messages concise and useful to the person editing the document.
- Run the relevant `source/tests_*.py` suites and the application's
  `--smoke-test REPORT.json` before proposing a release. Cloud service tests
  should use mocks unless a maintainer explicitly authorizes a paid call.

## Releases

`VERSION` is the only application version source. Update `CHANGELOG.md`, commit
all release files, tag `vVERSION`, and build that clean tagged commit. Preserve
the matching source ZIP, manifest, checksums, licenses and rebuild instructions.
Published assets and tags are immutable; fixes require a new version.

`python export_source.py NEW_DIRECTORY` exports the same allowlisted source
files as the source archive, without Git history or internal coordination
documents. It refuses to overlay an existing directory. Review the export before
initializing a new repository or sharing it. Offline OCR weights and runtime
libraries are not part of the application distribution; see
[AI OCR setup](docs/AI_OCR_SETUP.md).

Add new application modules and tests explicitly to `SOURCE_FILES.txt` before
release. Unlisted files are not exported. Release documents, license files and
OCR adapter scripts also have explicit inventories in `release.py`.

## Before opening a pull request

Read [Privacy](PRIVACY.md) and report vulnerabilities through [Security](SECURITY.md).
Describe the observable behavior, scope, verification commands and any untested
cases. Use synthetic fixtures for UI changes and check both 100% and 150% scaling.
Run the CI checks from PowerShell with the development environment active. Full discovery includes native Windows installer tests that can show windows. Run those separately in a dedicated test environment.

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:PYTHONPATH = 'source'
python -B -m unittest tests_agent_history tests_ai_privacy tests_agent_safety tests_pdf_links tests_release tests_third_party_sources tests_public_source
```
