# 0.3.0 · Transition preview / 接歌试听

- Pairwise cue selection, speed and key adjustments, background FFmpeg preview and export fields. 新增接歌位置、变速移调、后台转场试听和导出字段。
- FFmpeg on PATH required for pair preview. 双曲试听依赖本机 FFmpeg。

# 0.2.0 · Windows MVP

- 从命令行原型扩展为双语桌面应用，保留文件夹 CLI。Added a bilingual desktop application alongside folder CLI analysis.
- 新增节拍、响度、波形、试听和 Cue。Added beat grids, integrated loudness, waveforms, playback and cues.
- 更新 Camelot 评分和排序。Revised harmonic scoring and candidate ranking.
- CSV 列名及起点算法有变化，旧脚本需适配。CSV now uses overlap-aware start_s instead of nominal_start_seconds. JSON carries the same fields.
- 增加合成音频测试与 Windows 打包。Added synthetic audio tests and Windows packaging.
