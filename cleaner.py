# cleaner.py — 扫描/清理引擎（增强版）
# 设计要点：
# 1) 严格白名单目录 + 后缀 + 时间阈值
# 2) 浏览器缓存使用与 GUI 相同的 age_days
# 3) 可选扩展目录（WER/CrashDumps/INetCache）与所有用户 Temp
# 4) 被占用文件可登记“下次重启删除”兜底
# 5) 可选清理 Windows Update 下载缓存（仅旧文件，谨慎）

import os, sys, time, logging
from pathlib import Path
from logging.handlers import RotatingFileHandler
from dataclasses import dataclass, field
from typing import Callable, List, Dict, Any, Optional

# 获取程序日志目录
def get_log_dir() -> Path:
    """获取日志目录，优先使用程序目录，其次使用 AppData"""
    if getattr(sys, 'frozen', False):
        # 打包后使用程序所在目录
        log_dir = Path(sys.executable).parent / 'logs'
    else:
        # 开发时使用脚本目录
        log_dir = Path(__file__).parent / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir

@dataclass
class CleanConfig:
    dirs: List[str]
    exts: List[str]
    age_days: int = 7
    dry_run: bool = True
    clear_recycle: bool = False
    reg_cleanup: bool = False
    # 浏览器缓存清理
    clear_browser_cache: bool = False
    browser_types: List[str] = field(default_factory=lambda: ["chrome", "edge", "firefox"])
    # 增强功能
    enable_extra_dirs: bool = False            # 额外安全白名单目录（WER/CrashDumps/INetCache）
    all_users_temp: bool = False               # 所有用户的 Temp（管理员）
    schedule_on_reboot: bool = True            # 被占用文件登记为下次重启删除
    clear_wu_downloads: bool = False           # 清理 Windows Update 下载缓存（旧文件）

class Cleaner:
    def __init__(self, logger: Callable[[str], None] | None = None):
        self._ui_log = logger
        self._log = self._setup_logger()

    @staticmethod
    def default_dirs() -> List[str]:
        env = os.environ
        paths = set()
        for p in [
            env.get("TEMP", ""),
            os.path.join(env.get("LOCALAPPDATA", ""), "Temp"),
            r"C:\\Windows\\Temp",
        ]:
            if p and os.path.exists(p):
                try:
                    paths.add(str(Path(p).resolve()))
                except Exception:
                    pass
        return sorted(paths)

    @staticmethod
    def safer_extra_dirs() -> List[str]:
        """低风险额外缓存目录（按文件删除、受后缀与 age 限制）。"""
        paths: List[str] = []
        la = os.environ.get("LOCALAPPDATA", "")
        if la:
            candidates = [
                os.path.join(la, r"Microsoft\Windows\WER\ReportQueue"),
                os.path.join(la, r"Microsoft\Windows\WER\ReportArchive"),
                os.path.join(la, r"CrashDumps"),
                os.path.join(la, r"Microsoft\Windows\INetCache"),
            ]
            for p in candidates:
                if os.path.exists(p):
                    try:
                        paths.append(str(Path(p).resolve()))
                    except Exception:
                        pass
        return paths

    @staticmethod
    def all_users_temp_dirs() -> List[str]:
        r"""列出所有用户的 Local\Temp 目录（需管理员）。"""
        dirs: List[str] = []
        system_drive = os.environ.get("SystemDrive", "C:")
        users_root = os.path.join(system_drive, "Users")
        try:
            if os.path.exists(users_root):
                for name in os.listdir(users_root):
                    # 跳过特殊/系统配置文件夹
                    if name in {"Public", "Default", "Default User", "All Users"}:
                        continue
                    temp_path = os.path.join(users_root, name, r"AppData\Local\Temp")
                    if os.path.exists(temp_path):
                        try:
                            dirs.append(str(Path(temp_path).resolve()))
                        except Exception:
                            pass
        except Exception:
            pass
        return dirs

    @staticmethod
    def get_browser_cache_dirs(browser_types: Optional[List[str]] = None) -> Dict[str, List[str]]:
        """
        获取浏览器缓存目录
        返回格式: {browser_name: [cache_paths]}
        """
        if browser_types is None:
            browser_types = ["chrome", "edge", "firefox"]
        local_appdata = os.environ.get("LOCALAPPDATA", "")
        app_data = os.environ.get("APPDATA", "")
        browser_dirs: Dict[str, List[str]] = {}
        for browser in browser_types:
            b = browser.lower()
            paths: List[str] = []
            if b == "chrome" and local_appdata:
                chrome_base = Path(local_appdata) / "Google" / "Chrome" / "User Data"
                if chrome_base.exists():
                    paths.extend([
                        str(chrome_base / "Default" / "Cache"),
                        str(chrome_base / "Default" / "Code Cache"),
                        str(chrome_base / "Default" / "GPUCache"),
                        str(chrome_base / "Default" / "Local Storage"),
                        str(chrome_base / "ShaderCache"),
                    ])
                    for profile in chrome_base.glob("Profile*"):
                        paths.extend([
                            str(profile / "Cache"),
                            str(profile / "Code Cache"),
                            str(profile / "GPUCache"),
                        ])
            elif b == "edge" and local_appdata:
                edge_base = Path(local_appdata) / "Microsoft" / "Edge" / "User Data"
                if edge_base.exists():
                    paths.extend([
                        str(edge_base / "Default" / "Cache"),
                        str(edge_base / "Default" / "Code Cache"),
                        str(edge_base / "Default" / "GPUCache"),
                        str(edge_base / "ShaderCache"),
                    ])
                    for profile in edge_base.glob("Profile*"):
                        paths.extend([
                            str(profile / "Cache"),
                            str(profile / "Code Cache"),
                        ])
            elif b == "firefox" and app_data:
                ff_base = Path(app_data) / "Mozilla" / "Firefox" / "Profiles"
                if ff_base.exists():
                    for profile in ff_base.glob("*"):
                        if profile.is_dir():
                            cache2 = profile / "cache2"
                            if cache2.exists():
                                paths.append(str(cache2))
            if paths:
                filtered = [p for p in paths if Path(p).exists()]
                if filtered:
                    browser_dirs[b] = filtered
        return browser_dirs

    def _setup_logger(self, name: str = "cleaner") -> logging.Logger:
        log_dir = get_log_dir()
        log_file = log_dir / "cleanup.log"
        log = logging.getLogger(name)
        log.setLevel(logging.INFO)
        if not log.handlers:
            fh = RotatingFileHandler(
                str(log_file),
                maxBytes=1_000_000,
                backupCount=3,
                encoding="utf-8"
            )
            fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
            fh.setFormatter(fmt)
            log.addHandler(fh)
            # 控制台（调试）
            ch = logging.StreamHandler()
            ch.setFormatter(fmt)
            log.addHandler(ch)
        return log

    @staticmethod
    def _human(size: int) -> str:
        units = ["B","KB","MB","GB","TB"]
        i = 0
        s = float(size)
        while s >= 1024 and i < len(units)-1:
            s /= 1024.0
            i += 1
        # 保留一位小数
        return f"{s:.1f} {units[i]}"

    def scan(self, cfg: CleanConfig) -> Dict[str, Any]:
        cutoff = time.time() - cfg.age_days * 86400
        targets: List[Path] = []
        total_size = 0

        # 组装目录：基础 + 可选扩展 + 所有用户 Temp
        base_dirs: List[str] = list(cfg.dirs)
        if cfg.enable_extra_dirs:
            base_dirs.extend(self.safer_extra_dirs())
        if cfg.all_users_temp:
            base_dirs.extend(self.all_users_temp_dirs())
        # 去重 + 存在检查
        seen = set()
        white_dirs: List[Path] = []
        for d in base_dirs:
            try:
                p = Path(d).resolve()
                if p.exists() and str(p) not in seen:
                    seen.add(str(p))
                    white_dirs.append(p)
            except Exception:
                continue

        exts = set(e.lower() if e.startswith(".") else f".{e.lower()}" for e in cfg.exts)

        for base in white_dirs:
            for root, dirs, files in os.walk(base, topdown=True):
                root_p = Path(root).resolve()
                # 保护：确保仍在白名单目录内
                if base not in root_p.parents and root_p != base:
                    continue
                for name in files:
                    ext = Path(name).suffix.lower()
                    if ext not in exts:
                        continue
                    fp = root_p / name
                    try:
                        st = fp.stat()
                        # 近 24 小时内的新文件不删（额外保护）
                        if st.st_mtime <= cutoff and (time.time() - st.st_mtime) > 86400:
                            targets.append(fp)
                            total_size += st.st_size
                    except Exception:
                        continue

        samples = [str(p) for p in targets[:50]]
        return {"count": len(targets), "size": total_size, "size_human": self._human(total_size), "samples": samples, "targets": targets}

    def _clear_recycle_bin(self):
        # 可选：清空回收站（不默认）
        try:
            import ctypes
            SHERB_NOCONFIRMATION = 0x00000001
            SHERB_NOPROGRESSUI = 0x00000002
            SHERB_NOSOUND = 0x00000004
            ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND)
            self._log.info("RecycleBin cleared")
            if self._ui_log: self._ui_log("已清空回收站")
        except Exception as e:
            self._log.warning(f"清空回收站失败：{e}")
            if self._ui_log: self._ui_log(f"清空回收站失败：{e}")

    def _reg_cleanup(self):
        # 可选：仅示例，执行前导出备份；默认不开启（由 UI 勾选）
        ps = r'''
$timestamp = Get-Date -Format yyyyMMdd_HHmmss
$backup = "$env:ProgramData\SafeCleanerBackups\$timestamp"
New-Item -ItemType Directory -Path $backup -Force | Out-Null

# 备份若干非关键项（示例）
reg export "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\RunMRU" "$backup\RunMRU.reg" /y | Out-Null

# 温和清理示例（仅删除键值，不删除关键键）
Try {
  Remove-ItemProperty -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\RunMRU" -Name * -ErrorAction SilentlyContinue
} Catch {
  Write-Host $_.Exception.Message
}
'''
        try:
            import subprocess
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], check=False, capture_output=True, text=True)
            self._log.info("注册表清理完成（已备份）")
            if self._ui_log: self._ui_log("注册表清理完成（已备份）")
        except Exception as e:
            self._log.warning(f"注册表清理失败：{e}")
            if self._ui_log: self._ui_log(f"注册表清理失败：{e}")

    def _schedule_delete_on_reboot(self, path: Path) -> bool:
        """将文件标记为下次重启时删除。"""
        try:
            import ctypes
            MOVEFILE_DELAY_UNTIL_REBOOT = 0x00000004
            res = ctypes.windll.kernel32.MoveFileExW(str(path), None, MOVEFILE_DELAY_UNTIL_REBOOT)
            return bool(res)
        except Exception as e:
            self._log.warning(f"开机删除登记失败: {path} => {e}")
            return False

    def _clear_windows_update_downloads(self, age_days: int):
        """清理 Windows Update 下载缓存中的旧文件（谨慎）。"""
        ps = fr'''
$cut = (Get-Date).AddDays(-{age_days})
$sd = "$env:SystemRoot\SoftwareDistribution\Download"
Try {{
  Stop-Service wuauserv -Force -ErrorAction SilentlyContinue
  Stop-Service bits -Force -ErrorAction SilentlyContinue
}} Catch {{}}
if (Test-Path $sd) {{
  Get-ChildItem -Path $sd -File -Recurse -Force -ErrorAction SilentlyContinue |
    Where-Object {{ $_.LastWriteTime -lt $cut }} |
    ForEach-Object {{
      Try {{ Remove-Item $_.FullName -Force -ErrorAction Stop }} Catch {{}}
    }}
}}
Try {{
  Start-Service wuauserv -ErrorAction SilentlyContinue
  Start-Service bits -ErrorAction SilentlyContinue
}} Catch {{}}
'''
        try:
            import subprocess
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], check=False)
            self._log.info("Windows Update 下载缓存清理完成")
            if self._ui_log: self._ui_log("已清理 Windows Update 下载缓存（旧文件）")
        except Exception as e:
            self._log.warning(f"Windows Update 缓存清理失败：{e}")

    def _clear_browser_cache(self, browser_types: List[str], age_days: int) -> Dict[str, Any]:
        """
        清理浏览器缓存（使用与 GUI 相同的 age_days）
        返回: {browser: {"deleted": count, "skipped": count, "freed": bytes}}
        """
        results: Dict[str, Any] = {}
        cutoff = time.time() - age_days * 86400
        browser_dirs = self.get_browser_cache_dirs(browser_types)
        for browser, dirs in browser_dirs.items():
            deleted = 0
            skipped = 0
            freed = 0
            for cache_dir in dirs:
                cache_path = Path(cache_dir)
                if not cache_path.exists():
                    continue
                try:
                    for root, _, files in os.walk(cache_path):
                        for name in files:
                            fp = Path(root) / name
                            try:
                                st = fp.stat()
                                # 只清理旧文件
                                if st.st_mtime <= cutoff:
                                    fp.unlink()
                                    deleted += 1
                                    freed += st.st_size
                            except PermissionError:
                                skipped += 1
                            except FileNotFoundError:
                                skipped += 1
                            except Exception:
                                skipped += 1
                    # 尝试清理空目录
                    for root, dirnames, _ in os.walk(cache_path, topdown=False):
                        for d in dirnames:
                            try:
                                dpath = Path(root) / d
                                if not any(dpath.iterdir()):
                                    dpath.rmdir()
                            except Exception:
                                pass
                except Exception as e:
                    self._log.warning(f"清理 {browser} 缓存失败: {e}")
            results[browser] = {
                "deleted": deleted,
                "skipped": skipped,
                "freed": freed,
                "freed_human": self._human(freed)
            }
            self._log.info(f"浏览器 {browser}: 删除 {deleted}, 跳过 {skipped}, 释放 {freed}")
            if self._ui_log:
                self._ui_log(f"[{browser}] 删除 {results[browser]['deleted']} 个缓存文件，释放 {results[browser]['freed_human']}")
        return results

    def clean(self, cfg: CleanConfig) -> Dict[str, Any]:
        scan_res = self.scan(CleanConfig(
            dirs=cfg.dirs,
            exts=cfg.exts,
            age_days=cfg.age_days,
            dry_run=True,
            clear_recycle=False,
            reg_cleanup=False,
            clear_browser_cache=False,
            enable_extra_dirs=cfg.enable_extra_dirs,
            all_users_temp=cfg.all_users_temp,
            schedule_on_reboot=cfg.schedule_on_reboot,
            clear_wu_downloads=False,
        ))
        targets: List[Path] = scan_res["targets"]
        deleted = 0
        skipped = 0
        freed = 0

        if self._ui_log:
            self._ui_log(f"匹配到 {len(targets)} 个候选文件，总计 {scan_res['size_human']}")

        for fp in targets:
            try:
                if cfg.dry_run:
                    self._log.info(f"DRYRUN {fp}")
                    if self._ui_log: self._ui_log(f"[预览] {fp}")
                    continue
                st = fp.stat()
                try:
                    fp.unlink()
                    deleted += 1
                    freed += st.st_size
                    self._log.info(f"DELETE {fp}")
                except FileNotFoundError:
                    self._log.warning(f"SKIP (FileNotFound) {fp}: 文件已被删除")
                    if self._ui_log: self._ui_log(f"[跳过] {fp} (已被删除)")
                except (PermissionError, OSError) as e:
                    # 跳过并尝试登记开机删除（可选）
                    skipped += 1
                    self._log.warning(f"SKIP (Permission/OSError) {fp}: {e}")
                    if cfg.schedule_on_reboot and not cfg.dry_run:
                        if self._schedule_delete_on_reboot(fp):
                            if self._ui_log: self._ui_log(f"[已登记开机删除] {fp}")
                        else:
                            if self._ui_log: self._ui_log(f"[跳过-占用/权限] {fp}")
                    else:
                        if self._ui_log: self._ui_log(f"[跳过-占用/系统] {fp}")
                except Exception as e:
                    skipped += 1
                    self._log.warning(f"SKIP (Other) {fp}: {e}")
                    if self._ui_log: self._ui_log(f"[跳过-其他] {fp}")
            except Exception as e:
                # 外层异常捕获（文件访问整体失败）
                skipped += 1
                self._log.warning(f"SKIP (Outer) {fp}: {e}")
                if self._ui_log: self._ui_log(f"[跳过-访问失败] {fp}")

        if not cfg.dry_run and cfg.clear_recycle:
            self._clear_recycle_bin()

        if not cfg.dry_run and cfg.reg_cleanup:
            self._reg_cleanup()

        # 浏览器缓存清理
        browser_results: Dict[str, Any] = {}
        if not cfg.dry_run and cfg.clear_browser_cache:
            browser_results = self._clear_browser_cache(cfg.browser_types, cfg.age_days)

        # Windows Update 下载缓存（谨慎）
        if not cfg.dry_run and cfg.clear_wu_downloads:
            self._clear_windows_update_downloads(cfg.age_days)

        log_dir = get_log_dir()
        return {
            "deleted": deleted,
            "skipped": skipped,
            "freed": freed,
            "freed_human": self._human(freed),
            "log_path": str(log_dir / "cleanup.log"),
            "browser_results": browser_results
        }
