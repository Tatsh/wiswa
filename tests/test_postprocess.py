"""Tests for post-processing utilities."""

from __future__ import annotations

from shutil import which
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import AsyncMock
import asyncio
import json
import logging
import subprocess

import niquests
import pytest
import tomlkit

from wiswa.tool.utils.postprocess import (
    apply_python_pyproject_manifest_edits,
    maybe_revert_uv_lock_if_only_lockfile_changed,
    post_process_steps,
    uv_lock_diff_changes_only_exclude_newer,
)

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_mock import MockerFixture


def _make_settings(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        'project_type': 'python',
        'package_manager': 'uv',
        'want_tests': True,
        'want_docs': True,
        'want_codeql': True,
        'want_man': False,
        'want_yapf': True,
        'private': False,
        'stubs_only': False,
        'using_github': True,
        'using_gitlab': False,
        'using_django': False,
        'github_project_name': 'myproject',
        'project_name': 'myproject',
        'pypi_project_name': 'myproject',
        'primary_module': 'mymod',
        'primary_module_qualified': 'mymod',
        'version': '0.0.1',
        'default_branch': 'master',
        'repository_uri': 'https://github.com/testuser/myproject',
        'github': {
            'username': 'testuser',
            'immutable_releases': True,
            'pages_uri': 'https://testuser.github.io/myproject/'
        },
        'social': {},
        'keywords': [],
        'documentation_uri': 'https://myproject.readthedocs.io',
        'package_json': {
            'dependencies': {},
            'devDependencies': {}
        },
        'python_deps': {
            'main': {}
        },
        'pyproject': {
            'project': {
                'dependencies': []
            }
        },
        'export_requirements': {
            'enabled': False,
            'format': 'requirements.txt',
            'output_filename': 'requirements.txt',
            'all_extras': False,
            'all_groups': False,
            'all_packages': False,
            'extra': [],
            'frozen': False,
            'group': [],
            'locked': False,
            'no_annotate': False,
            'no_default_groups': False,
            'no_dev': False,
            'no_editable': False,
            'no_emit_local': False,
            'no_emit_package': [],
            'no_emit_project': True,
            'no_emit_workspace': False,
            'no_extra': [],
            'no_group': [],
            'no_hashes': False,
            'no_header': False,
            'only_dev': False,
            'only_group': [],
            'package': [],
            'prune': [],
            'script': '',
            'with_hashes': True
        },
        'vscode': {
            'launch': None
        },
        'regenerate_yarn_lock': False,
        '_readme_existed': False,
        '_has_established_pytest_modules': False,
        'publishing': {},
        'want_ai': True,
        'want_appimage': True,
        'want_flatpak': False,
        'want_pyinstaller': True,
        'want_snap': False
    }
    return base | overrides


async def test_apply_python_pyproject_manifest_edits_prunes_empty_tool_tables(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'pyproject.toml').write_text(
        '[tool.commitizen]\n'
        'name = "cz_path"\n'
        'version_files = ["README.md"]\n'
        '[tool.coverage]\nrun = {}\n'
        '[tool.pytest]\nini_options = {}\n'
        '[tool.yapf]\nbased_on_style = "pep8"\n'
        '[tool.yapfignore]\nignore_patterns = []\n'
        '[tool.ruff.lint]\nignore = []\n'
        '[tool.poetry]\n'
        '[dependency-groups]\n'
        'docs = []\ntests = []\ndev = []\n',
        encoding='utf-8')
    (tmp_path / 'package.json').write_text(
        '{"scripts": {"check-formatting": "x", "format": "y", "gen-docs": '
        '"uv run sphinx-build --fresh-env --builder html docs docs/_build/html", '
        '"gen-manpage": "uv run sphinx-build --fresh-env --builder man docs man"}}',
        encoding='utf-8')
    settings = cast('Any', _make_settings(want_yapf=False))
    await apply_python_pyproject_manifest_edits(settings)
    root = tomlkit.loads((tmp_path / 'pyproject.toml').read_text(encoding='utf-8')).unwrap()
    package_json = cast('dict[str, Any]',
                        json.loads((tmp_path / 'package.json').read_text(encoding='utf-8')))
    assert 'poetry' not in root.get('tool', {})
    assert root['tool']
    assert '--fail-on-warning' in package_json['scripts']['gen-docs']
    assert '--fail-on-warning' in package_json['scripts']['gen-manpage']


@pytest.mark.parametrize('package_manager', ['uv', 'poetry'])
async def test_apply_python_pyproject_manifest_edits_preserves_sphinx_fail_on_warning_scripts(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, package_manager: str) -> None:
    monkeypatch.chdir(tmp_path)
    if package_manager == 'uv':
        _setup_python_project(tmp_path)
    else:
        _setup_poetry_project(tmp_path)
    run_cmd = 'uv run' if package_manager == 'uv' else 'poetry run'
    gen_docs = (f'{run_cmd} sphinx-build --fresh-env --fail-on-warning --builder html '
                '--doctree-dir docs/_build/doctrees --define language=en docs docs/_build/html')
    gen_manpage = (f'{run_cmd} sphinx-build --fresh-env --fail-on-warning --builder man '
                   '--doctree-dir docs/_build/doctrees --define language=en docs man')
    (tmp_path / 'package.json').write_text(json.dumps({
        'scripts': {
            'check-formatting': 'old',
            'format': 'old',
            'gen-docs': gen_docs,
            'gen-manpage': gen_manpage
        }
    }),
                                           encoding='utf-8')
    settings = cast('Any', _make_settings(package_manager=package_manager, want_yapf=False))
    await apply_python_pyproject_manifest_edits(settings)
    pkg = json.loads((tmp_path / 'package.json').read_text(encoding='utf-8'))
    assert '--fail-on-warning' in pkg['scripts']['gen-docs']
    assert '--fail-on-warning' in pkg['scripts']['gen-manpage']
    assert 'sphinx-build' in pkg['scripts']['gen-docs']
    assert 'sphinx-build' in pkg['scripts']['gen-manpage']


async def test_post_process_steps_preserves_sphinx_fail_on_warning_scripts(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    gen_docs = ('uv run sphinx-build --fresh-env --fail-on-warning --builder html '
                '--doctree-dir docs/_build/doctrees --define language=en docs docs/_build/html')
    gen_manpage = ('uv run sphinx-build --fresh-env --fail-on-warning --builder man '
                   '--doctree-dir docs/_build/doctrees --define language=en docs man')
    pkg = json.loads((tmp_path / 'package.json').read_text(encoding='utf-8'))
    pkg['scripts']['gen-docs'] = gen_docs
    pkg['scripts']['gen-manpage'] = gen_manpage
    (tmp_path / 'package.json').write_text(json.dumps(pkg), encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_yapf=False))
    await post_process_steps(settings)
    out = json.loads((tmp_path / 'package.json').read_text(encoding='utf-8'))
    assert '--fail-on-warning' in out['scripts']['gen-docs']
    assert '--fail-on-warning' in out['scripts']['gen-manpage']


def _setup_python_project(tmp_path: Path) -> None:
    pyproject = tmp_path / 'pyproject.toml'
    pyproject.write_text(
        '[tool.commitizen]\n'
        'version_files = ["wiswa/__init__.py:^__version__"]\n'
        '[tool.coverage]\nrun = {}\n'
        '[tool.pytest]\nini_options = {}\n'
        '[tool.yapf]\nbased_on_style = "pep8"\n'
        '[tool.yapfignore]\nignore_patterns = []\n'
        '[tool.ruff.lint]\nignore = []\n'
        '[dependency-groups]\n'
        'docs = []\ntests = []\ndev = []\n',
        encoding='utf-8')
    package_json = tmp_path / 'package.json'
    package_json.write_text('{"scripts": {"check-formatting": "old", "format": "old"}}',
                            encoding='utf-8')


def _mock_subprocess(mocker: MockerFixture) -> AsyncMock:
    mock_process = AsyncMock()
    mock_process.communicate = AsyncMock(return_value=(b'', b''))
    mock_process.returncode = 0
    mocker.patch('wiswa.tool.utils.postprocess.asyncio.create_subprocess_exec',
                 return_value=mock_process)
    return mock_process


async def test_post_process_steps_python_uv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                            mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / 'poetry.lock').write_text('lock')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings())
    await post_process_steps(settings)
    assert not (tmp_path / 'poetry.lock').exists()


@pytest.mark.parametrize('project_type', ['python', 'c', 'c++', 'typescript', 'custom'])
@pytest.mark.parametrize('using_github', [False, True])
async def test_post_process_steps_actions_lock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                               mocker: MockerFixture, project_type: str, *,
                                               using_github: bool) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    create_process = mocker.patch('wiswa.tool.utils.postprocess.asyncio.create_subprocess_exec',
                                  return_value=AsyncMock(returncode=0))
    create_process.return_value.communicate.return_value = (b'', b'')
    on_command = mocker.Mock()
    settings = cast('Any', _make_settings(project_type=project_type, using_github=using_github))
    await post_process_steps(settings, on_command=on_command)
    commands = [call.args for call in create_process.call_args_list]
    assert commands.count(('gh', 'actions-lock', '--no-narrow')) == int(using_github)
    if using_github:
        assert commands.index(('gh', 'actions-lock', '--no-narrow')) < commands.index(('yarn',))
        on_command.assert_any_call('gh actions-lock --no-narrow')


async def test_post_process_steps_actions_lock_failure(tmp_path: Path,
                                                       monkeypatch: pytest.MonkeyPatch,
                                                       mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    process = AsyncMock(returncode=1)
    process.communicate.return_value = (b'', b'Could not lock actions.')
    create_process = mocker.patch('wiswa.tool.utils.postprocess.asyncio.create_subprocess_exec',
                                  return_value=process)
    settings = cast('Any', _make_settings(project_type='custom'))
    with pytest.raises(RuntimeError, match='gh actions-lock'):
        await post_process_steps(settings)
    create_process.assert_awaited_once_with('gh',
                                            'actions-lock',
                                            '--no-narrow',
                                            stderr=asyncio.subprocess.PIPE,
                                            stdout=asyncio.subprocess.PIPE)


@pytest.mark.parametrize(('workflow', 'overrides'), [('publish.yml', {
    'private': True
}), ('tests.yml', {
    'want_tests': False
}), ('qa.yml', {
    'project_type': 'custom'
})])
async def test_post_process_steps_actions_lock_after_workflow_removal(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture, workflow: str,
        overrides: dict[str, Any]) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    workflow_path = tmp_path / '.github' / 'workflows' / workflow
    workflow_path.parent.mkdir(parents=True)
    workflow_path.write_text('jobs: {}\n', encoding='utf-8')
    _mock_subprocess(mocker)
    commands: list[str] = []

    def on_command(command: str) -> None:
        if command == 'gh actions-lock --no-narrow':
            assert not workflow_path.exists()
        commands.append(command)

    await post_process_steps(cast('Any', _make_settings(**overrides)), on_command=on_command)
    assert 'gh actions-lock --no-narrow' in commands


async def test_post_process_steps_removes_legacy_wiswa_ai_files(tmp_path: Path,
                                                                monkeypatch: pytest.MonkeyPatch,
                                                                mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    legacy_cursor = tmp_path / '.cursor' / 'rules' / 'general.mdc'
    legacy_cursor.parent.mkdir(parents=True)
    legacy_cursor.write_text('legacy')
    legacy_gh = tmp_path / '.github' / 'instructions' / 'python.instructions.md'
    legacy_gh.parent.mkdir(parents=True)
    legacy_gh.write_text('legacy')
    legacy_claude_dist = tmp_path / '.claude' / 'settings.local.json.dist'
    legacy_claude_dist.parent.mkdir(parents=True)
    legacy_claude_dist.write_text('{}\n')
    legacy_release_agent = tmp_path / '.claude' / 'agents' / 'release.md'
    legacy_release_agent.parent.mkdir(parents=True)
    legacy_release_agent.write_text('legacy')
    legacy_comments_rule = tmp_path / '.claude' / 'rules' / 'minimal-comments.md'
    legacy_comments_rule.parent.mkdir(parents=True)
    legacy_comments_rule.write_text('legacy')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings())
    await post_process_steps(settings)
    assert not legacy_cursor.exists()
    assert not legacy_gh.exists()
    assert not legacy_claude_dist.exists()
    assert not legacy_release_agent.exists()
    assert not legacy_comments_rule.exists()


@pytest.mark.parametrize('project_type', ['python', 'c++', 'other'])
async def test_post_process_steps_removes_scan_build_workflows(tmp_path: Path,
                                                               monkeypatch: pytest.MonkeyPatch,
                                                               mocker: MockerFixture,
                                                               project_type: str) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    workflows = tmp_path / '.github' / 'workflows'
    workflows.mkdir(parents=True)
    scan_build = workflows / 'scan-build.yml'
    scan_build.write_text('run: scan-build --use-cc=clang\n', encoding='utf-8')
    custom = workflows / 'analysis.yml'
    custom.write_text('run: scan-build --use-cc=clang\n', encoding='utf-8')
    pages = workflows / 'pages.yml'
    pages.write_text("name: 'scan-build-${{ github.sha }}'\n", encoding='utf-8')
    tests = workflows / 'tests.yml'
    tests.write_text('jobs:\n  test: {}\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = _make_settings(project_type=project_type)
    settings['github']['workflows'] = {'scan_build': {'workflow_file': 'analysis.yml'}}
    await post_process_steps(cast('Any', settings))
    assert not scan_build.exists()
    assert not custom.exists()
    assert not pages.exists()
    assert tests.exists()


async def test_post_process_steps_keeps_project_pages_workflow(tmp_path: Path,
                                                               monkeypatch: pytest.MonkeyPatch,
                                                               mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    pages = tmp_path / '.github' / 'workflows' / 'pages.yml'
    pages.parent.mkdir(parents=True)
    pages.write_text("name: 'Pages'\njobs:\n  build: {}\n", encoding='utf-8')
    _mock_subprocess(mocker)
    await post_process_steps(cast('Any', _make_settings(project_type='c++')))
    assert pages.exists()


@pytest.mark.parametrize(('scan_build', 'name'), [
    ({}, 'scan-build.yml'),
    ({
        'workflow_file': 'analysis.yml'
    }, 'analysis.yml'),
    ({
        'setup_steps': []
    }, 'scan-build.yml'),
])
async def test_post_process_steps_keeps_workflows_without_scan_build(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture,
        scan_build: dict[str, Any], name: str) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    workflow = tmp_path / '.github' / 'workflows' / name
    workflow.parent.mkdir(parents=True)
    workflow.write_text('jobs:\n  lint: {}\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = _make_settings(project_type='c++')
    if scan_build:
        settings['github']['workflows'] = {'scan_build': scan_build}
    await post_process_steps(cast('Any', settings))
    assert workflow.exists()


async def test_post_process_steps_removes_default_scan_build_workflow_without_file_setting(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture,
        caplog: pytest.LogCaptureFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    workflow = tmp_path / '.github' / 'workflows' / 'scan-build.yml'
    workflow.parent.mkdir(parents=True)
    workflow.write_text('run: scan-build make\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = _make_settings(project_type='c++')
    settings['github']['workflows'] = {'scan_build': {'setup_steps': []}}
    with caplog.at_level(logging.INFO):
        await post_process_steps(cast('Any', settings))
    assert not workflow.exists()
    assert 'Removed `.github/workflows/scan-build.yml`' in caplog.text


@pytest.mark.parametrize(('languages', 'paths', 'content', 'removed', 'want_codeql'), [
    (['actions'], ['Project'], 'Usage: static-analysis.py --sarif FILE_OR_DIRECTORY', True, True),
    (['c-cpp', 'actions'], [], 'Usage: static-analysis.py --sarif FILE_OR_DIRECTORY', True, True),
    (['c-cpp', 'actions'], ['src'
                            ], 'Usage: static-analysis.py --sarif FILE_OR_DIRECTORY', False, True),
    (['cpp'], ['src'], 'Usage: static-analysis.py --sarif FILE_OR_DIRECTORY', False, True),
    (['c-cpp'], ['src'], 'Usage: static-analysis.py --sarif FILE_OR_DIRECTORY', True, False),
    (['actions'], ['Project'], 'print("project script")', False, True),
])
async def test_post_process_steps_removes_unused_analysis_helper(tmp_path: Path,
                                                                 monkeypatch: pytest.MonkeyPatch,
                                                                 mocker: MockerFixture,
                                                                 languages: list[str],
                                                                 paths: list[str], content: str, *,
                                                                 removed: bool,
                                                                 want_codeql: bool) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    helper = tmp_path / '.github' / 'scripts' / 'static-analysis.py'
    helper.parent.mkdir(parents=True)
    helper.write_text(content, encoding='utf-8')
    _mock_subprocess(mocker)
    settings = _make_settings(project_type='other',
                              static_analysis_paths=paths,
                              want_codeql=want_codeql)
    settings['github']['codeql'] = {'languages': languages}
    await post_process_steps(cast('Any', settings))
    assert helper.exists() is not removed


@pytest.mark.parametrize(('want_scan_build', 'workflow_settings', 'expected'), [
    (True, False, 'Delete `want_scan_build` from'),
    (False, False, 'Delete `want_scan_build` from'),
    (None, True, 'Delete `github.workflows.scan_build` from'),
    (True, True, 'Delete `want_scan_build` and `github.workflows.scan_build` from'),
])
async def test_post_process_steps_warns_about_scan_build_settings(tmp_path: Path,
                                                                  monkeypatch: pytest.MonkeyPatch,
                                                                  mocker: MockerFixture,
                                                                  caplog: pytest.LogCaptureFixture,
                                                                  expected: str, *,
                                                                  want_scan_build: bool | None,
                                                                  workflow_settings: bool) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    settings = _make_settings(project_type='c++')
    if want_scan_build is not None:
        settings['want_scan_build'] = want_scan_build
    if workflow_settings:
        settings['github']['workflows'] = {'scan_build': {'setup_steps': []}}
    with caplog.at_level(logging.WARNING):
        await post_process_steps(cast('Any', settings))
    assert 'scan-build support was removed' in caplog.text
    assert expected in caplog.text


async def test_post_process_steps_does_not_warn_without_scan_build_settings(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture,
        caplog: pytest.LogCaptureFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    with caplog.at_level(logging.WARNING):
        await post_process_steps(cast('Any', _make_settings(project_type='c++')))
    assert 'scan-build support was removed' not in caplog.text


async def test_post_process_steps_creates_wiswa_ci_cache_dirs(tmp_path: Path,
                                                              monkeypatch: pytest.MonkeyPatch,
                                                              mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_ai=True))
    await post_process_steps(settings)
    for subdir in ('mypy', 'ruff', 'uv', 'yarn'):
        assert (tmp_path / '.wiswa-ci' / 'cache' / subdir).is_dir()


async def test_post_process_steps_skips_cache_dirs_when_no_ai(tmp_path: Path,
                                                              monkeypatch: pytest.MonkeyPatch,
                                                              mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_ai=False))
    await post_process_steps(settings)
    assert not (tmp_path / '.wiswa-ci' / 'cache').exists()


async def test_post_process_steps_python_no_tests(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                  mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / 'tests').mkdir()
    (tmp_path / 'tests/test_foo.py').write_text('pass')
    (tmp_path / '.github/workflows').mkdir(parents=True)
    (tmp_path / '.github/workflows/tests.yml').write_text('test')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_tests=False))
    await post_process_steps(settings)
    assert not (tmp_path / 'tests').exists()
    assert not (tmp_path / '.github/workflows/tests.yml').exists()


async def test_post_process_steps_python_no_tests_removes_launch_json(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / '.vscode').mkdir()
    (tmp_path / '.vscode/launch.json').write_text('{}')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(want_tests=False,
                       vscode={'launch': {
                           'configurations': [{
                               'name': 'Run tests'
                           }]
                       }}))
    await post_process_steps(settings)
    assert not (tmp_path / '.vscode/launch.json').exists()


async def test_post_process_steps_python_no_docs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                 mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / 'docs').mkdir()
    (tmp_path / 'docs/conf.py').write_text('pass')
    (tmp_path / '.readthedocs.yaml').write_text('test')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_docs=False))
    await post_process_steps(settings)
    assert not (tmp_path / 'docs').exists()
    assert not (tmp_path / '.readthedocs.yaml').exists()


@pytest.mark.parametrize('want_docs', [False, True])
async def test_post_process_steps_docs_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                            mocker: MockerFixture, *, want_docs: bool) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / '.readthedocs.yaml').write_text('test')
    create_process = mocker.patch('wiswa.tool.utils.postprocess.asyncio.create_subprocess_exec',
                                  return_value=AsyncMock(returncode=0))
    create_process.return_value.communicate.return_value = (b'', b'')
    settings = cast('Any', _make_settings(project_type='docs-only', want_docs=want_docs))
    await post_process_steps(settings)
    commands = [call.args for call in create_process.call_args_list]
    assert ('uv', '--quiet', 'lock', '--upgrade') in commands
    assert ('uv', '--quiet', 'sync', '--all-groups') in commands
    assert not any('ruff' in command for command in commands)
    assert (tmp_path / '.readthedocs.yaml').exists() is want_docs


@pytest.mark.parametrize('workflow_file', ['codeql.yml', 'codeql-actions.yml'])
async def test_post_process_steps_python_no_codeql(workflow_file: str, tmp_path: Path,
                                                   monkeypatch: pytest.MonkeyPatch,
                                                   mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / '.github/workflows').mkdir(parents=True)
    workflow = tmp_path / '.github/workflows' / workflow_file
    workflow.write_text('test')
    custom = tmp_path / '.github/workflows/custom-codeql.yml'
    custom.write_text('custom')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_codeql=False))
    settings['github']['codeql'] = {'workflow_file': workflow_file}
    await post_process_steps(settings)
    assert not workflow.exists()
    assert custom.read_text() == 'custom'


async def test_post_process_steps_python_no_appimage(tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch,
                                                     mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / '.github/workflows').mkdir(parents=True)
    (tmp_path / '.github/workflows/appimage.yml').write_text('test')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_appimage=False))
    await post_process_steps(settings)
    assert not (tmp_path / '.github/workflows/appimage.yml').exists()


def _make_workflow_files(tmp_path: Path, *names: str) -> None:
    workflows = tmp_path / '.github/workflows'
    workflows.mkdir(parents=True, exist_ok=True)
    for name in names:
        (workflows / name).write_text('test', encoding='utf-8')


async def test_post_process_steps_python_deletes_pyinstaller_when_flag_false(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _make_workflow_files(tmp_path, 'pyinstaller.yml')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_pyinstaller=False, want_appimage=False))
    await post_process_steps(settings)
    assert not (tmp_path / '.github/workflows/pyinstaller.yml').exists()


async def test_post_process_steps_python_keeps_workflows_when_flags_true(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _make_workflow_files(tmp_path, 'appimage.yml', 'pyinstaller.yml')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_pyinstaller=True, want_appimage=True))
    await post_process_steps(settings)
    assert (tmp_path / '.github/workflows/appimage.yml').exists()
    assert (tmp_path / '.github/workflows/pyinstaller.yml').exists()


async def test_post_process_steps_deletes_snap_files_when_flag_false(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _make_workflow_files(tmp_path, 'snap.yml')
    (tmp_path / 'snapcraft.yaml').write_text('test', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_snap=False))
    await post_process_steps(settings)
    assert not (tmp_path / '.github/workflows/snap.yml').exists()
    assert not (tmp_path / 'snapcraft.yaml').exists()


async def test_post_process_steps_keeps_snap_files_when_flag_true(tmp_path: Path,
                                                                  monkeypatch: pytest.MonkeyPatch,
                                                                  mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _make_workflow_files(tmp_path, 'snap.yml')
    (tmp_path / 'snapcraft.yaml').write_text('test', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_snap=True))
    await post_process_steps(settings)
    assert (tmp_path / '.github/workflows/snap.yml').exists()
    assert (tmp_path / 'snapcraft.yaml').exists()


async def test_post_process_steps_deletes_flatpak_files_when_flag_false(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _make_workflow_files(tmp_path, 'flatpak.yml')
    (tmp_path / 'org.example.MyApp.yml').write_text('test', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any',
                    _make_settings(publishing={'flathub': 'org.example.MyApp'}, want_flatpak=False))
    await post_process_steps(settings)
    assert not (tmp_path / '.github/workflows/flatpak.yml').exists()
    assert not (tmp_path / 'org.example.MyApp.yml').exists()


async def test_post_process_steps_keeps_flatpak_files_when_flag_true(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _make_workflow_files(tmp_path, 'flatpak.yml')
    (tmp_path / 'org.example.MyApp.yml').write_text('test', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any',
                    _make_settings(publishing={'flathub': 'org.example.MyApp'}, want_flatpak=True))
    await post_process_steps(settings)
    assert (tmp_path / '.github/workflows/flatpak.yml').exists()
    assert (tmp_path / 'org.example.MyApp.yml').exists()


@pytest.mark.parametrize('app_id', ['', '   '])
async def test_post_process_steps_deletes_flatpak_workflow_without_app_id(
        app_id: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _make_workflow_files(tmp_path, 'flatpak.yml')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(publishing={'flathub': app_id}, want_flatpak=True))
    await post_process_steps(settings)
    assert not (tmp_path / '.github/workflows/flatpak.yml').exists()


async def test_post_process_steps_keeps_flatpak_manifest_when_app_id_cleared(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _make_workflow_files(tmp_path, 'flatpak.yml')
    (tmp_path / 'org.example.MyApp.yml').write_text('test', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(publishing={}, want_flatpak=False))
    await post_process_steps(settings)
    assert not (tmp_path / '.github/workflows/flatpak.yml').exists()
    assert (tmp_path / 'org.example.MyApp.yml').exists()


async def test_post_process_steps_keeps_snap_files_for_non_python_project(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'CMakeLists.txt').write_text('cmake_minimum_required(VERSION 3.20)')
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    _make_workflow_files(tmp_path, 'snap.yml')
    (tmp_path / 'snapcraft.yaml').write_text('test', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(project_type='c', want_snap=False))
    await post_process_steps(settings)
    assert (tmp_path / '.github/workflows/snap.yml').exists()
    assert (tmp_path / 'snapcraft.yaml').exists()


async def test_post_process_steps_keeps_flatpak_workflow_for_non_python_project(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'CMakeLists.txt').write_text('cmake_minimum_required(VERSION 3.20)')
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    _make_workflow_files(tmp_path, 'flatpak.yml')
    (tmp_path / 'org.example.MyApp.yml').write_text('test', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(project_type='c',
                       publishing={'flathub': 'org.example.MyApp'},
                       want_flatpak=False))
    await post_process_steps(settings)
    assert (tmp_path / '.github/workflows/flatpak.yml').exists()
    assert not (tmp_path / 'org.example.MyApp.yml').exists()


async def test_post_process_steps_python_want_man_with_man_dir(tmp_path: Path,
                                                               monkeypatch: pytest.MonkeyPatch,
                                                               mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    man_dir = tmp_path / 'man'
    man_dir.mkdir()
    (man_dir / 'mymod.1').write_text('.TH mymod 1')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_man=True))
    await post_process_steps(settings)


async def test_post_process_steps_python_want_man_without_man_dir(tmp_path: Path,
                                                                  monkeypatch: pytest.MonkeyPatch,
                                                                  mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_man=True, primary_module='mymod'))
    await post_process_steps(settings)


async def test_post_process_steps_python_no_yapf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                 mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_yapf=False))
    await post_process_steps(settings)
    pkg = json.loads((tmp_path / 'package.json').read_text(encoding='utf-8'))
    assert 'yarn prettier --check --ignore-unknown .' in pkg['scripts']['check-formatting']
    assert 'yarn prettier --write --ignore-unknown .' in pkg['scripts']['format']
    assert 'ruff format' in pkg['scripts']['check-formatting']
    assert 'ruff format' in pkg['scripts']['format']


async def test_post_process_steps_python_poetry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    pyproject = tmp_path / 'pyproject.toml'
    pyproject.write_text(
        '[tool.commitizen]\n'
        'version_files = ["wiswa/__init__.py:^__version__"]\n'
        '[tool.coverage]\nrun = {}\n'
        '[tool.pytest]\nini_options = {}\n'
        '[tool.yapf]\nbased_on_style = "pep8"\n'
        '[tool.yapfignore]\nignore_patterns = []\n'
        '[tool.ruff.lint]\nignore = []\n'
        '[tool.poetry.group.docs.dependencies]\nsphinx = "^7"\n'
        '[tool.poetry.group.tests.dependencies]\npytest = "^8"\n',
        encoding='utf-8')
    (tmp_path / 'package.json').write_text(
        '{"scripts": {"check-formatting": "old", "format": "old"}}', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(package_manager='poetry'))
    await post_process_steps(settings)


async def test_post_process_steps_python_poetry_no_docs_no_tests(tmp_path: Path,
                                                                 monkeypatch: pytest.MonkeyPatch,
                                                                 mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    pyproject = tmp_path / 'pyproject.toml'
    pyproject.write_text(
        '[tool.commitizen]\n'
        'version_files = ["wiswa/__init__.py:^__version__"]\n'
        '[tool.coverage]\nrun = {}\n'
        '[tool.pytest]\nini_options = {}\n'
        '[tool.yapf]\nbased_on_style = "pep8"\n'
        '[tool.yapfignore]\nignore_patterns = []\n'
        '[tool.ruff.lint]\nignore = []\n'
        '[tool.poetry.group.docs.dependencies]\nsphinx = "^7"\n'
        '[tool.poetry.group.tests.dependencies]\npytest = "^8"\n',
        encoding='utf-8')
    (tmp_path / 'package.json').write_text(
        '{"scripts": {"check-formatting": "old", "format": "old"}}', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any',
                    _make_settings(package_manager='poetry', want_docs=False, want_tests=False))
    await post_process_steps(settings)


async def test_post_process_steps_unknown_type_warns(tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch,
                                                     mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    _mock_subprocess(mocker)
    mock_log = mocker.patch('wiswa.tool.utils.postprocess.log')
    settings = cast('Any', _make_settings(project_type='generic', _readme_existed=False))
    await post_process_steps(settings)
    mock_log.warning.assert_called_once()


async def test_post_process_steps_checks_readme_badges(tmp_path: Path,
                                                       monkeypatch: pytest.MonkeyPatch,
                                                       mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# My Project\n\n[![old badge](http://example.com)]\n\nContent here.\n',
                      encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=True))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert '# My Project' in content
    assert 'WISWA-GENERATED-README:START' in content
    assert 'WISWA-GENERATED-README:STOP' in content


async def test_post_process_steps_readme_badges_replace_delimited_region_only(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text(
        '# My Project\n\n'
        '<!-- WISWA-GENERATED-README:START -->\n'
        '[![stale](http://example.com/stale)]\n'
        '<!-- WISWA-GENERATED-README:STOP -->\n\n'
        'Keep this paragraph.\n',
        encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=True))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'stale' not in content
    assert 'Keep this paragraph.' in content
    assert content.count('<!-- WISWA-GENERATED-README:START -->') == 1
    assert content.count('<!-- WISWA-GENERATED-README:STOP -->') == 1
    start = content.index('<!-- WISWA-GENERATED-README:START -->')
    stop = content.index('<!-- WISWA-GENERATED-README:STOP -->')
    assert start < stop


async def test_post_process_steps_readme_badges_unclosed_start_falls_back_to_legacy(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture,
        caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger='wiswa.tool.utils.postprocess')
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text(
        '# My Project\n\n'
        '<!-- WISWA-GENERATED-README:START -->\n'
        '[![old badge](http://example.com)]\n\n'
        'Content here.\n',
        encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=True))
    await post_process_steps(settings)
    assert 'without a matching' in caplog.text
    content = readme.read_text(encoding='utf-8')
    assert 'WISWA-GENERATED-README:STOP' in content


async def test_post_process_steps_checks_readme_badges_even_if_flag_false(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# My Project\n\n[![old badge](http://example.com)]\n\nContent here.\n',
                      encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=False))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'old badge' not in content
    assert '# My Project' in content
    assert 'WISWA-GENERATED-README:START' in content
    assert 'WISWA-GENERATED-README:STOP' in content


async def test_post_process_steps_readme_not_existed(tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch,
                                                     mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=False))
    await post_process_steps(settings)


async def test_post_process_steps_readme_removed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                 mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=True))
    await post_process_steps(settings)


async def test_post_process_steps_updates_changelog_reference_urls(tmp_path: Path,
                                                                   monkeypatch: pytest.MonkeyPatch,
                                                                   mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / 'poetry.lock').write_text('lock')
    changelog = tmp_path / 'CHANGELOG.md'
    changelog.write_text(
        '# Changelog\n\nThe format is based on [Keep a Changelog]'
        '(https://keepachangelog.com/en/1.0.0/), and this project adheres to [Semantic Versioning]'
        '(https://semver.org/spec/v1.2.3.html).\n',
        encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings())
    await post_process_steps(settings)
    body = changelog.read_text(encoding='utf-8')
    assert 'https://keepachangelog.com/en/1.1.1/' in body
    assert 'https://semver.org/spec/v2.0.0.html' in body
    assert 'keepachangelog.com/en/1.0.0' not in body
    assert 'semver.org/spec/v1.2.3.html' not in body


async def test_post_process_steps_changelog_urls_resolve_from_github(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / 'poetry.lock').write_text('lock')
    changelog = tmp_path / 'CHANGELOG.md'
    changelog.write_text(
        '# Changelog\n\nThe format is based on [Keep a Changelog]'
        '(https://keepachangelog.com/en/0.3.0/), and this project adheres to [Semantic Versioning]'
        '(https://semver.org/spec/v0.0.0.html).\n',
        encoding='utf-8')
    _mock_subprocess(mocker)
    mocker.patch('wiswa.tool.utils.postprocess.get_github_release_latest_tag',
                 new_callable=AsyncMock,
                 side_effect=['v9.9.9', '3.0.0'])
    session = mocker.MagicMock()
    session.head = AsyncMock(return_value=mocker.MagicMock(ok=True))
    settings = cast('Any', _make_settings())
    await post_process_steps(settings, session=session)
    body = changelog.read_text(encoding='utf-8')
    assert 'https://semver.org/spec/v3.0.0.html' in body
    assert 'https://keepachangelog.com/en/9.9.9/' in body
    assert 'https://keepachangelog.com/en/1.1.1/' not in body


async def test_post_process_steps_changelog_keepachangelog_resolution_failure_fallback(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / 'poetry.lock').write_text('lock')
    changelog = tmp_path / 'CHANGELOG.md'
    changelog.write_text(
        '# Changelog\n\nThe format is based on [Keep a Changelog]'
        '(https://keepachangelog.com/en/0.3.0/), and this project adheres to [Semantic Versioning]'
        '(https://semver.org/spec/v0.0.0.html).\n',
        encoding='utf-8')
    _mock_subprocess(mocker)
    mocker.patch('wiswa.tool.utils.postprocess.get_github_release_latest_tag',
                 new_callable=AsyncMock,
                 side_effect=[niquests.RequestException('simulated'), 'v2.0.0'])
    settings = cast('Any', _make_settings())
    await post_process_steps(settings, session=mocker.MagicMock())
    body = changelog.read_text(encoding='utf-8')
    assert 'https://keepachangelog.com/en/1.1.1/' in body
    assert 'https://semver.org/spec/v2.0.0.html' in body


async def test_post_process_steps_changelog_semver_resolution_failure_fallback(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / 'poetry.lock').write_text('lock')
    changelog = tmp_path / 'CHANGELOG.md'
    changelog.write_text(
        '# Changelog\n\nThe format is based on [Keep a Changelog]'
        '(https://keepachangelog.com/en/0.3.0/), and this project adheres to [Semantic Versioning]'
        '(https://semver.org/spec/v0.0.0.html).\n',
        encoding='utf-8')
    _mock_subprocess(mocker)
    mocker.patch('wiswa.tool.utils.postprocess.get_github_release_latest_tag',
                 new_callable=AsyncMock,
                 side_effect=['v9.9.9', niquests.RequestException('simulated')])
    session = mocker.MagicMock()
    session.head = AsyncMock(return_value=mocker.MagicMock(ok=True))
    settings = cast('Any', _make_settings())
    await post_process_steps(settings, session=session)
    body = changelog.read_text(encoding='utf-8')
    assert 'https://keepachangelog.com/en/9.9.9/' in body
    assert 'https://semver.org/spec/v2.0.0.html' in body


async def test_post_process_steps_changelog_keepachangelog_url_unreachable_fallback(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / 'poetry.lock').write_text('lock')
    changelog = tmp_path / 'CHANGELOG.md'
    changelog.write_text(
        '# Changelog\n\nThe format is based on [Keep a Changelog]'
        '(https://keepachangelog.com/en/0.3.0/), and this project adheres to [Semantic Versioning]'
        '(https://semver.org/spec/v0.0.0.html).\n',
        encoding='utf-8')
    _mock_subprocess(mocker)
    mocker.patch('wiswa.tool.utils.postprocess.get_github_release_latest_tag',
                 new_callable=AsyncMock,
                 side_effect=['v1.1.2', '2.0.0'])
    session = mocker.MagicMock()
    session.head = AsyncMock(return_value=mocker.MagicMock(ok=False))
    settings = cast('Any', _make_settings())
    await post_process_steps(settings, session=session)
    body = changelog.read_text(encoding='utf-8')
    assert 'https://keepachangelog.com/en/1.1.1/' in body
    assert 'https://keepachangelog.com/en/1.1.2/' not in body
    assert 'https://semver.org/spec/v2.0.0.html' in body


async def test_post_process_steps_changelog_keepachangelog_url_head_request_fails_fallback(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / 'poetry.lock').write_text('lock')
    changelog = tmp_path / 'CHANGELOG.md'
    changelog.write_text(
        '# Changelog\n\nThe format is based on [Keep a Changelog]'
        '(https://keepachangelog.com/en/0.3.0/), and this project adheres to [Semantic Versioning]'
        '(https://semver.org/spec/v0.0.0.html).\n',
        encoding='utf-8')
    _mock_subprocess(mocker)
    mocker.patch('wiswa.tool.utils.postprocess.get_github_release_latest_tag',
                 new_callable=AsyncMock,
                 side_effect=['v1.1.2', '2.0.0'])
    session = mocker.MagicMock()
    session.head = AsyncMock(side_effect=niquests.RequestException('simulated'))
    settings = cast('Any', _make_settings())
    await post_process_steps(settings, session=session)
    body = changelog.read_text(encoding='utf-8')
    assert 'https://keepachangelog.com/en/1.1.1/' in body
    assert 'https://keepachangelog.com/en/1.1.2/' not in body


async def test_post_process_steps_changelog_skips_rewrite_when_no_matching_links(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / 'poetry.lock').write_text('lock')
    changelog = tmp_path / 'CHANGELOG.md'
    original = '# Changelog\n\nNo boilerplate hyperlinks here.\n'
    changelog.write_text(original, encoding='utf-8')
    _mock_subprocess(mocker)
    mocker.patch('wiswa.tool.utils.postprocess.get_github_release_latest_tag',
                 new_callable=AsyncMock,
                 side_effect=['v9.9.9', 'v9.9.9'])
    session = mocker.MagicMock()
    session.head = AsyncMock(return_value=mocker.MagicMock(ok=True))
    settings = cast('Any', _make_settings())
    await post_process_steps(settings, session=session)
    assert changelog.read_text(encoding='utf-8') == original


@pytest.mark.parametrize('vscode', [{'launch': None}, {}])
async def test_post_process_steps_python_no_tests_no_launch_vscode(vscode: dict[str, Any],
                                                                   tmp_path: Path,
                                                                   monkeypatch: pytest.MonkeyPatch,
                                                                   mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(want_tests=False, vscode=vscode))
    await post_process_steps(settings)


async def test_post_process_steps_python_no_tests_multiple_launch_configs(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / '.vscode').mkdir()
    (tmp_path / '.vscode/launch.json').write_text('{}')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(
            want_tests=False,
            vscode={'launch': {
                'configurations': [{
                    'name': 'Run tests'
                }, {
                    'name': 'Debug'
                }]
            }}))
    await post_process_steps(settings)
    assert (tmp_path / '.vscode/launch.json').exists()


async def test_post_process_steps_badges_c_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                   mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(project_type='c', _readme_existed=True))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert '# Project' in content


async def test_post_process_steps_badges_cpp_project(tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch,
                                                     mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(project_type='c++', _readme_existed=True))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'C++' in content or '# Project' in content


async def test_post_process_steps_badges_lua_project(tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch,
                                                     mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(project_type='lua', _readme_existed=True))
    await post_process_steps(settings)


async def test_post_process_steps_badges_xcode_project(tmp_path: Path,
                                                       monkeypatch: pytest.MonkeyPatch,
                                                       mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(project_type='xcode', _readme_existed=True))
    await post_process_steps(settings)


async def test_post_process_steps_badges_use_github_project_name_not_project_name(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True,
                       project_name='my-pypi-name',
                       github_project_name='my-github-repo',
                       want_tests=True,
                       want_codeql=True,
                       want_docs=True))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'my-github-repo' in content
    assert 'testuser/my-github-repo' in content
    assert 'testuser/my-pypi-name' not in content


@pytest.mark.parametrize('workflow_file', ['codeql.yml', 'codeql-actions.yml'])
async def test_post_process_steps_badges_github_with_tests_codeql(workflow_file: str,
                                                                  tmp_path: Path,
                                                                  monkeypatch: pytest.MonkeyPatch,
                                                                  mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True, want_tests=True, want_codeql=True, want_docs=True))
    settings['github']['codeql'] = {'workflow_file': workflow_file}
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'Tests' in content
    assert 'CodeQL' in content
    assert f'/actions/workflows/{workflow_file}/badge.svg' in content
    assert 'Coverage' in content
    assert 'Documentation' in content


async def test_post_process_steps_badges_not_using_github(tmp_path: Path,
                                                          monkeypatch: pytest.MonkeyPatch,
                                                          mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=True, using_github=False))
    await post_process_steps(settings)


_LIVE_PRE_COMMIT_BADGE = ('[![pre-commit.ci status](https://results.pre-commit.ci/badge/github/'
                          'testuser/myproject/master.svg)]'
                          '(https://results.pre-commit.ci/latest/github/testuser/myproject/master)')
_STATIC_PRE_COMMIT_BADGE = ('[![pre-commit](https://img.shields.io/badge/'
                            'pre--commit-enabled-brightgreen?logo=pre-commit)]'
                            '(https://github.com/pre-commit/pre-commit)')


@pytest.mark.parametrize(('overrides', 'expected', 'unexpected'),
                         [({}, _LIVE_PRE_COMMIT_BADGE, _STATIC_PRE_COMMIT_BADGE),
                          ({
                              'private': True
                          }, _STATIC_PRE_COMMIT_BADGE, _LIVE_PRE_COMMIT_BADGE),
                          ({
                              'using_github': False
                          }, _STATIC_PRE_COMMIT_BADGE, _LIVE_PRE_COMMIT_BADGE)])
async def test_post_process_steps_badges_pre_commit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                    mocker: MockerFixture, overrides: dict[str,
                                                                                           Any],
                                                    expected: str, unexpected: str) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=True, **overrides))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert expected in content
    assert unexpected not in content


async def test_post_process_steps_badges_docs_github_pages_workflow(tmp_path: Path,
                                                                    monkeypatch: pytest.MonkeyPatch,
                                                                    mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    workflows_dir = tmp_path / '.github' / 'workflows'
    workflows_dir.mkdir(parents=True, exist_ok=True)
    (workflows_dir / 'pages.yml').write_text(
        'jobs:\n  deploy:\n'
        '    uses: actions/deploy-pages@v4\n', encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    mocker.patch('wiswa.tool.utils.postprocess.get_github_pages_build_type',
                 return_value='workflow')
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True, want_docs=True, project_type='c++', using_github=True))
    await post_process_steps(settings, session=mocker.MagicMock())
    content = readme.read_text(encoding='utf-8')
    assert 'GitHub Pages' in content
    assert 'actions/workflows/pages.yml/badge.svg' in content
    assert 'https://testuser.github.io/myproject/' in content


async def test_post_process_steps_badges_docs_github_pages_legacy(tmp_path: Path,
                                                                  monkeypatch: pytest.MonkeyPatch,
                                                                  mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    mocker.patch('wiswa.tool.utils.postprocess.get_github_pages_build_type', return_value='legacy')
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True, want_docs=True, project_type='c++', using_github=True))
    await post_process_steps(settings, session=mocker.MagicMock())
    content = readme.read_text(encoding='utf-8')
    assert 'pages-build-deployment' in content
    assert 'pages/pages-build-deployment/badge.svg' in content
    assert 'https://testuser.github.io/myproject/' in content


async def test_post_process_steps_badges_docs_github_pages_user_site_legacy(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    mocker.patch('wiswa.tool.utils.postprocess.get_github_pages_build_type', return_value='legacy')
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True,
                       want_docs=True,
                       project_type='c++',
                       using_github=True,
                       github_project_name='testuser.github.io',
                       repository_uri='https://github.com/testuser/testuser.github.io',
                       github={
                           'username': 'testuser',
                           'immutable_releases': True,
                           'pages_uri': 'https://testuser.github.io/'
                       }))
    await post_process_steps(settings, session=mocker.MagicMock())
    content = readme.read_text(encoding='utf-8')
    assert '](https://testuser.github.io/)' in content
    assert 'testuser.github.io/testuser.github.io' not in content
    assert ('https://github.com/testuser/testuser.github.io/actions/workflows/'
            'pages/pages-build-deployment/badge.svg') in content


async def test_post_process_steps_badges_docs_github_pages_user_site_workflow(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    workflows_dir = tmp_path / '.github' / 'workflows'
    workflows_dir.mkdir(parents=True, exist_ok=True)
    (workflows_dir / 'pages.yml').write_text(
        'jobs:\n  deploy:\n'
        '    uses: actions/deploy-pages@v4\n', encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    mocker.patch('wiswa.tool.utils.postprocess.get_github_pages_build_type',
                 return_value='workflow')
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True,
                       want_docs=True,
                       project_type='c++',
                       using_github=True,
                       github_project_name='testuser.github.io',
                       repository_uri='https://github.com/testuser/testuser.github.io',
                       github={
                           'username': 'testuser',
                           'immutable_releases': True,
                           'pages_uri': 'https://testuser.github.io/'
                       }))
    await post_process_steps(settings, session=mocker.MagicMock())
    content = readme.read_text(encoding='utf-8')
    assert 'GitHub Pages' in content
    assert '](https://testuser.github.io/)' in content
    assert 'testuser.github.io/testuser.github.io' not in content


async def test_post_process_steps_badges_docs_github_pages_workflow_no_workflow_file(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    mocker.patch('wiswa.tool.utils.postprocess.get_github_pages_build_type',
                 return_value='workflow')
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True, want_docs=True, project_type='c++', using_github=True))
    await post_process_steps(settings, session=mocker.MagicMock())
    content = readme.read_text(encoding='utf-8')
    assert 'GitHub Pages' not in content
    assert 'pages-build-deployment' not in content


async def test_post_process_steps_badges_docs_github_pages_workflow_no_matching_file(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    workflows_dir = tmp_path / '.github' / 'workflows'
    workflows_dir.mkdir(parents=True, exist_ok=True)
    (workflows_dir / 'ci.yml').write_text('jobs:\n  build:\n    runs-on: ubuntu-latest\n',
                                          encoding='utf-8')
    (workflows_dir / 'qa.yml').write_text('jobs:\n  lint:\n    runs-on: ubuntu-latest\n',
                                          encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    mocker.patch('wiswa.tool.utils.postprocess.get_github_pages_build_type',
                 return_value='workflow')
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True, want_docs=True, project_type='c++', using_github=True))
    await post_process_steps(settings, session=mocker.MagicMock())
    content = readme.read_text(encoding='utf-8')
    assert 'GitHub Pages' not in content


async def test_post_process_steps_badges_private_skips_github_pages(tmp_path: Path,
                                                                    monkeypatch: pytest.MonkeyPatch,
                                                                    mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True,
                       want_docs=True,
                       private=True,
                       project_type='c++',
                       using_github=True))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'GitHub Pages' not in content


async def test_post_process_steps_badges_python_poetry_django(tmp_path: Path,
                                                              monkeypatch: pytest.MonkeyPatch,
                                                              mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True,
                       using_django=True,
                       package_manager='poetry',
                       python_deps={'main': {
                           'numpy': '>=1'
                       }}))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'Django' in content
    assert 'Poetry' in content
    assert 'numpy' in content


async def test_post_process_steps_badges_use_pypi_name_for_registry_badges(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True,
                       project_name='myproject',
                       pypi_project_name='other-name'))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'static.pepy.tech/badge/other-name/month' in content
    assert 'pepy.tech/project/other-name)' in content
    assert 'img.shields.io/pypi/v/other-name' in content
    assert 'pepy.tech/badge/myproject' not in content
    assert 'pepy.tech/project/myproject' not in content
    assert 'img.shields.io/pypi/v/myproject' not in content


async def test_post_process_steps_badges_private_project(tmp_path: Path,
                                                         monkeypatch: pytest.MonkeyPatch,
                                                         mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=True, private=True))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    lower = content.lower()
    assert 'pypi.org/project' not in lower
    assert 'pepy.tech' not in lower
    assert 'readthedocs.org' not in lower
    assert 'coveralls.io' not in lower
    assert 'img.shields.io/pypi/' not in lower
    assert '/stargazers)' not in lower


async def test_post_process_steps_badges_private_python_skips_numpy_pypi_badge(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True, private=True, python_deps={'main': {
            'numpy': '>=1'
        }}))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'pypi.org/project/numpy' not in content.lower()


async def test_post_process_steps_badges_typescript_project(tmp_path: Path,
                                                            monkeypatch: pytest.MonkeyPatch,
                                                            mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(project_type='typescript',
                       _readme_existed=True,
                       package_json={
                           'dependencies': {
                               'react': '^18',
                               'next': '^14'
                           },
                           'devDependencies': {
                               'eslint': '^8',
                               'vitest': '^4'
                           }
                       }))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'TypeScript' in content
    assert 'https://img.shields.io/npm/v/myproject' in content
    assert 'https://img.shields.io/npm/dm/myproject' in content
    assert 'https://www.npmjs.com/package/myproject' in content


async def test_post_process_steps_badges_typescript_private_skips_npm_badges(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(project_type='typescript',
                       _readme_existed=True,
                       private=True,
                       package_json={
                           'dependencies': {
                               'react': '^18',
                               'next': '^14'
                           },
                           'devDependencies': {
                               'eslint': '^8',
                               'vitest': '^4'
                           }
                       }))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'npmjs.com' not in content
    assert 'TypeScript' in content
    assert 'Next.js' in content


async def test_post_process_steps_badges_typescript_non_npmjs_registry_skips_npm_badges(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(project_type='typescript',
                       _readme_existed=True,
                       package_json={
                           'dependencies': {},
                           'devDependencies': {},
                           'publishConfig': {
                               'registry': 'https://npm.pkg.github.com'
                           }
                       }))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'img.shields.io/npm/v/' not in content
    assert 'img.shields.io/npm/dm/' not in content
    assert 'TypeScript' in content


async def test_post_process_steps_badges_typescript_spoofed_registry_rejected(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(project_type='typescript',
                       _readme_existed=True,
                       package_json={
                           'dependencies': {},
                           'devDependencies': {},
                           'publishConfig': {
                               'registry': 'https://registry.npmjs.org.evil.example/'
                           }
                       }))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'img.shields.io/npm/v/' not in content
    assert 'img.shields.io/npm/dm/' not in content


async def test_post_process_steps_badges_dockerfile_exists(tmp_path: Path,
                                                           monkeypatch: pytest.MonkeyPatch,
                                                           mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    (tmp_path / 'Dockerfile').write_text('FROM python:3.13')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=True))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'Docker' in content


async def test_post_process_steps_badges_cmake_c(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                 mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'CMakeLists.txt').write_text('cmake_minimum_required(VERSION 3.20)')
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(project_type='c', _readme_existed=True))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'CMake' in content


async def test_post_process_steps_social_badges(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True,
                       keywords=['dotnet', 'ffmpeg', 'kde', 'qt', 'swift'],
                       social={
                           'bsky': 'testuser',
                           'buymeacoffee': 'testuser',
                           'calendly': {
                               'text': 'Book a call',
                               'uri': 'https://calendly.com/test'
                           },
                           'cashapp': '$testuser',
                           'libera_irc': 'testuser',
                           'mastodon': {
                               'id': '123456',
                               'domain': 'mastodon.social'
                           },
                           'patreon': 'testuser',
                           'slashdot': 'testuser',
                           'youtube': {
                               'text': 'My Channel',
                               'uri': 'https://youtube.com/@test'
                           },
                           'custom_badges': ['[![Custom](http://example.com)]']
                       }))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert '@testuser' in content
    assert 'Buy Me' in content or 'buymeacoffee' in content
    assert 'KDE%20Plasma-blue' in content
    assert 'KDE Plasma-blue' not in content


async def test_post_process_steps_social_badges_empty(tmp_path: Path,
                                                      monkeypatch: pytest.MonkeyPatch,
                                                      mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=True, social={}, keywords=[]))
    await post_process_steps(settings)


async def test_post_process_steps_python_uv_with_deps(tmp_path: Path,
                                                      monkeypatch: pytest.MonkeyPatch,
                                                      mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(
            _readme_existed=True,
            python_deps={'main': {
                'jinja': '>=3',
                'pydantic': '>=2',
                'sqlalchemy': '>=2'
            }},
            pyproject={'project': {
                'dependencies': ['pandas>=2', 'scrapy>=2']
            }}))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'Jinja' in content or 'jinja' in content


async def test_post_process_steps_stubs_only_skips_pytest_badge(tmp_path: Path,
                                                                monkeypatch: pytest.MonkeyPatch,
                                                                mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=True, stubs_only=True, want_tests=True))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'img.shields.io/badge/pytest-zz' not in content


async def test_post_process_steps_on_command_callback(tmp_path: Path,
                                                      monkeypatch: pytest.MonkeyPatch,
                                                      mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any', _make_settings())
    await post_process_steps(settings, on_command=commands.append)
    assert len(commands) > 0
    assert any('uv' in c for c in commands)


async def test_post_process_steps_uv_lock_has_upgrade_flag(tmp_path: Path,
                                                           monkeypatch: pytest.MonkeyPatch,
                                                           mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any', _make_settings())
    await post_process_steps(settings, on_command=commands.append)
    lock_cmds = [c for c in commands if 'uv' in c and 'lock' in c]
    assert len(lock_cmds) == 1
    assert '--upgrade' in lock_cmds[0]


async def test_post_process_steps_uv_quiet_by_default(tmp_path: Path,
                                                      monkeypatch: pytest.MonkeyPatch,
                                                      mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any', _make_settings())
    await post_process_steps(settings, on_command=commands.append)
    uv_cmds = [c for c in commands if c.startswith('uv')]
    assert all('--quiet' in c for c in uv_cmds)


async def test_post_process_steps_uv_no_quiet_in_debug(tmp_path: Path,
                                                       monkeypatch: pytest.MonkeyPatch,
                                                       mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any', _make_settings())
    await post_process_steps(settings, debug=True, on_command=commands.append)
    uv_cmds = [c for c in commands if c.startswith('uv')]
    assert all('--quiet' not in c for c in uv_cmds)


async def test_post_process_steps_poetry_quiet_by_default(tmp_path: Path,
                                                          monkeypatch: pytest.MonkeyPatch,
                                                          mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    pyproject = tmp_path / 'pyproject.toml'
    pyproject.write_text(
        '[tool.commitizen]\n'
        'version_files = ["wiswa/__init__.py:^__version__"]\n'
        '[tool.coverage]\nrun = {}\n'
        '[tool.pytest]\nini_options = {}\n'
        '[tool.yapf]\nbased_on_style = "pep8"\n'
        '[tool.yapfignore]\nignore_patterns = []\n'
        '[tool.ruff.lint]\nignore = []\n'
        '[tool.poetry.group.docs.dependencies]\nsphinx = "^7"\n'
        '[tool.poetry.group.tests.dependencies]\npytest = "^8"\n',
        encoding='utf-8')
    (tmp_path / 'package.json').write_text(
        '{"scripts": {"check-formatting": "old", "format": "old"}}', encoding='utf-8')
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any', _make_settings(package_manager='poetry'))
    await post_process_steps(settings, on_command=commands.append)
    poetry_cmds = [c for c in commands if c.startswith('poetry')]
    assert len(poetry_cmds) >= 4
    assert all('--quiet' in c for c in poetry_cmds)


async def test_post_process_steps_poetry_no_quiet_in_debug(tmp_path: Path,
                                                           monkeypatch: pytest.MonkeyPatch,
                                                           mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    pyproject = tmp_path / 'pyproject.toml'
    pyproject.write_text(
        '[tool.commitizen]\n'
        'version_files = ["wiswa/__init__.py:^__version__"]\n'
        '[tool.coverage]\nrun = {}\n'
        '[tool.pytest]\nini_options = {}\n'
        '[tool.yapf]\nbased_on_style = "pep8"\n'
        '[tool.yapfignore]\nignore_patterns = []\n'
        '[tool.ruff.lint]\nignore = []\n'
        '[tool.poetry.group.docs.dependencies]\nsphinx = "^7"\n'
        '[tool.poetry.group.tests.dependencies]\npytest = "^8"\n',
        encoding='utf-8')
    (tmp_path / 'package.json').write_text(
        '{"scripts": {"check-formatting": "old", "format": "old"}}', encoding='utf-8')
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any', _make_settings(package_manager='poetry'))
    await post_process_steps(settings, debug=True, on_command=commands.append)
    poetry_cmds = [c for c in commands if c.startswith('poetry')]
    assert len(poetry_cmds) >= 4
    assert all('--quiet' not in c for c in poetry_cmds)


async def test_post_process_steps_subprocess_failure(tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch,
                                                     mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    mock_proc = AsyncMock()
    mock_proc.communicate = AsyncMock(return_value=(b'', b''))
    mock_proc.returncode = 1
    mocker.patch('wiswa.tool.utils.postprocess.asyncio.create_subprocess_exec',
                 return_value=mock_proc)
    settings = cast('Any', _make_settings())
    with pytest.raises(RuntimeError, match='non-zero exit status'):
        await post_process_steps(settings)


async def test_post_process_steps_custom_project_badges(tmp_path: Path,
                                                        monkeypatch: pytest.MonkeyPatch,
                                                        mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(_readme_existed=True,
                       custom_project_badges=[{
                           'anchor': '[![High Priority](http://example.com/high.svg)',
                           'href': 'http://example.com/high',
                           'priority': -1
                       }, {
                           'anchor': '[![Low Priority](http://example.com/low.svg)',
                           'href': 'http://example.com/low',
                           'priority': 1
                       }]))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'High Priority' in content
    assert 'Low Priority' in content


async def test_post_process_steps_yarn_env_has_corepack_flag(tmp_path: Path,
                                                             monkeypatch: pytest.MonkeyPatch,
                                                             mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    mock_proc = AsyncMock()
    mock_proc.communicate = AsyncMock(return_value=(b'', b''))
    mock_proc.returncode = 0
    mock_create = mocker.patch('wiswa.tool.utils.postprocess.asyncio.create_subprocess_exec',
                               return_value=mock_proc)
    settings = cast('Any', _make_settings())
    await post_process_steps(settings)
    yarn_calls = [c for c in mock_create.call_args_list if c.args and c.args[0] == 'yarn']
    assert len(yarn_calls) == 4
    for call in yarn_calls:
        env = call.kwargs.get('env', {})
        assert env.get('COREPACK_ENABLE_DOWNLOAD_PROMPT') == '0'


async def test_post_process_steps_clang_format_expands_globs_and_literals(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    src = tmp_path / 'src'
    src.mkdir()
    (src / 'x.cpp').write_text('int x;\n', encoding='utf-8')
    mock_proc = AsyncMock()
    mock_proc.communicate = AsyncMock(return_value=(b'', b''))
    mock_proc.returncode = 0
    mock_create = mocker.patch('wiswa.tool.utils.postprocess.asyncio.create_subprocess_exec',
                               return_value=mock_proc)
    settings = cast(
        'Any',
        _make_settings(project_type='c',
                       clang_format_args=('src/*.cpp src/x.cpp orphaned.hpp orphaned.hpp'),
                       _readme_existed=False))
    await post_process_steps(settings)
    clang = [c for c in mock_create.call_args_list if c.args and c.args[0] == 'clang-format']
    assert len(clang) == 1
    cmd = clang[0].args
    assert '--in-place' in cmd
    assert cmd.count('src/x.cpp') == 1
    assert cmd.count('orphaned.hpp') == 1


async def test_post_process_steps_clang_format_skipped_when_no_paths(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    mock_proc = AsyncMock()
    mock_proc.communicate = AsyncMock(return_value=(b'', b''))
    mock_proc.returncode = 0
    mock_create = mocker.patch('wiswa.tool.utils.postprocess.asyncio.create_subprocess_exec',
                               return_value=mock_proc)
    settings = cast('Any',
                    _make_settings(project_type='c++', clang_format_args='', _readme_existed=False))
    await post_process_steps(settings)
    clang = [c for c in mock_create.call_args_list if c.args and c.args[0] == 'clang-format']
    assert clang == []


async def test_post_process_steps_non_python_removes_empty_qa_yml(tmp_path: Path,
                                                                  monkeypatch: pytest.MonkeyPatch,
                                                                  mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    workflows_dir = tmp_path / '.github' / 'workflows'
    workflows_dir.mkdir(parents=True, exist_ok=True)
    qa_yml = workflows_dir / 'qa.yml'
    qa_yml.write_text('jobs: {}', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(project_type='c++', _readme_existed=False))
    await post_process_steps(settings)
    assert not qa_yml.exists()


async def test_post_process_steps_badges_no_codeql_no_tests(tmp_path: Path,
                                                            monkeypatch: pytest.MonkeyPatch,
                                                            mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    workflows_dir = tmp_path / '.github' / 'workflows'
    workflows_dir.mkdir(parents=True, exist_ok=True)
    (workflows_dir / 'qa.yml').write_text('name: QA\n', encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=True, want_codeql=False,
                                          want_tests=False))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'CodeQL' not in content
    assert 'Tests' not in content
    assert 'QA' in content


async def test_post_process_steps_badges_no_qa_workflow(tmp_path: Path,
                                                        monkeypatch: pytest.MonkeyPatch,
                                                        mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=True))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'qa.yml' not in content


async def test_post_process_steps_badges_docs_non_python_non_github(tmp_path: Path,
                                                                    monkeypatch: pytest.MonkeyPatch,
                                                                    mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'package.json').write_text('{}', encoding='utf-8')
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast(
        'Any',
        _make_settings(project_type='c', _readme_existed=True, want_docs=True, using_github=False))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'readthedocs' not in content
    assert 'GitHub Pages' not in content


async def test_post_process_steps_badges_docs_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                   mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any',
                    _make_settings(project_type='docs-only', _readme_existed=True, want_docs=True))
    await post_process_steps(settings)
    assert 'readthedocs.org/projects/' in readme.read_text(encoding='utf-8')


async def test_post_process_steps_no_docs_badges(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                 mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    readme = tmp_path / 'README.md'
    readme.write_text('# Project\n\n[![old](http://example.com)]\n\nContent.\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(_readme_existed=True, want_docs=False))
    await post_process_steps(settings)
    content = readme.read_text(encoding='utf-8')
    assert 'readthedocs' not in content


def _export_settings(**overrides: Any) -> dict[str, Any]:
    er: dict[str, Any] = {
        'enabled': True,
        'format': 'requirements.txt',
        'output_filename': 'requirements.txt',
        'all_extras': False,
        'all_groups': False,
        'all_packages': False,
        'extra': [],
        'frozen': False,
        'group': [],
        'locked': False,
        'no_annotate': False,
        'no_default_groups': False,
        'no_dev': False,
        'no_editable': False,
        'no_emit_local': False,
        'no_emit_package': [],
        'no_emit_project': True,
        'no_emit_workspace': False,
        'no_extra': [],
        'no_group': [],
        'no_hashes': False,
        'no_header': False,
        'only_dev': False,
        'only_group': [],
        'package': [],
        'prune': [],
        'script': '',
        'with_hashes': True
    }
    return er | overrides


def _setup_poetry_project(tmp_path: Path) -> None:
    (tmp_path / 'pyproject.toml').write_text(
        '[tool.commitizen]\n'
        'version_files = ["wiswa/__init__.py:^__version__"]\n'
        '[tool.coverage]\nrun = {}\n'
        '[tool.pytest]\nini_options = {}\n'
        '[tool.yapf]\nbased_on_style = "pep8"\n'
        '[tool.yapfignore]\nignore_patterns = []\n'
        '[tool.ruff.lint]\nignore = []\n'
        '[tool.poetry.group.docs.dependencies]\nsphinx = "^7"\n'
        '[tool.poetry.group.tests.dependencies]\npytest = "^8"\n',
        encoding='utf-8')
    (tmp_path / 'package.json').write_text(
        '{"scripts": {"check-formatting": "old", "format": "old"}}', encoding='utf-8')


def _get_export_cmd(commands: list[str], tool: str = 'uv') -> str | None:
    for c in commands:
        if tool in c and 'export' in c:
            return c
    return None


async def test_post_process_steps_uv_export_defaults(tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch,
                                                     mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any', _make_settings(export_requirements=_export_settings()))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands)
    assert cmd is not None
    assert '--output-file requirements.txt' in cmd
    assert '--no-emit-project' in cmd
    assert '--format' not in cmd


async def test_post_process_steps_uv_export_disabled(tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch,
                                                     mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any', _make_settings())
    await post_process_steps(settings, on_command=commands.append)
    assert _get_export_cmd(commands) is None


async def test_post_process_steps_uv_export_all_flags(tmp_path: Path,
                                                      monkeypatch: pytest.MonkeyPatch,
                                                      mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast(
        'Any',
        _make_settings(export_requirements=_export_settings(format='pylock.toml',
                                                            output_filename='deps.txt',
                                                            all_extras=True,
                                                            all_groups=True,
                                                            all_packages=True,
                                                            extra=['docs'],
                                                            frozen=True,
                                                            group=['tests'],
                                                            locked=True,
                                                            no_annotate=True,
                                                            no_default_groups=True,
                                                            no_dev=True,
                                                            no_editable=True,
                                                            no_emit_local=True,
                                                            no_emit_package=['foo'],
                                                            no_emit_project=True,
                                                            no_emit_workspace=True,
                                                            no_extra=['bar'],
                                                            no_group=['ci'],
                                                            no_hashes=True,
                                                            no_header=True,
                                                            only_dev=True,
                                                            only_group=['lint'],
                                                            package=['pkg1'],
                                                            prune=['pkg2'],
                                                            script='script.py')))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands)
    assert cmd is not None
    for flag in ('--format pylock.toml', '--all-packages', '--package pkg1', '--prune pkg2',
                 '--extra docs', '--all-extras', '--no-extra bar', '--no-dev', '--only-dev',
                 '--group tests', '--no-group ci', '--no-default-groups', '--only-group lint',
                 '--all-groups', '--no-annotate', '--no-header', '--no-editable', '--no-hashes',
                 '--output-file deps.txt', '--no-emit-project', '--no-emit-workspace',
                 '--no-emit-local', '--no-emit-package foo', '--locked', '--frozen',
                 '--script script.py'):
        assert flag in cmd


async def test_post_process_steps_uv_export_with_hashes_false(tmp_path: Path,
                                                              monkeypatch: pytest.MonkeyPatch,
                                                              mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any', _make_settings(export_requirements=_export_settings(with_hashes=False)))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands)
    assert cmd is not None
    assert '--no-hashes' in cmd


async def test_post_process_steps_uv_export_hashes_default(tmp_path: Path,
                                                           monkeypatch: pytest.MonkeyPatch,
                                                           mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any', _make_settings(export_requirements=_export_settings()))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands)
    assert cmd is not None
    assert '--no-hashes' not in cmd


async def test_post_process_steps_uv_export_no_emit_project_false(tmp_path: Path,
                                                                  monkeypatch: pytest.MonkeyPatch,
                                                                  mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any',
                    _make_settings(export_requirements=_export_settings(no_emit_project=False)))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands)
    assert cmd is not None
    assert '--no-emit-project' not in cmd


async def test_post_process_steps_uv_export_pylock_derives_filename(tmp_path: Path,
                                                                    monkeypatch: pytest.MonkeyPatch,
                                                                    mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast(
        'Any',
        _make_settings(
            export_requirements=_export_settings(format='pylock.toml', output_filename='')))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands)
    assert cmd is not None
    assert '--output-file pylock.toml' in cmd


async def test_post_process_steps_uv_export_quiet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                  mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any', _make_settings(export_requirements=_export_settings()))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands)
    assert cmd is not None
    assert cmd.startswith('uv --quiet export')


async def test_post_process_steps_uv_export_debug_no_quiet(tmp_path: Path,
                                                           monkeypatch: pytest.MonkeyPatch,
                                                           mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any', _make_settings(export_requirements=_export_settings()))
    await post_process_steps(settings, debug=True, on_command=commands.append)
    cmd = _get_export_cmd(commands)
    assert cmd is not None
    assert '--quiet' not in cmd


async def test_post_process_steps_poetry_export_defaults(tmp_path: Path,
                                                         monkeypatch: pytest.MonkeyPatch,
                                                         mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_poetry_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast(
        'Any', _make_settings(package_manager='poetry', export_requirements=_export_settings()))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands, tool='poetry')
    assert cmd is not None
    assert '--format requirements.txt' in cmd
    assert '--output requirements.txt' in cmd
    assert '--with=dev' in cmd


async def test_post_process_steps_poetry_export_disabled(tmp_path: Path,
                                                         monkeypatch: pytest.MonkeyPatch,
                                                         mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_poetry_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast('Any', _make_settings(package_manager='poetry'))
    await post_process_steps(settings, on_command=commands.append)
    assert _get_export_cmd(commands, tool='poetry') is None


async def test_post_process_steps_poetry_export_all_groups(tmp_path: Path,
                                                           monkeypatch: pytest.MonkeyPatch,
                                                           mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_poetry_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast(
        'Any',
        _make_settings(package_manager='poetry',
                       export_requirements=_export_settings(all_groups=True)))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands, tool='poetry')
    assert cmd is not None
    assert '--with=dev,docs,tests' in cmd


async def test_post_process_steps_poetry_export_no_dev(tmp_path: Path,
                                                       monkeypatch: pytest.MonkeyPatch,
                                                       mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_poetry_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast(
        'Any',
        _make_settings(package_manager='poetry',
                       export_requirements=_export_settings(no_dev=True, group=['tests'])))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands, tool='poetry')
    assert cmd is not None
    assert '--with=tests' in cmd
    assert 'dev' not in cmd.split('--with=')[1].split(' ')[0]


async def test_post_process_steps_poetry_export_without_hashes(tmp_path: Path,
                                                               monkeypatch: pytest.MonkeyPatch,
                                                               mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_poetry_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast(
        'Any',
        _make_settings(package_manager='poetry',
                       export_requirements=_export_settings(no_hashes=True)))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands, tool='poetry')
    assert cmd is not None
    assert '--without-hashes' in cmd


async def test_post_process_steps_poetry_export_all_extras(tmp_path: Path,
                                                           monkeypatch: pytest.MonkeyPatch,
                                                           mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_poetry_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast(
        'Any',
        _make_settings(package_manager='poetry',
                       export_requirements=_export_settings(all_extras=True)))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands, tool='poetry')
    assert cmd is not None
    assert '--all-extras' in cmd
    assert '--extras=' not in cmd


async def test_post_process_steps_poetry_export_extras(tmp_path: Path,
                                                       monkeypatch: pytest.MonkeyPatch,
                                                       mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_poetry_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast(
        'Any',
        _make_settings(package_manager='poetry',
                       export_requirements=_export_settings(extra=['docs', 'tests'])))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands, tool='poetry')
    assert cmd is not None
    assert '--extras=docs' in cmd
    assert '--extras=tests' in cmd


async def test_post_process_steps_poetry_export_all_groups_empty_with(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_poetry_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast(
        'Any',
        _make_settings(package_manager='poetry',
                       want_docs=False,
                       want_tests=False,
                       export_requirements=_export_settings(all_groups=True, no_dev=True)))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands, tool='poetry')
    assert cmd is not None
    assert '--with=' not in cmd


async def test_post_process_steps_poetry_export_only_dev(tmp_path: Path,
                                                         monkeypatch: pytest.MonkeyPatch,
                                                         mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_poetry_project(tmp_path)
    _mock_subprocess(mocker)
    commands: list[str] = []
    settings = cast(
        'Any',
        _make_settings(package_manager='poetry',
                       export_requirements=_export_settings(only_dev=True)))
    await post_process_steps(settings, on_command=commands.append)
    cmd = _get_export_cmd(commands, tool='poetry')
    assert cmd is not None
    assert '--only=dev' in cmd


async def test_post_process_steps_regenerate_yarn_lock_true(tmp_path: Path,
                                                            monkeypatch: pytest.MonkeyPatch,
                                                            mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    yarn_lock = tmp_path / 'yarn.lock'
    yarn_lock.write_text('# yarn lockfile v1\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(regenerate_yarn_lock=True))
    await post_process_steps(settings)
    assert not yarn_lock.exists()


async def test_post_process_steps_regenerate_yarn_lock_false(tmp_path: Path,
                                                             monkeypatch: pytest.MonkeyPatch,
                                                             mocker: MockerFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _setup_python_project(tmp_path)
    yarn_lock = tmp_path / 'yarn.lock'
    yarn_lock.write_text('# yarn lockfile v1\n', encoding='utf-8')
    _mock_subprocess(mocker)
    settings = cast('Any', _make_settings(regenerate_yarn_lock=False))
    await post_process_steps(settings)
    assert yarn_lock.exists()


class _FakeAsyncSubprocess:
    """Stub for ``asyncio`` subprocess ``Process`` in ``create_subprocess_exec`` tests."""

    __slots__ = ('_stdout', 'returncode')

    def __init__(self, returncode: int, stdout: bytes = b'') -> None:
        self.returncode = returncode
        self._stdout = stdout

    async def communicate(self) -> tuple[bytes, bytes]:
        return self._stdout, b''


_MINIMAL_UV_LOCK = ('version = 1\n'
                    'revision = 1\n'
                    'requires-python = ">=3.10"\n'
                    '\n'
                    '[options]\n'
                    'exclude-newer = "2025-01-01T00:00:00Z"\n'
                    'exclude-newer-span = "P1W"\n'
                    '\n'
                    '[[package]]\n'
                    'name = "w"\n'
                    'version = "1.0.0"\n'
                    'source = { registry = "https://pypi.org/simple" }\n')

_UV_LOCK_DIFF_OK = ('diff --git a/uv.lock b/uv.lock\n'
                    '--- a/uv.lock\n'
                    '+++ b/uv.lock\n'
                    '@@ -2,2 +2,2 @@\n'
                    ' [options]\n'
                    '-exclude-newer = "a"\n'
                    '+exclude-newer = "b"\n'
                    ' exclude-newer-span = "P1W"\n')

_UV_LOCK_DIFF_WITH_BLANK_HUNK_LINE = ('diff --git a/uv.lock b/uv.lock\n'
                                      '--- a/uv.lock\n'
                                      '+++ b/uv.lock\n'
                                      '@@ -2,3 +2,3 @@\n'
                                      ' [options]\n'
                                      '\n'
                                      '-exclude-newer = "a"\n'
                                      '+exclude-newer = "b"\n')

_UV_LOCK_DIFF_BOGUS_HUNK = ('--- a/uv.lock\n'
                            '+++ b/uv.lock\n'
                            '@@ -1,1 +1,1 @@\n'
                            'bogus\n')

_UV_LOCK_DIFF_BAD_PLUS_LINE = ('--- a/uv.lock\n'
                               '+++ b/uv.lock\n'
                               '@@ -1,2 +1,2 @@\n'
                               '-exclude-newer = "a"\n'
                               '+version = "2"\n')


def test_uv_lock_diff_changes_only_exclude_newer_empty() -> None:
    assert uv_lock_diff_changes_only_exclude_newer('') is False


def test_uv_lock_diff_changes_only_exclude_newer_whitespace_only() -> None:
    assert uv_lock_diff_changes_only_exclude_newer('   \n  ') is False


def test_uv_lock_diff_changes_only_exclude_newer_valid() -> None:
    assert uv_lock_diff_changes_only_exclude_newer(_UV_LOCK_DIFF_OK) is True


def test_uv_lock_diff_changes_only_exclude_newer_blank_line_in_hunk() -> None:
    assert uv_lock_diff_changes_only_exclude_newer(_UV_LOCK_DIFF_WITH_BLANK_HUNK_LINE) is True


def test_uv_lock_diff_changes_only_exclude_newer_bogus_hunk_line() -> None:
    assert uv_lock_diff_changes_only_exclude_newer(_UV_LOCK_DIFF_BOGUS_HUNK) is False


def test_uv_lock_diff_changes_only_exclude_newer_non_matching_plus() -> None:
    assert uv_lock_diff_changes_only_exclude_newer(_UV_LOCK_DIFF_BAD_PLUS_LINE) is False


def test_uv_lock_diff_changes_only_exclude_newer_headers_only() -> None:
    assert uv_lock_diff_changes_only_exclude_newer('diff --git a/uv.lock b/uv.lock\n'
                                                   'index 111..222 100644\n'
                                                   '--- a/uv.lock\n'
                                                   '+++ b/uv.lock\n') is False


def _git_init_commit_uv_repo(tmp_path: Path, *, lock_text: str = 'committed-lock\n') -> None:
    git = which('git')
    assert git is not None
    subprocess.run([git, 'init'], check=True, cwd=tmp_path, capture_output=True)
    subprocess.run([git, 'config', 'user.email', 't@e.st'], check=True, cwd=tmp_path)
    subprocess.run([git, 'config', 'user.name', 't'], check=True, cwd=tmp_path)
    subprocess.run([git, 'config', 'commit.gpgsign', 'false'], check=True, cwd=tmp_path)
    (tmp_path / 'pyproject.toml').write_text('[project]\nname = "x"\nversion = "0"\n',
                                             encoding='utf-8')
    (tmp_path / 'uv.lock').write_text(lock_text, encoding='utf-8')
    subprocess.run([git, 'add', 'pyproject.toml', 'uv.lock'], check=True, cwd=tmp_path)
    subprocess.run([git, 'commit', '-m', 'init'], check=True, cwd=tmp_path, capture_output=True)


@pytest.mark.skipif(which('git') is None, reason='git not installed')
def test_uv_lock_diff_changes_only_exclude_newer_real_git_diff(tmp_path: Path) -> None:
    _git_init_commit_uv_repo(tmp_path, lock_text=_MINIMAL_UV_LOCK)
    drifted = _MINIMAL_UV_LOCK.replace('exclude-newer = "2025-01-01T00:00:00Z"',
                                       'exclude-newer = "2030-01-01T00:00:00Z"')
    (tmp_path / 'uv.lock').write_text(drifted, encoding='utf-8')
    git = which('git')
    assert git is not None
    diff = subprocess.run([git, 'diff', '--no-color', '-a', 'HEAD', '--', 'uv.lock'],
                          cwd=tmp_path,
                          check=False,
                          capture_output=True,
                          text=True)
    assert diff.returncode == 0
    assert uv_lock_diff_changes_only_exclude_newer(diff.stdout) is True


async def test_maybe_revert_uv_lock_skips_for_poetry(mocker: MockerFixture) -> None:
    delegate = mocker.patch('wiswa.tool.utils.postprocess.maybe_revert', new_callable=AsyncMock)
    settings = cast('Any', _make_settings(package_manager='poetry'))
    await maybe_revert_uv_lock_if_only_lockfile_changed(settings)
    delegate.assert_not_called()


async def test_maybe_revert_uv_lock_delegates_with_predicate(mocker: MockerFixture) -> None:
    delegate = mocker.patch('wiswa.tool.utils.postprocess.maybe_revert',
                            new_callable=AsyncMock,
                            return_value=True)
    settings = cast('Any', _make_settings(package_manager='uv'))
    await maybe_revert_uv_lock_if_only_lockfile_changed(settings)
    delegate.assert_awaited_once_with('uv.lock',
                                      should_revert=uv_lock_diff_changes_only_exclude_newer)
