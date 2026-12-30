# AkuuPy Release Checklist

Use this checklist for every tagged release. It assumes the repository is
clean, `main` is checked out, and the release version has already been updated
in `akuupy/keywords.py` and all version assertions.

## 1. Scope and code review

- [ ] Confirm the approved scope, explicitly deferred features, and security
      boundaries are recorded in `docs/roadmap/AkuuPy-<version>-PLAN.md`.
- [ ] Confirm no host `eval`/`exec`/`compile`/import-machinery, raw host
      callables, filesystem/network capability, or new third-party runtime
      dependency was introduced.
- [ ] Confirm `BUILTIN_NAMES` is still the 25-name whitelist and
      `_METHOD_ALLOWLIST` still has the exact approved sizes
      (`str` 42, `list` 11, `tuple` 2, `dict` 10, `set` 17, `frozenset` 8).
- [ ] Confirm the keyword registry still contains exactly 21 keywords.
- [ ] Confirm `APPROVED_STDLIB_MODULES` still contains only `stdlib.xisaab`,
      `stdlib.waqti`, and `stdlib.json`; `waqti`/`json` surfaces are unchanged.
- [ ] Review `git status`, `git diff --stat`, and the full diff for accidental
      files, debug output, credentials, private keys, or generated artifacts.
- [ ] Run `git diff --check` and confirm no whitespace errors.
- [ ] Confirm `LICENSE` remains MIT (Copyright (c) 2026 Akuu Developer).
- [ ] Confirm `requirements.txt` remains dependency-free (comment-only).

## 2. Documentation

- [ ] `README.md` states the new version, language/stdlib additions,
      security boundaries, limitations, test counts, and example counts.
- [ ] `CHANGELOG.md` has a dated `## [<version>] - YYYY-MM-DD` section using
      the actual release date.
- [ ] `SECURITY.md` supported-version table and scope match the release.
- [ ] `CONTRIBUTING.md` verification commands and test counts are current.
- [ ] `docs/roadmap/AkuuPy-<version>-PLAN.md` records implemented features,
      rejected/deferred features, boundaries, limitations, and verification
      evidence.
- [ ] All documentation links resolve to files that exist.

## 3. Local verification gates

Run from the project root with `PYTHONDONTWRITEBYTECODE=1`:

- [ ] Compile Python sources:
      `python -m compileall -q akuupy tests tools main.py`.
- [ ] Run the full test suite:
      `python -m unittest discover -s tests -t .` (or
      `python -m unittest discover -s tests -p "test_*.py"`).
      Require zero failures, zero errors, zero skips.
- [ ] Verify every example:
      `python tools/verify_examples.py`.
      All examples pass `check`; every standalone runnable example exits 0
      through both `python main.py run` and `python -m akuupy run` with
      byte-identical stdout.
- [ ] Verify both CLI entry points report the release version:
      `python main.py --version` and `python -m akuupy --version`.
- [ ] Run benchmarks:
      `python tools/benchmarks.py --repeats 5` and record results against the
      previous release's extracted archive with `--root <baseline>`.
- [ ] Remove generated `__pycache__`/`.pyc` and confirm `git status` shows only
      intended tracked changes.

## 4. Commit and tag

- [ ] Stage all intended changes (including new tests, examples, workflow,
      tools, and docs) and commit with a release message.
- [ ] Create an annotated tag on the release commit:
      `git tag -a v<version> -m "AkuuPy <version>"`.
- [ ] Confirm `git show --stat v<version>` and `git status` are clean.
- [ ] Never move or overwrite a tag that has already been pushed/published.

## 5. Build and verify the release archive

- [ ] Build deterministically from tracked files:
      `python tools/build_release.py` -> `dist/AkuuPy-<version>.tar.gz`.
- [ ] Verify structure, tracked-file parity, clean extraction, version, both
      CLI entries, full tests, and examples:
      `python tools/verify_release.py`.
- [ ] Confirm the archive root is exactly `AkuuPy-<version>/`; no `.git`,
      `__pycache__`, `.pyc`, `dist/`, `.env`, or key material is present.
- [ ] Record archive size and SHA-256 from the verifier output.
- [ ] Verify a second build of the same commit produces the same SHA-256
      (deterministic archive).

## 6. Publish

- [ ] Push the release commit and tag to `origin` (`git push origin main` and
      `git push origin v<version>`). Never force-push.
- [ ] Confirm the release tag does not already exist on GitHub; never
      overwrite a published release or tag.
- [ ] Publish a GitHub Release for `v<version>` with the dated highlights and
      attach `dist/AkuuPy-<version>.tar.gz`.
- [ ] Verify the published release JSON: tag name, target commit, draft/prerelease
      flags, release URL, asset name, size, content type, and SHA-256 digest.
- [ ] Confirm the asset digest matches the locally computed SHA-256.
- [ ] Record CI results for the supported Python/platform matrix. Report only
      platforms that actually passed; do not claim unavailable platforms.

## 7. Post-release

- [ ] Confirm `main` and the tag match the published release target commit.
- [ ] Confirm the working tree is clean and `dist/` remains untracked/ignored.
- [ ] Report final version, features, files changed, test results, security
      audit, platform verification, benchmark comparison, documentation status,
      commit hash, tag, release URL, archive size, SHA-256, remaining
      limitations, and any incomplete tasks.
