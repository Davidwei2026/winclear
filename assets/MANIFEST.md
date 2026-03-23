# SafeCleaner 资源清单

## 程序结构

```
winclear/
├── main.py              # GUI 入口、自提权、按钮事件
├── cleaner.py           # 扫描/删除引擎、日志
├── scheduler.py         # 计划任务创建/删除
├── build.spec           # PyInstaller 打包规格
├── requirements.txt     # Python 依赖
├── ps/
│   ├── scheduled_clean.ps1   # 定时清理脚本
│   └── reg_cleanup.ps1       # 注册表清理示例
└── assets/
    ├── README.md       # 图标获取说明
    └── icon.ico        # 程序图标 (需自行添加)
```

## 功能清单

### 核心功能
- [x] 白名单目录扫描 (%TEMP%, %LOCALAPPDATA%\Temp, C:\Windows\Temp)
- [x] 文件后缀过滤 (.tmp, .temp, .log, .bak, .dmp, .etl)
- [x] 时间阈值过滤 (默认 7 天)
- [x] 预览/确认模式
- [x] 跳过占用文件
- [x] 滚动日志记录

### 高级功能
- [x] 回收站清空 (可选开关)
- [x] 注册表非关键项清理 (可选，需先备份)
- [x] 定时任务创建 (每日 03:00 静默清理)
- [x] 管理员权限自提权

### 安全特性
- [x] 权限检查与 UAC 提权
- [x] 仅在白名单目录内操作
- [x] 不使用危险通配符
- [x] 所有删除动作可回滚 (通过日志)
- [x] 最小破坏性策略

## 打包命令

```bash
# 安装依赖
pip install -r requirements.txt

# 打包 (需要管理员权限)
pyinstaller build.spec

# 打包结果位置
# .\dist\SafeCleaner\SafeCleaner.exe
```

## 使用说明

### GUI 模式
1. 运行 `SafeCleaner.exe`
2. 程序会自动请求管理员权限
3. 配置清理参数 (后缀、目录、日期)
4. 点击「扫描预览」查看候选文件
5. 确认后点击「执行清理」

### 命令行模式 (静默)
```bash
SafeCleaner.exe --silent --age 7 --ext ".tmp,.temp,.log"
```

### 创建定时任务
1. 在 GUI 中配置清理参数
2. 点击「创建定时任务」
3. 任务将每天 03:00 以最高权限运行
