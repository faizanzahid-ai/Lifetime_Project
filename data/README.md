# Data

- `master/`: one CSV per sheet, the data the engine reads. `manifest.json` holds the version and the SHA-256 of every file.
  **Version `group39-local-1` is NOT the course master dataset.** The merged release was not available when this was built, so
  these files are an export of the group's own Iteration 1 workbook (50 cases, seed 39). When the release is available, put its
  CSV files here together with a manifest, or point `LIFELINE_DATA` at it, and rerun `python run.py all`. The tests
  and the campaign list name cases 39-xx and expect 50 cases, so they need adjusting for a larger release.
- `iteration1/`: the Iteration 1 submission, unchanged.
- Waves: Iteration 1 numbered waves from 1, the campaign calendar counts from 0. The loader sorts the wave numbers of a case
  and calls them waves 0, 1, 2, ...
