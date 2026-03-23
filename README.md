# SafeCleaner - Windows 临时文件清理工具

一个安全、可靠的 Windows 临时文件清理工具，采用"白名单目录 + 后缀过滤 + 最低破坏性动作 + 全程可回滚"的策略。

![Python](https://img.shields.io/badge/Python-3.8+-blue)
![Platform](https://img.shields.io/badge/Platform-Windows-blue)
![License](https://img.shields.io/badge/License-MIT-green)

## 功能特性

### 核心功能
- ✅ **白名单目录扫描** - 仅扫描指定目录，避免误删
- ✅ **文件后缀过滤** - 只清理指定的文件类型 (.tmp, .temp, .log, .bak, .dmp, .etl)
- ✅ **时间阈值过滤** - 默认仅清理 7 天前的文件
- ✅ **预览/确认模式** - 先扫描预览，确认后再执行
- ✅ **跳过占用文件** - 遇到被占用的文件自动跳过
- ✅ **滚动日志记录** - 完整的操作日志，支持审计回滚

### 高级功能
- ✅ **浏览器缓存清理** - 支持 Chrome、Edge、Firefox
- ✅ **回收站清空** - 可选开关
- ✅ **注册表清理** - 非关键使用痕迹（先备份）
- ✅ **定时任务** - 每日自动清理
- ✅ **开机删除** - 占用的文件登记重启后删除

### 安全特性
- ✅ **管理员权限自提权** - UAC 提权
- ✅ **白名单目录保护** - 严格限制清理范围
- ✅ **危险命令禁用** - 不使用通配符，不递归根目录
- ✅ **近 24 小时新文件保护** - 避免误删正在使用的文件

## 目录结构

```
winclear/
├── main.py              # GUI 入口、自提权、按钮事件
├── cleaner.py           # 扫描/删除引擎、日志
├── scheduler.py          # 计划任务创建/删除
├── build.spec           # PyInstaller 打包配置
├── requirements.txt     # Python 依赖
├── ps/
│   ├── scheduled_clean.ps1   # 定时清理脚本
│   └── reg_cleanup.ps1       # 注册表清理示例
└── assets/
    ├── README.md        # 图标获取说明
    └── MANIFEST.md     # 功能清单
```

## 安装依赖

```bash
pip install -r requirements.txt
```

## 使用方法

### GUI 模式
```bash
python main.py
```

### 命令行模式（静默清理）
```bash
# 基本用法
main.py --silent --age 7

# 带所有选项
main.py --silent --age 7 --ext ".tmp,.temp,.log" --clear-recycle --clear-browser --clear-wu
```

### 命令行参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--silent` | 静默模式（无 GUI） | - |
| `--age` | 清理 N 天前的文件 | 7 |
| `--ext` | 文件后缀（逗号分隔） | .tmp,.temp,.log,.bak,.dmp,.etl |
| `--clear-recycle` | 清空回收站 | false |
| `--clear-browser` | 清理浏览器缓存 | false |
| `--clear-wu` | 清理 Windows Update 下载 | false |
| `--extra-dirs` | 包含额外缓存目录 | false |
| `--all-users-temp` | 清理所有用户 Temp | false |
| `--no-reboot-delete` | 禁用开机删除 | false |

## 打包发布

```bash
# 打包为 EXE
pyinstaller build.spec

# 打包结果位置
./dist/SafeCleaner/SafeCleaner.exe
```

## 安全策略

1. **权限控制** - 程序启动即检测管理员权限
2. **白名单目录** - 仅清理指定的临时目录
3. **后缀过滤** - 只删除指定类型的垃圾文件
4. **时间阈值** - 只清理 N 天前的旧文件
5. **全程日志** - 所有操作记录到日志文件
6. **可回滚性** - 日志记录支持审计和问题排查

## 许可证

MIT License
