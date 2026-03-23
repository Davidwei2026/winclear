# main.py - 自提权与 GUI 入口（增强版）
# 实现思路：
# - 启动即检查是否管理员；否则 runas 重启自身。
# - GUI 提供"扫描→确认→清理"流程。
# - 增加可选能力：额外安全目录、所有用户 Temp、开机删除兜底、WU 下载缓存清理、浏览器缓存与 age 同步。

import sys, os, ctypes, subprocess, threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
from cleaner import Cleaner, CleanConfig
from scheduler import create_daily_task, remove_task_if_exists, query_task_status

APP_NAME = "SafeCleaner"
DEFAULT_AGE_DAYS = 7

# 命令行参数解析
def parse_args():
    """解析命令行参数"""
    args = {
        "silent": False,
        "age": DEFAULT_AGE_DAYS,
        "ext": ".tmp,.temp,.log,.bak,.dmp,.etl",
        "clear_recycle": False,
        "clear_browser": False,
        "reg_cleanup": False,
        # 新增增强开关
        "extra_dirs": False,
        "all_users_temp": False,
        "reboot_delete": True,  # 默认启用开机删除兜底
        "clear_wu": False,
    }
    i = 1
    while i < len(sys.argv):
        arg = sys.argv[i]
        if arg == "--silent":
            args["silent"] = True
        elif arg == "--age" and i + 1 < len(sys.argv):
            args["age"] = int(sys.argv[i + 1]); i += 1
        elif arg == "--ext" and i + 1 < len(sys.argv):
            args["ext"] = sys.argv[i + 1]; i += 1
        elif arg == "--clear-recycle":
            args["clear_recycle"] = True
        elif arg == "--clear-browser":
            args["clear_browser"] = True
        elif arg == "--reg-cleanup":
            args["reg_cleanup"] = True
        elif arg == "--extra-dirs":
            args["extra_dirs"] = True
        elif arg == "--all-users-temp":
            args["all_users_temp"] = True
        elif arg == "--no-reboot-delete":
            args["reboot_delete"] = False
        elif arg == "--clear-wu":
            args["clear_wu"] = True
        i += 1
    return args

def ensure_admin():
    # 检查是否管理员；非管理员则以 UAC 升权重启自身
    try:
        is_admin = ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        is_admin = False
    if not is_admin:
        params = " ".join(f'"{arg}"' for arg in sys.argv)
        # 使用 runas 升权
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
        sys.exit(0)

def run_gui():
    root = tk.Tk()
    root.title(f"{APP_NAME} - 垃圾清理工具")
    root.geometry("840x640")

    # 配置参数区域
    age_var = tk.IntVar(value=DEFAULT_AGE_DAYS)
    ext_var = tk.StringVar(value=".tmp,.temp,.log,.bak,.dmp,.etl")
    dirs_var = tk.StringVar(value=";".join(Cleaner.default_dirs()))

    reg_var = tk.BooleanVar(value=False)       # 注册表清理（默认关闭）
    recycle_var = tk.BooleanVar(value=False)   # 清空回收站（默认关闭）
    browser_var = tk.BooleanVar(value=False)   # 浏览器缓存（默认关闭）
    dryrun_var = tk.BooleanVar(value=True)     # 预览/模拟（默认开启）

    # 新增增强功能开关
    extra_dirs_var = tk.BooleanVar(value=False)       # 额外安全目录（WER/CrashDumps/INetCache）
    all_users_temp_var = tk.BooleanVar(value=False)   # 所有用户 Temp
    reboot_delete_var = tk.BooleanVar(value=True)     # 开机删除兜底
    clear_wu_var = tk.BooleanVar(value=False)         # 清 WU 下载缓存（谨慎）

    # 文件后缀
    ttk.Label(root, text="清理文件后缀（逗号分隔）：").pack(anchor="w", padx=12, pady=(12, 0))
    ttk.Entry(root, textvariable=ext_var).pack(fill="x", padx=12)

    # 白名单目录
    ttk.Label(root, text="白名单目录（分号分隔）：").pack(anchor="w", padx=12, pady=(12, 0))
    ttk.Entry(root, textvariable=dirs_var).pack(fill="x", padx=12)

    # 选项框架
    frame = ttk.Frame(root); frame.pack(fill="x", padx=12, pady=10)
    ttk.Label(frame, text="仅清理修改时间≥（天）：").pack(side="left")
    ttk.Spinbox(frame, from_=1, to=365, textvariable=age_var, width=6).pack(side="left", padx=6)
    ttk.Checkbutton(frame, text="模拟执行（仅预览）", variable=dryrun_var).pack(side="left", padx=20)

    # 额外选项框架（一）
    frame2 = ttk.Frame(root); frame2.pack(fill="x", padx=12, pady=(0, 6))
    ttk.Checkbutton(frame2, text="清空回收站", variable=recycle_var).pack(side="left", padx=12)
    ttk.Checkbutton(frame2, text="浏览器缓存 (Chrome/Edge/Firefox)", variable=browser_var).pack(side="left", padx=12)
    ttk.Checkbutton(frame2, text="注册表清理（先备份）", variable=reg_var).pack(side="left", padx=12)

    # 额外选项框架（二）
    frame3 = ttk.Frame(root); frame3.pack(fill="x", padx=12, pady=(0, 10))
    ttk.Checkbutton(frame3, text="额外安全目录（WER/CrashDumps/INetCache）", variable=extra_dirs_var).pack(side="left", padx=12)
    ttk.Checkbutton(frame3, text="所有用户 Temp（谨慎）", variable=all_users_temp_var).pack(side="left", padx=12)
    ttk.Checkbutton(frame3, text="被占用文件 → 开机删除兜底", variable=reboot_delete_var).pack(side="left", padx=12)
    ttk.Checkbutton(frame3, text="Windows Update 下载缓存（旧文件，谨慎）", variable=clear_wu_var).pack(side="left", padx=12)

    # 输出文本区域
    output = tk.Text(root, height=18)
    output.pack(fill="both", expand=True, padx=12, pady=(6, 0))

    def log(msg: str):
        output.insert("end", msg + "\n")
        output.see("end")
        root.update_idletasks()

    cleaner = Cleaner(logger=log)

    def do_scan():
        cfg = CleanConfig(
            dirs=[p.strip() for p in dirs_var.get().split(";") if p.strip()],
            exts=[e.strip().lower() for e in ext_var.get().split(",") if e.strip()],
            age_days=age_var.get(),
            dry_run=True,
            clear_recycle=False,
            reg_cleanup=False,
            clear_browser_cache=False,
            enable_extra_dirs=extra_dirs_var.get(),
            all_users_temp=all_users_temp_var.get(),
            schedule_on_reboot=reboot_delete_var.get(),
            clear_wu_downloads=False,
        )
        output.delete("1.0", "end")
        log("正在扫描候选文件...")
        stats = cleaner.scan(cfg)
        log(f"找到临时文件：{stats['count']} 个，总计 {stats['size_human']}")
        if browser_var.get():
            browser_dirs = cleaner.get_browser_cache_dirs()
            browser_count = sum(len(paths) for paths in browser_dirs.values())
            log(f"浏览器缓存目录：{browser_count} 个位置")
            for browser, paths in browser_dirs.items():
                log(f"  - {browser}: {len(paths)} 个缓存位置")
        if stats['count'] > 0:
            log("前 10 个示例：")
            for p in stats['samples'][:10]:
                log(f" - {p}")

    def do_clean():
        # 二次确认（避免误删）
        if not messagebox.askyesno("确认", "即将执行清理操作，是否继续？\n建议先点击「扫描预览」查看清单。"):
            return
        cfg = CleanConfig(
            dirs=[p.strip() for p in dirs_var.get().split(";") if p.strip()],
            exts=[e.strip().lower() for e in ext_var.get().split(",") if e.strip()],
            age_days=age_var.get(),
            dry_run=dryrun_var.get(),
            clear_recycle=recycle_var.get(),
            reg_cleanup=reg_var.get(),
            clear_browser_cache=browser_var.get(),
            enable_extra_dirs=extra_dirs_var.get(),
            all_users_temp=all_users_temp_var.get(),
            schedule_on_reboot=reboot_delete_var.get(),
            clear_wu_downloads=clear_wu_var.get(),
        )
        output.delete("1.0", "end")
        log("开始执行清理...")
        res = cleaner.clean(cfg)
        log(f"完成：删除 {res['deleted']} 个，跳过 {res['skipped']} 个，释放约 {res['freed_human']}")
        if res.get('browser_results'):
            log("浏览器缓存清理结果：")
            for browser, data in res['browser_results'].items():
                log(f"  - {browser}: 删除 {data['deleted']} 个，释放 {data['freed_human']}")
        log(f"日志文件：{res['log_path']}")
        if cfg.dry_run:
            log("提示：当前为模拟执行（未实际删除），取消「模拟执行」勾选后再清理。")

    def do_schedule():
        # 创建每天 03:00 的定时任务（最高权限、静默模式）
        try:
            exe = sys.executable  # 打包后即为程序路径
            args = f'--silent --age {age_var.get()} --ext "{ext_var.get()}"'
            if recycle_var.get():
                args += " --clear-recycle"
            if browser_var.get():
                args += " --clear-browser"
            if reg_var.get():
                args += " --reg-cleanup"
            if extra_dirs_var.get():
                args += " --extra-dirs"
            if all_users_temp_var.get():
                args += " --all-users-temp"
            if not reboot_delete_var.get():
                args += " --no-reboot-delete"
            if clear_wu_var.get():
                args += " --clear-wu"
            create_daily_task(task_name=APP_NAME, exe_path=exe, args=args, hour=3, minute=0)
            messagebox.showinfo("完成", "已创建每日 03:00 定时任务（最高权限、静默清理）。")
        except Exception as e:
            messagebox.showerror("失败", f"创建计划任务失败：{e}")

    def do_view_log():
        # 查看当前日志文件
        try:
            log_file = cleaner._log.handlers[0].baseFilename
            log_dir = Path(log_file).parent
            subprocess.Popen(["notepad.exe", str(log_dir / "cleanup.log")])
        except Exception as e:
            messagebox.showerror("错误", f"打开日志失败：{e}")

    def do_remove_schedule():
        # 删除定时任务
        try:
            remove_task_if_exists(APP_NAME)
            messagebox.showinfo("完成", "定时任务已删除。")
        except Exception as e:
            messagebox.showerror("失败", f"删除任务失败：{e}")

    # 按钮框架
    btn_frame = ttk.Frame(root); btn_frame.pack(fill="x", padx=12, pady=8)
    ttk.Button(btn_frame, text="扫描预览", command=lambda: threading.Thread(target=do_scan).start()).pack(side="left")
    ttk.Button(btn_frame, text="执行清理", command=lambda: threading.Thread(target=do_clean).start()).pack(side="left", padx=10)
    ttk.Button(btn_frame, text="创建定时任务", command=do_schedule).pack(side="left", padx=10)
    ttk.Button(btn_frame, text="删除定时任务", command=do_remove_schedule).pack(side="left", padx=10)
    ttk.Button(btn_frame, text="查看日志", command=do_view_log).pack(side="left", padx=10)

    # 状态栏
    status_frame = ttk.Frame(root); status_frame.pack(fill="x", padx=12, pady=(0, 8))
    try:
        task_info = query_task_status(APP_NAME)
        if task_info:
            ttk.Label(status_frame, text=f"定时任务：{task_info.get('state', '未知')}", foreground="green").pack(side="left")
        else:
            ttk.Label(status_frame, text="无定时任务", foreground="gray").pack(side="left")
    except:
        ttk.Label(status_frame, text="", foreground="gray").pack(side="left")

    root.mainloop()

if __name__ == "__main__":
    # 先解析参数
    args = parse_args()
    # --silent 模式用于计划任务（无 GUI），仅执行清理并写日志
    if args["silent"]:
        ensure_admin()
        cleaner = Cleaner()
        cfg = CleanConfig(
            dirs=Cleaner.default_dirs(),
            exts=[e.strip().lower() for e in args["ext"].split(",") if e.strip()],
            age_days=args["age"],
            dry_run=False,
            clear_recycle=args["clear_recycle"],
            reg_cleanup=args["reg_cleanup"],
            clear_browser_cache=args["clear_browser"],
            enable_extra_dirs=args["extra_dirs"],
            all_users_temp=args["all_users_temp"],
            schedule_on_reboot=args["reboot_delete"],
            clear_wu_downloads=args["clear_wu"],
        )
        res = cleaner.clean(cfg)
        print(f"[{APP_NAME}] 静默清理完成：删除={res['deleted']}，跳过={res['skipped']}，释放={res['freed_human']}。日志：{res['log_path']}")
        if res.get('browser_results'):
            print("浏览器缓存清理：")
            for browser, data in res['browser_results'].items():
                print(f"  - {browser}: 删除={data['deleted']}，释放={data['freed_human']}")
        sys.exit(0)
    else:
        ensure_admin()
        run_gui()
