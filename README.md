# qq-emoji-recover

[English](README.en.md)

用于整理 QQ 表情包缓存：识别真实文件格式、修正错误扩展名、集中导出到一个文件夹，并按内容哈希去重。

QQ 表情缓存里经常会出现真实内容是 GIF、PNG、APNG、WEBP 等格式，但文件名却保存成 `.jpg`、`.tmp`、`.jtmp` 或无扩展名的情况。本工具不信任文件名，而是读取文件头 magic bytes 判断真实格式，然后输出正确扩展名。

## 功能

- 递归扫描一个或多个表情包目录。
- 按真实文件头恢复扩展名。
- 使用 SHA-256 对文件内容精确去重。
- 默认只复制文件，不删除原始缓存。
- 可选复制、移动、硬链接。
- 生成 `manifest.csv` 和 `duplicates.csv`，方便审计。
- 不需要第三方 Python 依赖。

支持识别 JPEG、PNG/APNG、GIF、WEBP、BMP、TIFF、ICO、MP4、WEBM、ZIP、JSON 元数据。JSON 元数据默认跳过，可用 `--include-metadata` 保留。未知格式默认跳过，可用 `--include-unknown` 收集为 `.bin`。

## 安装

```powershell
python -m pip install .
```

也可以不安装，直接在源码目录运行：

```powershell
$env:PYTHONPATH = "src"
python -m qq_emoji_recover --help
```

## 在 Windows 上找到 QQ 表情

安装后直接运行 `qq-emoji-recover`。按序号选择账号的缓存目录，再选择全部表情、收藏原图、收到的表情或商城表情。核对来源、输出位置和操作后输入 `y` 开始。默认复制到当前目录的 `RecoveredEmoji`。找不到账号时，可以手动输入表情文件夹路径。

```powershell
# 只查看发现的目录
qq-emoji-recover --list-paths

# QQ 数据放在其他磁盘时，指定包含各账号文件夹的目录
qq-emoji-recover --qq-root "D:\QQ数据\Tencent Files" --dry-run
```

直接运行源码时，用 `python -m qq_emoji_recover` 代替 `qq-emoji-recover`，参数相同。

按 `Win + R`，输入 `shell:Personal` 打开当前用户的“文档”，再进入 `Tencent Files`，选择以自己 QQ 号命名的文件夹。Windows 版 NTQQ 的表情缓存通常在这里：

```text
文档\Tencent Files\<QQ号>\nt_qq\nt_data\Emoji
```

| 想整理的内容 | 扫描哪个文件夹 |
| --- | --- |
| 全部已缓存的表情 | 整个 `Emoji` 文件夹 |
| 自己收藏的表情原图 | `Emoji\personal_emoji\Ori` |
| 聊天中收到的表情 | `Emoji\emoji-recv` |
| 表情商城缓存 | `Emoji\marketface`，部分文件采用专用格式，会被跳过 |

如果改过存储位置，可在 QQ 设置中查看文件管理或存储位置，从实际的账号目录继续找 `nt_qq\nt_data\Emoji`。旧版 QQ 的目录结构随版本变化，可以先查看账号目录下的 `Image`。找到含图片文件的子目录后，把它作为输入路径。

## 使用

以下命令在项目根目录运行，需要 Python 3.9 或更高版本。假设缓存目录 `Emoji` 与项目目录同级。

```powershell
$env:PYTHONPATH = "src"
python -m qq_emoji_recover ..\Emoji -o ..\RecoveredEmoji
```

建议先试运行，只生成报告，不复制文件：

```powershell
python -m qq_emoji_recover ..\Emoji -o ..\RecoveredEmoji --dry-run
```

按格式创建子目录：

```powershell
python -m qq_emoji_recover ..\Emoji -o ..\RecoveredEmoji --group-by-format
```

同一磁盘上想节省空间，可以使用硬链接：

```powershell
python -m qq_emoji_recover ..\Emoji -o ..\RecoveredEmoji --action hardlink
```

确认无误后，如确实想移动唯一文件：

```powershell
python -m qq_emoji_recover ..\Emoji -o ..\RecoveredEmoji --action move
```

注意：`move` 只移动每组重复文件中的第一个唯一文件，重复源文件会留在原位置，并记录到 `duplicates.csv`。

## 输出结果

导出的唯一文件命名规则：

```text
<sha256前缀>_<原文件名主体>.<恢复后的扩展名>
```

例如：

```text
9f86d081884c7d65_funny.gif
```

报告文件：

- `manifest.csv`：记录每一个被扫描文件的状态、真实格式、输出路径、哈希等。
- `duplicates.csv`：记录重复文件对应的保留文件。

常见状态：

- `recovered`：已导出唯一文件。
- `duplicate`：重复文件，已跳过。
- `skipped_metadata`：JSON 等元数据，默认跳过。
- `skipped_unknown`：无法识别真实格式。
- `skipped_empty`：空文件。
- `error`：读取或导出失败。

## 说明

- CSV 报告含有本机绝对路径，请保存在本地。MIT 许可证适用于工具代码，表情素材的权利归各自权利人所有。
- 硬链接与缓存共享文件内容，编辑导出的硬链接也会修改源文件。

- 本工具不会转码，只根据文件实际字节恢复扩展名。
- APNG 兼容 PNG，输出扩展名使用 `.png`。
- 去重是精确字节去重；画面相同但压缩参数不同的图片不会被当成重复。
- 如果输出目录放在扫描目录里面，工具会自动跳过输出目录，避免重复扫描。
