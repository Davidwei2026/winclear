# SafeCleaner 图标资源

## 说明

此目录用于存放程序图标资源。

### 获取图标

1. **在线生成**: 访问 https://www.favicon.cc/ 或 https://convertio.co/png-ico/ 生成 `.ico` 文件
2. **设计建议**: 
   - 尺寸: 256x256 像素
   - 风格: 简洁、清爽、代表"清理"概念
   - 可用元素: 扫帚、垃圾桶、清洁剂水滴、螺旋等

### 文件要求

- **格式**: `.ico` (Windows 图标)
- **文件名**: `icon.ico`
- **尺寸**: 建议包含 16x16, 32x32, 48x48, 256x256 多尺寸

### 快速获取示例图标

如无自定义图标需求，可以使用系统默认图标，或从以下开源图标库获取：

- [Flaticon](https://www.flaticon.com/) - 免费图标库
- [IconArchive](https://www.iconarchive.com/) - Windows 图标集合
- [Icons8](https://icons8.com/) - 部分免费图标

### 注意事项

⚠️ 图标文件不是程序运行的必要条件
- 打包时如无图标，PyInstaller 会使用默认图标
- 程序功能完全独立于图标文件

---
生成后请将 `icon.ico` 放置于此目录
