# Charge 动作场景拟音

[题面](TASK.md) · [评分与实测](public/SCORING.md) · [材料及来源](PROVENANCE.json) · [展示页](https://huayuankou333.github.io/omniale/charge-foley/)

## 复算

评分端需提供Charge 的逐事件参考、可加和的贡献轨与通过校准的听评记录。

```sh
python tools/measure_foley.py /path/to/oracle.json /path/to/verified-replay --engineering /path/to/replay-gate.json > measured.json
python tools/score_foley.py /path/to/oracle.json measured.json --review /path/to/listening.json
```

`tools/` 在评测端运行。运行环境与所需工具见评分说明。实际分数与待核评分项见评分说明。

`judge_foley.py` 可用 Qwen 生成评审记录，使用 `QWEN_API_KEY` 环境变量。Spring 题按同一方式运行。
