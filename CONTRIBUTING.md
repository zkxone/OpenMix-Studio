# Contributing · 参与开发

按照 README 创建 Python 3.11 环境，修改后运行完整测试。请在 PR 中说明复现步骤、预期与实测值、算法局限和界面语言。仅使用代码生成的测试信号。请勿提交音频、包含私人路径的导出文件或构建产物。

Follow the README setup and run the full suite. Include reproduction steps, expected and measured values, limitations and both UI languages for UI changes. Generate fixtures in temporary directories. Keep recordings, personal paths and builds out of Git.

- openmix/core.py — Track, Camelot and sequencing / 数据模型与排序
- openmix/dsp.py — decode, meters and timing / 解码与测量
- openmix/gui.py, player.py — Qt workers and playback / 界面与试听
- openmix/timeline.py, cli.py — export and batch interface / 导出与批处理

Before publishing, verify third-party notices, test the extracted archive on a clean Windows machine and document any skipped checks. 发布前检查第三方声明、在干净的 Windows 系统验证解压包并记录跳过项。
