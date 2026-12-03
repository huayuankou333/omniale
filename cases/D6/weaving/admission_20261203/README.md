# 编织教程图文 PDF

[题面](TASK.md) · [评分与实测](public/SCORING.md) · [材料及来源](PROVENANCE.json) · [展示页](https://huayuankou333.github.io/omniale/weaving/)

## 复算

评分端需提供冻结的 317 项检查点答案与同义词。评分前需核定遮挡动作和续作状态。

```sh
python tools/score_structured.py /path/to/oracle.json /path/to/answers.json /path/to/tutorial.pdf
```

`tools/` 在评测端运行。运行环境与所需工具见评分说明。实际分数与待核评分项见评分说明。
