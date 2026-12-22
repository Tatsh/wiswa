local package = import 'defaults/package.libsonnet';
local pre_commit_configs = {
  cff: [import 'defaults/pre-commit-config/cff.libsonnet'],
  github: [import 'defaults/pre-commit-config/github.libsonnet'],
  zizmor: [import 'defaults/pre-commit-config/zizmor.libsonnet'],
};
local python_deps = import 'defaults/python-deps.libsonnet';
local vscode_settings = import 'defaults/vscode/settings.libsonnet';
local utils = import 'utils.libsonnet';
local gitlab_opinionated = import 'defaults/gitlab.libsonnet';

/**
 * @brief Default settings for project generation.
 * @file defaults.libsonnet
 * @namespace defaults
 */
{
  local default_deps = python_deps(
    self.want_main,
    self.want_yapf,
    self.stubs_only,
    self.project_name,
    self.want_coveralls,
    self.want_sqlfluff,
    self.want_ty,
    self.supported_python_versions[0],
    'tomlkit' in self.python_deps.main,
  ),
  local is_uv = self.package_manager == 'uv' || self.project_type == 'docs-only',
  // The package.json schema check applies to every host, the GitHub Actions checks only to GitHub.
  local github = [
    pre_commit_configs.github[0] {
      hooks: [x for x in super.hooks if settings.using_github || x.id == 'check-jsonschema'],
    },
  ],
  local zizmor = if settings.want_zizmor then pre_commit_configs.zizmor else [],
  local cff = if settings.want_cff then pre_commit_configs.cff else [],
  local local_hooks = import 'defaults/pre-commit-config/local.libsonnet',
  local cspell_hooks = if settings.cspell_pre_commit_hook then [import 'defaults/pre-commit-config/cspell.libsonnet'] else [],
  local rtd = import 'defaults/readthedocs.libsonnet',
  local settings = self,
  local _publish_registry = if std.objectHas(self.package_json, 'publishConfig') &&
                               std.objectHas(self.package_json.publishConfig, 'registry') then
    self.package_json.publishConfig.registry
  else
    '',
  local _custom_npm_registry = _publish_registry != '' &&
                               !std.startsWith(_publish_registry, 'https://registry.npmjs.org'),

  /** @brief Package manager. Valid values: poetry, uv. */
  package_manager: 'uv',
  /**
   * @brief Custom package index sources.
   *
   * Each entry is an object with ``name``, ``url``, optional ``priority``, and optional
   * ``publish-url`` (uv only: upload endpoint for ``uv publish``, distinct from the PEP 503
   * ``url``). The snake_case alias ``publish_url`` is accepted and emitted as ``publish-url`` in
   * ``pyproject.toml``.
   * Translated to ``[[tool.poetry.source]]`` for Poetry or ``[[tool.uv.index]]`` for uv.
   * Entries without a ``url`` (e.g. ``{name: 'PyPI', priority: 'primary'}``) are kept for
   * Poetry but omitted for uv.
   * @var object[]
   */
  package_sources: [],
  /**
   * @brief Project type: python, typescript, xcode, c, c++, docs-only, or generic.
   *
   * A docs-only project is a reStructuredText Sphinx site managed with uv as a non-package
   * project (`docs_pyproject`). Code in a docs-only project is illustrative and is not packaged.
   */
  project_type: 'python',
  /**
   * @brief Yarn version to use.
   * @var string
   */
  yarn_version: utils.latestYarnVersion(),
  /** @brief License. */
  license: 'MIT',
  /** @brief Version. */
  version: '0.0.0',
  /** @brief If the project should not ignore the `/dist/` directory. */
  keep_dist: false,
  /**
   * @brief If the project is published on PyPI.
   * @var boolean
   */
  using_pypi: self.project_type == 'python',
  /**
   * @brief Configuration for exporting requirements from the lock file.
   *
   * When ``enabled`` is true, a pre-commit hook is added (local ``uv export``
   * for uv, ``poetry-plugin-export`` for Poetry) and the export runs during
   * post-processing. All fields map directly to ``uv export`` flags;
   * Poetry-only equivalents are translated automatically.
   */
  export_requirements: {
    /** @brief Whether to run the export step and add a pre-commit hook. */
    enabled: false,
    /** @brief Output format (``requirements.txt``, ``pylock.toml``, ``cyclonedx1.5``). */
    format: 'requirements.txt',
    /** @brief Path to write the exported file. Derived from ``format`` when not overridden. */
    output_filename: if self.format == 'pylock.toml' then 'pylock.toml'
    else if self.format == 'cyclonedx1.5' then 'cyclonedx.json'
    else 'requirements.txt',
    /** @brief Include all optional dependencies. */
    all_extras: false,
    /** @brief Include dependencies from all dependency groups. */
    all_groups: false,
    /** @brief Export the entire workspace. */
    all_packages: false,
    /** @brief Include optional dependencies from these extra names. */
    extra: [],
    /** @brief Do not update the lock file before exporting. */
    frozen: false,
    /** @brief Include dependencies from these dependency groups. */
    group: [],
    /** @brief Assert that the lock file will remain unchanged. */
    locked: false,
    /** @brief Exclude comment annotations indicating the source of each package. */
    no_annotate: false,
    /** @brief Ignore the default dependency groups. */
    no_default_groups: false,
    /** @brief Disable the development dependency group. */
    no_dev: false,
    /** @brief Export editable dependencies as non-editable. */
    no_editable: false,
    /** @brief Do not include local path dependencies. */
    no_emit_local: false,
    /** @brief Do not emit these packages. */
    no_emit_package: [],
    /** @brief Do not emit the current project. */
    no_emit_project: true,
    /** @brief Do not emit any workspace members. */
    no_emit_workspace: false,
    /** @brief Exclude these optional dependencies when ``all_extras`` is set. */
    no_extra: [],
    /** @brief Disable these dependency groups. */
    no_group: [],
    /** @brief Omit hashes in the generated output. */
    no_hashes: false,
    /** @brief Exclude the comment header. */
    no_header: false,
    /** @brief Only include the development dependency group. */
    only_dev: false,
    /** @brief Only include dependencies from these groups. */
    only_group: [],
    /** @brief Export dependencies for these specific workspace packages. */
    package: [],
    /** @brief Prune these packages from the dependency tree. */
    prune: [],
    /** @brief Export dependencies for a PEP 723 script instead of the project. */
    script: '',
    /** @brief Include hashes (default true; set to false to pass --no-hashes). */
    with_hashes: true,
  },
  /** @brief Backward-compatible alias for ``export_requirements.enabled``. */
  saves_requirements_txt: self.export_requirements.enabled,
  /** @brief If the project is private (not published). */
  private: false,
  /**
   * @brief Supported platforms for the project, "all", string, or an array of strings.
   *
   * Values: "windows", "linux", "macos", "ios", "all".
   */
  supported_platforms: 'all',

  /**
   * @brief GitHub username (``gh`` when logged in, else owner from ``remote.origin`` in
   * ``.git/config``, else ``unknown``).
   */
  github_username: utils.githubCliUsername(),
  /**
   * @brief Project name on GitHub.
   * @var string
   */
  github_project_name: std.strReplace(std.strReplace(self.project_name, '@', ''), '/', '-'),
  /** @brief Default Git branch name (on the hosting provider). */
  default_branch: 'master',
  /**
   * @brief HTML repository URI of the hosting provider. Set to an empty string for a project with
   *     no remote repository; repository links are then omitted.
   * @var URL
   */
  repository_uri: utils.gitHubRepositoryUri(self.github.username, self.github_project_name),
  /**
   * @brief Documentation URI.
   * @var URL
   */
  documentation_uri: utils.readTheDocsUri(self.github_project_name),
  /**
   * @brief Directory name (generally what `git` would clone to without a specified output
   * directory).
   * @var string
   */
  directory_name: std.strReplace(std.strReplace(self.project_name, '@', ''), '/', '-'),
  /**
   * @brief Homepage URI. Defaults to GitHub Pages when hosted on GitHub, otherwise empty (omitted).
   * @var URL
   */
  homepage: if self.using_github then self.github.pages_uri else '',
  /**
   * These keywords are used to set the `keywords` field in `pyproject.toml` and the `keywords`
   * field in `package.json`. They are also used to set the keywords for a project on GitHub.
   * @brief Project keywords.
   * @var string[]
   */
  keywords: [],
  /** @brief Project description. */
  description: 'No description.',
  /**
   * @brief Array of modules (Python packages) in the project.
   * @var string[]
   */
  modules: [self.primary_module_qualified],
  /** @brief PyInstaller configuration. */
  pyinstaller: {
    /**
     * @brief Extra arguments to PyInstaller. Arguments will not be escaped.
     * @var string[]
     */
    extra_args: [],
    /**
     * @brief Array of script names to exclude from macOS.
     * @var string[]
     */
    macos_exclusions: [],
    /**
     * @brief Array of script names to exclude from Windows.
     * @var string[]
     */
    windows_exclusions: [],
    /**
     * @brief If non-empty, only build these script names (overrides exclusions).
     * @var string[]
     */
    include_only: [],
    /**
     * @brief Packages to pass as `--collect-data` arguments.
     * @var string[]
     */
    collect_data: [],
    /**
     * @brief Packages to pass as `--collect-submodules` arguments.
     * @var string[]
     */
    collect_submodules: [],
    /**
     * @brief Packages to pass as `--copy-metadata` arguments.
     * @var string[]
     */
    copy_metadata: [],
    /**
     * @brief Modules to pass as `--hidden-import` arguments.
     * @var string[]
     */
    hidden_imports: ['colorlog'],
    /**
     * @brief Extra test commands to run on each built binary (e.g. subcommands).
     *
     * Each entry is appended after the binary path. For example, `['add-cdda-times --help']`
     * produces `./dist/binary add-cdda-times --help` in addition to the default `--help` test.
     * @var string[]
     */
    test_commands: [],
    /**
     * @brief Extra arguments to `uv sync` or `poetry install`.
     * @var string[]
     */
    uv_sync_args: [],
    /** @brief vcpkg configuration for building native dependencies. */
    vcpkg: {
      /** @brief Whether vcpkg setup steps are generated. */
      enabled: false,
      /**
       * @brief Dictionary of matrix.os values to vcpkg target configurations.
       *
       * Each value is an object with `triplet` (string) and `packages` (string[]).
       */
      targets: {},
    },
  },
  /** @brief AppImage configuration (for Python only). */
  appimage: {
    /**
     * @brief Array of script names to exclude from Linux.
     * @var string[]
     */
    exclusions: [],
    /**
     * @brief If non-empty, only build these script names (overrides exclusions).
     * @var string[]
     */
    include_only: [],
    /** @brief Dictionary of script names to icon URIs. */
    icons: {},
    /**
     * @brief Array of AppImage categories.
     * @var string[]
     * @sa https://specifications.freedesktop.org/menu-spec/latest/apa.html for valid values.
     */
    categories: ['Utility'],
    /** @brief Python version to use for the AppImage. */
    python_version: '3.13',
    /** @brief If the application is a terminal application. */
    terminal: true,
    /**
     * @brief Extra test commands to run on each built binary (e.g. subcommands).
     * @var string[]
     */
    test_commands: [],
    /**
     * @brief Extra arguments to `uv sync` or `poetry install`.
     * @var string[]
     */
    uv_sync_args: [],
    /**
     * @brief Regex filter for `uv export` output to add optional deps to requirements.txt.
     *
     * If non-empty, runs `uv export | grep -E '<filter>'` and appends matches.
     */
    requirements_filter: '',
    /**
     * @brief Environment the AppImage is built in, as a dictionary of names to values.
     *
     * python-appimage hands each line of its requirements.txt to pip as one argument, so pip
     * options cannot be written there. PIP_EXTRA_INDEX_URL belongs here instead, which is what a
     * project needs when the wheels PyPI serves are too large to package, as with the CUDA
     * runtime that comes with torch.
     */
    build_env: {},
  },
  /**
   * @brief If the project should upload coverage to Coveralls.
   * @var boolean
   */
  want_coveralls: self.using_github && !self.stubs_only && !self.private,
  /** @brief If the cspell pre-commit hook should be included. */
  cspell_pre_commit_hook: true,
  /** @brief If the project will use SQLFluff. */
  want_sqlfluff: false,
  /**
   * @brief If Pyright should run in QA, ship as an npm dev dependency, and expose a ``yarn pyright``
   *     script.
   */
  want_pyright: true,
  /**
   * @brief If Astral ``ty`` should run in QA, and ship as a dev dependency.
   */
  want_ty: true,
  /** @brief If the project will publish to WinGet using GitHub Actions (C/C++ only). */
  want_winget: true,
  /**
   * @brief If the project should open pull requests against ``msys2/MINGW-packages`` to update its
   *     ``mingw-w64-{name}`` PKGBUILD on every published GitHub release (C/C++ only). Off by
   *     default; only meaningful when an upstream MSYS2 package already exists for this project.
   */
  want_msys2: false,

  /**
   * @brief Social media configuration (for badges).
   *
   * If a URI is provided, a badge will be generated for it. For GitHub and Mastodon, the username
   * is sufficient to generate the URI.
   */
  social: {
    /** @brief Bluesky username. */
    bsky: '',
    /** @brief Mastodon configuration. */
    mastodon: {
      /** @brief Mastodon account ID. */
      id: '',
      /** @brief Mastodon instance domain. */
      domain: 'hostux.social',
    },
    /** @brief YouTube configuration. */
    youtube: {
      /** @brief YouTube channel name displayed in badge. */
      text: 'YouTube',
      /** @brief YouTube channel URI. */
      uri: '',
    },
    /** @brief Patreon username. */
    patreon: '',
    /** @brief Cash App $Cashtag. */
    cashapp: '',
    /** @brief Slashdot username. */
    slashdot: '',
    /** @brief Calendly configuration. */
    calendly: {
      /** @brief Calendly username displayed in badge. */
      text: 'Calendly',
      /** @brief Calendly URI. */
      uri: '',
    },
    /** @brief Buy Me a Coffee username. */
    buymeacoffee: '',
    /** @brief Libera Chat IRC nick. */
    libera_irc: '',
    /**
     * @brief Array of custom badges (Markdown strings).
     * @var string[]
     */
    custom_badges: [],
  },
  /**
   * @brief Array of custom project badges displayed before the social section.
   *
   * Each entry is an object with the following keys:
   * - `anchor` (string): Markdown anchor text, e.g. `[![alt](image_url)]`.
   * - `href` (string): Link target URL.
   * - `priority` (int): Sort key (default 0). Lower values appear first.
   *
   * @var { anchor: string, href: string, priority: int }[]
   */
  custom_project_badges: [],

  // General settings
  /**
   * @brief Code owners for the project.
   *
   * Dictionary of string to string. The value is usually the GitHub or GitLab username but this is
   * host-dependent.
   */
  codeowners: {
    '*': '@%s' % settings.github_username,
  },
  /** @brief Supported versions for the security policy (table in `SECURITY.md`). */
  security_policy_supported_versions: { '0.0.x': ':white_check_mark:' },
  /** @brief Additional text to add to the end of `SECURITY.md`. */
  security_addendum: '',
  /**
   * @brief If the project uses Django.
   * @var boolean
   */
  using_django: self.project_type == 'python' && 'django' in self.python_deps.main,
  /**
   * @brief If the project uses Django REST Framework.
   * @var boolean
   */
  using_drf: self.project_type == 'python' && 'djangorestframework' in self.python_deps.main,
  /**
   * @brief If the project is hosted on GitHub.
   * @var boolean
   */
  using_github: std.member(self.repository_uri, 'github.com'),
  /**
   * @brief If the project is hosted on GitLab.
   * @details True when the repository host looks like GitLab (for example ``gitlab.com`` or
   *     ``gitlab.example.com``). For other hosts running GitLab, set ``using_gitlab: true`` in
   *     ``.wiswa.jsonnet``.
   * @var boolean
   */
  using_gitlab:
    local host = utils.repositoryUriHost(self.repository_uri);
    !self.using_github && (
      host == 'gitlab.com' ||
      (std.length(host) > 0 && std.length(std.findSubstr('gitlab', host)) > 0)
    ),
  /** @brief GitLab CI configuration object; manifest as `.gitlab-ci.yml` when non-empty. */
  gitlab_ci: {},
  /**
   * @brief HTTPS URI of a GitLab repository to mirror this GitHub repository to.
   * @details Example: ``https://gitlab.com/group/project.git``. When non-empty and the project is
   *     hosted on GitHub, Wiswa emits ``.github/workflows/sync-to-gitlab.yml`` which clones the
   *     GitHub repository with ``--mirror`` and pushes to this URI on every push, on a schedule,
   *     and on demand. The workflow expects a ``GITLAB_TOKEN`` repository secret containing a
   *     GitLab personal access token with ``write_repository`` scope.
   * @var string
   */
  gitlab_mirror_uri: '',
  /**
   * @brief If the project should include a workflow mirroring this GitHub repository to GitLab.
   * @details Defaults to true whenever ``gitlab_mirror_uri`` is set and the project is hosted on
   *     GitHub.
   * @var boolean
   */
  want_gitlab_mirror: self.using_github && self.gitlab_mirror_uri != '',
  /**
   * @brief GitLab remote project API tables (defaults in ``defaults/gitlab.libsonnet``).
   * @details Override with ``gitlab+: { project_settings+: { ... }, ... }`` in ``.wiswa.jsonnet``.
   */
  gitlab: gitlab_opinionated,
  /** @brief If the project hosts documentation on ReadTheDocs. */
  using_readthedocs: true,
  /** @brief If the project consists of only Python typing stubs. */
  stubs_only: false,
  /** @brief If the project should have a `CITATION.cff` file. */
  want_cff: true,
  /**
   * @brief If the generated ``package.json`` should include a ``_wiswa`` block recording
   *     ``commandLine``, ``lastRun``, and ``version`` after every successful run.
   * @var boolean
   */
  wiswa_tag: true,
  /**
   * @brief If the project should include ``AGENTS.md``, ``CLAUDE.md``, and the ``.claude/`` tree.
   * @var boolean
   */
  want_ai: true,
  /**
   * @brief If user-level ``defaults.jsonnet`` is merged with project settings.
   * @details Wiswa reads a ``uses_user_defaults: true`` literal only from ``.wiswa.jsonnet`` to
   *     enable merging; the flag cannot be enabled from user ``defaults.jsonnet`` alone.
   * @var boolean
   */
  uses_user_defaults: false,
  /** @brief JSON object written to ``.claude/settings.json`` when ``want_ai`` is true. */
  claude_settings_local: {
    /**
     * @brief Environment variables injected into every Claude Code subprocess.
     * @details Redirect tool caches into ``.wiswa-ci/cache/`` so writes land inside the repo
     * (already sandbox-writable and gitignored) instead of under ``~/.cache``. Eliminates
     * sandbox-bypass prompts when running ``yarn qa`` and similar.
     */
    env: {
      /** @brief mypy cache directory. */
      MYPY_CACHE_DIR: '.wiswa-ci/cache/mypy',
      /** @brief Ruff cache directory. */
      RUFF_CACHE_DIR: '.wiswa-ci/cache/ruff',
      /** @brief uv cache directory. */
      UV_CACHE_DIR: '.wiswa-ci/cache/uv',
      /** @brief Yarn Berry global cache directory. */
      YARN_CACHE_FOLDER: '.wiswa-ci/cache/yarn',
    },
    /** @brief Permissions dictionary. */
    permissions: {
      /**
       * @brief Allowed commands.
       * @var string[]
       */
      allow: std.set((if settings.using_github then [
                        'Bash(gh api *)',
                        'Bash(gh release edit *)',
                        'Bash(gh release list *)',
                        'Bash(gh release view *)',
                      ] else []) + (
                       if settings.using_gitlab then ['Bash(glab api *)'] else []
                     ) + [
                       'Bash(git commit -S -s -F *)',
                       'Bash(git commit -S -s -m *)',
                       'Bash(git rev-parse *)',
                       'Bash(git tag -s * -m *)',
                       'Bash(mkdir --parents .wiswa-ci)',
                       'Bash(mkdir -p .wiswa-ci)',
                       'Bash(mkdir .wiswa-ci)',
                       'Bash(mktemp *)',
                     ] + (if settings.project_type == 'python' then (
                            if settings.package_manager == 'uv' then [
                                                                       'Bash(uv add *)',
                                                                       'Bash(uv audit *)',
                                                                       'Bash(uv cache *)',
                                                                       'Bash(uv export *)',
                                                                       'Bash(uv lock)',
                                                                       'Bash(uv lock *)',
                                                                       'Bash(uv pip *)',
                                                                       'Bash(uv remove *)',
                                                                       'Bash(uv run cz bump *)',
                                                                       'Bash(uv run mypy *)',
                                                                       'Bash(uv run pre-commit run -a)',
                                                                       'Bash(uv run pytest *)',
                                                                       'Bash(uv run python *)',
                                                                       'Bash(uv run ruff *)',
                                                                       'Bash(uv run sphinx-build *)',
                                                                       'Bash(uv run wiswa *)',
                                                                       'Bash(uv run yapf *)',
                                                                     ] + (if settings.want_pyright then ['Bash(uv run yarn pyright *)'] else [])
                                                                     + (if settings.want_ty then ['Bash(uv run ty *)'] else []) + [
                              'Bash(uv sync *)',
                              'Bash(uv tree *)',
                              'Bash(uv venv *)',
                              'Bash(uv version *)',
                            ] else [
                                     'Bash(poetry about *)',
                                     'Bash(poetry add *)',
                                     'Bash(poetry cache *)',
                                     'Bash(poetry check *)',
                                     'Bash(poetry debug *)',
                                     'Bash(poetry env *)',
                                     'Bash(poetry export *)',
                                     'Bash(poetry help *)',
                                     'Bash(poetry install *)',
                                     'Bash(poetry list *)',
                                     'Bash(poetry lock *)',
                                     'Bash(poetry remove *)',
                                     'Bash(poetry run cz bump *)',
                                     'Bash(poetry run mypy *)',
                                     'Bash(poetry run pre-commit run -a)',
                                     'Bash(poetry run pytest *)',
                                     'Bash(poetry run python *)',
                                     'Bash(poetry run ruff *)',
                                     'Bash(poetry run sphinx-build *)',
                                     'Bash(poetry run wiswa *)',
                                     'Bash(poetry run yapf *)',
                                   ] + (if settings.want_pyright then ['Bash(poetry run yarn pyright *)'] else [])
                                   + (if settings.want_ty then ['Bash(poetry run ty *)'] else []) + [
                              'Bash(poetry search *)',
                              'Bash(poetry show *)',
                              'Bash(poetry sync *)',
                              'Bash(poetry up *)',
                              'Bash(poetry update *)',
                              'Bash(poetry version *)',
                            ]
                          ) + [
                            'Bash(yarn mypy *)',
                          ] + (
                            if settings.want_pyright then ['Bash(yarn pyright *)'] else []
                          ) + [
                            'Bash(yarn ruff *)',
                            'Bash(yarn ruff:fix *)',
                            'Bash(yarn test *)',
                            'Bash(yarn test:cov *)',
                            'WebFetch(domain:files.pythonhosted.org)',
                            'WebFetch(domain:pypi.org)',
                            'WebFetch(domain:readthedocs.io)',
                          ] else []) + [
                       'Bash(yarn check-formatting *)',
                       'Bash(yarn check-spelling *)',
                       'Bash(yarn cspell *)',
                       'Bash(yarn dict:update *)',
                       'Bash(yarn format *)',
                       'Bash(yarn gen-docs *)',
                       'Bash(yarn gen-manpage)',
                       'Bash(yarn gen-manpage *)',
                       'Bash(yarn markdownlint-cli2 *)',
                       'Bash(yarn prettier *)',
                       'Bash(yarn qa *)',
                       'Bash(yarn regen *)',
                       'Edit(/.vscode/dictionary.txt)',
                       'Edit(/.wiswa-ci/**)',
                       'Read(/.vscode/dictionary.txt)',
                       'Read(/.wiswa-ci/**)',
                       'Update(/.vscode/dictionary.txt)',
                       'WebFetch(domain:npmjs.com)',
                     ] + (if settings.project_type == 'c' || settings.project_type == 'c++' then [
                            'Bash(cmake *)',
                            'Bash(clang-format *)',
                            'Bash(vcpkg *)',
                          ] else []) +
                     (if settings.using_github then ['WebFetch(domain:api.github.com)'] else []) +
                     (if settings.using_gitlab && std.length(utils.repositoryUriHost(settings.repository_uri)) > 0
                      then ['WebFetch(domain:%s)' % utils.repositoryUriHost(settings.repository_uri)]
                      else [])),
    },
  },
  /**
   * @brief If the project should have a CodeQL configuration.
   * @var boolean
   */
  want_codeql: self.using_github && !self.private,
  /**
   * @brief If the project should run the zizmor GitHub Actions security linter via pre-commit.
   * @var boolean
   */
  want_zizmor: self.using_github,
  /** @brief If Git commits and tags should be GPG-signed. */
  want_gpg: true,
  /** @brief If the project will generate documentation. */
  want_docs: true,
  /**
   * @brief If Sphinx runs should treat warnings as errors (``yarn gen-docs``, ``yarn gen-manpage``,
   *     and ReadTheDocs ``sphinx.fail_on_warning``).
   * @var boolean
   */
  sphinx_fail_on_warning: true,
  /** @brief If ``yarn.lock`` should be deleted before running Yarn during post-processing. */
  regenerate_yarn_lock: true,
  /** @brief If the project should have a main module (for CLI). */
  want_main: false,
  /** @brief If the project has multiple entry points (CLI commands). */
  has_multiple_entry_points: false,
  /**
   * @brief If the project will have manual pages.
   * @var boolean
   */
  want_man: self.want_main,
  /**
   * @brief If the project will generate an AppImage workflow.
   *
   * Defaults to ``true`` for projects with at least one entry point on Linux. The workflow is
   * suppressed when every declared ``[project.scripts]`` entry is covered by
   * :py:attr:`appimage.exclusions`, or when :py:attr:`appimage.include_only` is non-empty but
   * does not match a declared script.
   * @var boolean
   */
  want_appimage:
    local appimage_scripts = std.objectFields(self.pyproject.project.scripts);
    local appimage_include_only = std.set(self.appimage.include_only);
    local appimage_script_set = std.set(appimage_scripts);
    local appimage_has_work =
      if std.length(appimage_scripts) == 0 then
        false
      else if std.length(self.appimage.include_only) > 0 then
        std.length(std.setInter(appimage_include_only, appimage_script_set)) > 0
      else
        std.length(std.setDiff(appimage_script_set, std.set(self.appimage.exclusions))) > 0;
    (self.want_main || self.has_multiple_entry_points) &&
    utils.supportsPlatform(self.supported_platforms, 'linux') &&
    appimage_has_work,
  /**
   * @brief If the project will generate a PyInstaller workflow.
   *
   * Defaults to ``true`` for Python projects with at least one entry point that targets Windows
   * or macOS. The workflow is suppressed when every declared ``[project.scripts]`` entry is
   * covered by both :py:attr:`pyinstaller.windows_exclusions` and
   * :py:attr:`pyinstaller.macos_exclusions` for every supported platform, or when
   * :py:attr:`pyinstaller.include_only` is non-empty but does not match a declared script.
   * @var boolean
   */
  want_pyinstaller:
    local pyi_scripts = std.objectFields(self.pyproject.project.scripts);
    local pyi_script_set = std.set(pyi_scripts);
    local pyi_include_only = std.set(self.pyinstaller.include_only);
    local sp = self.supported_platforms;
    local windows_supported = utils.supportsPlatform(sp, 'windows');
    local macos_supported = utils.supportsPlatform(sp, 'macos');
    local pyi_include_match = std.length(std.setInter(pyi_include_only, pyi_script_set)) > 0;
    local pyi_win_survivors =
      windows_supported &&
      std.length(std.setDiff(pyi_script_set, std.set(self.pyinstaller.windows_exclusions))) > 0;
    local pyi_mac_survivors =
      macos_supported &&
      std.length(std.setDiff(pyi_script_set, std.set(self.pyinstaller.macos_exclusions))) > 0;
    local pyi_has_work =
      if std.length(pyi_scripts) == 0 then
        false
      else if std.length(self.pyinstaller.include_only) > 0 then
        pyi_include_match
      else
        pyi_win_survivors || pyi_mac_survivors;
    (self.want_main || self.has_multiple_entry_points) &&
    (windows_supported || macos_supported) &&
    pyi_has_work,
  /**
   * @brief If the project will have a Snapcraft configuration.
   * @var boolean
   */
  want_snap: self.project_type != 'xcode' && self.want_main && !self.private,
  /**
   * @brief If the project will have a Flatpak configuration.
   * @var boolean
   */
  want_flatpak: self.project_type != 'xcode' && self.want_main && !self.private && self.publishing.flathub != '',
  /**
   * @brief If the project will have tests.
   * @var boolean
   */
  want_tests: !self.stubs_only && self.project_type != 'docs-only',
  /**
   * @brief If the project will use YAPF for formatting.
   *
   * YAPF only supports up to Python 3.11 as of the time of writing, so this is only true if the
   * project supports Python 3.10 or 3.11 (3.10 only when a project sets it explicitly).
   * @var boolean
   */
  want_yapf: std.contains(self.supported_python_versions, '3.10') ||
             std.contains(self.supported_python_versions, '3.11'),
  /**
   * @brief Copyright year of the project.
   *
   * The default setting requires that a native callback `year()` be registered.
   *
   * @var int
   */
  year: utils.year(),

  /** @brief Line width for code formatting. */
  line_width: 100,
  /**
   * @brief Node-engine constraint for generated `package.json` and the `engines.node` field.
   *
   * Written into `package_json.engines.node`, and also consulted by
   * `utils.latestNpmPackageVersion*` to filter out candidate npm releases whose own
   * `engines.node` requires a newer Node major. Defaults to an empty string so no Node-engine
   * filtering is applied unless a project explicitly opts in.
   */
  node_engine: '',
  /**
   * @brief List of npm package names whose `latestNpmPackageVersion` lookups bypass the
   * `yarnrc.npmMinimalAgeGate` cutoff. Use this to pin to a freshly published release of a
   * trusted package (for example, an own-org dependency you just released and need to consume
   * before the gate window elapses).
   * @var string[]
   */
  npm_age_gate_exclude_packages: [],
  /** @brief Depth of the Python package index (for Pyright and Pylance). */
  python_package_index_depth: 100,

  /** @brief Tab size for C/C++ files. */
  c_cpp_tab_size: 4,
  /** @brief Tab size for Python files. */
  python_tab_size: 4,
  /** @brief Tab size for reStructuredText files. */
  rst_tab_size: 3,
  /** @brief Tab size for shell scripts. */
  shell_tab_size: 4,
  /** @brief Default tab size. */
  tab_size: 2,

  /**
   * @brief Array of authors.
   * @sa [What is a CITATION.cff file?](https://citation-file-format.github.io/#/what-is-a-citation-cff-file)
   * @var object[]
   *
   * <dl class="section default-value">
   * <dt>Structure</dt>
   * <dd>
   * @code
   * [
   *   {
   *     'family-names': string; // Usually a last name.
   *     'given-names':  string; // Usually a first name.
   *     email: string;
   *     name?: string; // This field is optional and will be generated if not provided.
   *   },
   *   ...
   * ]
   * @endcode
   * </dd>
   * </dl>
   */
  authors: [
    {
      'family-names': 'Not',
      'given-names': 'Filled In',
      email: 'not-filled-in@email.com',
      name: '%s %s' % [self['given-names'], self['family-names']],
    },
  ],
  /** @brief The cspell language setting, derived from `package_json.cspell.language`. */
  cspell_language: self.package_json.cspell.language,
  /** @brief Project name. */
  project_name: 'not-a-project-name',
  /**
   * @brief Project name on PyPI.
   * @var string
   */
  pypi_project_name: self.project_name,
  /**
   * @brief Repository name (on any hosting provider).
   * @var string
   */
  repository_name: std.strReplace(std.strReplace(self.project_name, '@', ''), '/', '-'),
  /**
   * @brief Array of shared ignore patterns.
   * @var string[]
   */
  shared_ignore: import 'defaults/shared-ignore.libsonnet',
  /**
   * @brief Pre-commit configuration.
   *
   * <h3>Structure</h3>
   *
   * ```csharp
   * {
   *   default_install_hook_types: string[];
   *   repos: {
   *     hooks: {
   *       id: string;
   *       name: string;
   *     }[];
   *     repo: string;
   *     rev?: string;
   *   }[];
   * }
   * ```
   */
  pre_commit_config: {
    /**
     * @brief Array of default pre-commit hook types to install.
     * @var string[]
     */
    default_install_hook_types: [
      'pre-commit',
      'pre-push',
      'post-checkout',
      'post-merge',
    ],
    local ruff_precommit = [(import 'defaults/pre-commit-config/ruff.libsonnet')(settings)],
    local yapf_precommit = if settings.want_yapf then
      [import 'defaults/pre-commit-config/yapf.libsonnet']
    else [],
    local poetry_plugin_export = if settings.project_type == 'python' && settings.export_requirements.enabled && !is_uv then
      [(import 'defaults/pre-commit-config/poetry-plugin-export.libsonnet').get(settings)]
    else [],
    local pkg_mgr_hooks = if is_uv then [import 'defaults/pre-commit-config/uv.libsonnet']
    else [import 'defaults/pre-commit-config/poetry.libsonnet'],
    local precommit_python_repos = if settings.project_type == 'python' then
      pkg_mgr_hooks + poetry_plugin_export + ruff_precommit + yapf_precommit
    else if settings.project_type == 'docs-only' then pkg_mgr_hooks else [],
    local precommit_c_cpp_repos = if settings.project_type == 'c' || settings.project_type == 'c++' then [
      import 'defaults/pre-commit-config/clang-format.libsonnet',
    ] else [],
    /**
     * @brief Array of pre-commit repositories.
     * @var object[]
     *
     * <h3>Structure</h3>
     *
     * ```csharp
     * {
     *   hooks: {
     *     id: string;
     *     name: string;
     *   }[];
     *   repo: string;
     *   rev?: string;
     * }[];
     * ```
     */
    repos: [(import 'defaults/pre-commit-config/main.libsonnet').get(settings)] +
           precommit_python_repos + precommit_c_cpp_repos + github + zizmor + cff + [local_hooks.get(settings)] + cspell_hooks,
  } + (if !settings.private then {
         ci: {
           // pre-commit.ci cannot turn autoupdate off or delay it. Dependabot updates the hooks
           // after a cooldown instead.
           autoupdate_schedule: 'quarterly',
           skip: [
             'check-jsonschema',
           ] + (if settings.cspell_pre_commit_hook then ['cspell'] else []) + [
             'detect-aws-credentials',
           ] + (if settings.force_eslint then ['fix-eslint'] else []) + [
             'fix-formatting-markdown',
             'fix-formatting-prettier',
             'yarn-check-lock',
           ],
         },
       } else {}),
  /** @brief Visual Studio Code configuration. */
  vscode: {
    /** @brief C/C++ configuration for Visual Studio Code. */
    c_cpp: import 'defaults/vscode/c_cpp_properties.libsonnet',
    /** @brief Array of VS Code extensions. */
    extensions: (import 'defaults/vscode/extensions.libsonnet').get(settings),
    /** @brief VS Code launch configuration. */
    launch: (import 'defaults/vscode/launch.libsonnet').get(settings),
    /** @brief VS Code settings. */
    settings: vscode_settings.get(settings),
  },
  /** @brief ReadTheDocs configuration. */
  readthedocs: rtd {
    build+: {
      jobs+: {
        post_install: if is_uv then [
          'pip install uv',
          'UV_PROJECT_ENVIRONMENT="$READTHEDOCS_VIRTUALENV_PATH" uv sync --group docs --inexact --all-extras --no-dev',
        ] else rtd.build.jobs.post_install,
      },
      tools+: {
        python: settings.supported_python_versions[std.length(settings.supported_python_versions) - 1],
      },
    },
    sphinx+: {
      fail_on_warning: settings.sphinx_fail_on_warning,
    },
  },

  /** @brief GitHub settings. */
  github: {
    /** @brief CodeQL configuration. */
    codeql: {
      /** @brief Array of languages for CodeQL analysis. */
      languages: (if settings.stubs_only then ['actions']
                  else if settings.project_type == 'python' then ['python', 'actions']
                  else if settings.project_type == 'typescript' then ['javascript-typescript', 'actions']
                  else if settings.project_type == 'c' || settings.project_type == 'c++' then ['c-cpp', 'actions']
                  else ['actions']),
      /** @brief Operating system for CodeQL runs on GitHub runners. */
      runs_on: if settings.project_type != 'xcode' then settings.tests_run_on else 'macos-15',
      /** @brief Filename for managed CodeQL workflow. */
      workflow_file: 'codeql.yml',
      /** @brief Build mode for CodeQL extraction. */
      build_mode: 'none',
      /** @brief Environment variables for CodeQL analysis jobs. */
      env: {},
    },
    /** @brief Dependabot configuration. */
    dependabot: (import 'defaults/dependabot.libsonnet').updates(settings),
    /** @brief Funding configuration. */
    funding: {
      /** @brief GitHub username. */
      github: settings.github_username,
    },
    /** @brief GitHub Pages configuration. */
    pages_config: import 'defaults/_config.libsonnet',
    /** @brief GitHub Pages URI. */
    pages_uri: utils.gitHubPagesUri(settings.github_username, settings.github_project_name),
    /** @brief If the immutable OIDC subject claim format should be enabled for the repository. */
    immutable_oidc_subject: true,
    /** @brief If releases should be immutable (prevent asset modification after publish). */
    immutable_releases: true,
    /** @brief If GitHub Pages is using Jekyll. */
    pages_using_jekyll: true,
    /** @brief If GitHub Actions must be pinned to a full-length commit SHA (enforced via API). */
    sha_pinning_required: true,
    /** @brief GitHub username. */
    username: settings.github_username,
    /**
     * @brief Names of GitHub repository or organisation secrets used for binary signing.
     *
     * These are the secret variable names configured in GitHub, not the actual secret values.
     */
    secret_vars: {
      /** @brief Windows Authenticode signing secret variable names. */
      windows: {
        /** @brief Name of the secret containing the base64-encoded PFX file. */
        signing_certificate: 'WINDOWS_SIGNING_CERTIFICATE',
        /** @brief Name of the secret containing the PFX password. */
        signing_password: 'WINDOWS_SIGNING_PASSWORD',
        /** @brief Name of the secret containing the RFC 3161 timestamp server URL (optional). */
        timestamp_url: 'WINDOWS_TIMESTAMP_URL',
      },
      /** @brief macOS code signing and notarisation secret variable names. */
      apple: {
        /** @brief Name of the secret containing the base64-encoded .p12 file. */
        signing_certificate: 'APPLE_SIGNING_CERTIFICATE',
        /** @brief Name of the secret containing the .p12 password. */
        signing_password: 'APPLE_SIGNING_PASSWORD',
        /** @brief Name of the secret containing the code-signing identity string. */
        signing_identity: 'APPLE_SIGNING_IDENTITY',
        /** @brief Name of the secret containing the Apple ID email used for notarisation. */
        apple_id: 'APPLE_ID',
        /** @brief Name of the secret containing the app-specific password. */
        app_specific_password: 'APPLE_APP_SPECIFIC_PASSWORD',
        /** @brief Name of the secret containing the Team ID. */
        team_id: 'APPLE_TEAM_ID',
      },
    },
    /** @brief GitHub Actions workflows configuration. */
    workflows: {
      /** @brief AppImage generation settings. */
      appimage: {
        /**
         * List of packages to install with APT.
         * @var string[]
         */
        apt_packages: [],
      },
      codeql: {
        /**
         * List of packages to install with APT.
         * @var string[]
         */
        apt_packages: [],
      },
      /** @brief NPM publishing settings. */
      publish_npm_any: {
        /**
         * @brief Build command run before `yarn npm publish`.
         *
         * Defaults to `yarn tsc` so projects that emit declarations or per-file output keep
         * working. Projects that bundle (for example with webpack) should override to
         * `yarn webpack` so the published `dist/` matches the bundle the package's `bin` or
         * `main` field points at.
         */
        build_command: 'yarn tsc',
        /** @brief Node version to use for the build. */
        node_version: '24',
        /** @brief Operating system. */
        runs_on: 'ubuntu-latest',
        /**
         * @brief Registry URI.
         *
         * Defaults to `package_json.publishConfig.registry` when set so the workflow's
         * `actions/setup-node` writes `.npmrc` for the same registry the package targets;
         * otherwise falls back to `https://registry.npmjs.org/`.
         */
        registry_url: if _publish_registry != '' then _publish_registry else 'https://registry.npmjs.org/',
      },
      /** @brief PyPI publishing settings. */
      publish_pypi_any: {
        /** @brief Python version to use for the build. */
        python_version: '3.13',
        /** @brief Operating system. */
        runs_on: 'ubuntu-latest',
      },
      /** @brief WinGet publishing settings. */
      publish_winget: {
        /**
         * Package identifier.
         * @var string
         */
        identifier: '%s.%s' % [settings.github_username, settings.github_project_name],
        /** @brief Maximum number of versions to keep published. */
        max_versions_to_keep: 3,
      },
      /** @brief MSYS2 PKGBUILD-publishing settings. */
      publish_msys2: {
        /**
         * @brief Package directory under ``msys2/MINGW-packages`` (without the ``mingw-w64-``
         *     prefix). Defaults to the project name.
         * @var string
         */
        package_name: settings.project_name,
        /**
         * @brief Repository the workflow's pull request branch is pushed to before opening the PR
         *     against ``msys2/MINGW-packages``. Should be a fork of MINGW-packages owned by the
         *     person whose ``MSYS2_TOKEN`` secret authorises the push.
         * @var string
         */
        fork: '%s/MINGW-packages' % settings.github_username,
      },
      /** @brief QA task settings. */
      qa: {
        /**
         * List of packages to install with APT.
         * @var string[]
         */
        apt_packages: [],
        /**
         * @brief Whether Pyright may fail without failing CI or ``yarn qa``. When true, the Pyright
         *     job uses ``continue-on-error`` and ``yarn qa`` wraps Pyright in ``{ yarn pyright ||
         *     true; }``. When false, Pyright must pass in CI and locally.
         * @var boolean
         */
        allow_pyright_failure: false,
        /**
         * @brief Whether ty may fail without failing CI or ``yarn qa``. When true, the ty job uses
         *     ``continue-on-error`` and ``yarn qa`` wraps ty in ``{ uv run ty check || true; }``.
         *     When false, ty must pass in CI and locally.
         * @var boolean
         */
        allow_ty_failure: false,
      },
      /** @brief Tests running settings. */
      tests: {
        /**
         * List of packages to install with APT.
         * @var string[]
         */
        apt_packages: [],
      },
      /**
       * @brief Extra GitHub Actions workflow ``name`` values that must succeed before the Publish
       *     workflow's gate job finishes and before the Release workflow promotes a draft release.
       *
       * Each string must match that workflow file's top-level ``name`` field (as in
       * ``gh workflow list``).
       * @var string[]
       */
      release_gate_workflows: [],
      /**
       * @brief GitHub deployment environment that gates the publish and release-promotion jobs.
       *
       * When non-empty, the publishing jobs declare ``environment`` so a configured environment
       * protection rule (for example a required reviewer) must be satisfied before the job runs.
       * Set to an empty string to disable the gate.
       * @var string
       */
      release_environment: 'release',
    },
    /**
     * @brief `.github/zizmor.yml` contents.
     *
     * Only workflows Wiswa generates are listed by default. A project that hand-maintains a
     * workflow zizmor flags (for example another `workflow_run` consumer) extends the relevant
     * `ignore` array rather than editing the generated file, which a regen would overwrite.
     */
    zizmor: {
      rules: {
        // Updating npm itself before a publish is deliberate and cannot come from a lockfile.
        'adhoc-packages': {
          ignore: ['publish.yml'],
        },
        // The vcpkg cache is gated to non-tag builds, so release artifacts are unaffected.
        'cache-poisoning': {
          ignore: ['pyinstaller.yml'],
        },
        // workflow_run is required to gate the draft release on upstream workflows, and to start
        // the publishers after `Release` publishes it with the built-in token.
        'dangerous-triggers': {
          ignore: ['publish-msys2.yml', 'publish-winget.yml', 'release.yml'],
        },
        'undocumented-permissions': {
          disable: true,
        },
      },
    },
  },
  /** @brief Operating system for `qa.yml` runs on GitHub runners. */
  qa_runs_on: self.tests_run_on,
  /** @brief Operating system for `tests.yml` on GitHub runners. */
  tests_run_on: 'ubuntu-latest',

  // .cz.json
  /** @brief Commitizen configuration. */
  local cz = import 'defaults/cz.libsonnet',
  cz: cz.get(settings),

  /** @brief `CITATION.cff` output. */
  citation: {
    /** @brief CITATION.cff version. */
    'cff-version': '1.2.0',
    /**
     * @brief Date when the software was released.
     *
     * Requires a native function `isodate()` to be defined in the Jsonnet environment that returns
     * the current date in ISO 8601 format (YYYY-MM-DD).
     */
    'date-released': utils.isodate(),
    /**
     * @brief Array of authors.
     * @sa [What is a CITATION.cff file?](https://citation-file-format.github.io/#/what-is-a-citation-cff-file)
     **/
    authors: utils.citationAuthors(settings.authors),
    /** @brief Message to display when citing the software. */
    message: 'If you use this software, please cite it as below.',
    /** @brief Title of the software. */
    title: settings.project_name,
    /** @brief Version of the software. */
    version: settings.version,
  },

  /**
   * @brief Array of `.gitattributes` entries.
   * @var string[]
   */
  gitattributes: [
    '* text=auto eol=lf',
    '*.lock binary',
    '/.github/workflows/actions.lock text diff merge',
    '/.yarn/**/*.cjs binary',
  ],
  local cpp_ignore = if self.project_type == 'c++' || self.project_type == 'c' then [
    '*.info',
    '/build/',
    '/CMakeUserPresets.json',
    '/vcpkg_installed/',
  ] else [],
  local claude_ignore = if self.want_ai then [
    '/.claude/settings.local.json',
  ] else [],
  local docs_only_ignore = if self.project_type == 'docs-only' then [
    '/.venv/',
    '/docs/_build/',
  ] else [],
  local python_ignore = if self.project_type == 'python' then [
    '/.venv/',
    '/docs/_build/',
    '/man/_static/',
    '/mypy-report*/',
    '__pycache__/',
    'cobertura.xml',
    'coverage.xml',
    'htmlcov/',
    'mypy-report.xml',
  ] else [],
  local typescript_ignore = if self.project_type == 'typescript' then ['/coverage/'] else [],
  /** @brief Array of .gitignore entries. */
  gitignore: std.set(self.shared_ignore + docs_only_ignore + python_ignore + cpp_ignore + typescript_ignore +
                     claude_ignore + if !self.keep_dist then ['/dist/'] else []),

  // C/C++ only
  local clang_format = import 'defaults/clang-format.libsonnet',
  local cmake_user_presets = import 'defaults/cmake-user-presets.libsonnet',
  local vcpkg = import 'defaults/vcpkg.libsonnet',
  local vcpkg_config = import 'defaults/vcpkg-config.libsonnet',
  vcpkg_root: '/home/tatsh/dev/vcpkg',
  /** @brief Clang format configuration. */
  clang_format: clang_format.get(self.line_width, self.c_cpp_tab_size),
  /** @brief Arguments (file globs) passed to clang-format. */
  clang_format_args: 'src/*.cpp src/*.h',
  /**
   * @brief If the `clang-format` workflow is generated. On by default for C and C++ projects. Any
   *     other project type with C or C++ sources can turn it on, set `clang_format_args`, and add
   *     the `mirrors-clang-format` hook to `pre_commit_config`. The workflow runs the version that
   *     hook pins in `.pre-commit-config.yaml`.
   */
  want_clang_format: self.project_type == 'c' || self.project_type == 'c++',
  /**
   * @brief First-party source and test paths. Native CodeQL findings outside them are dropped
   * before upload.
   */
  static_analysis_paths: [],
  /** @brief CMake presets. */
  cmake_presets: import 'defaults/cmake-presets.libsonnet',
  /** @brief CMake user presets. */
  cmake_user_presets: cmake_user_presets.get(self.vcpkg_root),
  /** @brief vcpkg package metadata. */
  vcpkg: vcpkg.get(settings),
  /** @brief vcpkg configuration. */
  vcpkg_config: vcpkg_config,
  cmake: {
    shared_deps: [],
    googletest_version: '1.17.0',
    uses_ecm: false,
    uses_qt: false,
    want_feature_summary: true,
    want_cpack: true,
  },
  cxx_standard: 23,

  // Python only
  local pyproject = import 'defaults/pyproject.libsonnet',
  /** @brief Array of supported Python versions. */
  supported_python_versions: ['3.%d' % i for i in std.range(11, 14)],
  /**
   * @brief Lower bound of `requires-python`. The bound may include a patch release.
   *
   * Defaults to the first supported version. On 3.11 the bound is 3.11.5. soupsieve, required by
   * the `enum-tools[sphinx]` docs dependency, fixes its advisories only in releases that require
   * 3.11.5, and a bound below 3.11.5 locks a vulnerable soupsieve for 3.11.0 to 3.11.4.
   */
  python_requires_floor: if self.supported_python_versions[0] == '3.11' then '3.11.5'
  else self.supported_python_versions[0],
  /** @brief If true, add upper boundary to Python version requirement. */
  python_dep_upper_boundary: false,
  /**
   * @brief Import name for the Python tree Wiswa manages (dots become nested directories).
   *
   * For PEP 420 namespace layouts, set this to the top-level namespace directory only (no dots)
   * and set ``primary_module_qualified`` to the full dotted import path.
   */
  primary_module: std.strReplace(self.project_name, '-', '_'),
  /**
   * @brief Fully qualified import name for the on-disk package (dots between segments).
   *
   * Defaults to ``primary_module``. Namespace-style layouts are inferred when this value differs
   * from ``primary_module`` and contains at least one ``.`` (e.g. ``vendor`` and
   * ``vendor.product.service``).
   */
  primary_module_qualified: self.primary_module,
  /**
   * @brief Python dependencies in Poetry-style syntax.
   *
   * Users add project-specific deps with `python_deps+: { main+: { colorlog: '^6.0' } }`.
   * Values may be version strings (`^1.0`), objects (`{ extras: ['x'], version: '^1.0' }`),
   * or arrays of `{ version, python }` objects for marker-conditional deps.
   * Wiswa converts these to the correct format for the chosen package manager.
   */
  python_deps: if self.project_type == 'python' then
    local has_poetry = std.objectHasAll(self.pyproject.tool, 'poetry');
    local poetry_obj = if has_poetry then self.pyproject.tool.poetry else {};
    local poetry_deps_obj = if has_poetry && std.objectHas(poetry_obj, 'dependencies')
    then poetry_obj.dependencies
    else {};
    local is_optional_dep(v) = std.isObject(v) && std.objectHas(v, 'optional') && v.optional;
    local legacy_main = if is_uv then {
      [k]: poetry_deps_obj[k]
      for k in std.objectFields(poetry_deps_obj)
      if k != 'python' && !is_optional_dep(poetry_deps_obj[k])
    } else {};
    local poetry_group = if has_poetry && std.objectHas(poetry_obj, 'group')
    then poetry_obj.group
    else {};
    local poetry_group_deps(name) =
      if std.objectHas(poetry_group, name) && std.objectHas(poetry_group[name], 'dependencies')
      then poetry_group[name].dependencies
      else {};
    local legacy_group(name) = if is_uv then poetry_group_deps(name) else {};
    default_deps {
      main+: legacy_main,
      dev+: legacy_group('dev'),
      docs+: legacy_group('docs'),
      tests+: legacy_group('tests'),
    }
  else if self.project_type == 'docs-only' then
    local pick(group, names) = { [k]: group[k] for k in names if std.objectHas(group, k) };
    {
      main: {},
      dev: pick(default_deps.dev, ['commitizen', 'cz-path']),
      docs: pick(default_deps.docs, ['doc8', 'esbonio', 'restructuredtext-lint', 'sphinx', 'sphinx-immaterial', 'tomlkit']),
      tests: {},
    }
  else {
    main: {},
    dev: {},
    docs: {},
    tests: {},
  },
  /** @brief Python project configuration (`pyproject.toml`). */
  pyproject: pyproject {
    local primary_module_qualified_path = std.join('/', std.split(settings.primary_module_qualified, '.')),
    local hatch_wheel_top_level_only =
      settings.primary_module_qualified != settings.primary_module
      && std.length(std.findSubstr('.', settings.primary_module_qualified)) > 0,
    local poetry_package_includes = std.set([std.split(m, '.')[0] for m in settings.modules]),
    local python_req = if settings.python_dep_upper_boundary then ('>=%s,<3.%d' % [
                                                                     settings.python_requires_floor,
                                                                     std.parseInt(
                                                                       settings.supported_python_versions[
                                                                         std.length(settings.supported_python_versions) - 1][2:]
                                                                     ) + 1,
                                                                   ])
    else ('>=%s,<4.0' % settings.python_requires_floor),
    local py_deps = settings.python_deps,
    local to_pep508(group) = std.sort(
      std.flatMap(function(k) utils.formatPep508Deps(k, group[k]), std.objectFields(group))
    ),
    local has_poetry = std.objectHasAll(self.tool, 'poetry'),
    local poetry_obj = if has_poetry then self.tool.poetry else {},
    local poetry_deps_obj = if has_poetry && std.objectHas(poetry_obj, 'dependencies')
    then poetry_obj.dependencies
    else {},
    local is_optional_dep(v) = std.isObject(v) && std.objectHas(v, 'optional') && v.optional,
    local legacy_poetry_optional_deps =
      if is_uv then
        { [k]: poetry_deps_obj[k] for k in std.objectFields(poetry_deps_obj) if is_optional_dep(poetry_deps_obj[k]) }
      else {},
    local poetry_extras = if has_poetry && std.objectHas(poetry_obj, 'extras') then poetry_obj.extras else {},
    local poetry_plugins = if has_poetry && std.objectHas(poetry_obj, 'plugins') then poetry_obj.plugins else {},
    project+: {
      authors: utils.pyprojectAuthors(settings.authors),
      classifiers: utils.pyprojectClassifiers(settings),
      description: settings.description,
      keywords: settings.keywords,
      name: settings.project_name,
      version: settings.version,
      license: settings.license,
      scripts: if settings.want_main then {
        [settings.project_name]: '%s.main:main' % settings.primary_module_qualified,
      } else {},
      urls: {
        [k.key]: k.value
        for k in std.objectKeysValues({
          homepage: settings.homepage,
          documentation: settings.documentation_uri,
          Issues: if settings.repository_uri == '' then '' else
            (if settings.using_github then '%s/issues' else '%s/-/issues') % settings.repository_uri,
          repository: settings.repository_uri,
        })
        if k.value != ''
      },
    } + if is_uv then {
      dependencies: std.set(to_pep508(py_deps.main)),
      'requires-python': python_req,
      dynamic:: super.dynamic,
    } + (if is_uv && std.length(std.objectFields(poetry_plugins)) > 0 then {
           'entry-points': poetry_plugins,
         } else {}) + (if std.length(std.objectFields(poetry_extras)) > 0 then {
                         'optional-dependencies': {
                           [extra]: std.set(std.flatMap(
                             function(dep_name)
                               if std.objectHas(legacy_poetry_optional_deps, dep_name) then
                                 utils.formatPep508Deps(dep_name, legacy_poetry_optional_deps[dep_name])
                               else
                                 [dep_name],
                             poetry_extras[extra]
                           ))
                           for extra in std.objectFields(poetry_extras)
                         },
                       } else {}) else {},
    [if is_uv then 'dependency-groups']: {
                                           dev: std.set(to_pep508(py_deps.dev)),
                                         } + (if settings.want_docs then {
                                                docs: std.set(to_pep508(py_deps.docs)),
                                              } else {})
                                         + (if settings.want_tests then {
                                              tests: std.set(to_pep508(py_deps.tests)),
                                            } else {}),
    tool+: {
             commitizen+: {
               remove_path_prefixes: std.set(pyproject.tool.commitizen.remove_path_prefixes + [
                 primary_module_qualified_path,
               ]),
               version_files: std.set(pyproject.tool.commitizen.version_files +
                                      (if !settings.stubs_only then [
                                         '%s/__init__.py' % primary_module_qualified_path,
                                       ] else []) +
                                      (if !settings.stubs_only then [
                                         'docs/badges.rst',
                                         'docs/index.rst',
                                       ] else []) +
                                      (if settings.want_snap then [
                                         'snapcraft.yaml',
                                       ] else []) +
                                      (if utils.wantFlatpakOutputs(settings) then [
                                         '%s.yml' % settings.publishing.flathub,
                                       ] else [])),
             },
             coverage+: {
               report+: {
                 omit: std.set(pyproject.tool.coverage.report.omit + (
                   if settings.want_main then ['%s/__main__.py' % primary_module_qualified_path] else []
                 )),
               },
               run+: {
                 omit: std.set(pyproject.tool.coverage.run.omit + (
                   if settings.want_main then ['%s/__main__.py' % primary_module_qualified_path] else []
                 )),
               },
             },
             mypy+: { python_version: settings.supported_python_versions[0] },
             local poetry_include = (if settings.want_docs && settings.want_man then ['man'] else []) +
                                    (if settings.want_tests then [{ path: 'tests', format: 'sdist' }] else []),
             [if !is_uv then 'poetry']+: {
               packages: [{ include: x } for x in poetry_package_includes],
               dependencies: {
                 python: python_req,
               } + py_deps.main,
               local docs_section = if settings.want_docs then { docs: { optional: true, dependencies: py_deps.docs } } else {},
               local tests_section = if settings.want_tests then { tests: { optional: true, dependencies: py_deps.tests } } else {},
               group+: {
                 dev+: {
                   dependencies: py_deps.dev,
                 },
                 docs+: {
                   dependencies: py_deps.docs,
                 },
                 tests+: {
                   dependencies: py_deps.tests,
                 },
               } + docs_section + tests_section,
             } + (if std.length(poetry_include) > 0 then { include: poetry_include } else {}),
             pyright+: {
                         include: ['./%s' % [r] for r in poetry_package_includes] + if settings.want_tests then [
                           './tests',
                         ] else [],
                         pythonVersion: settings.supported_python_versions[0],
                       } + (if settings.stubs_only then { reportImplicitOverride: 'none' } else {})
                       + (if is_uv then { venv: '.venv', venvPath: '.' } else {}),
             ruff+: {
               local min_py_minor = std.parseInt(std.split(settings.supported_python_versions[0], '.')[1]),
               local missing_trailing_comma = ['missing-trailing-comma'],
               lint+: if settings.stubs_only then {
                 ignore: std.set(pyproject.tool.ruff.lint.ignore + missing_trailing_comma + [
                   // ``N`` and ``S`` select a whole linter. A whole linter does not have a name
                   // to be written as.
                   'N',
                   'S',
                   'boolean-annotated-positional-parameter',
                   'builtin-parameter-shadowing',
                   'print',
                   'relative-imports',
                   'too-many-blank-lines',
                   'unsorted-imports',
                 ]),
               } else (
                 (if settings.want_main && !settings.has_multiple_entry_points then {
                    'per-file-ignores': {
                      ['%s/main.py' % primary_module_qualified_path]: ['too-many-parameters'],
                    },
                  } else {})
                 + {
                   ignore: std.set(pyproject.tool.ruff.lint.ignore + missing_trailing_comma),
                   isort+: {
                     'known-first-party': std.set([std.split(m, '.')[0] for m in settings.modules]),
                   },
                 }
               ),
               'target-version': 'py3%s' % settings.supported_python_versions[0][2:],
             },
             [if is_uv then 'hatch']: {
               build: {
                 targets: {
                   sdist: {
                     include: std.set([std.split(m, '.')[0] for m in settings.modules]) +
                              (if settings.want_man then ['man'] else []) +
                              (if settings.want_tests then ['tests'] else []),
                   },
                   wheel: {
                     packages: if hatch_wheel_top_level_only then
                       std.set([std.split(m, '.')[0] for m in settings.modules])
                     else
                       [utils.moduleImportToPath(m) for m in settings.modules],
                   },
                 },
               },
             },
           } + (if settings.want_sqlfluff then { sqlfluff: (import 'defaults/sqlfluff.libsonnet')('postgres') } else {})
           + (if is_uv then { poetry:: super.poetry }
                            + (if std.length(settings.package_sources) > 0 then {
                                 uv+: {
                                   index: [
                                     { name: s.name, url: s.url }
                                     + (if std.objectHas(s, 'publish-url') then { 'publish-url': s['publish-url'] }
                                        else if std.objectHas(s, 'publish_url') then { 'publish-url': s.publish_url }
                                        else {})
                                     + (if std.objectHas(s, 'priority') && s.priority == 'default' then { default: true } else {})
                                     for s in settings.package_sources
                                     if std.objectHas(s, 'url')
                                   ],
                                 },
                               } else {})
              else { uv:: super.uv }
                   + (if !is_uv && std.length(settings.package_sources) > 0 then {
                        poetry+: { source: settings.package_sources },
                      } else {})),
    'build-system': if is_uv then {
      requires: ['hatchling'],
      'build-backend': 'hatchling.build',
    } else {
      requires: ['poetry-core'],
      'build-backend': 'poetry.core.masonry.api',
    },
  },
  /** @brief Sphinx documentation configuration. */
  docs_conf: (import 'defaults/docs_conf.libsonnet') + {
    config+: {
      html_theme_options+: (if settings.repository_uri != '' then {
                              edit_uri: '/tree/%s/docs' % settings.default_branch,
                              repo_name: settings.directory_name,
                              repo_url: settings.repository_uri,
                            } else {}) + (if settings.documentation_uri != '' then {
                                            site_url: settings.documentation_uri,
                                          } else {}),
    },
  } + (if settings.project_type == 'docs-only' then {
         config+: {
           datatables_class:: super.datatables_class,
           datatables_options:: super.datatables_options,
           datatables_version:: super.datatables_version,
         },
         extensions: ['sphinx.ext.intersphinx', 'sphinx_immaterial'],
       } else {}),
  /**
   * @brief `pyproject.toml` for docs-only projects. It declares metadata for `docs/conf.py` and uv
   *     dependency groups. The project is never built or installed.
   */
  docs_pyproject: {
    local to_pep508(group) = std.set(
      std.flatMap(function(k) utils.formatPep508Deps(k, group[k]), std.objectFields(group))
    ),
    'dependency-groups': {
      dev: to_pep508(settings.python_deps.dev),
      docs: to_pep508(settings.python_deps.docs),
    },
    project: {
      authors: utils.pyprojectAuthors(settings.authors),
      dependencies: [],
      description: settings.description,
      name: settings.project_name,
      'requires-python': '>=%s' % settings.python_requires_floor,
      version: settings.version,
    },
    tool: {
      doc8: pyproject.tool.doc8,
      uv: (import 'defaults/uv.libsonnet') + { package: false },
    },
  },
  /** @brief Ruff configuration for test files (`pyproject.toml` inside `tests`). */
  tests_pyproject: import 'defaults/pyproject-tests.libsonnet',

  // TypeScript only
  local tsconfig = import 'defaults/tsconfig.libsonnet',
  /** @brief TypeScript configuration. */
  tsconfig: tsconfig,
  /** @brief Configuration used to render `vitest.config.mts`. */
  vitest: {
    /** @brief Test environment, such as `node` or `jsdom`. */
    environment: 'node',
    /**
     * @brief Worker pool, such as `forks`, `threads`, or `vmThreads`. When empty, the Vitest
     * default is used. `vmThreads` creates the environment once per worker instead of once per
     * file. The `vmThreads` pool is faster for `jsdom`.
     */
    pool: '',
    /** @brief Whether to inject test globals (`describe`, `it`, and `expect`) without imports. */
    globals: false,
    /** @brief Setup files run before each test file. */
    setup_files: [],
    /**
     * @brief Module alias map, such as `{ '@': './' }`. Each value is a path resolved relative to
     * the config file directory.
     */
    aliases: {},
    /** @brief Coverage configuration. */
    coverage: {
      /** @brief Coverage provider. */
      provider: 'v8',
      /** @brief Coverage reporters. When empty, the Vitest default is used. */
      reporter: [],
      /** @brief Paths excluded from coverage. */
      exclude: [],
    },
  },
  /** @brief ESLint configuration (extra flat-config objects appended after the recommended sets). */
  eslint: [
    {
      rules: {
        '@typescript-eslint/no-unused-vars': [
          'error',
          {
            argsIgnorePattern: '^_',
            caughtErrorsIgnorePattern: '^_',
            destructuredArrayIgnorePattern: '^_',
            varsIgnorePattern: '^_',
          },
        ],
      },
    },
  ],
  /** @brief Paths ESLint ignores (the first flat-config `ignores` entry). */
  eslint_ignores: ['coverage', 'dist'],
  /**
   * @brief ESLint plugins to register. Each entry is `{ name, import, from }` and renders both an
   * import and a `{ plugins: { <name>: <import> } }` flat-config object. Plugin rules go in
   * the `eslint` setting.
   */
  eslint_plugins: [],
  /**
   * @brief `globals` presets applied to source files. A single entry renders as `globals.<name>`;
   * multiple entries render as a spread object, such as `{ ...globals.browser, ...globals.node }`.
   */
  eslint_globals: ['browser'],
  /**
   * @brief Shareable ESLint configs to import and (optionally) spread before the appended
   * `eslint` objects. Each entry is `{ import: <identifier>, from: <module>, spread: <bool> }`;
   * for example `{ import: 'next', from: 'eslint-config-next', spread: true }`.
   */
  eslint_configs: [],
  /** @brief If ESLint tasks should be added on non-TypeScript projects. */
  force_eslint: self.project_type == 'typescript',

  /** @brief Configuration for `package.json`. */
  package_json: package.get(self) + {
    contributors: ['%s <%s>' % [utils.authorName(x), x.email] for x in settings.authors],
    keywords: settings.keywords,
    license: settings.license,
    name: std.asciiLower(settings.project_name),
    packageManager: 'yarn@%s' % settings.yarn_version,
    version: settings.version,
  } + (if settings.homepage != '' then { homepage: settings.homepage } else {}) + (
    if settings.repository_uri != '' then {
      repository: {
        type: 'git',
        // Use the `git+https://` form rather than SSH so GitHub Packages can auto-link a
        // freshly published package to the repository on first publish; the SSH form is silently
        // ignored by the linker and yields `permission_denied: write_package`.
        url: if settings.using_github then 'git+%s.git' % utils.gitHubRepositoryUri(settings.github_username, settings.github_project_name) else '%s.git' % settings.repository_uri,
      },
    } else {}
  ) + {
    local run_cmd = if is_uv then 'uv run' else 'poetry run',
    local fail_on_warning_flag = if settings.sphinx_fail_on_warning then '--fail-on-warning ' else '',
    scripts+: if settings.want_docs && (settings.project_type == 'python' || settings.project_type == 'docs-only') then {
      'gen-docs': '%s sphinx-build --fresh-env %s--builder html --doctree-dir docs/_build/doctrees --define language=en docs docs/_build/html' % [run_cmd, fail_on_warning_flag],
    } + if settings.want_man && settings.project_type == 'python' then {
      'gen-manpage': '%s sphinx-build --fresh-env %s--builder man --doctree-dir docs/_build/doctrees --define language=en docs man' % [run_cmd, fail_on_warning_flag],
    } else {}
    else {},
  },

  /** @brief Publishing configuration. */
  publishing: {
    /** @brief App Store app identifier. */
    appstore: '',
    /** @brief Chrome Web Store app identifier. */
    chrome: '',  // chromewebstore
    /** @brief F-Droid app identifier. */
    fdroid: '',
    /** @brief Flathub app identifier. */
    flathub: '',
    /** @brief NuGet package identifier. */
    nuget: '',
    /** @brief Snapcraft app identifier. */
    snapcraft: '',
  },

  local cpp_prettierignore = if self.project_type == 'c++' || self.project_type == 'c' then
    cpp_ignore + ['vcpkg*.json'] else [],
  /**
   * @brief Array of patterns to ignore for Prettier.
   *
   * Files Prettier has no parser for need no entry. Directory expansion skips them, and the
   * pre-commit hook passes `--ignore-unknown`. Lock files are listed because
   * `prettier-plugin-toml` parses `uv.lock`, and uv rewrites the file in its own style on every
   * lock.
   *
   * @var string[]
   */
  prettierignore: std.set(self.shared_ignore +
                          [
                            '*.lock',
                            '*.min.js',
                            'pylock*.toml',
                            '.shellcheckrc',
                            '/.yarn/**/*.cjs',
                            '/dist/',
                          ] +
                          cpp_prettierignore + python_ignore),

  /**
   * @brief Yarn configuration used to generate `.yarnrc.yml`.
   *
   * The default disables telemetry, uses 'node-modules' as the node linker, and sets the Yarn
   * version to the one specified in the settings. It also adds plugin
   * `plugin-prettier-after-all-installed.cjs`.
   *
   * <h3>Structure</h3>
   *
   * ```csharp
   * {
   *   enableTelemetry?: boolean;
   *   nodeLinker?: 'node-modules' | 'pnp';
   *   npmMinimalAgeGate?: number;
   *   plugins?: { path: string }[];
   *   yarnPath: string;
   * }
   * ```
   */
  yarnrc: (import 'defaults/yarnrc.libsonnet') + {
    npmPreapprovedPackages: settings.npm_age_gate_exclude_packages,
    yarnPath: '.yarn/releases/yarn-%s.cjs' % settings.yarn_version,
  } + (if _custom_npm_registry then {
         // npm provenance is an npmjs.org Sigstore feature; non-default registries reject the
         // OIDC dance, so disable it whenever the project targets a different registry.
         npmPublishProvenance: false,
         npmRegistries: {
           // The bash-style `${VAR-default}` fallback prevents Yarn from raising a hard error on
           // local invocations where `NODE_AUTH_TOKEN` is unset; CI exports it for real auth.
           [_publish_registry]: {
             npmAlwaysAuth: true,
             npmAuthToken: '${NODE_AUTH_TOKEN-}',
           },
         },
       } else {}),

  /**
   * @brief Array of configuration lines.
   * @var string[]
   */
  luacheck: [],

  /**
   * @brief Array of additional APT packages to install in the Snapcraft Python part.
   * @var string[]
   */
  snap_python_build_packages: [],
  snap_python_stage_packages: [],
  local python_part = if settings.project_type == 'python' then {
    [settings.project_name]: {
      plugin: if is_uv then 'python' else 'poetry',
      source: '%s.git' % settings.repository_uri,
      'source-tag': 'v%s' % settings.version,
      'build-packages': settings.snap_python_build_packages,
      'stage-packages': settings.snap_python_stage_packages,
    } + (if is_uv then { 'python-packages': ['.'] } else {}),
  } else {},
  /** @brief Snapcraft configuration. */
  snapcraft: {
    /**
     * This section defines the commands that will be available to users after installing the Snap,
     * as well as the permissions (plugs) required for those commands.
     * @brief Generate the `apps` section of `snapcraft.yaml` based on the provided settings.
     * @sa https://documentation.ubuntu.com/snapcraft/stable/reference/project-file/snapcraft-yaml/
     */
    apps: {
      [settings.project_name]: {
        command: 'bin/%s' % settings.project_name,
        plugs: ['home', 'network', 'network-bind'],
      },
    },
    /**
     * @brief Base.
     * @sa https://documentation.ubuntu.com/snapcraft/stable/reference/bases/
    */
    base: 'core24',
    /** @brief Confinement. One of: `['classic', 'devmode', 'strict']`.
     * @sa https://documentation.ubuntu.com/snapcraft/stable/reference/confinement/
     */
    confinement: 'strict',
    /**
     * @brief Package description.
     * @var string
     */
    description: settings.description,
    /**
     * @brief Package grade.
     * @var string
     */
    grade: if settings.private then 'devel' else 'stable',
    /**
     * @brief Package name.
     * @var string
     */
    name: settings.project_name,
    /** @brief Parts. */
    parts: python_part,
    /** @brief Platforms supported. */
    platforms: {
      /** @brief x86-64 settings. */
      amd64: {
        /** @brief Builds on this platform. */
        'build-on': 'amd64',
      },
      /** @brief arm64 settings. */
      arm64: {
        /** @brief Builds on this platform. */
        'build-on': 'arm64',
      },
    },
    /** @brief Source code URL. */
    'source-code': settings.repository_uri,
    /**
     * @brief A short description of the project. Maximum length 78 characters. Should not end in a
     * full stop.
     * @var string
     */
    summary: settings.description,
    /** @brief Title displayed in the Snap Store. */
    title: settings.project_name,
    /**
     * @brief Package version.
     * @var string
     */
    version: settings.version,
    /** @brief Project website. */
    website: settings.homepage,
  } + (if settings.using_github then {
         contact: '%s/issues' % settings.repository_uri,
         issues: '%s/issues' % settings.repository_uri,
         license: settings.license,
       } + (if settings.social.buymeacoffee != '' then {
              donation: 'https://buymeacoffee.com/%s' % settings.social.buymeacoffee,
            } else {}) else {}),

  /**
   * @brief Container image the Flatpak workflow builds in, pinned by digest.
   *
   * Resolved on each regen to the newest `freedesktop-<version>` tag. The manifest
   * `runtime-version` is read from the same tag. Empty when the project builds no Flatpak.
   */
  flatpak_image: if settings.want_flatpak then
    'ghcr.io/flathub-infra/flatpak-github-actions:' +
    utils.ghcrLatestImageTagDigest('flathub-infra/flatpak-github-actions', 'freedesktop-')
  else '',
  /** @brief Flatpak manifest configuration. */
  flatpak: {
    'app-id': settings.publishing.flathub,
    command: settings.project_name,
    'finish-args': [
      '--share=ipc',
      '--share=network',
      '--socket=fallback-x11',
      '--socket=wayland',
    ],
    modules: [
      {
        name: settings.project_name,
        buildsystem: 'simple',
        'build-options': {
          'build-args': ['--share=network'],
        },
        'build-commands': if settings.package_manager == 'uv' then [
          'pip3 install --prefix=/app uv',
          '/app/bin/uv pip install --prefix=/app .',
        ] else [
          'pip3 install --prefix=/app .',
        ],
        sources: [
          {
            tag: 'v%s' % settings.version,
            type: 'git',
            url: settings.repository_uri,
          },
        ],
      },
    ],
    runtime: 'org.freedesktop.Platform',
    'runtime-version': if settings.want_flatpak then
      std.split(std.split(settings.flatpak_image, '@')[0], ':freedesktop-')[1]
    else '24.08',
    sdk: 'org.freedesktop.Sdk',
  },
}
