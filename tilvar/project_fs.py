"""Sandboxed project-folder file operations for the chat UI (per-conversation project_dir).

Every path is resolved to its real location (symlinks/junctions followed) and must stay inside the
project root. Absolute paths, drive switches, UNC paths, alternate data streams and secret files are refused.
"""
from __future__ import annotations

import difflib
import fnmatch
import json
import os
import re
import shutil
import stat
import threading
import time
from pathlib import Path, PureWindowsPath

IGNORE_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"}
MAX_READ_BYTES = 256 * 1024
MAX_WRITE_BYTES = 512 * 1024
MAX_LIST_ENTRIES = 400
MAX_SEARCH_RESULTS = 60
MAX_SEARCH_FILES = 5000
MAX_SEARCH_FILE_BYTES = 1024 * 1024
DIFF_MAX_LINES = 400

_SECRET_PATTERNS = [".env", ".env.*", "*.pem", "*.key", "*.pfx", "*.p12", "id_rsa*", "id_ed25519*", "id_ecdsa*",
                    "id_dsa*", "*.keystore", ".netrc", ".npmrc", ".pypirc", "credentials", "credentials.json"]
_RESERVED = re.compile(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?$", re.I)
_WIN = os.name == "nt"


class SandboxError(Exception):
    pass


_locks: dict[str, threading.RLock] = {}
_locks_guard = threading.Lock()


def _lock_for(root: Path) -> threading.RLock:
    k = os.path.normcase(str(root))
    with _locks_guard:
        return _locks.setdefault(k, threading.RLock())


def is_secret_name(name: str) -> bool:
    n = name.lower() if _WIN else name
    return any(fnmatch.fnmatchcase(n, p.lower() if _WIN else p) for p in _SECRET_PATTERNS)


class Sandbox:
    def __init__(self, root: str | Path, app_config_path: str | Path | None = None, data_dir: str | Path | None = None):
        r = Path(root)
        if not r.is_dir():
            raise SandboxError(f"Proje klasörü bulunamadı: {root}")
        self.root = Path(os.path.realpath(r))
        self.app_config = Path(os.path.realpath(app_config_path)) if app_config_path else None
        self.data_dir = Path(os.path.realpath(data_dir)) if data_dir else None

    # ---------- path resolution ----------
    def resolve(self, rel: str | None, *, must_exist: bool = False, allow_root: bool = True) -> Path:
        p = "" if rel is None else str(rel)
        p = p.strip()
        if p in ("", ".", "./", ".\\"):
            if not allow_root:
                raise SandboxError("Bir dosya yolu gerekli.")
            target = self.root
        else:
            if "\x00" in p:
                raise SandboxError("Geçersiz yol.")
            if p.startswith(("\\\\", "//")) or p.startswith(("\\\\?\\", "\\\\.\\")):
                raise SandboxError("UNC yolları kullanılamaz.")
            if ":" in p:
                raise SandboxError("Mutlak yollar, sürücü değişimi ve alternatif veri akışları (':') kullanılamaz; proje klasörüne göre göreli yol verin.")
            if p.startswith(("/", "\\")):
                raise SandboxError("Mutlak yollar kullanılamaz; proje klasörüne göre göreli yol verin.")
            parts = [x for x in re.split(r"[\\/]+", p) if x not in ("", ".")]
            for part in parts:
                if part == "..":
                    raise SandboxError("Üst klasöre çıkış ('..') kullanılamaz.")
                if _WIN and (part.endswith((" ", ".")) or _RESERVED.match(part)):
                    raise SandboxError(f"Geçersiz yol bileşeni: {part}")
            target = self.root.joinpath(*parts)
        real = Path(os.path.realpath(target))
        if not self._inside(real):
            raise SandboxError("Yol proje klasörünün dışında; erişim reddedildi.")
        # check every existing component for links that escape (realpath already follows them; this catches the target itself)
        if must_exist and not real.exists():
            raise SandboxError(f"Bulunamadı: {self.rel(real)}")
        return real

    def _inside(self, real: Path) -> bool:
        try:
            real.relative_to(self.root)
            return True
        except ValueError:
            return False

    def rel(self, p: Path) -> str:
        try:
            r = Path(p).relative_to(self.root).as_posix()
        except ValueError:
            return str(p)
        return r if r != "." else "."

    def check_allowed(self, real: Path, *, write: bool = False) -> None:
        relp = self.rel(real)
        for part in Path(relp).parts:
            if is_secret_name(part):
                raise SandboxError(f"'{relp}' gizli/hassas bir dosya olduğu için engellendi.")
        if self.app_config is not None:
            for cand in (self.app_config, Path(str(self.app_config) + ".bak")):
                try:
                    if real == cand or (real.exists() and cand.exists() and os.path.samefile(real, cand)):
                        raise SandboxError("Uygulamanın config.yaml dosyasına erişim engellendi.")
                except OSError:
                    pass
        if self.data_dir is not None and (real == self.data_dir or self.data_dir in real.parents):
            raise SandboxError("Uygulamanın veri klasörüne erişim engellendi.")
        if write and relp == ".":
            raise SandboxError("Proje klasörünün kendisi yazılamaz.")

    # ---------- text helpers ----------
    @staticmethod
    def _decode(raw: bytes) -> tuple[str, bool, str]:
        if b"\x00" in raw[:8192]:
            raise SandboxError("İkili (binary) dosya; okunamaz.")
        bom = raw.startswith(b"\xef\xbb\xbf")
        try:
            text = raw[3:].decode("utf-8") if bom else raw.decode("utf-8")
        except UnicodeDecodeError:
            raise SandboxError("Dosya UTF-8 değil veya ikili (binary); okunamaz.")
        nl = "\r\n" if "\r\n" in text else "\n"
        return text, bom, nl

    @staticmethod
    def _encode(text: str, bom: bool, nl: str) -> bytes:
        text = text.replace("\r\n", "\n")
        if nl == "\r\n":
            text = text.replace("\n", "\r\n")
        data = text.encode("utf-8")
        return (b"\xef\xbb\xbf" + data) if bom else data

    # ---------- operations ----------
    def list_dir(self, path: str = ".", depth: int = 2) -> str:
        base = self.resolve(path, must_exist=True)
        if not base.is_dir():
            raise SandboxError(f"'{self.rel(base)}' bir klasör değil.")
        depth = max(1, min(int(depth or 2), 5))
        lines: list[str] = [self.rel(base) + "/"]
        count = 0
        truncated = False

        def walk(d: Path, level: int, prefix: str):
            nonlocal count, truncated
            try:
                entries = sorted(os.scandir(d), key=lambda e: (not e.is_dir(follow_symlinks=False), e.name.lower()))
            except OSError:
                return
            shown = []
            for e in entries:
                ep = Path(e.path)
                if e.is_dir(follow_symlinks=False) and e.name in IGNORE_DIRS:
                    shown.append((e, True))
                    continue
                if e.is_symlink() or _is_junction(ep):
                    real = Path(os.path.realpath(ep))
                    if not self._inside(real):
                        continue  # links escaping the root are hidden
                shown.append((e, False))
            for i, (e, ignored) in enumerate(shown):
                if count >= MAX_LIST_ENTRIES:
                    truncated = True
                    return
                last = i == len(shown) - 1
                branch = "└── " if last else "├── "
                is_dir = e.is_dir(follow_symlinks=False)
                if ignored:
                    lines.append(prefix + branch + e.name + "/ (içerik atlandı)")
                    count += 1
                    continue
                lines.append(prefix + branch + e.name + ("/" if is_dir else ""))
                count += 1
                if is_dir and level < depth:
                    walk(Path(e.path), level + 1, prefix + ("    " if last else "│   "))

        walk(base, 1, "")
        if truncated:
            lines.append(f"... (en fazla {MAX_LIST_ENTRIES} giriş gösterildi)")
        return "\n".join(lines)

    def read_file(self, path: str, start_line: int | None = None, end_line: int | None = None) -> str:
        real = self.resolve(path, must_exist=True, allow_root=False)
        self.check_allowed(real)
        if real.is_dir():
            raise SandboxError(f"'{self.rel(real)}' bir klasör; list_dir kullanın.")
        size = real.stat().st_size
        raw = real.read_bytes() if size <= MAX_READ_BYTES * 4 else real.open("rb").read(MAX_READ_BYTES * 4)
        text, bom, nl = self._decode(raw[:MAX_READ_BYTES * 4] if size > 0 else raw)
        lines = text.replace("\r\n", "\n").split("\n")
        if lines and lines[-1] == "":
            lines = lines[:-1]
        total = len(lines)
        s = max(1, int(start_line or 1))
        e = min(total, int(end_line)) if end_line else total
        if s > total and total:
            raise SandboxError(f"start_line {s} dosya sonunu ({total} satır) aşıyor.")
        sel = lines[s - 1:e] if total else []
        out, used = [], 0
        for i, ln in enumerate(sel, start=s):
            row = f"{i:>5}| {ln}"
            used += len(row) + 1
            if used > MAX_READ_BYTES:
                out.append(f"... (boyut sınırı: {i}. satırdan sonrası gösterilmedi; start_line/end_line kullanın)")
                break
            out.append(row)
        head = f"{self.rel(real)} ({total} satır, {size} bayt" + (", BOM" if bom else "") + (", CRLF" if nl == chr(13) + chr(10) else "") + ")"
        rng = f" [satır {s}-{min(e, s + len(sel) - 1)}]" if (start_line or end_line) else ""
        return head + rng + "\n" + "\n".join(out)

    def search_files(self, query: str = "", glob: str = "", path: str = ".", regex: bool = False) -> str:
        base = self.resolve(path, must_exist=True)
        query = (query or "").strip()
        glob = (glob or "").strip()
        if not query and not glob:
            raise SandboxError("query (içerik) veya glob (dosya adı) verilmeli.")
        rx = None
        if query:
            try:
                rx = re.compile(query if regex else re.escape(query), re.I)
            except re.error as e:
                raise SandboxError(f"Geçersiz regex: {e}")
        results: list[str] = []
        scanned = 0
        capped = False
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS and self._inside(Path(os.path.realpath(os.path.join(dirpath, d))))]
            for fn in sorted(filenames):
                fp = Path(dirpath) / fn
                real = Path(os.path.realpath(fp))
                if not self._inside(real):
                    continue
                try:
                    self.check_allowed(real)
                except SandboxError:
                    continue
                scanned += 1
                if scanned > MAX_SEARCH_FILES:
                    capped = True
                    break
                relp = self.rel(real)
                if glob and not (fnmatch.fnmatch(fn, glob) or fnmatch.fnmatch(relp, glob)):
                    continue
                if rx is None:
                    results.append(relp)
                else:
                    try:
                        if real.stat().st_size > MAX_SEARCH_FILE_BYTES:
                            continue
                        raw = real.read_bytes()
                        text, _, _ = self._decode(raw)
                    except (OSError, SandboxError):
                        continue
                    for n, ln in enumerate(text.replace("\r\n", "\n").split("\n"), start=1):
                        if rx.search(ln):
                            results.append(f"{relp}:{n}: {ln.strip()[:200]}")
                            if len(results) >= MAX_SEARCH_RESULTS:
                                break
                if len(results) >= MAX_SEARCH_RESULTS:
                    capped = True
                    break
            if capped:
                break
        if not results:
            return "Sonuç yok."
        return f"{len(results)} sonuç" + (" (sınıra ulaşıldı, daha fazlası olabilir)" if capped else "") + ":\n" + "\n".join(results)

    def make_dir(self, path: str) -> dict:
        real = self.resolve(path, allow_root=False)
        self.check_allowed(real, write=True)
        if real.exists():
            if real.is_dir():
                return {"content": f"Klasör zaten var: {self.rel(real)}", "change": None}
            raise SandboxError(f"'{self.rel(real)}' bir dosya.")
        real.mkdir(parents=True)
        return {"content": f"Klasör oluşturuldu: {self.rel(real)}", "change": None}

    def write_file(self, path: str, content: str, cid: str, backup_root: Path) -> dict:
        real = self.resolve(path, allow_root=False)
        self.check_allowed(real, write=True)
        if real.is_dir():
            raise SandboxError(f"'{self.rel(real)}' bir klasör.")
        if not isinstance(content, str):
            raise SandboxError("content metin olmalı.")
        with _lock_for(self.root):
            existed = real.exists()
            bom, nl, old_text = False, "\n", ""
            if existed:
                raw = real.read_bytes()
                old_text, bom, nl = self._decode(raw)
            data = self._encode(content, bom, nl)
            if len(data) > MAX_WRITE_BYTES:
                raise SandboxError(f"İçerik çok büyük ({len(data)} bayt; sınır {MAX_WRITE_BYTES}).")
            backup = self._backup(real, cid, backup_root, existed)
            real.parent.mkdir(parents=True, exist_ok=True)
            real.write_bytes(data)
            new_text = content
            diff = unified(old_text, new_text, self.rel(real), existed)
        action = "üzerine yazıldı" if existed else "oluşturuldu"
        return {"content": f"Dosya {action}: {self.rel(real)} ({len(data)} bayt). Önceki sürüm yedeklendi; kullanıcı arayüzden geri alabilir.\n\n{diff}",
                "change": {"path": self.rel(real), "kind": "overwrite" if existed else "create", "backup": backup,
                           "diff": diff, "conv": cid}}

    def edit_file(self, path: str, old: str, new: str, cid: str, backup_root: Path, replace_all: bool = False) -> dict:
        real = self.resolve(path, must_exist=True, allow_root=False)
        self.check_allowed(real, write=True)
        if real.is_dir():
            raise SandboxError(f"'{self.rel(real)}' bir klasör.")
        if not isinstance(old, str) or not old:
            raise SandboxError("old_string boş olamaz.")
        new = new if isinstance(new, str) else ""
        with _lock_for(self.root):
            if real.stat().st_size > MAX_WRITE_BYTES * 2:
                raise SandboxError("Dosya düzenleme için çok büyük.")
            raw = real.read_bytes()
            text, bom, nl = self._decode(raw)
            norm = text.replace("\r\n", "\n")
            old_n = old.replace("\r\n", "\n")
            new_n = new.replace("\r\n", "\n")
            cnt = norm.count(old_n)
            if cnt == 0:
                raise SandboxError("old_string dosyada bulunamadı. Dosyayı read_file ile okuyup birebir metni kullanın.")
            if cnt > 1 and not replace_all:
                raise SandboxError(f"old_string dosyada {cnt} kez geçiyor; benzersiz değil. Daha fazla bağlam ekleyin veya replace_all=true verin.")
            updated = norm.replace(old_n, new_n) if replace_all else norm.replace(old_n, new_n, 1)
            data = self._encode(updated, bom, nl)
            if len(data) > MAX_WRITE_BYTES:
                raise SandboxError("Sonuç dosya boyut sınırını aşıyor.")
            backup = self._backup(real, cid, backup_root, True)
            real.write_bytes(data)
            diff = unified(norm, updated, self.rel(real), True)
        return {"content": f"Dosya düzenlendi: {self.rel(real)} ({cnt if replace_all else 1} değişiklik). Önceki sürüm yedeklendi; kullanıcı arayüzden geri alabilir.\n\n{diff}",
                "change": {"path": self.rel(real), "kind": "edit", "backup": backup, "diff": diff, "conv": cid}}

    # ---------- backups ----------
    def _backup(self, real: Path, cid: str, backup_root: Path, existed: bool) -> str:
        cid = re.sub(r"[^A-Za-z0-9_-]", "", cid or "nocid") or "nocid"
        stamp = time.strftime("%Y%m%d-%H%M%S") + f"-{time.time_ns() % 1_000_000_000:09d}"
        relp = self.rel(real)
        d = Path(backup_root) / cid / stamp
        if existed:
            dst = d / relp
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(real, dst)
        d.mkdir(parents=True, exist_ok=True)
        (d / "meta.json").write_text(json.dumps({"relpath": relp, "existed": existed, "root": str(self.root),
                                                 "after_sha": None}, ensure_ascii=False), encoding="utf-8")
        return f"{cid}/{stamp}"


def _is_junction(p: Path) -> bool:
    if not _WIN:
        return False
    try:
        st = os.lstat(p)
        return bool(getattr(st, "st_reparse_tag", 0)) or bool(st.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except (OSError, AttributeError):
        return False


def unified(old: str, new: str, relp: str, existed: bool) -> str:
    old_l = old.replace("\r\n", "\n").splitlines()
    new_l = new.replace("\r\n", "\n").splitlines()
    a = f"a/{relp}" if existed else "/dev/null"
    lines = list(difflib.unified_diff(old_l, new_l, fromfile=a, tofile=f"b/{relp}", lineterm="", n=3))
    if len(lines) > DIFF_MAX_LINES:
        lines = lines[:DIFF_MAX_LINES] + [f"... (diff {len(lines) - DIFF_MAX_LINES} satır daha, kısaltıldı)"]
    return "\n".join(lines)


def restore_backup(backup_root: Path, backup_id: str, current_root: str) -> str:
    """Restore the previous version saved under backup_root/<cid>/<stamp>. Returns a status message."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+/[0-9]{8}-[0-9]{6}-[0-9]{9}", backup_id or ""):
        raise SandboxError("Geçersiz yedek kimliği.")
    d = Path(backup_root) / backup_id
    meta_p = d / "meta.json"
    if not meta_p.is_file():
        raise SandboxError("Yedek bulunamadı.")
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    if os.path.normcase(os.path.realpath(meta["root"])) != os.path.normcase(os.path.realpath(current_root)):
        raise SandboxError("Yedek bu sohbetin proje klasörüne ait değil.")
    sb = Sandbox(current_root)
    target = sb.resolve(meta["relpath"], allow_root=False)
    sb.check_allowed(target, write=True)
    with _lock_for(sb.root):
        if meta.get("existed"):
            src = d / meta["relpath"]
            if not src.is_file():
                raise SandboxError("Yedek dosyası bulunamadı.")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
            msg = f"Geri alındı: {meta['relpath']} önceki sürümüne döndürüldü."
        else:
            if target.is_file():
                target.unlink()  # the file was created by the agent; undoing removes only that new file
            msg = f"Geri alındı: yeni oluşturulan {meta['relpath']} kaldırıldı."
        (d / "undone").write_text(str(time.time()), encoding="utf-8")
    return msg


# ---------- folder browser (server-side) ----------
def list_drives() -> list[str]:
    if _WIN:
        try:
            import ctypes
            mask = ctypes.windll.kernel32.GetLogicalDrives()
            return [f"{chr(65 + i)}:\\" for i in range(26) if mask & (1 << i)]
        except Exception:  # noqa: BLE001
            return ["C:\\"]
    return ["/"]


def validate_project_dir(path: str) -> Path:
    p = (path or "").strip().strip('"')
    if not p:
        raise SandboxError("Klasör yolu boş.")
    if p.startswith(("\\\\", "//")):
        raise SandboxError("Ağ (UNC) yolları kullanılamaz.")
    pp = Path(p).expanduser()
    if not pp.is_absolute():
        raise SandboxError("Tam (mutlak) bir klasör yolu girin.")
    if not pp.is_dir():
        raise SandboxError("Klasör bulunamadı.")
    return Path(os.path.realpath(pp))


def browse(path: str | None) -> dict:
    if not path or not str(path).strip():
        return {"path": "", "parent": None, "crumbs": [], "dirs": [{"name": d, "path": d} for d in list_drives()],
                "drives": True}
    real = validate_project_dir(path)
    dirs = []
    try:
        for e in sorted(os.scandir(real), key=lambda e: e.name.lower()):
            try:
                if e.is_dir():
                    dirs.append({"name": e.name, "path": e.path})
            except OSError:
                continue
            if len(dirs) >= 1000:
                break
    except PermissionError:
        raise SandboxError("Bu klasöre erişim izni yok.")
    crumbs = []
    cur = real
    while True:
        crumbs.append({"name": cur.name or str(cur), "path": str(cur)})
        if cur.parent == cur:
            break
        cur = cur.parent
    crumbs.reverse()
    parent = str(real.parent) if real.parent != real else ""
    return {"path": str(real), "parent": parent, "crumbs": crumbs, "dirs": dirs, "drives": False}
