"""Import-hook integration for PyRolyze source transformation."""

from __future__ import annotations

import ast
import importlib.abc
import importlib.machinery
import importlib.util
import inspect
import marshal
import os
import sys
import types
import hashlib
from threading import RLock, local
from typing import Any, Callable

from .compiler import (
    PyRolyzeCompileError,
    analyze_source,
    compile_source,
    compile_source_with_env,
    kernel_loader,
    lower_plan_to_ast,
)
from .compiler.debug import _DUMP_TRANSFORMED_PY_ENV
from .importer import (
    BytecodeCache,
    PersistentArtifactCache,
    compute_source_fingerprint,
    read_source_head,
    should_transform,
    source_head_has_pyrolyze_marker,
    write_bytes_atomic,
)


_ENABLE_CACHE_ENV = "PYROLYZE_ENABLE_CACHE"
_CACHE_DIR_ENV = "PYROLYZE_CACHE_DIR"
_INSTALLED_FINDER: "PyRolyzeFinder | None" = None
# Compilers whose code the hook builds itself from the kernel's lowered AST.
_KERNEL_COMPILERS: frozenset[Callable[..., Any]] = frozenset({compile_source, compile_source_with_env})


def _raw_source_has_pyrolyze_marker(source: str) -> bool:
    """Match the ``#@pyrolyze`` eligibility rule on decoded source."""

    return should_transform(module_name="", file_path="", source_text=source)


class _PyRolyzeLoader(importlib.abc.SourceLoader):
    """Load a ``#@pyrolyze`` module from its transformed code.

    Bytecode is cached in the hook's own file next to the interpreter's
    (``<name>.<cache_tag>.pyrolyze.pyc``) and keyed by a digest of the source
    and the transformer, so a plain ``.pyc`` from ``compileall``, a reproducible
    build or the hook-less interpreter is never mistaken for transformed code.
    """

    def __init__(
        self,
        *,
        fullname: str,
        path: str,
        delegate: importlib.abc.Loader,
        compiler_fn: Callable[..., Any],
        cache: BytecodeCache | PersistentArtifactCache,
    ) -> None:
        self._fullname = fullname
        self._path = path
        self._delegate = delegate
        self._compiler_fn = compiler_fn
        self._cache = cache
        self._prepared_artifact: Any | None = None
        self._prepared_transformer_fingerprint: str | None = None
        self._prepared_dependencies: tuple[_DependencyStamp, ...] = ()

    def create_module(self, spec: importlib.machinery.ModuleSpec) -> Any:
        if hasattr(self._delegate, "create_module"):
            return self._delegate.create_module(spec)  # type: ignore[call-arg]
        return None

    def get_filename(self, fullname: str) -> str:
        del fullname
        return self._path

    def get_data(self, path: str) -> bytes:
        # The wrapped loader knows where its data lives (a zip, for one).
        delegate_get_data = getattr(self._delegate, "get_data", None)
        if delegate_get_data is not None:
            return delegate_get_data(path)
        with open(path, "rb") as stream:
            return stream.read()

    def get_code(self, fullname: str) -> Any:
        del fullname
        return self._code_for_source(
            self.get_data(self._path),
            transformer_fingerprint=kernel_loader.active_transformer_fingerprint(),
        )

    def source_to_code(
        self,
        data: bytes,
        path: str,
        fullname: str | None = None,
        *,
        _optimize: int = -1,
    ) -> Any:
        # Python 3.15's SourceLoader.get_code also passes the module name.
        del fullname, _optimize
        source = importlib.util.decode_source(data)
        transformer_fingerprint = self._prepared_transformer_fingerprint
        lowers_in_kernel = self._compiler_fn in _KERNEL_COMPILERS
        if not lowers_in_kernel or _debug_dump_requested():
            # Custom compilers hand back text only; debug dumps are written by
            # the compiler facade, so request the artifact eagerly for both.
            self._prepared_artifact = self._resolve_artifact(
                source,
                file_path=path,
                transformer_fingerprint=transformer_fingerprint,
            )
        if lowers_in_kernel:
            # Compile the lowered AST, not its unparsed text: the AST carries the
            # authored line numbers, the text drops comments and blank lines. The
            # artifact stays lazy (see ``_install_lazy_artifact``).
            plan = analyze_source(source, module_name=self._fullname, filename=path)
            imported = _top_level_from_imports(plan.module_ast)
            module_ast = lower_plan_to_ast(plan, filename=path)
            # Lowering imported these modules to classify the names; record
            # what it saw so the cached bytecode follows them.
            self._prepared_dependencies = _dependency_stamps(imported)
            return kernel_loader.load_ast_kernel().emit_code(module_ast, filename=path)
        transformed_source = getattr(self._prepared_artifact, "transformed_source", None)
        if not isinstance(transformed_source, str):
            # Running the untransformed module would only fail later, at the
            # first ``@pyrolyze``, far from the cause.
            raise PyRolyzeCompileError(
                f"The PyRolyze compiler produced no transformed source for {self._fullname!r}.",
                code="PYR-E-NO-TRANSFORMED-SOURCE",
                path=path,
            )
        # ``dont_inherit``: this file's ``from __future__`` flags must not leak
        # into the user's module.
        return compile(transformed_source, path, "exec", dont_inherit=True)

    def _code_for_source(self, source_bytes: bytes, *, transformer_fingerprint: str) -> Any:
        bytecode_path = _hook_bytecode_path(self._path)
        key = _bytecode_key(
            source_bytes,
            module_name=self._fullname,
            transformer_fingerprint=transformer_fingerprint,
        )
        if bytecode_path is not None:
            code = _read_hook_bytecode(bytecode_path, key)
            if code is not None:
                return code
        self._prepared_transformer_fingerprint = transformer_fingerprint
        self._prepared_dependencies = ()
        code = self.source_to_code(source_bytes, self._path)
        if bytecode_path is not None and not sys.dont_write_bytecode:
            try:
                body = marshal.dumps((self._prepared_dependencies, code))
                write_bytes_atomic(bytecode_path, _hook_bytecode_header(key) + body)
            except (OSError, ValueError):
                # Caching is an optimisation: an unwritable directory or an
                # unmarshallable constant only costs a recompile next time.
                pass
        return code

    def exec_module(self, module: Any) -> None:
        self._prepared_artifact = None
        source_bytes = self.get_data(self._path)
        source = importlib.util.decode_source(source_bytes)
        file_path = getattr(module, "__file__", None) or self._path
        transformer_fingerprint = kernel_loader.active_transformer_fingerprint()
        try:
            code = self._code_for_source(source_bytes, transformer_fingerprint=transformer_fingerprint)
            module.__dict__.pop("__pyrolyze_artifact__", None)
            if self._prepared_artifact is not None:
                setattr(module, "__pyrolyze_artifact__", self._prepared_artifact)
            exec(code, module.__dict__)
            self._install_lazy_artifact(
                module,
                source=source,
                file_path=str(file_path),
                transformer_fingerprint=transformer_fingerprint,
            )
        finally:
            self._prepared_artifact = None
            self._prepared_transformer_fingerprint = None

    def _install_lazy_artifact(
        self,
        module: Any,
        *,
        source: str,
        file_path: str,
        transformer_fingerprint: str,
    ) -> None:
        if "__pyrolyze_artifact__" in module.__dict__:
            return
        fallback = module.__dict__.get("__getattr__")
        artifact_lock = RLock()

        def module_getattr(name: str) -> Any:
            if name == "__pyrolyze_artifact__":
                with artifact_lock:
                    if name in module.__dict__:
                        return module.__dict__[name]
                    artifact = self._resolve_artifact(
                        source,
                        file_path=file_path,
                        transformer_fingerprint=transformer_fingerprint,
                    )
                    setattr(module, name, artifact)
                    return artifact
            if fallback is not None:
                return fallback(name)
            raise AttributeError(f"module '{module.__name__}' has no attribute '{name}'")

        module.__getattr__ = module_getattr

    def _resolve_artifact(
        self,
        source: str,
        *,
        file_path: str,
        transformer_fingerprint: str | None = None,
    ) -> Any:
        mtime = _safe_mtime(self._path)
        python_magic = importlib.util.MAGIC_NUMBER.hex()
        if transformer_fingerprint is None:
            transformer_fingerprint = kernel_loader.active_transformer_fingerprint()
        cache_key = compute_source_fingerprint(
            source,
            mtime=mtime,
            python_magic=python_magic,
            transformer_fingerprint=transformer_fingerprint,
        )
        artifact = self._cache.get(module_name=self._fullname, cache_key=cache_key)
        if artifact is None:
            artifact = _invoke_compiler(
                self._compiler_fn,
                source,
                module_name=self._fullname,
                filename=str(file_path),
            )
            self._cache.put(module_name=self._fullname, cache_key=cache_key, payload=artifact)
        return artifact


class _FinderReentry(local):
    """Per-thread flag set while a :class:`PyRolyzeFinder` is inspecting a module."""

    active: bool = False


_FINDER_REENTRY = _FinderReentry()


class PyRolyzeFinder(importlib.abc.MetaPathFinder):
    """Meta-path finder that wraps eligible source modules with PyRolyze compilation."""

    def __init__(
        self,
        *,
        compiler_fn: Callable[..., Any] = compile_source_with_env,
        cache: BytecodeCache | PersistentArtifactCache | None = None,
    ) -> None:
        self._compiler_fn = compiler_fn
        self._cache = cache or BytecodeCache()

    def find_spec(
        self,
        fullname: str,
        path: list[str] | None = None,
        target: Any = None,
    ) -> importlib.machinery.ModuleSpec | None:
        del target
        # Inspecting a module imports too: the stdlib's get_source runs
        # ``import tokenize``. Leave such nested imports to the other finders, or
        # a not-yet-loaded tokenize recurses through here until RecursionError.
        if _FINDER_REENTRY.active:
            return None
        _FINDER_REENTRY.active = True
        try:
            return self._find_transformable_spec(fullname, path)
        finally:
            _FINDER_REENTRY.active = False

    def _find_transformable_spec(
        self,
        fullname: str,
        path: list[str] | None,
    ) -> importlib.machinery.ModuleSpec | None:
        spec = importlib.machinery.PathFinder.find_spec(fullname, path)
        if spec is None or spec.loader is None:
            return None

        if not spec.origin or not spec.origin.endswith(".py"):
            return None

        # Every import on sys.path comes through here: look only at the first
        # lines, as bytes, so unrelated modules are neither read in full nor
        # decoded (a decode error must stay the interpreter's to report).
        head = _read_spec_source_head(spec)
        if head is None or not source_head_has_pyrolyze_marker(head):
            return None

        if spec.cached is not None:
            spec.cached = hook_bytecode_path(spec.origin)
        spec.loader = _PyRolyzeLoader(
            fullname=fullname,
            path=spec.origin,
            delegate=spec.loader,
            compiler_fn=self._compiler_fn,
            cache=self._cache,
        )
        return spec


def _install_finder(
    *,
    compiler_fn: Callable[..., Any] = compile_source_with_env,
    cache: BytecodeCache | PersistentArtifactCache | None = None,
) -> PyRolyzeFinder:
    global _INSTALLED_FINDER

    if _INSTALLED_FINDER is None:
        effective_cache = cache
        if effective_cache is None and _is_truthy(os.getenv(_ENABLE_CACHE_ENV, "")):
            cache_dir = os.getenv(_CACHE_DIR_ENV, ".pyrolyze_cache")
            try:
                effective_cache = PersistentArtifactCache(cache_dir=cache_dir)
            except OSError:
                # An unwritable cache location must not break ``import pyrolyze``.
                effective_cache = None

        _INSTALLED_FINDER = PyRolyzeFinder(
            compiler_fn=compiler_fn,
            cache=effective_cache,
        )

    while _INSTALLED_FINDER in sys.meta_path:
        sys.meta_path.remove(_INSTALLED_FINDER)
    sys.meta_path.insert(0, _INSTALLED_FINDER)
    return _INSTALLED_FINDER



def install_import_hook(
    *,
    compiler_fn: Callable[..., Any] | None = None,
    cache: BytecodeCache | PersistentArtifactCache | None = None,
) -> PyRolyzeFinder:
    """Install the singleton PyRolyze finder at ``sys.meta_path[0]`` and return it.

    ``import pyrolyze`` already installs the default finder, so with no
    arguments this only makes sure it is first. Passing ``compiler_fn`` or
    ``cache`` replaces the installed finder with one that uses them.
    """

    if compiler_fn is not None or cache is not None:
        uninstall_import_hook()
    return _install_finder(
        compiler_fn=compiler_fn if compiler_fn is not None else compile_source_with_env,
        cache=cache,
    )



def uninstall_import_hook() -> bool:
    """Remove installed PyRolyze finder(s) from sys.meta_path."""
    global _INSTALLED_FINDER

    removed = False
    for finder in list(sys.meta_path):
        if isinstance(finder, PyRolyzeFinder):
            sys.meta_path.remove(finder)
            removed = True

    _INSTALLED_FINDER = None
    return removed



def _is_truthy(value: str) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


_HOOK_BYTECODE_SUFFIX = ".pyrolyze"
# Format tag after the interpreter's magic number; bump the digit on layout changes.
_HOOK_BYTECODE_TAG = b"PYRZ0002"
# ``(path, st_mtime_ns, st_size)`` of a file the lowering read facts from.
_DependencyStamp = tuple[str, int, int]


def hook_bytecode_path(source_path: str) -> str | None:
    """Return where the hook caches transformed bytecode for ``source_path``.

    The interpreter's own ``.pyc`` path with ``.pyrolyze`` before the suffix,
    so it follows ``PYTHONPYCACHEPREFIX`` and the optimisation level but never
    collides with plain bytecode. ``None`` when the source is not a real file
    (a zip member, for one) or the interpreter has no cache tag.
    """

    if not os.path.isfile(source_path):
        return None
    try:
        standard = importlib.util.cache_from_source(source_path)
    except NotImplementedError:
        return None
    stem, suffix = os.path.splitext(standard)
    return f"{stem}{_HOOK_BYTECODE_SUFFIX}{suffix}"


_hook_bytecode_path = hook_bytecode_path


def _bytecode_key(source_bytes: bytes, *, module_name: str, transformer_fingerprint: str) -> bytes:
    digest = hashlib.sha256()
    digest.update(f"{module_name}\0{transformer_fingerprint}\0".encode("utf-8"))
    digest.update(source_bytes)
    return digest.digest()


def _hook_bytecode_header(key: bytes) -> bytes:
    return importlib.util.MAGIC_NUMBER + _HOOK_BYTECODE_TAG + key


def _read_hook_bytecode(bytecode_path: str, key: bytes) -> Any | None:
    """Return the cached code for ``key``, or ``None`` to recompile.

    Anything unexpected (another key, a foreign or truncated file) is a miss.
    """

    try:
        with open(bytecode_path, "rb") as stream:
            data = stream.read()
    except OSError:
        return None
    header = _hook_bytecode_header(key)
    if not data.startswith(header):
        return None
    try:
        dependencies, code = marshal.loads(memoryview(data)[len(header):])
    except (EOFError, ValueError, TypeError):
        return None
    if not isinstance(code, types.CodeType) or not _dependencies_unchanged(dependencies):
        return None
    return code


def _top_level_from_imports(module_ast: ast.Module) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """``(module, names)`` for each absolute top-level ``from X import ...``.

    These are the imports the lowering resolves at compile time to classify
    the imported names (component, slotted helper, event handler, ...).
    """

    imports: list[tuple[str, tuple[str, ...]]] = []
    for statement in getattr(module_ast, "body", ()):
        if not isinstance(statement, ast.ImportFrom):
            continue
        if statement.level != 0 or statement.module is None:
            continue
        imports.append((statement.module, tuple(alias.name for alias in statement.names)))
    return tuple(imports)


def _dependency_stamps(
    imports: tuple[tuple[str, tuple[str, ...]], ...],
) -> tuple[_DependencyStamp, ...]:
    """Stamp the files behind the modules and names the lowering looked at.

    For each import that is now in ``sys.modules``: the imported module's file
    and the file of the module that defines each imported name, which covers
    re-exports. Imports the compiler could not resolve are skipped, as the
    compiler skips them.
    """

    files: set[str] = set()
    for module_name, names in imports:
        module = sys.modules.get(module_name)
        if module is None:
            continue
        _add_module_file(files, module)
        namespace = getattr(module, "__dict__", {})
        for name in names:
            # Read the namespace directly: never realise a lazy attribute here.
            value = namespace.get(name)
            if value is None:
                continue
            if isinstance(value, types.ModuleType):
                _add_module_file(files, value)
                continue
            try:
                defining_name = getattr(value, "__module__", None)
            except Exception:
                continue
            if isinstance(defining_name, str):
                defining = sys.modules.get(defining_name)
                if defining is not None:
                    _add_module_file(files, defining)
    stamps: list[_DependencyStamp] = []
    for path in sorted(files):
        try:
            stat = os.stat(path)
        except OSError:
            continue
        stamps.append((path, stat.st_mtime_ns, stat.st_size))
    return tuple(stamps)


def _add_module_file(files: set[str], module: types.ModuleType) -> None:
    path = getattr(module, "__file__", None)
    if isinstance(path, str):
        files.add(path)


def _dependencies_unchanged(dependencies: Any) -> bool:
    if not isinstance(dependencies, tuple):
        return False
    for stamp in dependencies:
        try:
            path, mtime_ns, size = stamp
            stat = os.stat(path)
        except (OSError, TypeError, ValueError):
            return False
        if stat.st_mtime_ns != mtime_ns or stat.st_size != size:
            return False
    return True



def _debug_dump_requested() -> bool:
    return _is_truthy(os.getenv(_DUMP_TRANSFORMED_PY_ENV, ""))



def _safe_mtime(path: str) -> float:
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0.0



def _read_spec_source_head(spec: importlib.machinery.ModuleSpec) -> list[bytes] | None:
    origin = spec.origin
    if origin is None:
        return None
    try:
        if os.path.isfile(origin):
            return read_source_head(origin)
        # A zip member, for one: ask the loader that knows where it lives.
        get_data = getattr(spec.loader, "get_data", None)
        if get_data is None:
            return None
        return get_data(origin).splitlines(keepends=True)
    except OSError:
        return None



def _get_code_from_loader(loader: importlib.abc.Loader, fullname: str) -> Any:
    if hasattr(loader, "get_code"):
        code = loader.get_code(fullname)  # type: ignore[call-arg]
        if code is not None:
            return code
    raise ImportError(f"Unable to load module code for '{fullname}' via delegated loader.")


def _invoke_compiler(
    compiler_fn: Callable[..., Any],
    source: str,
    *,
    module_name: str,
    filename: str,
) -> Any:
    signature = inspect.signature(compiler_fn)
    if "filename" in signature.parameters:
        return compiler_fn(source, module_name=module_name, filename=filename)
    return compiler_fn(source, module_name=module_name)


def install_startup_import_hook() -> None:
    """Install the source-transform import hook used by ``#@pyrolyze`` modules.

    This is the canonical startup/bootstrap path for venv ``.pth`` loading and
    should remain idempotent.
    """

    _install_finder()


def uninstall_startup_import_hook() -> None:
    """Remove the source-transform startup hook used by ``#@pyrolyze`` modules."""

    uninstall_import_hook()


PyrolyzeLoader = _PyRolyzeLoader
PyrolyzeMetaPathFinder = PyRolyzeFinder


__all__ = [
    "PyrolyzeLoader",
    "PyrolyzeMetaPathFinder",
    "PyRolyzeFinder",
    "_raw_source_has_pyrolyze_marker",
    "install_import_hook",
    "install_startup_import_hook",
    "uninstall_import_hook",
    "uninstall_startup_import_hook",
]
