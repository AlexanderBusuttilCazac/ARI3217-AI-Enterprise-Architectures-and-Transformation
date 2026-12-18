# 0004 · Pinned dataset version, checked by SHA-256, mounted outside the image

- **Status:** Accepted. Partly superseded by ADR 0009 (18 Dec 2026): the API no longer mounts the data folder; it
  reads the raw files the registered version carries. The pinned version and the SHA-256 check stand.
- **Date:** November 2026 (recorded 18 Dec 2026), commit `8435169`
- **Decided by:** project owner

## Context

The Kaggle dataset changes: version 2 is the 13 Oct 2026 snapshot the notebook's numbers come from, and version 3 is
the 11 Nov refresh. `kagglehub` without a version fetches the latest, so a fresh copy could reproduce different
numbers without saying so. The data is 0.67 M words of legislation and must not be committed (hand-in checklist).

## Decision

- `config.yaml` pins `kaggle_version: 2` and the SHA-256 of each of the four raw files. `get_raw()` uses a local copy
  if there is one, otherwise downloads that version, and refuses any file whose fingerprint differs.
- `DATA_PATH` in `.env` says where the data lives. The container mounts it read-only (`/data`); the image holds code
  only.

## Options considered

| Option | Why it lost |
|---|---|
| Always fetch the latest version | The numbers would move with every refresh, silently |
| Bake the data into the image | A data refresh would need a rebuild, and the image would carry 4 files it can fetch |
| Commit the data to the repository | Not allowed (checklist), and the fingerprints already prove which data was used |

## Consequences

- A fresh clone of `8435169` with an empty download cache passed 38 tests in 29.7 s, recall@1 0.81.
- Moving to version 3 is a deliberate change: new fingerprints in `config.yaml`, in a commit of its own.
- `kagglehub` caches downloads in `~/.cache/kagglehub`; a true cold test needs `KAGGLEHUB_CACHE` set to an empty folder.
