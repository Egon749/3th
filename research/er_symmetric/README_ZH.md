# ER 集合内对称读出：单项验证

唯一建模改动：原 `readout` 将任何包含祖先 A 的焦元质量全交给 A；本版把每个焦元 B 的质量在其成员间等分，alpha_c=sum_{B contains c} m(B)/|B|。完全无知且 N/O/A 都可用时各 1/3；只有祖先有支持时仍 100% 回退祖先。

森林结构、bootstrap、源划分、训练权重、30日网格、评分口径、epsilon、可靠度公式、模块重要性及外层等权均不变。`role_key_version` 保留旧版本字符串，防止新实验名称改变散列分组。祖先曲线变化会影响下游候选，因此按原流程从部署前数据重新计算证据与可靠度；不复用失配的旧参数，不重训森林。

预定比较：2023–2025 合并、2024–2025、分年度；6/12/18自然月公司等权联合 IBS 为主，24个月支持单列。固定模型公司配对 bootstrap 1000 次，种子沿用 20261204。比较旧 ER、同网格 Pooled_AJ/Recent_AJ/Linear_Hierarchical/Root_AJ 和既有外部参照。评价年度此前已经查看，只作开发期回顾分析。

必须检查：对称及无知极限；原四个对照的完整曲线和逐周评分与上一版逐项相同；公司分组不变；原 Q 的精确 q<=2 重构；概率非负、单调、总和为1；全部旧输入/结果运行前后 SHA-256 不变。任何断言失败都保留日志，不放宽阈值。

在仓库根目录，以 `SYM_RUN` 指定全新目录，以 `V1_ROOT`、`PREVIOUS_ER`、`ALLG_RUN`、`SXR_RUN` 指向授权私有输入；`bash research/er_symmetric/reproduce.sh` 提交 Slurm。亦可直接调用 `run.py fit --v1-root ... --output NEW --year 2024`。构造自检：`python research/er_symmetric/run.py selftest --output NEW.json`。完整实证需 Lemon 私有资料，公开汇总不能重建风险集。
