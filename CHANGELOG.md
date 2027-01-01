<!-- markdownlint-configure-file {"MD024": { "siblings_only": true } } -->

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.1/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- Publish and Release gates passing on the result of a branch run. When a tag and a branch point at
  the same commit, each workflow runs twice, and the gates read the newest run for the commit. A
  failed tag build then did not block publishing. The gates now prefer the run for the tag
- zizmor 1.34.0 failing every commit on `unpinned-uses`. The generated `.pre-commit-config.yaml`
  now pins each GitHub hook repository to the full commit SHA of its tag or abbreviated SHA.
- `clang-format` workflow passing the commit SHA of the pinned hook to pipx as a version. The
  workflow now runs the release of the hook's tag, written when the workflow is generated.

## [0.7.0] - 2026-12-22

### Added

- `docs-only` project type for reStructuredText Sphinx sites. The generated `pyproject.toml` is a
  uv non-package project with `dev` and `docs` dependency groups (`docs_pyproject`). The project
  receives `docs/conf.py`, a toctree `docs/index.rst`, `.readthedocs.yaml`, `yarn gen-docs`, uv
  pre-commit hooks, and `yarn qa` (a strict Sphinx build, doc8, spelling, and formatting). Tests,
  packaging, and Python linters are not generated. Regeneration warns when an existing
  `docs/conf.py` came from another project type. Wiswa does not overwrite `docs/conf.py`.
- Generated Dependabot configuration updates pre-commit hooks weekly in one grouped pull request,
  after the same 7-day cooldown as the other ecosystems. Public projects set the pre-commit.ci
  `autoupdate_schedule` to `quarterly`. pre-commit.ci cannot disable or delay its autoupdate.
- `python_requires_floor` sets the lower bound of `requires-python`. The bound may include a patch
  release. It defaults to the first supported version, and to 3.11.5 when that version is 3.11.
  Every soupsieve release that fixes its advisories requires 3.11.5, and every project with docs
  depends on soupsieve through `enum-tools[sphinx]`. A 3.11 bound locks a vulnerable soupsieve for
  3.11.0 to 3.11.4.
- `github.codeql.env` configures environment variables for generated CodeQL analysis jobs.
- CodeQL Actions analysis for stub-only GitHub projects. Configured CodeQL languages determine
  combined path filters. `github.codeql.workflow_file` (default `codeql.yml`) supports a generated
  workflow alongside custom workflows, and `github.codeql.build_mode` defaults to `none`. Private
  projects do not enable CodeQL by default.
- GitHub projects run `gh actions-lock --no-narrow` during regeneration to generate dependency lock
  files and preserve SHA pins. An authenticated GitHub CLI and the `github/gh-actions-lock`
  extension are required. Generated `.gitattributes` treats `.github/workflows/actions.lock` as text
  for Git diffs and merges.
- `want_clang_format` generates the `clang-format` workflow for any project type (for example
  Objective-C or Python projects with C and C++ sources). It defaults to true for C and C++
  projects. The workflow also runs when `*.mm` files change.
- An empty `repository_uri` marks a project with no remote repository. Generated files omit the
  repository, issues, and changelog comparison links.
- Generated VS Code settings for Python projects set `mypy-type-checker.importStrategy` to
  `fromEnvironment`. The mypy extension's bundled mypy did not see the project's dependencies,
  stubs, or plugins and reported errors that `uv run mypy` did not.
- Generated VS Code settings for Python projects with docs managed by uv set
  `esbonio.sphinx.pythonCommand` to the interpreter in `.venv`. Esbonio otherwise used an
  interpreter that could not import the project for autodoc.

### Changed

- Generated `.readthedocs.yaml` uses the newest version in `supported_python_versions` instead of
  Python 3.12. Sphinx requires Python 3.13 or later, and a 3.12 build did not install Sphinx.
- Generated doc8 configuration ignores `docs/_build`. Sphinx copies the reStructuredText sources
  into the build, and doc8 reported each error twice after `yarn gen-docs`.
- Generated Ruff configuration, the Claude Python rules, and the test `pyproject.toml` use the rule
  names from Ruff 0.17.7 (for example `exception-class-without-error-suffix` and
  `too-many-parameters`). Ruff 0.17.7 reports each old name as `renamed-rule`.
- The generated publish workflows wait up to 90 minutes, not 30, for required workflows to
  complete. A PyInstaller `macos-15` job queued for a runner no longer fails the publish.
- The generated PyInstaller workflow builds one universal2 macOS binary on the `macos-15` Arm64
  runner, published as `mac-universal2`, instead of separate `mac-x86_64` and `mac-arm64`
  binaries. Runtime dependencies with a thin extension module are merged into universal2 wheels
  with `delocate-merge`, and an x86_64 half absent from PyPI is cross-compiled (with a static
  x86_64 OpenSSL for `cryptography`). A `lipo` check rejects a binary without both architectures.
  Only the Arm64 half runs in CI. `supported_platforms` selects the macOS build with `'macos'` or
  `'macos-universal2'`. `'macos-arm64'` alone selects an Arm64 binary for a
  project whose dependencies have no x86_64 build, and `'macos-x86_64'` selects no macOS build.
- The generated Flatpak manifest and `snapcraft.yaml` build from the project's Git repository at
  the release tag instead of a local directory. The Flatpak source is a `type: git` entry with
  `tag: v<version>`, and the Snap part sets `source` to the repository and `source-tag` to the
  release tag.
- `/.sbclaude-venv/` is in `shared_ignore` and is therefore ignored by Git and Prettier for every
  project type, not only Python projects.
- The generated `make-release` skill sets `date-released` in `CITATION.cff` to the current date
  when the file exists. `cz bump` does not update the field.
- GitHub macOS runners use the lowest available image per architecture: `macos-15` (arm64) and
  `macos-15-intel` (x86_64) instead of `macos-latest`.
- Prettier formats `*.toml` with `singleQuote: false`. `prettier-plugin-toml` 3 applies
  `singleQuote`, and the resulting single quotes conflicted with the double-quoted strings tomlkit
  writes.
- Dependabot ignores TypeScript 7 for TypeScript projects until `typescript-eslint` supports it.
- TypeScript projects with tests add `vite`, a required peer of vitest 5.
- The `clang-format` workflow runs the clang-format version pinned by the `mirrors-clang-format`
  hook in `.pre-commit-config.yaml` instead of the runner's version (18.1.3 on `ubuntu-latest`),
  and also runs when `.pre-commit-config.yaml` changes. The two versions formatted some constructs
  differently, and code that passed the pre-commit hook failed in CI.
- The `Spelling` workflow runs `yarn check-spelling` (the project's locked cspell and dictionaries)
  instead of `streetsidesoftware/cspell-action`. The action bundles its own cspell and
  dictionaries. `dict:update` drops words the local dictionaries include, and the action then
  reported them (for example `worktree`). Unknown words are still reported as annotations through
  cspell's `--issue-template`.
- Generated workflows pass the zizmor `pedantic` persona. Every job has a `name`. Job names change
  the check names that branch protection rules match. Every workflow sets `concurrency`. A new push
  to a pull request cancels the check runs of the previous push, and runs on the default branch are
  never cancelled. Build, publish, and release workflows queue their runs (`queue: max`) instead of
  cancelling them.
- `Release`, `CodeQL`, and `Cleanup` grant permissions on the job instead of the workflow. The
  publish jobs and the private build jobs drop write permissions their steps do not use.
- Workflow `run` scripts read GitHub expressions from step environment variables instead of
  expanding them in the script.
- The AppImage and PyInstaller workflows no longer restore the Poetry cache. The uv setup does not
  restore it.
- `.github/zizmor.yml` disables the `undocumented-permissions` audit.
- The Flatpak workflow container image is the newest `freedesktop-<version>` tag of
  `ghcr.io/flathub-infra/flatpak-github-actions`, resolved on each regen and pinned by digest. The
  Flatpak manifest `runtime-version` follows the same tag (26.08 at the time of writing).
- `publish-msys2.yml` pushes the PKGBUILD branch and opens the pull request with `git` and `gh`
  instead of `peter-evans/create-pull-request`. An open pull request for the same branch is
  updated instead of duplicated. The job is skipped with a warning when the `MSYS2_TOKEN` secret
  is not set, as the WinGet job is for `WINGET_TOKEN`.
- Generated `run` scripts pass ShellCheck (the LuaRocks upload glob, an unused AppImage variable,
  and a `cd` without a failure check in `publish-msys2.yml`).
- The default `prettierignore` drops patterns for files Prettier has no parser for (`*.1`, `*.3`,
  `*.7`, `*.desktop`, `*.j2`, `*.jsonnet`, `*.libsonnet`, `*.lock`, and `.eslintignore`, and
  `*.c`, `*.cpp`, `*.h`, and `*.in` for C and C++ projects). Prettier skips such files during
  directory expansion, and the pre-commit hook passes `--ignore-unknown`.

### Fixed

- Generated uv configuration constrains `roman` below 5.3. roman 5.3 and 5.3.post0, a
  sphinx-toolbox dependency, install a top-level `tests.py` module that shadows the project's
  `tests` directory, and pytest could not import `tests.*`.
- The default `homepage` is empty for projects not hosted on GitHub, instead of a GitHub Pages URL.
- Projects not hosted on GitHub retain the `package.json` schema check in pre-commit.
- The Bluesky contact in `SECURITY.md` uses `social.bsky` and appears whenever that value is set.
- Generated AppImage workflows convert icons to PNG and repair icon links and permissions before
  packaging with current `appimagetool` versions.
- The default `prettierignore` lists `*.lock` again. `prettier-plugin-toml` parses `uv.lock`, and
  the Prettier check failed on every `uv lock` that restored uv's formatting.
- `publish-winget.yml` and `publish-msys2.yml` find the release from the commit of the completed
  `Release` run. The WinGet job required a `push` run on a `v*` branch, and `Release` runs from
  `workflow_run` on the default branch. The mismatch skipped every WinGet update. The MSYS2
  workflow used `release: published`. `release: published` does not fire for a release that
  `Release` publishes with the built-in token. The MSYS2 workflow now runs after `Release`. Both
  workflows skip drafts and prereleases.
- `publish-winget.yml` skips releases without an installer asset (`.exe`, `.msi`, `.msix`, or
  `.appx`, including bundles).
- The generated README PyPI version and pepy.tech downloads badges for Python projects use
  `pypi_project_name` instead of `project_name`. The badges work when the PyPI name differs.
- The Keep a Changelog fallback URL in generated `CHANGELOG.md` boilerplate is
  `https://keepachangelog.com/en/1.1.1/` instead of `1.1.0/`. Regeneration no longer downgrades
  existing `1.1.1/` links when the latest release tag is not published on keepachangelog.com or
  resolution fails.
- The generated `.pre-commit-config.yaml` adds `fix-eslint` to `ci.skip` when `force_eslint` is set
  (the default for TypeScript projects). pre-commit.ci cannot run the `language: system` hook
  (`yarn eslint --fix`) and failed on TypeScript projects.
- The generated Prettier pre-commit hook runs `yarn exec prettier --write --ignore-unknown`. The
  hook passed files Prettier has no parser for (CMake, assembly, linker scripts, and similar text
  files) and failed with `No parser could be inferred`.

### Removed

- The `macos-15-intel` runner and the `OPENSSL_STATIC` step from the generated PyInstaller
  workflow. GitHub retires its Intel macOS images on 29 November 2027.
- Python 3.10 support, in Wiswa and in the generated projects. `supported_python_versions` defaults
  to 3.11 to 3.14. Projects that use the default require Python 3.11 after the next regen.
- The experimental Clang scan-build workflow, its Pages workflow, `want_scan_build`, and
  `github.workflows.scan_build`. Regeneration deletes `.github/workflows/scan-build.yml` and the
  Pages workflow that published its reports, for every project type, and warns while either
  setting remains in `.wiswa.jsonnet`. `static_analysis_paths` still scopes native CodeQL findings,
  and `.github/scripts/static-analysis.py` is now generated only with CodeQL C and C++ analysis.

## [0.6.2] - 2026-09-23

### Added

- `eslint_plugins`, a list of ESLint plugins registered by the generated `eslint.config.mts`. Each
  entry is `{ name, import, from }` and renders an import plus a
  `{ plugins: { <name>: <import> } }` flat-config object. Plugin rules go in the `eslint` setting.
  The default is an empty list.
- `vitest`, the settings rendered into the generated `vitest.config.mts`. The keys are
  `environment` (default `node`), `pool`, `globals`, `setup_files`, `aliases`, and `coverage`
  (`provider` with default `v8`, `reporter`, and `exclude`). An empty `pool` or `reporter` falls
  back to the Vitest default. A generation run now overwrites `vitest.config.mts` instead of
  writing the file only when absent.

## [0.6.1] - 2026-09-21

### Added

- `*.tsbuildinfo` in the shared ignore list. TypeScript writes an incremental build information
  file beside compiled sources.
- `eslint_configs`, a list of shareable ESLint configs imported by the generated
  `eslint.config.mts`. Each entry is `{ import: <identifier>, from: <module>, spread: <bool> }`. An
  entry with `spread` set to `true` is also spread into the flat-config array before the appended
  `eslint` objects. The default is an empty list.
- `eslint_globals`, the `globals` presets applied to source files in the generated
  `eslint.config.mts`. A single entry renders as `globals.<name>`, and several entries render as a
  spread object such as `{ ...globals.browser, ...globals.node }`. The preset was a literal
  `globals.browser` inside the template. The default is `['browser']`.
- `eslint_ignores`, the paths ESLint ignores in the generated `eslint.config.mts`. The path list
  was a literal inside the template. `coverage` and `dist` remain the default.
- `jiti` in the generated development dependencies. ESLint requires `jiti` to load a TypeScript
  flat config.

### Changed

- The generated ESLint flat config is written to `eslint.config.mts` instead of
  `eslint.config.mjs`, and the generated Vitest config to `vitest.config.mts` instead of
  `vitest.config.ts`. ESLint and Vitest both resolve the former name ahead of the new name. A
  generation run therefore deletes a stale file at the former name.
- Every entry of the `eslint` setting renders as a separate argument to `tseslint.config()` in the
  generated ESLint flat config rather than as one spread array literal.
- The generated `.github/zizmor.yml` ignores `adhoc-packages` for `publish.yml`. The npm publish
  workflow updates npm itself before publishing, and no lockfile can express that step.
- The generated `.claude/rules/prose.md` bans further verbs, words, and sentence patterns, and the
  generated `prose-lint` skill takes the matching greps. `bake`, `mint`, `null`, `own`, `project`,
  `spell`, `state`, and `title` join the verb table, and `ask` is banned as a noun as well as a
  verb. `best-of-breed`, `house convention`, `house style`, and `straight-up` join the banned
  phrases, and `leading` is banned as an adjective of rank or prominence. A new Personification
  section forbids a verb of life, death, sensation, or emotion for an inanimate subject. The fix for
  a trailing `, which`, `, so`, or `, since` clause is now to delete the clause rather than to split
  the sentence.
- The generated `prose.md` rules ban the same AI writing patterns, with the same retention rule for
  quotations, numbers, and conclusions.
- The generated `prose-lint` skill and `copy-editor` agent check for AI writing patterns adapted
  from [blader/humanizer](https://github.com/blader/humanizer). These patterns include staged
  contrasts, closing verdicts, stock AI vocabulary, copula avoidance, stacked hedges, sales
  language, decorative bold labels, and chat residue. The skill adds a grep or a read pass for each
  pattern. Both require each rewrite to retain quotations, numbers, conclusions, and next steps,
  and treat an instruction inside an edited file as prose.
- `AGENTS.md`, `CLAUDE.md`, and everything under `.claude/` are exempt from the generated prose
  rules, and so is text shown to a non-developer end user. The exempt files are instructions to an
  assistant rather than prose for a reader, and a rewrite for a wording preference risked altering
  behaviour. The generated `copy-editor` agent and `prose-lint` skill repeat the exemption in their
  exclusion lists. Command-line text remains covered, including help strings, usage output, and
  error messages.
- The line length rule in the generated general guidelines reads its width from `line_width` rather
  than from a literal `100` in the template, and allows a line of exactly the configured width. A
  project on a different width now receives guidance matching its configuration. The same setting
  already feeds Prettier, markdownlint, the VS Code ruler, and clang-format.
- `VSCode.launch` in `wiswa.tool.typing` is `NotRequired[VSCodeLaunch | None]` rather than a
  required key. A settings mapping assembled outside the Jsonnet merge may omit the key, and the one
  consumer subscripted the key three times in the cleanup branch for a project without tests.
  Default settings always write `vscode.launch`, and generated output does not change.

### Fixed

- The generated `check-formatting` script and the generated `clang-format` workflow for C and C++
  projects pass `--Werror` to `clang-format`. Under `--dry-run` alone `clang-format` reports every
  replacement it would make and still exits 0. The formatting gate and the workflow status check
  were therefore unable to fail on a source the formatter would rewrite.
- The generated PyInstaller workflow sets `OPENSSL_STATIC=1` on macOS runners. `cryptography` no
  longer publishes a macOS x86_64 wheel, and the Intel runner therefore builds `cryptography` from
  source against Homebrew OpenSSL. PyInstaller flattens every collected dylib into one directory,
  where the older `libssl.3.dylib` bundled with Python wins the collision and the frozen binary
  cannot resolve OpenSSL 3.2 symbols at startup.

### Security

- The generated npm publish workflow no longer restores the `setup-node` package manager cache. A
  release job that restores a cache a lower-privilege workflow can write to is a cache poisoning
  route.

## [0.6.0] - 2026-09-10

### Added

- `.claude/rules/prose.md`, a prose rule set for generated projects. It bans contractions, en and em
  dashes, a list of vague verbs and idioms, several sentence patterns such as a trailing
  `, which ...` clause, and heading forms such as `The problem`. It applies to Markdown, plain
  comments, formal documentation comments (Numpydoc, JSDoc, Doxygen), user-facing strings, and
  commit messages. The `copy-editor` agent applies it as well.
- `appimage.build_env`, a dictionary of environment variables for the AppImage build step. A
  project whose wheels are too large to package can point pip at another index with
  `PIP_EXTRA_INDEX_URL`. Linux wheels for torch include the CUDA runtime. An AppImage built with
  them exceeds GitHub's 2 GiB limit for a release asset, and the CPU-only wheels bring it back
  under. The environment is the only route available. Every line of the `requirements.txt` for
  python-appimage is passed to pip as a single argument, where an option is read as a requirement.
- `github.zizmor`, the generated `.github/zizmor.yml` contents. Rule ignore lists were a literal
  inside the generator and covered only workflows Wiswa itself writes. A project that
  hand-maintains a workflow zizmor flags had to edit the generated file and lose the edit on the
  next regen. The lists can now be extended from `.wiswa.jsonnet`.
- `latestVcpkgPortVersion`, a function resolving the newest version of a vcpkg port from the vcpkg
  version database. A `vcpkg.json` dependency constraint can now be written as
  `utils.latestVcpkgPortVersion('qtbase')` instead of a literal. A non-zero port version is
  appended as `#N` to match the constraint syntax `vcpkg.json` accepts. `vcpkg.json` was
  serialised verbatim from the settings and no version lookup existed for it. Every regen reset the
  constraints to whatever literal was last written in `.wiswa.jsonnet` and silently undid the bumps
  Dependabot had made.
- `prose-lint`, a skill that audits prose against `.claude/rules/prose.md` with a set of greps and
  applies the fixes.

### Changed

- `supported_platforms` entries may specify an architecture. `macos-arm64` or `windows-x86_64`
  builds for the single architecture, while the bare `macos` or `windows` still builds for both
  architectures. The PyInstaller matrix was a literal covering both architectures of each platform.
  A project whose dependencies publish no wheels for one architecture had to delete the job from
  the generated workflow and lose the edit on the next regen. vcpkg targets identifying a runner
  that is no longer in the matrix are dropped as well rather than emitting steps that never run.
- The generated `pyproject.toml` no longer pins Ruff exactly. Ruff was the one dev dependency
  written as `ruff==X.Y.Z` while every other tool took a `>=` floor, and it is now a floor as well.
  A project can take a Ruff release without waiting for a regen. The pre-commit revision is still
  derived from the same PyPI lookup, and a fresh regen produces a matching pair. A lock file
  upgraded on its own can now move ahead of the hook. That is the trade the floor buys.
- The Ruff ignore lists in the generated `pyproject.toml` and `tests/pyproject.toml` use rule names
  rather than codes, such as `any-type` in place of `ANN401` and `assert` in place of `S101`. A
  code does not indicate what the rule covers, and an entry can drift from the rule it stands for
  while still looking correct. Ruff resolves a selector by name only under preview mode.
  `tests/pyproject.toml` now enables preview mode as the top-level file already did. Selectors in a
  configuration file are resolved before the merge with the file it extends, and the setting does
  not transfer on its own. The lists are re-sorted by name. A project that replaces either list
  wholesale in `.wiswa.jsonnet`, rather than extending it with `+:`, should expect a different
  order.
- `output-prefer-rule-codes` is gone from the generated Ruff configuration. A diagnostic now prints
  the rule name and reads the same as the ignore list that would silence it. The three rules
  enforcing the same form in source are no longer ignored. `noqa-comments`,
  `rule-codes-in-suppression-comments`, and `rule-codes-in-selectors` together move a file from
  `# noqa: S101` to `# ruff: ignore[assert]`, and `ruff check --fix` rewrites the comments that
  spell out codes. The change reverses the previous preference for the shorter `# noqa`. The
  `# noqa` form accepts codes only and cannot identify a rule that has none.
  `rule-codes-in-selectors` applies to the generated `pyproject.toml` as well, where a code in
  `lint.ignore` or `lint.per-file-ignores` is flagged and rewritten. A selector overridden in
  `.wiswa.jsonnet` should therefore use a name too. A selector covering a whole linter, such as `N`
  or `S`, has no name form and is not rewritten.
- `pytest-fixture-autouse` is ignored for tests. Ruff 0.16.5 added the rule with no code at all,
  making it the one selector that has to be written as a name. A fixture installing a suite-wide
  guard has no call site for the explicit injection the rule requires.
- `yarn dict:update` sorts `.vscode/dictionary.txt` in byte order, and the `file-contents-sorter`
  pre-commit hook now covers the same file. The script used a bare `sort -u`, whose order follows
  the shell locale. Under a UTF-8 locale a word such as `Ångström` collates with `Angstrom` and
  lands near the top of the file, and under the C locale it sorts after every ASCII word.
  `file-contents-sorter` reads the file in binary mode and sorts lines as bytes, with no option to
  change the behaviour. Both the script and the hook are pinned to `LC_ALL=C` and produce
  byte-identical output. Projects re-sort once on the next regen, and any word beginning with a
  non-ASCII character moves to the end of the file. The generated general guidelines now direct a
  project to refresh the dictionary with `yarn dict:update` rather than with a hand edit.

### Fixed

- The generated `.cz.json` listed `CITATION.cff` under `version_files` for every project,
  including a project that did not set `want_cff`. `cz bump` then failed on a file the run never
  generated. The entry is written only when `want_cff` is set.
- The `Lint with Ruff` job in the generated `qa.yml` now reads its version out of `uv.lock`. The
  action otherwise takes the version from `pyproject.toml`, where the dependency is a `>=` floor,
  and resolves the floor to whatever Ruff released most recently. One job ran a Ruff version no
  other job had. A commit that passed everywhere else failed in CI on a rule the installed Ruff
  does not implement. Projects on Poetry are unchanged. The action cannot read `poetry.lock`.
- The generated `.pre-commit-config.yaml` took its Ruff revision from the newest `ruff-pre-commit`
  tag, while `pyproject.toml` pinned the dev dependency to the newest release on PyPI. Nothing tied
  the two together. They drifted apart on separate schedules, and the hook could enforce a
  different rule set than the project. Generated projects select `ALL` with preview mode on. A hook
  that ran ahead applied rules the pinned Ruff does not implement, and the commit failed on a
  diagnostic `yarn qa` could not reproduce. The revision is now derived from the same PyPI lookup
  that resolves the dependency, and one version decides both. A dev dependency is not always a bare
  specifier. It may be an object with a `version` field or an array of specifiers, and stripping
  the specifier characters off either form aborted the run. A multi-constraint specifier such as
  `>=0.16.4,<0.17` produced a revision of `0.16.4,<0.17`, matching no tag. The first constraint of
  a range is now taken, that being the oldest Ruff the project accepts, and a dependency with no
  version to read falls back to the PyPI lookup.
- The generated `.pre-commit-config.yaml` took its yapf revision from the newest tag on GitHub while
  the dev dependency came from PyPI, the same split as the Ruff revision above. The consequence is
  milder. The dependency is a `>=` floor rather than an exact pin. Two yapf versions disagree about
  formatting, and the hook can reject what the project format script just produced. The revision
  now comes from the same PyPI lookup. A `>=` floor still lets uv resolve a newer yapf than the
  hook pins. The two therefore agree at generation time rather than for all time.
- A run deleted `.github/workflows/flatpak.yml` from every project with `want_flatpak` off,
  including projects Wiswa never generates the workflow for. The workflow is only ever written for
  Python projects. For a C, C++, Lua, TypeScript, or Xcode project the deletion removed a
  hand-written file the project maintained itself, and the file came back on the next run only
  after someone noticed and restored it. Enabling `want_flatpak` was no escape. It additionally
  requires `publishing.flathub`, and setting `publishing.flathub` makes Wiswa write a Python
  manifest over the project manifest. The deletion is now limited to Python projects. The manifest
  titled after `publishing.flathub` is generated for every project type and is still removed as
  before.
- A run deleted `.github/workflows/snap.yml` and `snapcraft.yaml` from every project with
  `want_snap` off, the same fault as the Flatpak workflow above. The workflow is only ever written
  when `want_snap` is set and the project is Python. For a C, C++, Lua, TypeScript, or Xcode
  project the deletion removed hand-written Snap packaging on every run. The manifest is generated
  for any project type, but its `parts` section is assembled from the Python part alone and comes
  out empty for every other project type. Outside Python the manifest is not an artefact Wiswa can
  usefully own. Both deletions are now limited to Python projects.
- Overriding `authors` in `.wiswa.jsonnet` aborted the run with `field does not exist: name`. The
  `name` field is documented as optional and generated from `given-names` and `family-names`, but
  only the default entry supplies it, through `self`. An override replaces the whole entry and
  takes the generated value with it. Four places read `authors[].name` directly: `contributors` in
  `package.json`, the authors table in `pyproject.toml`, `maintainers` in `vcpkg.json`, and the
  `git config` step of the generated `publish-msys2.yml`. All four now resolve the name through
  `authorName`, a function falling back to joining the given and family names.

## [0.5.2] - 2026-08-26

### Changed

- The generated `.claude/skills/make-release/SKILL.md` now carries a step to bring the security
  policy's supported versions up to date before the bump. `SECURITY.md` renders from
  `security_policy_supported_versions`, so the setting and the rendered table have to move
  together, or the next regen reverts the file. Without the step, a project keeps advertising
  support for a series it no longer ships; Wiswa itself declared `0.3.x` up to the 0.5.1 release
  and now declares `0.5.x`.

### Fixed

- The generated PyInstaller workflow attached only one binary per file extension to a release,
  silently discarding the rest. Every matrix job built its binary under the same name, so a
  four-way matrix produced two files called `myproject` and two called `myproject.exe`; the release
  job downloaded all four artifacts with `merge-multiple: true`, which flattened them into one
  directory, and the second of each pair overwrote the first. A release advertising four platforms
  therefore shipped two binaries, and neither name said which architecture it was for. The workflow
  already built correctly named archives carrying the version and the architecture, and already
  attested them, but never uploaded them anywhere; the release job now takes those instead. An
  archive also keeps the executable bit and any macOS notarisation, both of which a bare release
  asset loses.

## [0.5.1] - 2026-08-26

### Added

- New generated `.claude/rules/comments.md` rule. It sets one test for whether a comment is worth
  writing (does it say something the code genuinely cannot?) and lists the kinds that fail it:
  restating the code, labelling obvious structure, announcing a phase, decorative separators,
  summarising the function below, describing the edit itself, and commented-out code.
  Post-processing deletes `.claude/rules/minimal-comments.md`, the name the rule carried before
  release, so a project regenerated from an intermediate development version does not end up
  carrying both.

### Changed

- Generated Ruff configuration now lists the project's own top-level modules under
  `lint.isort.known-first-party` and adds the `first-party` group to `lint.isort.section-order`, so
  a project's own imports sort into a group of their own instead of alongside third-party ones.
  Stubs-only projects are unaffected, as they do not enforce import sorting.
- Generated `.claude/rules/python.md` now forbids a rationale after a suppression directive.
  `# noqa`, `# ruff: ignore[...]`, `# type: ignore[...]`, `# ty: ignore[...]`, and
  `# pyright: ignore[...]` end with their codes and nothing else. This replaces the instruction to
  explain the limitation behind every `# type: ignore[...]` in a comment on the same line.
- The Python section of the generated `.claude/skills/ci/SKILL.md` now runs its review agents in
  parallel, each reporting suggestions that are then applied in one pass, rather than running them
  in sequence with each editing the tree in turn. `qa-fixer` and a `yarn test:cov` run follow the
  applied suggestions instead of sitting in the same numbered list, and the `click-auditor` entry
  now also requires that the project uses Click.
- Generated `.claude/rules/python.md` now requires an acronym inside a class name to keep every
  letter capitalised (`PNGFile`, not `PngFile`). `CamelCase` on its own says nothing about acronyms,
  so a project could end up holding both spellings.
- The generated general guidelines (in `AGENTS.md` and the Claude, Cursor, and Copilot rule files)
  now forbid writing files with `echo`, `cat`, `printf`, or an interpreter, directing the assistant
  to the editing tools instead. A shell write skips the read-before-write check and leaves no
  diff to review, so a quoting mistake produces the wrong content silently rather than failing.
- Post-processing now deletes the Snap and Flatpak outputs that a project no longer generates, so
  turning a packaging flag off no longer leaves the workflow and manifest on disk. With `want_snap`
  off, it removes `.github/workflows/snap.yml` and `snapcraft.yaml`; with Flatpak output off
  (either `want_flatpak` off or a blank `publishing.flathub`), it removes
  `.github/workflows/flatpak.yml` and the `{publishing.flathub}.yml` manifest. The manifest is
  named after `publishing.flathub`, so it can only be removed while that ID is still set; clearing
  the ID in the same run that disables the flag leaves the manifest behind.
- Generated Ruff configuration now sets `output-prefer-rule-codes`, so diagnostics are labelled
  with their rule codes rather than the human-readable rule names that preview mode would
  otherwise print. The generated configuration enables preview for both the linter and the
  formatter, which is what makes the setting necessary.

### Fixed

- The virtualenv entries in `python_ignore` are now anchored to the repository root (`/.venv/`
  rather than `.venv/`). A virtualenv only ever sits beside the project file, but the unanchored
  entries also matched a directory of that name at any depth. `python_ignore` feeds both the
  generated `.gitignore` and the generated `.prettierignore`. The yapf and pyright exclude lists
  keep the bare name, as neither reads its patterns the way gitignore does.

## [0.5.0] - 2026-08-21

### Added

- A dependency's constraint array (used by `python_deps` and the legacy Poetry path) now accepts
  `{version, markers}` objects, emitting the version with an arbitrary PEP 508 marker string (for
  example a combined `platform_machine`/`sys_platform`/`python_version` condition). The existing
  `{version, python}` shorthand is unchanged.
- Generated GitHub Actions workflows now pin every action to a full-length commit SHA (resolved
  from the latest release tag) rather than a moving tag, including the previously branch-pinned
  `pypa/gh-action-pypi-publish` and `vedantmgoyal9/winget-releaser` actions. A new
  `githubLatestActionSha` Jsonnet native function and `github_latest_action_sha` Jinja global back
  this.
- New `want_zizmor` flag (default on for GitHub projects) adds the
  [zizmor](https://github.com/zizmorcore/zizmor) GitHub Actions security linter as a pre-commit
  hook.
- New `github.workflows.release_environment` setting (default `release`) gates the publish and
  release-promotion jobs behind a GitHub deployment environment, so a required-reviewer protection
  rule can approve releases.
- New `github.sha_pinning_required` and `github.immutable_oidc_subject` settings (default on) make
  Wiswa configure the GitHub repository, through the API, to require SHA-pinned actions and to use
  the immutable OIDC subject claim.
- After writing the `_wiswa` run-metadata block, Wiswa restores `package.json` from `HEAD` when that
  block is the only drift, so the incidental `lastRun` and `version` churn no longer shows up as a
  change. Mirrors the existing `uv.lock` revert, but always gates on the diff (a regen that
  genuinely changes scripts, dependencies, or any other key is left untouched even when
  `package.json` is the only changed file).

### Changed

- Hardened generated GitHub Actions workflows against zizmor findings: every `actions/checkout`
  sets `persist-credentials: false`, publish and release-gate write permissions are scoped to the
  job level (the workflow level defaults to none), caching is disabled in release builds (the
  PyInstaller vcpkg cache only restores on non-tag builds), and draft releases are created with the
  `gh` CLI instead of `softprops/action-gh-release`. A generated `.github/zizmor.yml` documents the
  accepted findings (`workflow_run` in the Release and WinGet workflows, and the gated vcpkg cache
  in PyInstaller).
- The npm publish job no longer restores the Yarn cache, removing a cache-poisoning vector during
  releases.
- Replaced the generated `release` agent (`.claude/agents/release.md`) with a `make-release` skill
  (`.claude/skills/make-release/SKILL.md`), so the release workflow is now invoked as
  `/make-release`. Projects that already have the old agent shed it on the next regen.
- The default generated `.clang-format` for C/C++ projects now sets `InsertBraces: true`, so
  clang-format wraps single-statement `if`, `else`, `for`, and `while` bodies in braces.
- The generated `README.md` and `docs/badges.rst` now carry the live
  [pre-commit.ci](https://results.pre-commit.ci) status badge for the default branch instead of the
  static "pre-commit enabled" shields.io badge, and the badge links to the latest run. Because the
  pre-commit.ci endpoints are scoped to a GitHub owner, repository, and branch, private and
  non-GitHub projects keep the static badge.
- Generated TypeScript projects now resolve the `typescript` dependency to the TypeScript 6
  compatibility package (`npm:@typescript/typescript6@^6`) instead of the latest release.
  `typescript-eslint` and `ts-jest` cannot load the TypeScript 7 API, so ESLint aborts with
  "typescript-eslint does not support TS 7.0" whenever `typescript` resolves to 7.x. See
  [typescript-eslint#10940](https://github.com/typescript-eslint/typescript-eslint/issues/10940).
- Release assets are now attached by a single locked job rather than by each build job. GitHub
  enforces tag uniqueness only for published releases, so `gh release create --draft` succeeded
  even when a draft already existed for the tag, and every job that ran it created a draft of its
  own, scattering one tag's assets across several releases. Build jobs now only publish artifacts,
  and one small job collects them behind a repository-wide concurrency group (with `queue: max`,
  since the default cancels a queued run), so exactly one job writes the release. `GH_REPO` is set
  explicitly so `gh` never invokes `git` to detect the repository, which fails in container jobs
  whose workspace is owned by another user.
- The generated AppImage workflow now resolves and fetches the base image itself instead of
  letting python-appimage do it. The python-appimage tool asks `api.github.com` which releases
  exist, using an anonymous request that accepts no token, and because hosted runners share egress
  addresses, the shared hourly limit was reached at times unrelated to the project being built,
  failing the build with `HTTP Error 403: rate limit exceeded`. Supplying the base image skips
  that call.
- The Dependabot `cooldown` default of seven days now also covers the `github-actions` ecosystem,
  which clears zizmor's `dependabot-cooldown` finding.
- The generated Ruff configuration now ignores `RUF105`, `RUF106`, and `RUF201`, preferring
  shorter `noqa:` comments carrying codes over `ruff: ignore`.
- The generated pre-commit AWS credentials hook now passes `--allow-missing-credentials`.

### Fixed

- The generated PyInstaller workflow now sets a short `UV_CACHE_DIR` on Windows runners. Disabling
  the uv cache for zizmor left uv using its default `%LOCALAPPDATA%` cache, and because setuptools
  repeats the source path inside the object path, building a native dependency from an sdist
  exceeded the 260-character `MAX_PATH` limit and failed to link on `windows-11-arm`.
- When resolving the latest PyPI package versions, Wiswa now applies a one-week `exclude-newer`
  cutoff by default. Previously the age gate was skipped entirely unless `exclude-newer` was set in
  a user `uv.toml` or the project's `pyproject.toml` `[tool.uv]`, so users without that
  configuration received the very newest releases. This mirrors uv's own one-week default and the
  existing npm age gate.
- A repository named `<username>.github.io` is the user or organisation GitHub Pages site, which is
  served from the domain root rather than a path beneath it. `github.pages_uri` and the `homepage`
  derived from it now account for that instead of always appending the repository name, so such a
  project no longer advertises `https://<username>.github.io/<username>.github.io/`. A new
  `gitHubPagesUri` Jsonnet utility backs this.
- The GitHub Pages README badge now links to `github.pages_uri` rather than rebuilding the URL from
  the username and repository name. The badge was derived independently in the post-processing step
  and in the README template, so it disagreed with `homepage` for a user site and ignored a
  `pages_uri` override set for a custom domain.
- The generated `publish-luarocks` workflow now checks the API key before uploading and skips the
  step with a warning when the secret is empty. Previously the empty value was passed straight to
  `luarocks upload`, so a project without the secret failed on an authentication error that said
  nothing about the cause. This matches what `publish-winget` already does for its token.
- The PyPI version, Downloads, and Python versions badges in the generated `README.md` and
  `docs/badges.rst` now use `pypi_project_name` rather than `project_name` in the shields.io and
  pepy.tech image URLs. Where the two names differ, those badges pointed at a project that does not
  exist on PyPI and rendered as "not found", and the two files disagreed with each other.

## [0.4.0] - 2026-05-22

### Added

- New `gitlab_mirror_uri` setting and accompanying `want_gitlab_mirror` flag. When a GitHub-hosted
  project sets `gitlab_mirror_uri` to an HTTPS GitLab repository URI, Wiswa emits
  `.github/workflows/sync-to-gitlab.yml`. The workflow clones the source as a `git --mirror`,
  pushes it to GitLab on every push (using a `GITLAB_TOKEN` repository secret), then invokes the
  new companion [`wiswa-vcs`](https://github.com/Tatsh/wiswa-vcs) package's `wiswa-sync-gh-gl`
  command to copy GitHub description, homepage, topics, protected branches, and protected tag
  patterns to GitLab, synchronise project badges parsed from `docs/badges.rst`, apply the
  opinionated GitLab project settings (with merge requests, CI/CD, Git LFS, and service desk
  disabled because the project is a read-only mirror), and trigger GitLab housekeeping.

### Changed

- New `want_pyinstaller` setting and refined `want_appimage` setting in `defaults.libsonnet` now
  fold script-level exclusion and include-only filters into a single truth source. Both default
  to `true` when the project has at least one entry point that survives `pyinstaller.include_only`
  / `windows_exclusions` / `macos_exclusions` (per supported platform) and
  `appimage.include_only` / `exclusions`, respectively. The Release workflow's `workflow_run`
  trigger list, the PyPI publish workflow's "Wait for workflows" gate, the templating step that
  emits the workflow files, and the post-processing cleanup all consult these flags, so a project
  whose settings exclude every entry point no longer keeps PyInstaller/AppImage workflows on disk
  or waits on them during release.
- **Breaking:** the project now lives under an implicit `wiswa/` namespace. Python source code
  has been moved from `wiswa/` to `wiswa/tool/` (so `from wiswa.X import Y` becomes
  `from wiswa.tool.X import Y`), and the Jsonnet sources have moved from `wiswa-jsonnet/` to
  `wiswa/jsonnet/`. The `wiswa` console script entry point is now `wiswa.tool.main:main`. Anyone
  importing from `wiswa` as a library should update their imports accordingly.
- Wiswa now depends on [`wiswa-vcs`](https://github.com/Tatsh/wiswa-vcs) for all VCS plumbing
  (GitHub and GitLab project configuration, repository discovery, GitHub tag/SHA caching, and
  the git-restore primitive used by the post-process `uv.lock` revert). Public entry points
  (`setup_github_project`, `setup_gitlab_project`, `get_github_pages_build_type`,
  `maybe_revert_uv_lock_if_only_lockfile_changed`) keep their existing signatures and
  semantics, so downstream callers do not need to change. Internal helpers
  (`_DESIRED_RULESETS`, `_configure_github_repo`, `_configure_gitlab_project_sync`,
  `_desired_gitlab_badges`, `_sync_gitlab_badges`, ruleset upsert logic, GitHub Pages bootstrap,
  etc.) have been deleted now that wiswa-vcs owns the protocol details.
- `wiswa.tool.typing` now imports `PackageManager` and `ProjectType` from the
  [`wiswa-typing`](https://pypi.org/project/wiswa-typing/) package instead of redefining them
  locally; both names continue to be the same `Literal` aliases.

### Security

- `wiswa.tool.utils.postprocess` now compares the npm publish registry hostname via
  `urlparse(...).hostname` instead of a `startswith('https://registry.npmjs.org')` prefix check, so
  spoofed hosts such as `https://registry.npmjs.org.evil.example/` no longer trick the README badge
  generator into emitting npmjs.com badges. Fixes CodeQL alert
  [#4](https://github.com/Tatsh/wiswa/security/code-scanning/4)
  (`py/incomplete-url-substring-sanitization`, CWE-20).

### Removed

- **Breaking:** the `wiswa-mcp` console script and the `wiswa.mcp` Python module have been
  extracted into a separate [`wiswa-mcp`](https://github.com/Tatsh/wiswa-mcp) package. Install it
  with `pipx install wiswa-mcp` to keep using the MCP server. Wiswa itself no longer depends on
  `fastmcp`.
- **Breaking:** the `GitlabRemoteSettings` TypedDict has been dropped from `wiswa.tool.typing`;
  `Settings['gitlab']` is now typed as `Mapping[str, Any]`. Consumers that need a typed view
  should import `RemoteSettings` from the companion `wiswa-vcs` package's `wiswa.vcs.typing`.
- `python-gitlab` is no longer a runtime dependency. GitLab orchestration now uses the async
  HTTP client in `wiswa-vcs` (`gidgetlab` + `niquests`); the legacy `python-gitlab` thread-pool
  bridge in `wiswa.tool.utils.gitlab` has been removed.
- The internal helpers `get_github_release_latest_tag` and the GitHub tag disk cache
  (`github_tag_cache.json` read/write helpers, the in-memory memo box, the
  `_github_newest_release_tag_respecting_cutoff` pagination loop) have been deleted from
  `wiswa.tool.utils.versions`; that function is now a thin adapter around
  `wiswa.vcs.github.latest_release_tag` that still resolves the local npm minimum-release-age
  gate and maps `google/yapf` to `require_v_prefix=True`. The on-disk cache file path
  (`~/.cache/wiswa/github_tag_cache.json`) is unchanged.

## [0.3.5] - 2026-05-10

### Added

- Generated `dependabot.yml` now includes a `vcpkg` ecosystem entry for C/C++ projects
  (`project_type` of `c` or `c++`), so vcpkg manifest baselines are kept up to date alongside the
  existing `npm`, `github-actions`, and Python ecosystems.
- New Jsonnet helper `utils.githubRefCommitSha(owner, repo, ref)` (backed by a native callback)
  resolves any Git ref (branch, tag, or full SHA) to its underlying commit SHA via the GitHub API,
  with in-process and on-disk caching plus rate-limit fallback. The generated
  `vcpkg-configuration.json` now composes it with `utils.githubLatestReleaseTag` against
  `microsoft/vcpkg` so the `default-registry.baseline` always pins the latest non-pre-release
  vcpkg release rather than a hardcoded SHA.
- Generated `.prettierignore` now lists `*.3`, `*.7`, and `*.desktop` alongside the existing `*.1`
  entry, so Prettier no longer touches additional manpage sections or XDG desktop entry files.

### Fixed

- Generated `vcpkg.json` and `vcpkg-configuration.json` are now written without a trailing newline,
  added to the generated `.prettierignore`, and excluded from the `end-of-file-fixer` pre-commit
  hook. Dependabot's vcpkg updater rewrites these files without a trailing newline, so the previous
  behaviour caused an endless loop of formatting-only PRs.
- Rendering `docs/badges.rst` and `README.md` no longer crashes with
  `jinja2.exceptions.UndefinedError: 'dict object' has no attribute 'priority'` when
  `custom_project_badges` contains entries without a `priority` field. The templates now sort via a
  new `sort_dicts` Jinja2 filter that treats a missing key as `0` (the same default the surrounding
  `priority` guards already used), so badges with no explicit priority sort alongside the other
  default-priority entries instead of aborting the render.
- Generated `release.yml` workflow no longer lists `QA` in its watched `optional_workflows` for
  project types that do not emit a `QA` workflow. The `QA` workflow is only generated for `python`
  and `typescript` projects; for `c`, `c++`, `lua`, `xcode`, and other project types, the QA-style
  workflow is named `clang-format` instead. Previously the release gate enumerated a phantom `QA`
  run for those projects, so the watched-workflow list referenced a workflow that would never run.

## [0.3.4] - 2026-05-07

### Added

- Generated `publish-msys2.yml` workflow for C/C++ projects via the new `want_msys2` setting
  (default `false`). When opted in, it opens a pull request against `msys2/MINGW-packages` to bump
  the project's `mingw-w64-{name}` PKGBUILD on every published GitHub release. Configuration lives
  under `github.workflows.publish_msys2` with `package_name` (defaults to `project_name`) and
  `fork` (defaults to `{github_username}/MINGW-packages`). The trigger is `release: published`, so
  the run reads the tag from `github.event.release.tag_name` rather than relying on a chained
  `workflow_run.head_branch` (which is rebound to the default branch at the second hop).
- Jsonnet `npm_age_gate_exclude_packages` (default `[]`) lists npm packages whose
  `latestNpmPackageVersion` lookups bypass the `yarnrc.npmMinimalAgeGate` cutoff at Jsonnet
  evaluation time. The same list cascades into a new `yarnrc.npmPreapprovedPackages` field so Yarn
  itself skips the gate for those packages on `yarn install`. This unblocks consuming a freshly
  published trusted dependency without lowering the gate globally.
- `github.workflows.publish_npm_any.build_command` (default `yarn tsc`) so generated TypeScript
  projects that bundle (for example via webpack) can override to `yarn webpack` without forking
  the workflow.
- Generated `publish-npm-any` workflow now exports `NODE_AUTH_TOKEN` on the `yarn npm publish`
  step (`secrets.NODE_AUTH_TOKEN || secrets.GITHUB_TOKEN`) so the `${NODE_AUTH_TOKEN}` placeholder
  that `actions/setup-node` writes into `.npmrc` resolves at publish time. GitHub Packages
  authenticates through the auto-injected `GITHUB_TOKEN`; npmjs.org continues to work with a
  project-supplied `NODE_AUTH_TOKEN` secret.
- `PackageJSONPublishConfig` TypedDict (with `registry: str`) and a `NotRequired` `publishConfig`
  field on `PackageJSON` in `wiswa.typing`, exported via `__all__`.

### Changed

- Generated TypeScript projects now use Vitest as the test runner instead of Jest. The default
  `devDependencies` for `want_tests` projects emit `vitest` and `@vitest/coverage-v8` (replacing
  `jest`, `ts-jest`, and `@types/jest`); the generated `test` script becomes `vitest run`; the
  generated `Tests` workflow runs `yarn vitest run --coverage`; and a `vitest.config.ts` template
  is written in place of `jest.config.ts`. The Vitest npm badge replaces the Jest badge in
  generated TypeScript READMEs.
- Generated `publish-winget` workflow now triggers off the `Release` workflow's completion
  (`workflow_run` against `Release`) instead of GitHub's native `release` event. The `check` job
  no longer waits on the shared required/optional workflow lists; it gates on
  `workflow_run.conclusion == 'success'`, `workflow_run.event == 'push'`, and
  `startsWith(workflow_run.head_branch, 'v')`, then exposes `has_winget_token` and `tag` outputs.
  The `update-winget` step passes `release-tag` to `vedantmgoyal9/winget-releaser` so the publish
  targets the resolved tag explicitly rather than implicitly the latest release.
- Generated `package.json` `repository.url` for GitHub remotes now uses the npm-conventional
  `git+https://github.com/.../...git` form instead of `git@github.com:.../...git`. GitHub Packages
  auto-links a freshly published package to the source repository only when the URL is in the
  HTTPS form; the SSH form was silently ignored and yielded `permission_denied: write_package`.
- When `package_json.publishConfig.registry` is set to a non-npmjs.org host (such as
  `https://npm.pkg.github.com`), Wiswa now auto-configures the publish workflow: defaults
  `github.workflows.publish_npm_any.registry_url` to that registry, adds a `yarnrc.npmRegistries`
  entry with `npmAuthToken: ${NODE_AUTH_TOKEN-}` (bash-style fallback so unset tokens do not
  crash local Yarn), and disables `yarnrc.npmPublishProvenance` (Sigstore provenance is
  unsupported by GitHub Packages and other third-party registries). The `publish-npm-any`
  workflow also gains `packages: 'write'` permissions so the auto-injected `GITHUB_TOKEN` can
  publish to GitHub Packages.
- Default generated TypeScript `tsconfig.json` now sets `rootDir: './src/'` (TypeScript 6 raises
  TS5011 when `outDir` is set without an explicit `rootDir`) and drops the
  `moduleResolution: 'bundler'` default (it conflicted with `module: 'commonjs'`; TypeScript
  picks `node10` automatically). Projects that prefer `bundler` can opt back in via their own
  `tsconfig+` override.
- Generated TypeScript Dependabot config no longer pins `typescript` below `6.0.0`; the previous
  transitional `ignore` block (added for `ts-jest` compatibility) is removed now that Vitest is
  the default test runner.

### Fixed

- Generated TypeScript `README.md` no longer emits `NPM Version` and `NPM Downloads` shields when
  `package_json.publishConfig.registry` points at a non-default npm registry (for example GitHub
  Packages), where the `img.shields.io/npm/v/...` and `/dm/...` endpoints return 404. The README
  template and the post-processing helper both honour the gate.
- Generated `README.md` KDE Plasma badge now renders: the shields.io label is percent-encoded
  (`KDE%20Plasma`) so the space no longer breaks the Markdown image URL.
- Generated `yarn gen-docs` and `yarn gen-manpage` scripts now respect the `sphinx_fail_on_warning`
  setting: the `sphinx-build --fail-on-warning` flag is included only when the setting is true (the
  default), so projects that opt out get `sphinx-build` invocations without it. Previously the flag
  was always emitted regardless of the setting, which already governed the generated ReadTheDocs
  config.
- Generated `release` workflow now resolves the release tag via the GitHub API instead of
  `github.event.workflow_run.head_branch`, which was unreliable for chained `workflow_run`
  triggers. The "Check trigger conditions" step queries `repos/${REPO}/git/matching-refs/tags/v`
  and walks each ref to find the tag whose target SHA matches the triggering `HEAD_SHA` (following
  annotated tags through `git/tags/{obj_sha}` to their commit), exposing the resolved tag as
  `steps.guard.outputs.tag`. The next step now consumes `TAG` instead of `HEAD_BRANCH`, so the
  gate clears reliably on tag pushes that arrive via `workflow_run` chains where `head_branch`
  was being lost or misreported.

## [0.3.3] - 2026-05-02

### Fixed

- Generated `publish-luarocks` workflow now installs Lua 5.1 via `leafo/gh-actions-lua` immediately
  after `actions/checkout`, before invoking `leafo/gh-actions-luarocks`. The LuaRocks setup action
  expects a `lua` binary already on the runner, so without the preceding Lua install step the
  workflow failed at LuaRocks setup for downstream Lua projects.

## [0.3.2] - 2026-05-02

### Added

- Generated TypeScript projects published on npm now include 'NPM Version' and 'NPM Downloads'
  badges in `README.md`, linking to the package page on npmjs.com. Private TypeScript projects do
  not get them.
- Generated TypeScript projects' Dependabot npm-ecosystem config now ignores `typescript` versions
  `>=6.0.0`, preventing Dependabot from opening PRs that bump TypeScript past major version 6.

### Fixed

- Generated `publish-*` workflows (`publish-pypi-any`, `publish-luarocks`, `publish-winget`,
  `publish-npm-any`) and the `release` workflow gate no longer treat freshly-queued tag-triggered
  workflows as 'missing' and silently skip them. Watched workflows are split at template time into
  a required list (build artefacts plus user-supplied `release_gate_workflows`) that must register
  a run before the gate clears, and an optional list (`Prettier`, `QA`, `Spelling`,
  `markdownlint`, and `Tests` when applicable) that is master- or PR-triggered and is skipped
  silently when absent. Previously, when GitHub's API had not yet indexed the freshly-queued runs
  on a tag push, the gate could exit on its first iteration and let `pypa/gh-action-pypi-publish`
  upload a wheel before the build matrix had finished.
- Workflow names with spaces or shell metacharacters (for example `Windows Installer (NSIS)`) now
  round-trip through the gate scripts intact: the bash uses real arrays with `"${arr[@]}"`
  instead of word-splitting a space-delimited string.
- The `process_workflow` helper returns code `2` to signal 'pending'. Under GitHub Actions' default
  `bash -e` shells, that non-zero return previously aborted the gate script before the caller could
  inspect `$?`, so the loop exited with code 2 instead of retrying. Each call site now uses the
  `rc=0; cmd || rc=$?` idiom so the helper's return code is captured without tripping `errexit`.
- Generated `publish-winget` workflow skips the `update-winget` job (with a workflow warning)
  when the `WINGET_TOKEN` secret is empty, instead of failing the job. Because GitHub Actions
  does not permit `secrets.X` references in a job-level `if`, the `check` job now reads
  `WINGET_TOKEN` into an environment variable, exposes its presence as a `has_winget_token`
  output, and `update-winget` gates on that output.
- Generated `CHANGELOG.md` and `.claude/agents/changelog.md` no longer link to a 404 Keep a
  Changelog URL: the resolved `keepachangelog.com/en/<tag>/` URL is HEAD-verified before being
  emitted (falling back to `1.1.0/` when the tag-derived page is not published), and the Claude
  changelog agent template now consumes the resolved URL instead of a hardcoded literal.

## [0.3.1] - 2026-04-27

### Changed

- `node_engine` now defaults to an empty string. Generated projects no longer carry a `>=20.0`
  Node-engine constraint by default, and the npm version resolver skips Node-engine filtering
  unless a project sets `node_engine` explicitly.

## [0.3.0] - 2026-04-27

### Added

- After a successful run, Wiswa records a `_wiswa` block in the generated `package.json` with the
  invocation `commandLine`, the UTC `lastRun` timestamp, and the `version` of Wiswa that produced
  the file. The version is the seven-character commit SHA (suffixed `-dirty` when the working
  tree has uncommitted changes) when Wiswa runs from a source checkout, otherwise the installed
  package version reported by `importlib.metadata`.
- `wiswa_tag` setting (default `true`) controls whether the `_wiswa` block is written. Setting it
  to `false` removes the block from `package.json` on the next run.

## [0.2.3] - 2026-04-26

### Changed

- `tomlkit` is no longer added to default docs dependencies for Python projects below 3.11 when
  the project already lists `tomlkit` in its main dependencies.
- `latestPypiPackageVersion` (and the caret/ge/tilde wrappers) now read the project's
  `pyproject.toml` `[tool.uv]` section in addition to the user-level `uv.toml`, with project
  values overriding user values. This matches uv's own precedence so per-project overrides take
  effect during Wiswa runs.

### Fixed

- `[tool.uv.exclude-newer-package].<package> = false` now correctly exempts that package from any
  global `exclude-newer` cutoff during PyPI version resolution. Previously this entry was
  ignored, so the global cutoff still filtered out releases of the named package.

### Removed

- `docutils<0.22` constraint and `numpydoc` from default docs dependencies.
- `engines.node` field from generated `package.json` files.

## [0.2.2] - 2026-04-23

### Added

- `get_pypi_latest_package_version` accepts a `host` parameter (default `'pypi.org'`) for querying
  private or alternative PyPI-compatible registries.
- `get_pypi_latest_package_version` accepts a `python` parameter for filtering releases by
  `requires_python` compatibility using `packaging.specifiers.SpecifierSet`.
- Jsonnet `latestPypiPackageVersion`, `latestPypiPackageVersionCaret`,
  `latestPypiPackageVersionGe`, and `latestPypiPackageVersionTilde` accept optional `host` and
  `python` parameters.

### Changed

- Generated `eslint.config.mjs` uses `tseslint.config()` with spread syntax instead of
  `defineConfig()` with `globalIgnores()` and `.concat()`.
- Default `tsconfig.json` for generated TypeScript projects removes `baseUrl: 'src'` from
  `compilerOptions` and changes `moduleResolution` from `'node'` to `'bundler'`.
- `get_pypi_latest_package_version` uses the PyPI JSON API (`/pypi/<package>/json`) instead of the
  RSS feed, removing the `beautifulsoup4` and `lxml` runtime dependencies.
- README badge for GitHub Pages now uses the GitHub API to detect whether Pages deploys from a
  branch or GitHub Actions. Legacy deploys render the built-in `pages-build-deployment` badge;
  workflow deploys scan `.github/workflows/*.yml` for `actions/deploy-pages` and render that
  workflow's badge. Previously it always rendered a `pages.yml` badge.

### Fixed

- QA badge is no longer rendered in the README when `.github/workflows/qa.yml` does not exist
  (e.g. C++ projects that use `clang-format.yml` instead).
- Generated PyPI publish workflow no longer gates on the Tests workflow for `stubs_only` packages,
  which do not have tests.
- Hatchling sdist `include` now adds `man` when `want_man` is true, so generated sdists for
  uv/Hatchling projects include man pages (previously only Poetry-based projects included them).

### Removed

- `beautifulsoup4` and `lxml` runtime dependencies.

## [0.2.1] - 2026-04-18

### Added

- GitLab remote project setup (`python-gitlab`): Jsonnet defaults live in `defaults/gitlab.libsonnet`
  and merge with `gitlab+:` overrides; `using_gitlab` detects GitLab hosts from `repository_uri`.
- CLI `--skip-remote` to skip GitHub or GitLab API configuration (replaces `--skip-github` /
  `--skip-gitlab`).
- Host-scoped keyring services for API tokens: `wiswa-github:<hostname>` and
  `wiswa-gitlab:<hostname>`; documented in README and `docs/remote-api-tokens.rst`.
- `RemoteHostConflictError` when merged settings set both `using_github` and `using_gitlab`.
- `package_sources` entries may set `publish-url` (or Jsonnet `publish_url`) for uv projects;
  Wiswa copies them into `[[tool.uv.index]]` for `uv publish` alongside the PEP 503 `url`.
- Jsonnet `primary_module_qualified` (defaults to `primary_module`): full dotted import path for the
  on-disk package, with `primary_module` as the namespace root when they differ.
- Jsonnet `utils.moduleImportToPath` for turning dotted import names into POSIX path segments.
- VS Code default `files.associations` mapping `*.json.dist` to the JSON language id.
- Jsonnet `sphinx_fail_on_warning` (default `true`): controls ReadTheDocs `sphinx.fail_on_warning`
  in generated configs, and is exposed on `Settings`.
- README template marks the generated badge block with `<!-- WISWA-GENERATED-README:START -->` and
  `<!-- WISWA-GENERATED-README:STOP -->` so post-processing replaces only that region.
- Sphinx library docs include a `wiswa.mcp` API page (`docs/library/mcp.rst`) linked from the
  library toctree.
- Sphinx `conf.py` intersphinx mappings for Jinja2, niquests, and niquests-cache (alongside the
  Python mapping).
- GitLab project badge management via the Badge API during remote setup (`wiswa` without
  `--skip-remote`). Wiswa creates and updates project badges (QA pipeline, Coverage, Latest Release,
  and tool badges like mypy, uv, Ruff, pytest, pre-commit, and Prettier) on GitLab projects.
  Duplicates are avoided by matching on badge name; user-added badges with different names are
  preserved.

### Changed

- Jsonnet GitLab defaults no longer force `container_registry_access_level: 'disabled'`; project
  setup now relies on the GitLab server default when applying remote settings.
- Generated `yarn gen-docs` and `yarn gen-manpage` scripts always include
  `sphinx-build --fail-on-warning`, regardless of `sphinx_fail_on_warning`; ReadTheDocs
  `sphinx.fail_on_warning` still follows that flag.
- GitHub API error handling during repository setup is improved: each failed step logs a short,
  readable warning (HTTP status plus body or GitHub's JSON `message` when available, without a
  traceback), and the rest of the setup still runs instead of stopping at the first error.
- GitHub Actions workflows that attach draft releases (AppImage, Flatpak, PyInstaller, publish, Snap)
  pin `softprops/action-gh-release` to v3.0.0.
- CONTRIBUTING explains that `man/wiswa.1` and other `man/` output must come from `yarn gen-manpage`,
  not manual edits.
- Bundled `.claude/rules/python.md` is emitted from
  `wiswa/templates/claude/rules/python.md.j2` instead of `wiswa/static/claude/rules/python.md`;
  YAPF-related bullets follow `want_yapf`, and the rule is still omitted for stubs-only or
  non-Python projects.
- CLI: `wiswa` command help shows a single-line imperative summary instead of a multi-line
  description with a `Raises` section (Click command docstrings stay one line).
- Generated Flatpak workflow names the bundle, GitHub Actions artifact, attestation subject, and
  draft release attachment as `{flathub}-{version}-{arch}.flatpak`, using the Flathub app id
  (`publishing.flathub`) as-is, with `version` from `pyproject.toml`, instead of a single
  `{project_name}.flatpak` for every arch and build.
- Generated Flatpak workflow `push.paths` includes the Flatpak manifest (`{flathub}.yml`) so edits to
  the manifest trigger CI without touching Python sources.
- Default Jekyll `pages_config` excludes `CHANGELOG.md` so GitHub Pages does not treat it as site
  content; merge with `exclude+:` still appends project-specific paths.
- Default `modules` uses `primary_module_qualified` so packaging and CI path filters follow the real
  package tree; workflow `paths` globs use slashes, not dots.
- Hatch defaults: `sdist` `include` lists unique top-level package directories (for example `aps`,
  plus `tests` when enabled); `wheel` `packages` use filesystem paths, and namespace-style projects
  (`primary_module_qualified` != `primary_module` with a dotted qualified name) list only those
  top-level directories in `packages` (for example `["aps"]`).
- Commitizen `remove_path_prefixes` and `__init__.py` `version_files` entries use the qualified
  package path; generated coverage and Ruff paths target `__main__.py` and `main.py` under that
  tree.
- Wiswa places templated `__init__.py`, `py.typed`, and static `main.py` / `__main__.py` under
  `primary_module_qualified`; post-processing picks the man page stem from the last segment of the
  qualified name.
- Generated Claude agent docs, the CI skill template, Sphinx `index.rst`, and `tests/test_main.py`
  use the qualified name for imports and slash-separated paths for directories.
- CLI: without `--debug`, failures end with a short message and `click.Abort` raised with
  `from None` so Python does not print chained exception context or a full traceback; with
  `--debug`, the original exception is re-raised for a normal traceback.
- Jsonnet merge with `uses_user_defaults: true` treats a missing user-level `defaults.jsonnet` as an
  empty object instead of failing with `FileNotFoundError`.
- README and Sphinx docs recommend a global Wiswa install (`uv tool` or `pipx`) or adding Wiswa as
  a project development dependency.
- Generated README and Sphinx `docs/badges.rst` badge order and shields match post-processing:
  Dependabot after CI badges; `want_codeql`, `want_tests`, and privacy flags gate CodeQL, Tests, and
  Coveralls; documentation badge honours `want_docs`; Python badges include uv/Poetry, optional
  PyPI badges for common dependencies, pytest when tests are enabled and not stubs-only, Ruff,
  Downloads, Stargazers, `pre-commit`, and Prettier; custom project badges list negative priority
  entries first.
- Post-process README Python badges: removed pydocstyle; pytest, `pre-commit`, and Prettier shields
  match the Sphinx templates (including label text and targets).
- Ruff `COM812` rule is now always included in the ignore list for Python projects, instead of being
  conditional on `want_yapf`. The rule conflicts with formatters regardless of which formatter is
  used.
- Wiswa CLI progress spinner now uses `rich.status.Status` on a `rich.console.Console` bound to
  stderr instead of `yaspin`; spinner names come from `rich.spinner.SPINNERS`, keeping the
  weighted random dots-heavy pool. `yaspin` is no longer a runtime dependency.
- Generated Publish workflow's wait-for-workflows step and Release workflow's gate step treat gating
  workflows as optional: a missing run for the commit (for example because the workflow's `on:`
  filters exclude tag pushes) or a `skipped` / `neutral` conclusion is no longer waited on; the
  loop still fails fast on `failure`, `cancelled`, `timed_out`, `startup_failure`, or
  `action_required`, and only genuinely in-progress runs are waited on. This fixes the Publish job
  timing out after 30 minutes when gating workflows do not run for tag pushes.
- Generated Release workflow always runs its body, records the `workflow_run` trigger decision in
  a `guard` step output, deletes prior Release runs on the same commit that concluded `skipped`,
  `cancelled`, or `neutral`, and self-cancels when it did not publish so a later invocation
  removes it. This keeps the release history free of non-publishing runs without requiring manual
  cleanup.
- Wiswa CLI progress now renders a full live display instead of a single spinner line when stderr
  is a TTY (or `WISWA_PROGRESS=1` is set) and neither `--debug` nor `--quiet` is passed:
  - A bold NFO-style block-letter `wiswa` banner drawn with Unicode box characters
    (`█`, `║`, `╗`, and similar), using the terminal's default foreground colour so it reads on
    both light and dark backgrounds.
  - The project URL `https://github.com/Tatsh/wiswa` right-aligned beneath the banner.
  - A seven-task checklist using Unicode ballot boxes: `☐` for pending or running tasks, green
    `☑` for completed tasks, and dim strike-through `☒` for skipped tasks. The tasks are
    evaluate settings, evaluate project, write templated files, download Yarn, copy static files,
    post-process, and configure remote.
  - A spinner line below the checklist that shows the latest status message (for example,
    ``Running `yarn install` ...``).
  - `--quiet`, `--debug`, and the `WISWA_PROGRESS=1` override keep their existing behaviour: the
    display is disabled when stderr is not a TTY (unless `WISWA_PROGRESS=1` is set), when
    `--debug` is used, or when `--quiet` is passed.

### Removed

- Jsonnet `using_beads` and the optional Beads issue-tracker section in generated `AGENTS.md`.
- Jsonnet `primary_module_implicit_namespace`; namespace-style layout is inferred when
  `primary_module_qualified` differs from `primary_module` and contains a dot (documented on
  `primary_module` and `primary_module_qualified`).
- `pyright` script from generated `package.json` for Python projects; `want_pyright` no longer adds
  a `pyright: 'yarn pyright'` entry. The `want_ty` conditional remains.
- Unused runtime dependency `aiofiles`.
- Pydocstyle badge from generated README and Sphinx HTML badge lists.

### Fixed

- Post-processing `_subprocess_log_run` no longer expects an extra positional argv tuple after
  `cmd`; callers pass the executable and arguments only in `cmd`, fixing an `IndexError`
  during uv, Poetry, ruff, Prettier, and related subprocess steps.
- Post-processing emits Prettier `format` / `check-formatting` commands with `--ignore-unknown`
  before the path (and an explicit `.` target) when rewriting `package.json` after dropping YAPF.
- CLI: handle `click.Abort` before `RuntimeError` in the async main path (`click.Abort` subclasses
  `RuntimeError`, so aborts were previously treated as runtime failures).
- Pytest autouse fixture `recover_stale_process_cwd` resets the process working directory when it
  no longer exists (fixing `FileNotFoundError` from `monkeypatch.chdir` under aggressive `tmp_path`
  retention). Included in this repository and in the generated `tests/conftest.py` template.
- `docs/badges.rst` template no longer inserts an extra blank line between `.. image::` blocks when
  optional badges are omitted (for example private projects without Downloads or Stargazers).
- `docs/badges.rst` template no longer stacks extra blank lines before Bluesky/Mastodon badges: the
  second custom-badge loop uses `{% endfor -%}`, the spare newline after Prettier is removed, and the
  blank line between Bluesky and Mastodon `{% if %}` blocks is dropped so spacing matches other
  badges.
- Flatpak manifest: use `build-options.build-args: ['--share=network']` so `flatpak-builder` allows
  PyPI during the module build (the `network: true` key is not a valid `BuilderOptions` field and
  was ignored). Uv projects install uv with `pip3 install --prefix=/app uv`, then run
  `/app/bin/uv pip install --prefix=/app .` (a bare `pip3 install uv` targets the user site and
  breaks `python3 -m uv` under the SDK). Poetry projects use `pip3 install --prefix=/app .`.
- Jsonnet always emits `tool.hatch.build.targets` for uv-managed projects. It was previously skipped
  when `primary_module` matched the hyphen-normalised `project_name` (for example `yapf-gitlab` →
  `yapf_gitlab`), so only `stubs_only` or a customised `primary_module` received Hatch sdist/wheel
  settings.

## [0.2.0] - 2026-04-06

### Added

- Post-processing restores `uv.lock` from `HEAD` when it is the only path differing from the last
  commit (for example after `uv lock --upgrade` without any tracked manifest edit). This avoids
  noisy lock-only diffs from ambient resolution (rolling `exclude-newer` cutoffs, index churn, and
  similar).
- `cspell_pre_commit_hook` setting (default `true`). When set to `false`, the cspell pre-commit
  hook is excluded from `.pre-commit-config.yaml`.
- Version age gating for PyPI and npm package version fetching:
  - PyPI version fetching now respects `exclude-newer` and `exclude-newer-package` from
    `~/.config/uv/uv.toml`, filtering out versions published after the configured cutoff.
  - npm version fetching now filters out versions published within the last 7 days, matching Yarn's
    `npmMinimalAgeGate` default.
- `npmMinimalAgeGate: 10080` to default yarnrc settings, enforcing a 7-day minimum age before new
  npm package versions are used.
- 7-day cooldown and `multi-ecosystem-groups` to default Dependabot configuration.
- `regenerate_yarn_lock` setting (default `true`). When enabled, `yarn.lock` is deleted before
  running Yarn during post-processing, ensuring a fresh lock file is generated.
- `export_requirements` setting that replaces the `saves_requirements_txt` boolean with a rich
  configuration object supporting all `uv export` options.
  - When enabled, a local pre-commit hook runs `uv export` (for uv projects) or the
    `poetry-plugin-export` hook is configured (for Poetry projects) to keep requirements in sync
    with the lock file.
  - Post-processing now runs `uv export` or `poetry export` when `export_requirements.enabled` is
    true.
  - `output_filename` automatically derives from `format` (e.g. `pylock.toml` format produces a
    `pylock.toml` filename).
  - Backward-compatible alias `saves_requirements_txt` is preserved.
- Wiswa CLI progress uses `yaspin` on stderr with weighted random CLI spinners (dots-style
  animations are more likely than other styles), shows a `Starting up.` message before long-running
  work, ends progress labels with ellipses, and shows post-processing subprocess commands in the
  progress line (shell command in backticks with a trailing ellipsis).
- `clear_resolved_defaults_cache()` on `wiswa.mcp` and `clear_resolution_caches()` on
  `wiswa.utils.versions` for tests and long-lived processes that need fresh Jsonnet defaults or
  version-resolution caches.
- With `--skip-postprocess`, Python projects still apply the same `pyproject.toml` and
  `package.json` manifest edits as full post-processing (including pruning empty nested tables) so
  Jsonnet output does not leave empty `[tool]` sections.
- Python: skip generating `tests/test_main.py` when `tests/` already contains other `test_*.py`
  files (existing projects keep their own test layout).
- Jsonnet `using_beads` (default `false`) for Beads-related defaults.
- Post-processing rewrites existing `CHANGELOG.md` boilerplate links from GitHub when an HTTP
  session is available: Keep a Changelog uses the latest `olivierlacan/keep-a-changelog` release tag
  mapped to `keepachangelog.com/en/...`, and Semantic Versioning uses `semver/semver` mapped to
  `semver.org/spec/...`. Pinned fallbacks are `https://keepachangelog.com/en/1.1.1/` and
  `https://semver.org/spec/v2.0.0.html` when there is no session or resolution fails.
- New projects receive the same resolved Keep a Changelog and SemVer intro URLs when templates are
  rendered (`resolve_changelog_boilerplate_urls`), not only after post-processing.
- The Markdown Claude rule ships from `wiswa/templates/claude/rules/markdown.md.j2` instead of a
  static file under `wiswa/static/claude/rules/`. The GitHub Pages (Jekyll) / Liquid bullet is
  emitted only when `using_github` is true.
- Template output uses a shared `_write_rendered_template` coroutine so empty renders delete the
  target path consistently; Python-only Claude agent templates no longer use `continue` when
  skipping non-Python projects.
- Coverage `omit` lists now include `**/*.j2` in generated `pyproject.toml` defaults so Jinja
  templates are not measured as Python.
- Generated Sphinx `conf.py` now uses the standard-library `tomllib` module instead of `tomlkit`
  when the project's minimum Python version is 3.11 or higher. The `tomlkit` docs dependency is only
  included for projects that still support Python < 3.11.
- Expanded default Claude Code permissions in `defaults.libsonnet`: package manager commands (uv or
  Poetry based on `package_manager` setting), `cspell` / `markdownlint-cli2` / `prettier` yarn
  scripts, C/C++ tools (`cmake`, `clang-format`, `vcpkg`), `WebFetch` domains, and temp file
  read/write permissions. `gh` and `glab` API permissions are now conditional on platform settings.
- `get_github_release_latest_tag` writes successful tag results to a JSON file under the Wiswa user
  cache directory (via `platformdirs`) and falls back to that file when the GitHub API returns HTTP
  403 or 429 (for example rate limits without a token). Persistence failures are logged at debug
  level and do not block resolution.
- New runtime dependency: `platformdirs`.
- Split QA workflows for all project types (Python, TypeScript, C/C++) into granular parallel jobs
  (ruff, mypy, format, eslint, prettier, markdownlint, and spelling) using native GitHub Actions
  path filters instead of `dorny/paths-filter`.
- Path filters on the TypeScript tests workflow.
- Publish workflows (NPM, PyPI, LuaRocks, WinGet) wait for QA and test workflows to succeed before
  publishing.
- NPM and LuaRocks publish workflows create a draft GitHub release.
- Python, TypeScript, and Lua projects get a release workflow that publishes the draft GitHub
  release after all workflows succeed.
- `uv lock` runs with `--upgrade` during post-processing so all packages (including transitive
  dependencies) are resolved to their highest possible versions.
- British English spelling rules in generated templates (Copilot `general.instructions.md`, Cursor
  `general.mdc`, Claude `copy-editor.md`) are conditional on the `cspell_language` setting. When
  `cspell_language` is `en-US`, en-GB rules are excluded. Cursor `general.mdc` is a Jinja2
  template, and `cspell_language` is a derived Jsonnet field.
- `gitlab_ci` in `defaults.libsonnet` defaults to an empty object; `project.jsonnet` checks
  non-emptiness instead of using `std.objectHas`, so users do not need to define `gitlab_ci` when
  `using_gitlab` is true.
- Regenerated template layout uses `claude/`, `cursor/`, and `github/` segments under
  `wiswa/templates/` instead of dotted directories (`.claude`, `.cursor`, `.github`) in the
  template tree.
- Static AI language rules ship as Markdown under `wiswa/static/claude/rules/`; bundled Cursor
  `.mdc` rule copies under `wiswa/static/.cursor/rules/` are removed.
- Post-processing removes legacy Cursor rule and GitHub Copilot instruction paths from generated
  projects when consolidating on the new layout.
- Jsonnet `uses_user_defaults` (default `false`); user-level `defaults.jsonnet` merges when the
  project file contains the literal `uses_user_defaults: true`.

### Deprecated

- `saves_requirements_txt` setting. Use `export_requirements` instead.

### Removed

- `-u` / `--user-defaults` CLI flags. User-level `defaults.jsonnet` merges when `.wiswa.jsonnet`
  contains the literal `uses_user_defaults: true` (regex scan, then Jsonnet evaluation). Enabling
  that behaviour only inside user `defaults.jsonnet`, without the literal in the project file, is
  not supported.

### Changed

- Generated VS Code extension defaults for Python: uv projects recommend
  `ms-python.vscode-python-envs` instead of `donjayamanne.python-environment-manager`; Poetry
  projects keep the environment manager and Poetry extensions and list
  `ms-python.vscode-python-envs` under `unwantedRecommendations` only in that layout.
- Wiswa raises the `fastmcp` dependency floor to `>=3.2.0`.
- `npmMinimalAgeGate` for npm registry fetches and for GitHub `githubLatestReleaseTag` age filtering
  now resolves in order: merged settings `yarnrc.npmMinimalAgeGate`, a numeric `npmMinimalAgeGate`
  field in `.wiswa.jsonnet`, repository then home `.yarnrc.yml`, `~/.npmrc` (`min-release-age` in
  days), then the 10080-minute default. Jsonnet natives use the merge-aware and snippet-aware value.
- Jsonnet defaults replace `want_claude` and `want_claude_agents` with `want_ai`, which gates
  `AGENTS.md`, `CLAUDE.md`, and the `.claude/` tree. Removed `want_copilot` and `want_cursor`;
  editor artefacts follow the consolidated template layout.
- CLI `--skip-jsonnet` help text: it skips only `project.jsonnet` manifest output; evaluating merged
  settings from `.wiswa.jsonnet` still runs Jsonnet (0.1.0 help said `Skip Jsonnet evaluation.`).
- Default `github_username` in shipped Jsonnet defaults resolves from the GitHub CLI (`gh`) when
  authenticated, then from `remote.origin.url` in `.git/config` for GitHub remotes, before falling
  back to `unknown` (0.1.0 shipped a static `unknown` default).
  - `remote.origin.url` values are trimmed, and whitespace-only values are ignored.
  - Duplicate git `config` paths reached via a linked working tree layout (for example when
    `commondir` is `.`) are de-duplicated after `Path.resolve()`.
- `--quiet` (`-q`) suppresses the final `Done.` line as well as the progress spinner; `--help` and
  the man page describe this behaviour. Post-processing passes `--quiet` through to Ruff when not in
  debug mode, Yarn install and format capture subprocess stdout/stderr, and failed command errors
  use the shell command string.
- `get_github_release_latest_tag` no longer truncates action tags to the major version (e.g. `v7`
  instead of `v7.0.0`), returning full semver tags instead. This fixes compatibility with
  repositories like `astral-sh/setup-uv` that only publish immutable full version tags.
- Version resolution reads uv's user `uv.toml` via `platformdirs.user_config_path('uv')` instead of
  assuming `~/.config` on all platforms. The HTTP session cache and user `defaults.jsonnet` paths
  use `platformdirs` with application name `wiswa` and `appauthor=False`.
- PyInstaller workflow template no longer excludes `windows-11-arm` from the build matrix based on
  the `niquests` dependency. Windows ARM64 builds are always included for non-private projects.
- Poetry commands receive `--quiet` when debug mode is off, matching uv commands.
- Post-processing still runs root `yarn` install before other Yarn steps, then runs concurrently:
  legacy AI artefact cleanup, Prettier then markdownlint-cli2 (sequential inside one task), language
  format (YAPF or Ruff, or clang-format), `yarn dict:update`, and incidental `uv.lock` revert when
  applicable. After the project-type step, README badge refresh and changelog link refresh still run
  concurrently.
- C/C++ post-processing expands glob tokens in `clang_format_args` on disk before invoking
  `clang-format` (no shell). Restoring `uv.lock` from `HEAD` when it is the only drift now logs at
  debug level.
- Post-processing also restores `uv.lock` from `HEAD` when other tracked paths differ, if
  `git diff --no-color -a HEAD -- uv.lock` changes only the `exclude-newer` line under `[options]`
  (for example a rolling cut-off in user `uv.toml` alongside real template edits). The same `HEAD`
  baseline is used as `git restore --source=HEAD`; untracked files no longer block this step, and
  the previous working-tree-vs-index diff could be empty after staging.
- Generated `package.json` scripts, workflow templates, and agent instructions prefer long-form CLI
  flags (Prettier, YAPF, clang-format, GitHub CLI, Sphinx, npm global installs, Poetry export, and
  related tools) where applicable.
- Jsonnet defaults no longer define `copilot.intro`; generated `AGENTS.md` drops the optional
  Overview section from that field.
- Regen agent no longer requires a `copilot` key in `.wiswa.jsonnet`.

### Fixed

- With `cspell_pre_commit_hook` false, Jsonnet defaults no longer append an empty pre-commit
  repository stanza or keep `cspell` in `ci.skip`; the cspell hook and skip entry are fully
  omitted.
- Incidental `uv.lock` restore from `HEAD` runs `git restore` / `git checkout` with `core.hooksPath`
  set to the null device so pre-commit and other hooks cannot fail the operation (for example when
  `.pre-commit-config.yaml` is unstaged).
- Templates that render to empty content now auto-delete the output file instead of writing a
  near-empty file, using template-driven conditional rendering instead of hardcoded filtering.
- The `gitlab_ci` field is now optional when `using_gitlab` is true, preventing a crash when
  projects override `using_gitlab` without providing a `.gitlab-ci.yml` configuration.
- `get_npm_latest_package_version` now filters out unpublished npm versions (versions present in the
  registry `time` map but absent from the `versions` map), fixing incorrect version resolution for
  packages with unpublished versions such as `pyright-to-gitlab-ci`.
- Bundled Jsonnet defaults failed to load on Python 3.10 and 3.11 in the CLI and MCP server when
  `importlib.resources.as_file()` was used on the package directory (multiplexed path); resolution
  now anchors on `defaults.libsonnet` and uses its parent as the library path.
- PyInstaller workflow passes `--collect-data yaspin` so frozen binaries bundle `yaspin` package
  data (for example `spinners.json`).
- Regen agent template splits Jinja branches so a closing `endif` directive is not emitted
  immediately before Markdown code fences when `trim_blocks` is enabled, fixing broken shell blocks
  after regen.

## [0.1.0] - 2026-03-27

### Added

- `--no-cache` CLI option to disable HTTP response caching.
- `--cache-time` CLI option to set cache expiry duration in seconds.
- `--skip-yarn` CLI option to skip Yarn download.
- `--skip-static` CLI option to skip static file copying.
- `--skip-postprocess` CLI option to skip post-processing.
- `-o`/`--output-dir` CLI option to set the output directory for generated files.
- `-q`/`--quiet` CLI option to suppress the progress spinner.
- Optional Windows Authenticode signing and macOS code signing with notarisation steps to the
  PyInstaller workflow template (`pyinstaller.yml.j2`).
- Configurable GitHub secret variable names under `github.secret_vars` in `defaults.libsonnet`,
  allowing users to customise the secret names used for binary signing.
- Sphinx documentation page (`docs/binary-signing.rst`) explaining how to set up binary signing.
- Explicit `permissions: { contents: 'read' }` to the LuaRocks and WinGet publish workflows,
  restricting the default `GITHUB_TOKEN` to read-only.
- MCP server (`wiswa-mcp`) that exposes settings discovery tools for AI assistants.
- `utils.libjsonnet` symlink for backwards compatibility.

### Changed

- Replaced `aiohttp` and `aiohttp-client-cache` with `niquests` as the HTTP client. The session
  module now implements its own filesystem-backed cache via `CachedAsyncSession`. HTTP/2 and HTTP/3
  are supported natively.
- urllib3 request logging now appears in debug mode. Noisy `urllib3.util.retry` messages are
  suppressed.
- Jsonnet evaluation now emits a debug log message.
- Legacy Poetry dependencies declared via `pyproject.tool.poetry.dependencies` and
  `pyproject.tool.poetry.group.*.dependencies` are now merged into `python_deps` at evaluation time,
  making `python_deps` the single source of truth for all dependency existence checks in templates
  and settings.
- Parallelised independent async operations across the generation pipeline for faster project
  creation and updates:
  - `wiswa/main.py`: Yarn download and plugin fetch now run concurrently; static file copying and
    `py.typed` creation also run in parallel.
  - `wiswa/utils/templating.py`: Common, agent/skill, and Python-specific template writes now
    execute concurrently via `asyncio.gather`.
  - `wiswa/utils/github.py`: Removed duplicate API calls; security PUT requests and ruleset upsert
    operations now run in parallel.
  - `wiswa/utils/postprocess.py`: File cleanup operations and configuration file writes now run
    concurrently.
- Renamed `.libjsonnet` files to `.libsonnet`.
- `uv` is now invoked with `--quiet` when not in debug mode during post-processing.
- `license` field is now always included in generated `package.json`.

### Fixed

- GitHub expressions in workflow `run:` blocks moved to `env:` variables to prevent script injection
  (release, cleanup, publish-pypi, publish-luarocks workflows).
- `dict:update`, `format`, `check-formatting`, and `check-spelling` scripts are now included in
  `package.json` for all project types (previously only Python, C/C++, and TypeScript).
- QA workflow no longer generates an empty `changes` job for non-C/C++ project types.
- Cache and artifact cleanup for private projects is now a dedicated `cleanup.yml` workflow running
  on Linux instead of inline steps in PyInstaller, AppImage, Snap, and Flatpak workflows (fixes
  failures on Windows runners where `xargs` is unavailable).
- CodeQL workflow now filters by language-specific file extensions (`.py`/`.pyi` for Python,
  `.ts`/`.tsx`/`.js`/`.jsx` for TypeScript, C/C++ extensions for C/C++ and Xcode/Swift projects),
  so it only runs when relevant source files change. When `actions` is in the CodeQL languages
  array, workflow YAML files are also included in the path filters.
- `python_deps`, `using_django`, and `using_drf` in `defaults.libsonnet` are now guarded by
  `project_type == 'python'`, skipping unnecessary PyPI version lookups for non-Python project types.
- Coveralls steps in generated tests workflows now skip pull request events.
- Post-processing now sets `COREPACK_ENABLE_DOWNLOAD_PROMPT=0` in the environment for yarn
  subprocess calls, preventing Corepack from prompting interactively.
- `_setup_github_session` now catches `keyring.errors.NoKeyringError` and logs a warning instead of
  crashing, so environments without a keyring backend no longer produce a traceback.
- Vcpkg setup in the PyInstaller workflow template now appends to `PKG_CONFIG_PATH`,
  `CMAKE_PREFIX_PATH`, `LIB`, and `INCLUDE` environment variables instead of overriding them,
  preserving existing values from Visual Studio and other tools.
- PyInstaller workflow template now excludes `windows-11-arm` from the build matrix when `niquests`
  is a main dependency, since niquests' dependency qh3 does not provide a non-free-threaded wheel
  for Windows ARM64.
- MacOS binaries are now signed before testing in PyInstaller workflow.

## [0.0.1] - 2026-03-24

First version.

[unreleased]: https://github.com/Tatsh/wiswa/compare/v0.7.0...HEAD
[0.7.0]: https://github.com/Tatsh/wiswa/compare/v0.6.2...v0.7.0
[0.6.2]: https://github.com/Tatsh/wiswa/compare/v0.6.1...v0.6.2
[0.6.1]: https://github.com/Tatsh/wiswa/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/Tatsh/wiswa/compare/v0.5.2...v0.6.0
[0.5.2]: https://github.com/Tatsh/wiswa/compare/v0.5.1...v0.5.2
[0.5.1]: https://github.com/Tatsh/wiswa/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/Tatsh/wiswa/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/Tatsh/wiswa/compare/v0.3.5...v0.4.0
[0.3.5]: https://github.com/Tatsh/wiswa/compare/v0.3.4...v0.3.5
[0.3.4]: https://github.com/Tatsh/wiswa/compare/v0.3.3...v0.3.4
[0.3.3]: https://github.com/Tatsh/wiswa/compare/v0.3.2...v0.3.3
[0.3.2]: https://github.com/Tatsh/wiswa/compare/v0.3.1...v0.3.2
[0.3.1]: https://github.com/Tatsh/wiswa/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/Tatsh/wiswa/compare/v0.2.3...v0.3.0
[0.2.3]: https://github.com/Tatsh/wiswa/compare/v0.2.2...v0.2.3
[0.2.2]: https://github.com/Tatsh/wiswa/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/Tatsh/wiswa/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/Tatsh/wiswa/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Tatsh/wiswa/compare/v0.0.1...v0.1.0
[0.0.1]: https://github.com/Tatsh/wiswa/releases/tag/v0.0.1
