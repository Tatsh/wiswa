local common = import 'github/workflows/_qa-common.libsonnet';
local utils = import 'utils.libsonnet';

function(settings)
  local hooks = [
    repo
    for repo in settings.pre_commit_config.repos
    if repo.repo == 'https://github.com/pre-commit/mirrors-clang-format'
  ];
  local version = if std.length(hooks) > 0 then std.lstripChars(hooks[0].rev, 'v')
  else error 'want_clang_format requires the mirrors-clang-format hook in pre_commit_config.';
  local cpp_paths = ['**/*.c', '**/*.cc', '**/*.cpp', '**/*.h', '**/*.hpp', '**/*.mm', '.clang-format', '.github/workflows/clang-format.yml', '.pre-commit-config.yaml'];
  {
    concurrency: utils.ciConcurrency,
    jobs: {
      'clang-format': {
        name: 'clang-format',
        'runs-on': settings.qa_runs_on,
        steps: [
          common.checkout,
          // The runner image ships an older clang-format that formats some constructs differently.
          // Run the release of the pre-commit hook so CI and local checks agree. The generated
          // hook revision is a commit SHA, so the release is taken from its tag here.
          {
            name: 'Check formatting (clang-format)',
            run: |||
              pipx run --spec 'clang-format==%(version)s' clang-format --version
              # shellcheck disable=SC2035,SC2046 # The file arguments are globs and command substitutions.
              pipx run --spec 'clang-format==%(version)s' clang-format --dry-run --Werror %(args)s
            ||| % { version: version, args: settings.clang_format_args },
            shell: 'bash',
          },
        ],
      },
    },
    name: 'clang-format',
    on: common.on_trigger(settings) + {
      pull_request+: { paths: cpp_paths },
      push+: { paths: cpp_paths },
    },
    permissions: common.permissions,
  }
