# 动作喜剧配乐重剪

[题面](TASK.md) · [评分与实测](public/SCORING.md) · [材料及来源](PROVENANCE.json) · [展示页](https://huayuankou333.github.io/omniale/music-locked-picture/)

## 复算

评分端需提供随媒体发放许可清单。评分需 v5 冻结曲库、两版窗口、候选乐句标注和可复核的 REAPER 重放证据。

```sh
python tools/score.py /path/to/case /path/to/annotations /path/to/submission /path/to/native-replay.json score.json --spectral-fallback
```

`tools/` 在评测端运行。运行环境与所需工具见评分说明。实际分数与待核评分项见评分说明。
