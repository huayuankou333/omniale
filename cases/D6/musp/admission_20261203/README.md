# 乐谱与钢琴演奏联合研习

[题面](TASK.md) · [评分与实测](public/SCORING.md) · [材料及来源](PROVENANCE.json) · [展示页](https://huayuankou333.github.io/omniale/musp/)

## 复算

评分端需提供MuSP 的官方答案放在 tools/answer-key.json。网页评审记录作为单独输入。

```sh
node tools/grade_composite.mjs /path/to/answers.json /path/to/website-review.json MODEL_ID
```

`tools/` 在评测端运行。运行环境与所需工具见评分说明。实际分数与待核评分项见评分说明。
