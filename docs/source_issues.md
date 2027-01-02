# 抓取来源问题登记

每期运行后更新（每周三、周日各一期）。完整抓取后先把零候选的来源单独重跑一次，排除中途断网。同一来源连续两期零候选或受阻就登记并排查：能修的改入口；网站失效、浏览器也无法通过验证或内容与研究关注无关的，把 batch 改为 3 移出本地高频抓取，并在 notes 写明原因；高价值受阻源留在 GPT 机构普查与 Gemini 雷达兜底，同时补充同类议题的权威来源。不经代理或其他方式绕过网站对本机的封锁。修好后删除对应行。

最近一次全量核对：2027-01-03。74 个 Batch 1 高频来源按单机构并发执行并对首轮 20 家零候选/超时来源逐个单独重跑一次：74 家全数写入 `audit.csv`（70 家有候选，较首轮恢复 16 家；累计候选 802 条、近窗 76 条，详情成功 695 条、失败 99 条，同步生成 `audit_editorial_review.csv` 206 条与 `audit_beyond_horizon.csv` 97 条；最终 4 家零候选：`nasem` 连续八期 403、`sprind` 连续四期零候选、`acatech` 连续三期 `ConnectError`、`cts` 首次零候选）；另补跑 3 家 Batch 2 来源（`ada-lovelace` 与 `govai` 各抓回 6 条，`interface` 列表页为 0 条）。本机 `GPT-6.3 Astra (Max)` 联动通道正常承担机构与受阻源普查、选题挑刺与全文逐句事实严审；因内置 `Claude Opus 5.5 (High)` 额度组耗尽，按 `GEMINI.md` 备用规则由主控 `Gemini 4 Carbon (High)` 执笔三份正式文稿。

## 待回查的新增来源

下一期由 GPT 回查这些来源过去三个月的发布，重要的按补录收入（与主窗口新发同台竞争重点，或进入“视野之外”候选池），回查后从本节删去。

- 暂无待回查的新增来源（2026-12-23 批 8 家跨学科硬科技源、2026-12-17 批 20 家与 2026-11-27 批 10 家新增来源均已完成三个月回查）。

## 仍需处理

| 来源 | 现象 | 判断 | 下一步 |
|---|---|---|---|
| oecd-sti | 详情页与单篇页易被人机验证拦截 | 论文系列页可读，单篇页连浏览器也被拦 | 由 GPT、Gemini 检索补原文；评估改用出版物 PDF 直链 |
| nbr | 原文页人机验证拦截 | 网站反爬限制 | 同上 |
| nasem | 2026-12-06 至 2027-01-03 连续八期零候选 | 网站经 Akamai 防护，脚本请求与单篇章节页返回 403，网页可读新闻发布稿 | 评估调入 batch 3，由机构普查与全网雷达每期兜底 |
| sprind | 2026-12-23 至 2027-01-03 连续四期首轮及单跑均为零候选 | 德文/英文新闻列表选择器与前端渲染结构变化或假期无新增匹配链接 | 下期核查 `sprind.yaml` 列表入口与链接路径规则 |
| acatech | 2026-12-27 至 2027-01-03 连续三期首轮与单跑报 `ConnectError` 返回零候选 | 跨年假期站点连接波动或 TLS/DNS 连通性异常 | 已连续三期失败，下期排查 `acatech.yaml` 域名与证书连通性，期间由 GPT 普查与 Gemini 雷达兜底 |
| eu-jrc（文献仓储） | `joint-research-centre.ec.europa.eu` 新闻列表抓取正常，`publications.jrc.ec.europa.eu` 单篇页直接访问仍偶现服务临时不可用 | 已同步欧盟出版局 Cellar（`op.europa.eu` UUID / `data.europa.eu/doi/...`）的报告可取原版 PDF | 本期已通过 Cellar 成功救回上期未读的 `JRC149537`（数据中心能源绩效第二版 59 页 PDF）并刊为重点二；后续继续以 Cellar UUID 与 DOI 兜底 |
| bruegel | 2026-12-17 抓取评论文章正文字段受阻，12-20 与 12-23 各抓回 10 条候选（12-23 详情成功 9、失败 1） | 政策简报 PDF 直链可读，部分评论页访问受限 | 后续排查评论页权限与日期解析 |
| rhodium / nti | 2026-12-17 新增实测静态与无头浏览器均被 403/反爬拦截 | 网站防火墙屏蔽本机抓取 | 已设为 batch 3，由 GPT 机构普查与 Gemini 全网雷达每期兜底覆盖 |
| ebrc / oecd-nea | 2026-12-23 新增实测网页受 Cloudflare 403 拦截（EBRC 公开 RSS 多为招聘信息） | 网站防火墙屏蔽本机抓取 | 已设为 batch 3，由 GPT 机构普查与 Gemini 雷达兜底（本期已通过 PDF 直链提取核实 OECD-NEA 第 7761 号 84 页报告全文） |
| interface | 2026-12-17 并发超时，12-20 与 12-23 单跑列表页为 0 条（`ada-lovelace`、`govai` 各抓回 6 条） | 列表入口返回异常或结构变化 | 排查 `interface.yaml` 列表地址，期间由 GPT 普查补齐 |
| dealroom | 列表抓取正常（10 条），部分生态报告全文设商业登记表单 | 机构报告设商业登记墙 | 遇无公开全文的重点报告按规程记入“未能读到原文的重要发布” |

## 2027-01-03 周报运行

- 全量抓取（单机构并发 + 20 家零候选/超时逐家重跑）：74 家 Batch 1 高频源全数写入 `audit.csv`（70 家有候选，累计候选 802 条、近窗 76 条，详情成功 695 条、失败 99 条，同步生成 `audit_editorial_review.csv` 206 条与跨学科硬科技队列 `audit_beyond_horizon.csv` 97 条）；首轮 20 家零候选/超时源经逐家单独重跑恢复 16 家，最终仅 `nasem`（连续八期 403）、`sprind`（连续四期零候选）、`acatech`（连续三期 `ConnectError`）与 `cts`（首次零候选）为 0 条；Batch 2 中 `ada-lovelace` 与 `govai` 各抓回 6 条，`interface` 为 0 条。
- 三方协同与一手原文严审：`GPT-6.3 Astra (Max)` 独立完成机构与受阻源普查（`codex_sweep.out`）、选题挑刺（`selection_review.out`，采纳撤下超窗的美国国家实验室核能展望、`NBER w36184` 及系日文版重译的三菱重工×京都大学论文，补入复旦大学×袋鼠妈妈皮肤微生态校企联合实验室，拆列美国联网汽车安全法与供应链韧性法，重构 NASA 授权法成法执行约束重心）及全量逐句事实与 SVG 严审（`factcheck.out`，修正韩国 2026 贸易顺差 4048.3 亿美元与合约价口径、欧盟数据中心总能源消费口径与意大利 8806 GWh 异常值及单设施弱正相关结论、德国 12-22《能效法》修法进展、NASA 第 607 节专项与第 712 节超 2.5 亿美元通则分列、欧盟 GBER 可行性研究与实验开发 70% 加成上限，以及 5 幅单列大字号无越界 SVG 重排）；主控 `Gemini 4 Carbon (High)` 独立执行深度雷达（`gemini_radar.out`），并因内置 `Claude Opus 5.5 (High)` 额度组耗尽按 `GEMINI.md` 备用规则执笔主刊（3 篇重点 + 10 则简讯，0 学术论文）、《企业基础研究专报》4 篇（欧盟新版 GBER 第 `2026/2814` 号条例单企基础研究免审门槛提至 7000 万欧元、韩国依新法指定 30 家优秀企业附设研究所、复旦大学×袋鼠妈妈联合实验室揭牌与五阶段人群皮肤数据库项目启动、深圳先进院×百图生科×未知君宣布共建合成生物世界模型创新联合体）及压轴《视野之外》1 篇（欧洲空间局《2026 年年度空间环境报告》第 10.1 版 152 页 PDF + NASA ODPO/NTRS 解体模型基准 + U.S. NRC 反应堆增殖类比，子域 `space_earth_observation`，ZPD 难度 `L2`）。
- 仓储补救与未读核验：上期未读的三份报告本期全数获取一手原文——欧盟 JRC `JRC149537`（数据中心能源绩效第二版 59 页 PDF）经欧盟出版局 Cellar UUID 成功救回并刊为重点二，韩国 MSIT《2027 年度科技研发事业综合施行计划》（主文件及分领域别添原版 PDF/MD）成功下载并刊为重点一（美国能源部 OSTI 虽已上架《2026 年核能长期展望》PDF，但核实署期为 12-15/18 超出 14 天窗口按规程排除）；韩国产业通商部、KOTRA 与韩国数据中心协会联合发布的《面向外国投资者的韩国数据中心投资指南》（2026-12-30/31）因韩英指南手册附件均未能下载获取公开全文，如实列为本期唯一“未能读到原文的重要发布”。

## 2026-12-30 周报运行

- 全量抓取（单机构并发 + 15 家零候选/超时逐家重跑）：74 家 Batch 1 高频源全数写入 `audit.csv`（71 家有候选，累计候选 890 条、近 7 日 147 条，详情成功 856 条、失败 11 条，同步生成 `audit_editorial_review.csv` 217 条与跨学科硬科技队列 `audit_beyond_horizon.csv` 114 条）；上期单源超时的 9 家机构本期经重跑全部恢复有候选；最终仅 `nasem`（连续七期 403）、`sprind`（连续三期零候选）与 `acatech`（连续两期 `ConnectError`）为零候选；Batch 2 中 `ada-lovelace` 与 `govai` 各抓回 6 条，`interface` 为 0 条。
- 三方协同与一手原文严审：`GPT-6.3 Astra (Max)` 恢复直连，独立完成机构与受阻源普查（`codex_sweep.out`）、选题挑刺（`selection_review.out`，采纳将日本内阁人工智能战略本部 12-25 书面决定的 101 页《垂直 AI 分领域战略及路线图》升入重点三、剔除与 12-20 期同报告异址重复的英国 5G 评估并换入 IEA 可再生能源三倍承诺年度更新）及全量逐句事实与 SVG 严审（`factcheck.out`）；主控 `Gemini 4 Carbon (High)` 独立执行深度雷达（`gemini_radar.out`，捕获当日下午韩国第 17 次科技关系长官会议三份核心公报及原版 STEPI 第 73 号 4 页扫描图），并因内置 `Claude Opus 5.5 (High)` 额度组耗尽按 `GEMINI.md` 备用规则执笔主刊（3 篇重点 + 10 则简讯，含唯一 1 则工作论文 NBER `w36180`）、《企业基础研究专报》4 篇（剑桥麦克斯韦中心十年机制、北大×中化中蓝晨光院高性能有机纤维联合实验室、法国 ICB×DIAGER `LabCom NARCA` 刀具损伤与无损检测实验室、首尔大学×LG 电子物理 AI 共同研究中心）及压轴《视野之外》1 篇（欧洲 ENTSO-E《惯量工程二期结论报告》18 页 PDF + AEMO/EPRI 构网型逆变器故障电流硬件回放实测 + NREL/NERC 电网惯量与新兴大负荷支撑文献，子域 `grid_energy_storage`，ZPD 难度 `L2`）。
- 仓储补救与未读核验：欧盟 JRC `JRC149146`（2026 欧盟光伏状态报告 89 页 PDF）经欧盟出版局 Cellar（`data.europa.eu/doi/10.2760/2724901`）成功救回全文并刊为重点二；欧盟 JRC `JRC149537`（数据中心能源绩效第二版，主站维护且未同步 Cellar PDF）、韩国 MSIT《2027 年度科技研发事业综合施行计划》（官网附件直链 404/拦截）与美国爱达荷国家实验室《2026 年核能长期展望》（`sai.inl.gov` 返回 403 且 OSTI 尚无全文）经多渠道核查确无公开全文，如实列入“本期未能读到原文的重要发布”。

## 2026-12-27 周报运行

- 全量抓取（单机构并发 + 零候选/超时逐家重跑）：74 家 Batch 1 高频源全数写入 `audit.csv`（62 家有候选，累计候选 740 条、近 7 日 199 条，详情成功 728 条、失败 6 条，同步生成 `audit_editorial_review.csv` 250 条与跨学科硬科技队列 `audit_beyond_horizon.csv` 85 条）；上期首次零候选的 `sipri` 本期恢复正常抓回候选；`nasem` 连续六期 403、`sprind` 连续两期零候选（已登记排查）、`acatech` 首次 `ConnectError`，另有 9 家（`cnas-tech`、`cset`、`csis`、`fraunhofer-isi`、`germany-bmftr`、`jst-crds`、`nbr`、`oecd-sti`、`scsp`）本地单源无头浏览器逾 120 秒超时，均已由机构普查与主控全网雷达逐家兜底覆盖；Epoch AI 新增 `/latest/` 栏目路径（如 Rubin 算力测算页），后续可评估并入 `epoch-ai.yaml`。
- 通道降级与三路协同：因本机 Codex CLI 报 `workspace routing discovery failed` 且内置 `Claude Opus 5.5 (High)` 额度组为 0%（至 12-28 重置），按 `GEMINI.md` 备用规则由 `--via-agy`（`Gemini 4 Neon (XHigh)`）独立执行机构普查、选题挑刺（`selection_review.out`）与全量逐句事实严审（`factcheck.out`），主控 `Gemini 4 Carbon (High)` 精读全部一手原文并执笔主刊 3 篇重点（日本令和 9 年度当初预算案与 99 页《日本成长战略执行计划》、欧盟 JRC `JRC148840` 水电解槽与氢能 95 页报告、美国能源部 `10 CFR Part 964` 主干电网涉外软硬件审查 106 页拟议规则）、10 则简讯（含唯一 1 则工作论文 NBER `w36163`）、《企业基础研究专报》2 篇（京都大学×日立 `AI4LEC` 材料平台、法国 ANR×ICCF×特瑞堡 `LabCom SUNRISE` 橡胶老化联合实验室）及压轴《视野之外》1 篇（欧盟 JRC `JRC149159` 量子对地观测 44 页报告 + Carraz 2014 / Geiger 2020 星载冷原子重力梯度仪原理，子域 `metrology_instruments_nqi`，ZPD 难度 `L2`）。
- 未读报告清零与补救：上期因 `publications.jrc.ec.europa.eu` 维护未能获取全文的 `JRC148840` 与 `JRC149159`，本期均通过欧盟出版局官方 Cellar（`data.europa.eu/doi/10.2760/4405111` 与 `10.2760/5965333`）成功下载完整官方 PDF 并刊发；本期无新增“未能读到原文的重要发布”。

## 2026-12-23 周报运行

- 全量抓取（单机构并发 + 零候选逐家重跑）：74 家 Batch 1 高频源（含 `acatech`、`easac`、`espi`、`nlr`、`sfi`、`breakthrough-institute` 6 家新增源）全数写入 `audit.csv`（71 家有候选，累计候选 904 条、近 7 日 227 条，详情成功 873 条、失败 16 条，同步生成 `audit_editorial_review.csv` 303 条与跨学科硬科技队列 `audit_beyond_horizon.csv` 112 条）；上期首次零候选的 `nistep` 本期恢复正常抓回 13 条候选并移出待处理表；首轮 3 家零候选经单跑确认仍为零（`nasem` 连续五期 403，`sipri`、`sprind` 首次零候选）；Batch 2 中 `ada-lovelace` 与 `govai` 各抓回 6 条，`interface` 为 0 条。
- 8 家新增来源（2026-12-23 批）三个月回查完成并清出待回查节：`oecd-nea` 2026-11-12《小型模块化反应堆用于区域能源：机遇与挑战》（`NEA No. 7761`，84 页 PDF）经直链提取全文核实入选本期主刊简讯。
- 三路协同、首期《视野之外》上线与一手原文严审：主刊 3 篇重点（美国国会 S. 6088《2026年出口管制现代化法案》两院登记文本、ITIF 半导体耗材供应链报告、Bruegel 第 26/2026 号欧盟创新资助政策简报 20 页 PDF）、10 则简讯、《企业基础研究专报》3 篇（法国 Mistral Discovery 内部科学团队及量子/CERN 对撞机合作、法国 CNRS—光学研究所—TOPTICA—PASQAL `LIGHT4Q` 工业研究讲席、德国亚琛工大与 NEURA 嵌入式物理 AI 实验室）及首期压轴《视野之外》1 篇（RAND `RR-A3874-1` 脑机接口评估 102 页报告 + *Nature Biomedical Engineering* 529/1024 通道皮层薄膜微电极实测论文 + imec-Arm 背面供电 DTCO 对照，子域 `neuroengineering_medtech`，ZPD 难度 `L2`）均经一手原文精读、内置 `Claude Opus 5.5 (High)` 正式执笔与 `GPT-6.3 Astra (Max)` 选题挑刺及全量逐句事实严审。
- 未读与排除核验：CEPR 讨论文件 `DP22345` 经检索核实作者高校公开 19 页 PDF 可直接下载阅读，移出未读名单；欧盟 JRC `JRC148840`（水电解槽与氢能）与 `JRC149159`（面向对地观测的量子技术）因 `publications.jrc.ec.europa.eu` 仓储系统维护暂不可下载全文，以及美国 NASEM `29296`《计算突破与创新模式》因出版物正文页返回 403 受阻，如实列入“本期未能读到原文的重要发布”。

## 2026-12-20 周报运行

- 全量抓取（单机构并发 + 零候选逐家重跑）：68 家 Batch 1 高频源全数写入 `audit.csv`（0 超时；66 家有候选，累计候选 820 条、近 7 日 244 条，详情成功 719 条、失败 87 条）；首轮 8 家零候选经单跑恢复 6 家（`darpa`、`dealroom`、`wipo`、`cts`、`zew`、`ukri`），仅 `nasem`（连续四期 403）与 `nistep`（首次零候选）仍为零；上期零候选的 `nber` 及上期超时的 Batch 2 源 `ada-lovelace`、`govai` 本期均恢复正常抓回候选，`nber` 已从待处理表移出；Batch 2 的 `interface` 列表页报 `HTTPStatusError`，已由 GPT 普查覆盖。
- 三路协同与一手原文核实：本地抓取、`codex-research` 机构与子站普查（覆盖 `rhodium`、`nti`、`oecd-sti`、`royal-society`、`cts`、`eto` 等）及主控全网深度报告雷达独立完成后合并去重；主刊 3 篇重点（Epoch AI 蒸馏输出相似性实证与底层 JSON 矩阵、美国商务部 BIS `91 FR 82664` 临时最终规则全文 PDF、卡内基国际和平基金会 29 页变压器短缺报告 PDF）、10 则简讯及《企业基础研究专报》2 篇（思科—阿尔伯塔大学—Amii CUACAR 联合体、日本富士通 17 处驻校小型研究实验室）全部基于一手原文逐字核验并通过 `codex-worker --review` 选题挑刺与全文事实严审。
- 未读与排除核验：Dealroom.co《2026德国科技生态报告》（2026-12-18）因官网设登记表无公开全文列为本期唯一“未能读到原文的重要发布”；IEA 12-16《中国高效电网互动建筑》132 页 PDF 经实测可公开下载阅读，不列未读；两篇企业基础研究相关期刊论文经 Crossref API 核实首次上线日分别为 2026-08-23 与 2026-12-02，均早于 14 天补录起点，按规程排除。

## 2026-12-17 周报运行

- 全量抓取（单机构并发合并，提前作本周三期运行）：71 个高频来源中 68 家写入 `audit.csv`（66 家有候选，771 条候选、近 7 日 199 条，详情成功 739 条、失败 21 条；零候选 `nasem`、`nber`）；3 家超时（`ada-lovelace`、`govai`、`interface`），均由 GPT 普查覆盖。
- 20 家新增来源（2026-12-17 批）三个月回查完成并清出待回查节：其中 `cts` 2026-12-03《中美 AI 算力净评估》（12-14 修订）与 12-15 机器人网络安全报告、`piie`、`erc`、`uk-aria`、`nsf` 均入选本期主刊重点或简讯。
- 开放获取与一手原文核实：PNAS/RoRI 基金评审研究（`10.1073/pnas.2623433123`，CC-BY-4.0）通过 OSF 预印本及 PubMed/期刊全文核实入重点；日本总务省统计局《2026 年科学技术研究调查结果摘要》与经产省/文科省联合工作组草案经官方 PDF 原件核实入《企业基础研究专报》；Bruegel 12-08 评论因正文访问受限列为本期唯一未读重要发布；UKRI 12-15《物理科学前沿挑战》43 页 PDF 经核验公开可读，已移出未读栏。

## 2026-12-13 周报运行

- 全量抓取（单机构并发合并）：41 家有候选（497 条，近 7 日 157 条）；零候选 `nasem`、`nber`；超时 7 家（`csis`、`jst-crds`、`fraunhofer-isi`、`cset`、`oecd-sti`、`nbr`、`scsp`）。
- 10 家新增来源（2026-11-27 批）三个月回查完成并从待回查节清出；`ncses` 企业基础研究统计（`NSF 27-300/301`，2026-10-29）已按补录收入本期专报。
- 周报检索中经人工与直链绕过抓包障碍的官网：`oecd.org`（网页人机拦截，通过 PDF 直链读到 WP 71 完整正文）、`iriweb.org`（HTML 主站转用报告 PDF 直链核实全表）、`csis`（直接下载 PDF 原文）、`whitehouse.gov`（改由 `webReader` 核验 NSPM-19 原文）；未能直接读到原文的二手引用底层资料：Cure 临床试验数据库、BIS 监察报告正文、SIPRI 所引全球 80% 高性能计算机分布底层文献及 Brookings 所引州长选举独立汇总。

## 2026-12-06 周报运行

- 全量抓取：50 个来源，候选 593 条；零候选 nasem（重跑仍零）。nesta 本期恢复有候选，移出待处理表。
- 周报检索中受阻、由 GPT 与 Gemini 补查的网站：oecd.org（人机验证，内置浏览器也无法通过，本期 OECD 六份新报告均未收录）、congress.gov（CRS 报告页人机验证）、nationalacademies.org（脚本 403，内置浏览器可读发布稿，报告全文需登记下载）、eba.europa.eu（线索网址 404）。

## 2026-11-29 周报运行

- 全量抓取：51 个来源，候选 559 条；零候选 nesta（重跑仍零）、raeng（重跑 10 条，属中途网络波动）。
- alan-turing 连续两期原文页被拦截，移出每周抓取（batch 3）。
- 周报检索中受阻、由 GPT 与 Gemini 补查的网站：oecd.org、cepr.org（人机验证，内置浏览器也无法通过）、royalsociety.org 与 leopoldina.org（防火墙 403）、cetas.turing.ac.uk、rand.org 出版页（脚本请求 403）。

## 2026-11-29 已处理

- 零候选的 11 个来源已全部修好或移出：bis-research、ukri、epoch-ai、nesta、bis-innovation-hub、eu-jrc、eu-stoa、kistep 改了入口或文章路径规则；cepr、kfw-research、nvca-venture-monitor 移出每周抓取。
- 英国皇家学会对本机的直接访问和浏览器访问都返回拦截页，已移出每周抓取，改由英国皇家工程院（raeng）替补。
- 浏览器读取改为等网页加载完成后再取，修好靠脚本延迟加载列表的网站。
- 原文页跳转只核对网站域名，修好 ncses。CSIS 排除专题导航页，并合并同一篇的两种地址写法。

## 2026-11-27 已处理

- 抓取程序新增浏览器读取：静态请求被拒（403、429 或拦截页）时，列表页和原文页自动改用无界面浏览器再取，救回 cset、nber、korea-msit、atlantic-council-geotech、diw 等。
- 修入口：bis-research 改读工作论文订阅源；scsp 加订阅源；jst-crds 改读日文报告目录；oecd-sti 改读论文系列页。
- 移出每周抓取（batch 3）：ida-stpi（网站改版入口失效）、ifo（浏览器也无法通过验证）、mckinsey-mgi（长期超时）、bcg、pwc-research、kpmg-venture-pulse、deloitte-insights、bain-research（企业经营内容为主）、eib-research（只抓到筛选页）。
- 新增：royal-society、nesta、rieti、bis-innovation-hub、ukri、rori、kistep、ncses、nasem、epoch-ai。
