# AkuuPy Release Checklist

Use this checklist for every tagged release. It assumes the repository is
clean, `main` is checked out, and the release version has already been updated
in `akuupy/keywords.py` and all version assertions. For a maintenance release,
confirm that any previously merged portability or packaging fixes are included
in the release commit itself, not left as post-release commits.

## 1. Scope and code review

- [ ] Confirm the approved scope, explicitly deferred features, and security
      boundaries are recorded in `docs/roadmap/AkuuPy-<version>-PLAN.md`.
- [ ] Confirm the production diff from the prior release is limited to
      approved version/release metadata; for a maintenance release, no
      language, stdlib, CLI, or runtime behavior change is included.
- [ ] Confirm no host `eval`/`exec`/`compile`/import-machinery, raw host
      callables, filesystem/network capability, or new third-party runtime
      dependency was introduced.
- [ ] Confirm `BUILTIN_NAMES` is still the 25-name whitelist and
      `_METHOD_ALLOWLIST` still has the exact approved sizes
      (`str` 42, `list` 11, `tuple` 2, `dict` 10, `set` 17, `frozenset` 8).
- [ ] Confirm the keyword registry still contains exactly 21 keywords.
- [ ] Confirm `APPROVED_STDLIB_MODULES` still contains only `stdlib.xisaab`,
      `stdlib.waqti`, and `stdlib.json`; stdlib surfaces are unchanged.
- [ ] Confirm no existing test was removed, skipped, or weakened, and that
      any previously merged portability fixes are present in the release
      commit and archive.
- [ ] Review `git status`, `git diff --stat`, and the full diff for accidental
      files, debug output, credentials, private keys, or generated artifacts.
- [ ] Run `git diff --check` and confirm no whitespace errors.
- [ ] Confirm `LICENSE` remains MIT (Copyright (c) 2026 Akuu Developer).
- [ ] Confirm `requirements.txt` remains dependency-free (comment-only).

## 2. Documentation

- [ ] `README.md` states the new version, release scope, security boundaries,
      limitations, test counts, and example counts.
- [ ] `CHANGELOG.md` has a dated `## [<version>] - YYYY-MM-DD` section using
      the actual release date. Maintenance notes must not claim new production
      functionality or performance improvements.
- [ ] `SECURITY.md` supported-version table and scope match the release.
- [ ] `CONTRIBUTING.md` verification commands and test counts are current.
- [ ] `docs/roadmap/AkuuPy-<version>-PLAN.md` records scope, changes,
      non-changes, boundaries, limitations, and release gates.
- [ ] `tools/verify_release.py` requires the new release plan and every
      release asset that must be present in the archive.
- [ ] All documentation links resolve to files that exist.

## 3. Local verification gates

Run from the project root with `PYTHONDONTWRITEBYTECODE=1`:

- [ ] Compile Python sources:
      `python -m compileall -q akuupy tests tools main.py`.
- [ ] Run the full test suite:
      `python -m unittest discover -s tests -t .` (or
      `python -m unittest discover -s tests -p "test_*.py"`).
      Require zero failures, zero errors, zero skips. The expected baseline
      for 0.6.1 is **525 tests**.
- [ ] Run the security and regression tests as part of the full suite; do not
      skip or weaken guards to obtain a passing result.
- [ ] Verify every example:
      `python tools/verify_examples.py`.
      All examples pass `check`; every standalone runnable example exits 0
      through both `python main.py run` and `python -m akuupy run` with
      byte-identical stdout.
- [ ] Verify both CLI entry points report the release version:
      `python main.py --version` and `python -m akuupy --version`.
- [ ] Remove generated `__pycache__`/`.pyc` and confirm `git status` shows only
      intended tracked changes.

## 4. Release commit and exact-commit CI gate

- [ ] Stage all intended changes (including tests, workflow, tools, and docs)
      and create one clean release commit.
- [ ] Push the release commit to `main` (`git push origin main`); never
      force-push.
- [ ] Confirm the GitHub Actions CI run is triggered for the **exact release
      commit SHA**. Do not use an earlier commit's successful run.
- [ ] Wait until all **nine** required jobs complete successfully:
      Ubuntu, Windows, and macOS with Python 3.12, 3.13, and 3.14. Each job
      must pass the full test suite, example verification, archive build,
      archive verification smoke, and benchmark smoke.
- [ ] If any job fails or is pending, do not tag or publish. Fix within
      approved scope, commit the fix before tagging, push, and rerun the full
      matrix against the new ultimate release commit.
- [ ] Record the exact release commit SHA and successful CI run URL.

## 5. Tag, build, and verify the release archive

- [ ] Only after all nine CI jobs pass on the exact release commit, create an
      annotated tag on that commit:
      `git tag -a v<version> -m "AkuuPy <version>"`.
- [ ] Confirm `git show --stat v<version>`, `git rev-parse v<version>^{}`, and
      the CI-verified SHA are identical. Never move or overwrite an existing
      tag.
- [ ] Push the tag: `git push origin v<version>`.
- [ ] Build deterministically from tracked files at the tagged commit:
      `python tools/build_release.py` -> `dist/AkuuPy-<version>.tar.gz`.
- [ ] Verify structure, tracked-file parity, clean extraction, import/version,
      both CLI entries, full tests, and examples:
      `python tools/verify_release.py`.
- [ ] Confirm the archive root is exactly `AkuuPy-<version>/`; no `.git`,
      `__pycache__`, `.pyc`, `dist/`, `.env`, or key material is present.
- [ ] Confirm the archive contains the corrected portability tests and the
      release version metadata.
- [ ] Record archive size and SHA-256 from the verifier output.
- [ ] Verify a second build of the same tagged commit produces the same
      SHA-256 (deterministic archive).

## 6. Publish

- [ ] Confirm the release tag does not already exist on GitHub; never
      overwrite a published release or tag. The existing 0.6.0 release must
      remain immutable.
- [ ] Confirm all nine CI jobs are still successful for the tagged commit at
      publication time.
- [ ] Publish a GitHub Release for `v<version>` with dated highlights and the
      archive SHA-256 in the notes; attach `dist/AkuuPy-<version>.tar.gz`.
- [ ] Verify the published release JSON: tag name, target commit, draft and
      prerelease flags, release URL, asset name, size, content type, state,
      and SHA-256 digest.
- [ ] Confirm the asset digest matches the locally computed SHA-256 and that
      the downloaded asset hash matches independently.
- [ ] Publish/update release notes and the final report with the actual CI run
      URL and archive checksum. Do not claim platforms that did not actually
      pass.

## 7. Post-release

- [ ] Confirm `main` and the tag match the published release target commit.
- [ ] Confirm no post-release commits are needed to repair release CI or
      packaging; the archive was built from the already-verified tagged commit.
- [ ] Confirm the working tree is clean and `dist/` remains untracked/ignored.
- [ ] Confirm the previous release tag, asset, and GitHub Release were not
      modified.
- [ ] Report final version, features/maintenance scope, files changed, test
      results, security audit, platform verification, archive size/SHA-256,
      commit/tag/release URL, remaining limitations, and any incomplete tasks.
