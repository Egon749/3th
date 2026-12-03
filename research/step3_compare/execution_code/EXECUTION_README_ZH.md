# 第 3 步执行与汇总代码说明

数值实验入口为仓库 `research/run_step3.slurm`。基线为 `984cf7b85f93c37dd4c0eb2de49a76f89aaa8f0b`，补丁原件见 `research/patches/fdrsf_step3.patch`。补丁 SHA-256 必须为 `1f0ad1f89e7d721050a22c6fd7309b867c47a3f4d923ee91889c45dd476ffcc6`。实际运行使用补丁原代码；这里的脚本用于来源整理、执行记录、汇总和公开范围检查。

重跑数值实验需要 Lemon 上的冻结输入及原逐周评分。公开汇总不能恢复公司级风险集或逐周评分。请从基线建立新的工作目录，核验补丁并应用，按 `research/README_ZH.md` 第 3 步设置 `FROZEN_RUN`、`V1_ROOT`、`ALLG_RUN`，连接原第 2 步只读运行目录；新实验输出目录必须为空。类型 CSV 仅在具有可靠来源时设置，并始终保留在私有目录。

执行辅助脚本按原布局放在 `<RUN_ROOT>/audit/`，研究代码在 `<RUN_ROOT>/repo/research/`：

- `prepare_types.py`：从既有核验台账和原始公告字节片段生成私有类型表；公开产物仅含来源说明和计数。
- `preserve_inputs.py`：运行前后核对 67 份冻结快照输入以及受保护目录。45 份 V1 输入清单与 67 份快照的对应关系在回执中记录。
- `launch_step3.py`、`watch_step3.py`、`progress.py`：提交原 Slurm 入口、记录状态、在实验失败时停止本次剩余作业。
- `supplement_pairs.py`：全部必需核验通过后，调用未修改的 `phase_report.py` 补齐用户明确要求而原 PAIRS 数组遗漏的三个比较；不重新拟合或预测。
- `build_step3_report.py --root <RUN_ROOT>`、`plot_season_profiles.py --root <RUN_ROOT>`：生成两种年度口径的中文报告、汇总和半月季节图。
- `postprocess_step3.py`：全部原 Slurm 作业成功后，一次性顺序执行结束哈希检查、补充对比、报告、图形及执行代码归档，记录日志与耗时。不要先单独生成同名输出后再运行此入口。
- `collect_public.py`：仅传输允许的汇总与核验格式；公司明细、模型及预测文件不传输。
- `check_publication.py`：提交前核验暂存内容、补丁哈希、受保护路径及公开文件清单。

原比较目录为 `step3_compare_all` 和 `step3_compare_2024on`。交付目录中保留其副本，并将三个补充比较放在独立的 `supplemental_pairs_all`、`supplemental_pairs_2024on`。`comparisons_complete_*.csv` 合并原比较和补充比较；重采样种子、次数、公司权重及成熟样本口径与原入口一致。

补充比较固定为：sxM:Evidence_param − exR:Recent；sxR:Evidence_param − allg:Pooled；sxR:Evidence_param − exM:Recent。此清单在比较结果产生前记录于 `report_plan.json`。

报告直接描述数值和区间，不执行方法优越性的通过／不通过判定。数值核验状态与实验结论分开记录。任何实验失败或重跑须保留原日志，不放宽阈值，不改数值代码绕过。
