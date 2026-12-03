# 30 秒演唱声线重建与音画匹配

[题面](TASK.md) · [评分与实测](public/SCORING.md) · [材料及来源](PROVENANCE.json) · [展示页](https://huayuankou333.github.io/omniale/voice-reconstruction/)

## 复算

评分端需提供封存导唱和目标参考、源帧答案、校准文件及已通过工程检验的交付。

```sh
python tools/score_singing.py --existing-case /path/to/staged-case --submission /path/to/submission --engineering /path/to/engineering.json --voice-review /path/to/listening.json
```

`tools/` 在评测端运行。运行环境与所需工具见评分说明。实际分数与待核评分项见评分说明。

按 `TASK.md` 先发放第一阶段，再发放 `public/STAGE2.zh-CN.md` 和第二阶段素材。将 `control/score_retrieval.py` 放入原两阶段题包。听评可输入经核定的记录，或用 `review_singing.py` 生成试评。
