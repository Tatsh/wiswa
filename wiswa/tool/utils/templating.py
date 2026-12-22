"""Render Jinja2 templates and write generated project files."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple, cast
import asyncio
import logging

import anyio
import jinja2

from .path import non_empty_file_exists, primary_module_to_path
from .postprocess import resolve_changelog_boilerplate_urls

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from niquests import AsyncSession

    from wiswa.tool.typing import Settings

log = logging.getLogger(__name__)

__all__ = ('write_templated_files',)


async def _warn_stale_docs_only_conf() -> None:
    conf = anyio.Path('docs/conf.py')
    # Only the template for other project types extends sys.path for autodoc.
    if await conf.exists() and 'sys.path.insert(' in await conf.read_text(encoding='utf-8'):
        log.warning('`docs/conf.py` was generated for another project type and is not regenerated. '
                    'Delete `docs/conf.py` and run Wiswa again to generate the docs-only version.')


class _TemplateEnvTuple(NamedTuple):
    env: jinja2.Environment
    templates_dir: Path
    resolve_template: Callable[[Path], jinja2.Template]
    write_file: Callable[..., Awaitable[None]]


async def _write_rendered_template(template: jinja2.Template,
                                   output_file: Path | str,
                                   *,
                                   settings: Settings,
                                   overwrite: bool = False,
                                   extra_context: dict[str, Any] | None = None) -> None:
    """Render one template to disk, or remove the output if the render is empty."""
    output_file = Path(output_file)
    if not overwrite and await non_empty_file_exists(output_file):
        log.debug('Skipping template `%s`.', output_file)
        return
    aio_output = anyio.Path(output_file)
    await aio_output.parent.mkdir(parents=True, exist_ok=True)
    context: dict[str, Any] = {'settings': settings}
    if extra_context:
        context.update(extra_context)
    content = await template.render_async(context)
    stripped = content.strip()
    if not stripped:
        log.debug('Removed empty template output `%s`.', output_file)
        await aio_output.unlink(missing_ok=True)
    else:
        await aio_output.write_text(f'{stripped}\n')
        log.debug('Wrote `%s`.', output_file)


def _template_env(module_path: Path,
                  settings: Settings,
                  session: AsyncSession | None = None) -> _TemplateEnvTuple:
    # Local import: ``wiswa.tool.extensions`` may import ``wiswa.tool.utils.versions``, which
    # loads this package's ``__init__`` before ``templating`` has finished initializing.
    from wiswa.tool.extensions import (  # ruff:ignore[unsorted-imports, import-outside-top-level]
        GithubAPIExtension, ParseMarkdownBadgeExtension, ShellExtension, SortDictsExtension,
        ToPythonExtension)

    env = jinja2.Environment(autoescape=jinja2.select_autoescape(),
                             enable_async=True,
                             extensions=(GithubAPIExtension, ParseMarkdownBadgeExtension,
                                         ShellExtension, SortDictsExtension, ToPythonExtension),
                             loader=jinja2.PackageLoader('wiswa.tool'),
                             lstrip_blocks=True,
                             trim_blocks=True,
                             undefined=jinja2.StrictUndefined)
    if session is not None:
        cast('dict[str, Any]', env.globals)['_http_session'] = session
    templates_dir = module_path / 'templates'

    def resolve_template(file_path: Path) -> jinja2.Template:
        return env.get_template(str(file_path.relative_to(templates_dir)))

    async def write_file(template: jinja2.Template,
                         output_file: Path | str,
                         *,
                         overwrite: bool = False,
                         extra_context: dict[str, Any] | None = None) -> None:
        await _write_rendered_template(template,
                                       output_file,
                                       settings=settings,
                                       overwrite=overwrite,
                                       extra_context=extra_context)

    return _TemplateEnvTuple(env, templates_dir, resolve_template, write_file)


async def _write_templated_files_c_cpp(templates_dir: Path,
                                       resolve_template: Callable[[Path], jinja2.Template],
                                       write_file: Callable[..., Awaitable[None]]) -> None:
    await write_file(resolve_template(templates_dir / 'CMakeLists.txt.j2'), 'CMakeLists.txt')
    await write_file(resolve_template(templates_dir / 'src/CMakeLists.txt.j2'),
                     'src/CMakeLists.txt')


async def _write_templated_files_cpp(settings: Settings, templates_dir: Path,
                                     resolve_template: Callable[[Path], jinja2.Template],
                                     write_file: Callable[..., Awaitable[None]]) -> None:
    if settings['want_main'] and not settings['has_multiple_entry_points']:
        await write_file(resolve_template(templates_dir / 'src/main.cpp.j2'), 'src/main.cpp')


async def _write_templated_files_c(settings: Settings, templates_dir: Path,
                                   resolve_template: Callable[[Path], jinja2.Template],
                                   write_file: Callable[..., Awaitable[None]]) -> None:
    if settings['want_main'] and not settings['has_multiple_entry_points']:
        await write_file(resolve_template(templates_dir / 'src/main.c.j2'), 'src/main.c')


async def _write_template_files_lua(templates_dir: Path,
                                    resolve_template: Callable[[Path], jinja2.Template],
                                    write_file: Callable[..., Awaitable[None]]) -> None:
    await write_file(resolve_template(templates_dir / '.busted.j2'), '.busted')
    await write_file(resolve_template(templates_dir / '.luacov.j2'), '.luacov')


async def _write_templated_files_python(settings: Settings, templates_dir: Path,
                                        resolve_template: Callable[[Path], jinja2.Template],
                                        write_file: Callable[..., Awaitable[None]]) -> None:
    tasks: list[Awaitable[None]] = []
    if not settings['stubs_only']:
        qualified_path = primary_module_to_path(settings['primary_module_qualified'])
        tasks.append(
            write_file(resolve_template(templates_dir / '_module_/__init__.py.j2'),
                       f'{qualified_path}/__init__.py'))
    if settings['want_tests']:
        tasks.append(
            write_file(resolve_template(templates_dir / 'tests/conftest.py.j2'),
                       'tests/conftest.py'))
        if (settings['want_main'] and not settings['has_multiple_entry_points']
                and not settings['_has_established_pytest_modules']):
            tasks.append(
                write_file(resolve_template(templates_dir / 'tests/test_main.py.j2'),
                           'tests/test_main.py'))
    if settings['want_docs']:
        doc_outputs = ((templates_dir / 'docs/conf.py.j2',
                        False), (templates_dir / 'docs/index.rst.j2', False),
                       (templates_dir / 'docs/badges.rst.j2', True))
        tasks.extend(
            write_file(resolve_template(file_path),
                       file_path.relative_to(templates_dir).with_suffix(''),
                       overwrite=overwrite) for file_path, overwrite in doc_outputs)
    if settings['using_github']:
        if settings.get('want_pyinstaller', False):
            tasks.append(
                write_file(resolve_template(templates_dir / 'github/workflows/pyinstaller.yml.j2'),
                           '.github/workflows/pyinstaller.yml',
                           overwrite=True))
        if settings.get('want_appimage', False):
            tasks.append(
                write_file(resolve_template(templates_dir / 'github/workflows/appimage.yml.j2'),
                           '.github/workflows/appimage.yml',
                           overwrite=True))
    await asyncio.gather(*tasks)


async def _write_templated_files_typescript(settings: Settings, templates_dir: Path,
                                            resolve_template: Callable[[Path], jinja2.Template],
                                            write_file: Callable[..., Awaitable[None]]) -> None:
    if not settings['stubs_only']:
        await write_file(resolve_template(templates_dir / 'src/index.ts.j2'), 'src/index.ts')
    if settings['want_tests'] and not settings['stubs_only']:
        # Vitest resolves vitest.config.ts ahead of the .mts form. A stale copy would override
        # the generated configuration.
        await anyio.Path('vitest.config.ts').unlink(missing_ok=True)
        await write_file(resolve_template(templates_dir / 'vitest.config.mts.j2'),
                         'vitest.config.mts',
                         overwrite=True)
    # ESLint resolves eslint.config.mjs ahead of the .mts form. A stale copy would override the
    # generated configuration.
    await anyio.Path('eslint.config.mjs').unlink(missing_ok=True)
    await write_file(resolve_template(templates_dir / 'eslint.config.mts.j2'),
                     'eslint.config.mts',
                     overwrite=True)


_PYTHON_ONLY_AGENTS = frozenset({
    'click-auditor', 'coverage-improver', 'docstring-fixer', 'mypy-fixer', 'python-expert',
    'python-moderniser', 'test-writer'
})

_PYTHON_RULE_TEMPLATE = 'python.md.j2'


async def _cleanup_claude_when_disabled(settings: Settings, module_path: Path,
                                        session: AsyncSession | None,
                                        changelog_context: dict[str, Any]) -> None:
    if settings['want_ai']:
        return
    _, templates_dir, resolve_template, _ = _template_env(module_path, settings, session)

    async def try_unlink_template(template_file: Path, output: Path) -> None:
        if not await anyio.Path(template_file).exists():
            return
        template = resolve_template(template_file)
        context: dict[str, Any] = {'settings': settings, **changelog_context}
        expected = f'{(await template.render_async(context)).strip()}\n'
        aio = anyio.Path(output)
        if await aio.exists() and await aio.read_text(encoding='utf-8') == expected:
            await aio.unlink()
            log.debug('Removed `%s` (matched would-be content).', output)

    await try_unlink_template(templates_dir / 'AGENTS.md.j2', Path('AGENTS.md'))
    await try_unlink_template(templates_dir / 'CLAUDE.md.j2', Path('CLAUDE.md'))
    rules_aio = anyio.Path(templates_dir / 'claude/rules')
    if await rules_aio.is_dir():
        rule_templates: list[Path] = [Path(fp) async for fp in rules_aio.glob('*.md.j2')]
        for file_path in sorted(rule_templates):
            output = Path('.claude/rules') / file_path.name.removesuffix('.j2')
            if file_path.name == _PYTHON_RULE_TEMPLATE and settings['project_type'] != 'python':
                continue
            await try_unlink_template(file_path, output)
    agents_aio = anyio.Path(templates_dir / 'claude/agents')
    if await agents_aio.is_dir():
        agent_templates: list[Path] = [Path(fp) async for fp in agents_aio.iterdir()]
        for file_path in sorted(agent_templates):
            if file_path.suffix != '.j2':
                continue
            agent_name = file_path.stem.removesuffix('.md')
            output = Path('.claude/agents') / file_path.stem
            if agent_name in _PYTHON_ONLY_AGENTS and settings['project_type'] != 'python':
                continue
            await try_unlink_template(file_path, output)
    skills_aio = anyio.Path(templates_dir / 'claude/skills')
    if await skills_aio.is_dir():
        skill_subdirs: list[Path] = [
            Path(sd) async for sd in skills_aio.iterdir() if await anyio.Path(sd).is_dir()
        ]
        for skill_subdir in sorted(skill_subdirs):
            skill_files: list[Path] = [Path(fp) async for fp in anyio.Path(skill_subdir).iterdir()]
            for file_path in sorted(skill_files):
                if file_path.suffix == '.j2':
                    output = Path('.claude/skills') / skill_subdir.name / file_path.stem
                    await try_unlink_template(file_path, output)


async def _write_templated_files_claude(settings: Settings, templates_dir: Path,
                                        resolve_template: Callable[[Path], jinja2.Template],
                                        write_file: Callable[..., Awaitable[None]],
                                        changelog_context: dict[str, Any]) -> None:
    tasks: list[Awaitable[None]] = []
    rules_aio = anyio.Path(templates_dir / 'claude/rules')
    if await rules_aio.is_dir():
        rule_templates: list[Path] = [Path(fp) async for fp in rules_aio.glob('*.md.j2')]
        for file_path in sorted(rule_templates):
            output = Path('.claude/rules') / file_path.name.removesuffix('.j2')
            if (file_path.name == _PYTHON_RULE_TEMPLATE
                    and (settings['project_type'] != 'python' or settings['stubs_only'])):
                await anyio.Path(output).unlink(missing_ok=True)
            else:
                tasks.append(write_file(resolve_template(file_path), output, overwrite=True))
    agents_aio = anyio.Path(templates_dir / 'claude/agents')
    if await agents_aio.is_dir():
        agent_templates: list[Path] = [Path(fp) async for fp in agents_aio.iterdir()]
        for file_path in sorted(agent_templates):
            if file_path.suffix != '.j2':
                continue
            agent_name = file_path.stem.removesuffix('.md')
            output = Path('.claude/agents') / file_path.stem
            if agent_name in _PYTHON_ONLY_AGENTS and settings['project_type'] != 'python':
                await anyio.Path(output).unlink(missing_ok=True)
            else:
                extra = changelog_context if agent_name == 'changelog' else None
                tasks.append(
                    write_file(resolve_template(file_path),
                               output,
                               overwrite=True,
                               extra_context=extra))
    skills_aio = anyio.Path(templates_dir / 'claude/skills')
    if await skills_aio.is_dir():
        skill_subdirs: list[Path] = [
            Path(sd) async for sd in skills_aio.iterdir() if await anyio.Path(sd).is_dir()
        ]
        for skill_subdir in sorted(skill_subdirs):
            skill_files: list[Path] = [Path(fp) async for fp in anyio.Path(skill_subdir).iterdir()]
            for file_path in sorted(skill_files):
                if file_path.suffix == '.j2':
                    output = Path('.claude/skills') / skill_subdir.name / file_path.stem
                    tasks.append(write_file(resolve_template(file_path), output, overwrite=True))
    tasks.extend((write_file(resolve_template(templates_dir / 'CLAUDE.md.j2'),
                             'CLAUDE.md',
                             overwrite=True),
                  write_file(resolve_template(templates_dir / 'AGENTS.md.j2'),
                             'AGENTS.md',
                             overwrite=True)))
    await asyncio.gather(*tasks)


async def _should_overwrite_contributing(settings: Settings) -> bool:
    contributing = anyio.Path('CONTRIBUTING.md')
    if not await contributing.exists():
        return False
    content = await contributing.read_text(encoding='utf-8')
    if settings['package_manager'] == 'uv' and 'poetry' in content.lower():
        return True
    return bool(settings['package_manager'] == 'poetry' and 'uv sync' in content)


async def write_templated_files(module_path: Path,
                                settings: Settings,
                                session: AsyncSession | None = None) -> None:
    """
    Write templated files.

    Parameters
    ----------
    module_path : Path
        Path to the :py:mod:`wiswa` package directory.
    settings : Settings
        Project settings.
    session : AsyncSession | None
        Optional HTTP session for callbacks in templates.
    """
    keep_url, semver_url = await resolve_changelog_boilerplate_urls(session)
    changelog_context: dict[str, Any] = {
        'changelog_keep_a_changelog_url': keep_url,
        'changelog_semver_spec_url': semver_url
    }
    await _cleanup_claude_when_disabled(settings, module_path, session, changelog_context)
    _, templates_dir, resolve_template, write_file = _template_env(module_path, settings, session)
    if settings['want_ai']:
        await _write_templated_files_claude(settings, templates_dir, resolve_template, write_file,
                                            changelog_context)
    contributing_overwrite = await _should_overwrite_contributing(settings)
    common_templates = (('CODEOWNERS.j2', True), ('CONTRIBUTING.md.j2', contributing_overwrite), *(
        (('LICENSE.txt.j2', not settings['private']),) if settings.get('license') == 'MIT' else
        ()), ('SECURITY.md.j2', True), ('CHANGELOG.md.j2', False), ('README.md.j2', False))

    async def _write_one_common(template_name: str, *, overwrite: bool) -> None:
        extra = changelog_context if template_name == 'CHANGELOG.md.j2' else None
        await write_file(resolve_template(templates_dir / template_name),
                         Path(template_name).with_suffix(''),
                         overwrite=overwrite,
                         extra_context=extra)

    await asyncio.gather(*(_write_one_common(tn, overwrite=ow) for tn, ow in common_templates))
    match settings['project_type']:
        case 'python':
            await _write_templated_files_python(settings, templates_dir, resolve_template,
                                                write_file)
        case 'c++':
            await _write_templated_files_c_cpp(templates_dir, resolve_template, write_file)
            await _write_templated_files_cpp(settings, templates_dir, resolve_template, write_file)
        case 'c':
            await _write_templated_files_c_cpp(templates_dir, resolve_template, write_file)
            await _write_templated_files_c(settings, templates_dir, resolve_template, write_file)
        case 'docs-only':
            if settings['want_docs']:
                await _warn_stale_docs_only_conf()
                await asyncio.gather(
                    write_file(resolve_template(templates_dir / 'docs/conf.py.j2'), 'docs/conf.py'),
                    write_file(resolve_template(templates_dir / 'docs/index.rst.j2'),
                               'docs/index.rst'))
        case 'lua':
            await _write_template_files_lua(templates_dir, resolve_template, write_file)
        case 'typescript':
            await _write_templated_files_typescript(settings, templates_dir, resolve_template,
                                                    write_file)
        case _:
            log.warning('No templated files to write for project type `%s`.',
                        settings['project_type'])
