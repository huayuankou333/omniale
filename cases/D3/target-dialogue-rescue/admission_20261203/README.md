# 画面指定人物的重叠原声抢救

[题面](TASK.md) · [评分与实测](public/SCORING.md) · [材料及来源](PROVENANCE.json) · [展示页](https://huayuankou333.github.io/omniale/target-dialogue-rescue/)

## 复算

评分端需提供EasyCom 官方转写窗口、近讲参考 WAV 与实际候选输出。

```sh
python tools/score_separation.py /path/to/oracle.json /path/to/submission
```

`tools/` 在评测端运行。运行环境与所需工具见评分说明。实际分数与待核评分项见评分说明。
