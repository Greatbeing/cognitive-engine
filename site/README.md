# 算力回收 · Compute Recycling — 项目宣传网站

> **算力，不该一次性燃烧。**

它是本仓库（[Greatbeing/compute-recycling](https://github.com/Greatbeing/compute-recycling)）自带的单页品牌站，位于 `site/`，由仓库的 GitHub Pages 工作流直接托管：

**https://greatbeing.github.io/compute-recycling/**

站点把一个开源项目的主张讲成一次有记忆点的视觉体验：历史计算 → 可验证资产 → 被下一位 Agent 继承。

---

## 预览

| Hero · 回收仪 | 02 洞见 · 实验剧场 |
|---|---|
| ![hero](docs/hero.png) | ![insight](docs/insight.png) |

| 03 资产馆 | 档案抽屉（真实不变量） |
|---|---|
| ![archive](docs/archive.png) | ![dossier](docs/dossier.png) |

| 04 六道工序 | 收束 CTA |
|---|---|
| ![pipeline](docs/pipeline.png) | ![final](docs/final.png) |

---

## 设计语言

- **暗场天文台 × 暖纸编辑档案**：深墨绿上的铜橙（被烧掉的算力）与翡翠绿（被验证的资产），过渡到暖纸底编辑版面，再回到暗场收束。
- **Hero · 回收仪**：墨绿夜空里的粒子 canvas（ember → jade），配合生成式 SVG 回收仪——刻度环、双向旋转轨道、94% 进度弧、核心数字 31 与四格真实统计；数字滚动、鼠标视差。
- **01 问题**：编辑式双栏 + 示意折旧曲线 + 三个真实证据数字（162,292 token 被重算烧掉 / 4 of 4 首轮重建 / 0 token 回收）。
- **02 洞见 · 实验剧场**：巨幅宋体引语“可回收的不是代码，是钉住代码的测试。”+ 可切换的 A1（只给接口）/ A2（接口+原测试）/ C（回收原资产）——代码面板、0/4 或 4/4 结果、试验逐格点亮、token 与耗时实时更新。
- **03 资产馆**：33 件真实资产（31 已验证 + 2 已退役）的索引卡；搜索、状态/仓库筛选、展开全部；点开为档案抽屉（测试钉住的不变量原文、验证配方、自愈记录、溯源、许可证、复制 IAS ID）。
- **04 六道工序**：扫描 / 抽取 / 验证 / 入册 / 继承 / 退役；右侧标本切换真实输出。
- **05 四条法则** + **06 MCP 终端**（search / get / verify / stats 四工具）+ “别再重算。去继承。”收束 CTA。
- **可访问与降级**：键盘 `/` 聚焦搜索、`Esc` 关闭档案、`prefers-reduced-motion` 降级；1440 / 390 多视口核验，无横向溢出、无外部资源加载。

## 数据是真的

站内资产与不变量来自 2026-12-17 主仓库工具链 `cr code-build` 对 3 个公开仓库（geointel / stockintel / modellens-repo）的真实运行；快照已随仓库提交，可用 `site/refresh_data.py` 重新生成：

- 3 个公开仓库 → 33 候选 → **31 件今日验证通过**（2 件失败，保留为 retired）
- **371** 个测试、**853** 条断言原文被抽进不变量；**7,377** 行可继承代码；全量验证 **0 token**、约 30.9 秒
- 重建对照（历史完整实验记录，原始结果随站点保存在 `site/data/experiments/`）：`opendesign-go/gpt-6.3-astra` 只给接口 **0/4**、给接口+原测试 **4/4 首轮通过**（均值 4,032 token / 50.3 秒）；`mistral/codestral-2508` 24 次 **0 通过**、累计 162,292 token；回收原资产 0.10–0.16 秒 / 0 token

> 诚实边界：重建对照为 4 个模块、标准库级依赖的小样本；主臂有基础设施丢轮（已重跑，方向一致）；token 未折价；未测真实复用的适配成本与负迁移。资产馆统计用当前主仓库 `cr code-build` 复跑值；两者资产口径同源（geointel / stockintel / modellens-repo），实验原始记录保存在 `site/data/experiments/`。

**数据快照随仓库提交**：`site/data/site-data.json` 只含元数据与断言片段（摘要、行数、测试数、不变量断言摘录、配方、哈希/溯源），不含被扫描仓库的源码副本，也不含本机绝对路径。页面可完全离线重建，不依赖外部仓库存在。

---

## 本地构建

从仓库根目录：

```bash
# 从随仓库提交的快照重建 index.html（零依赖，仅 Python 标准库）
python site/build.py

# 资产数据更新：用主仓库工具链重建 code-assets 输出，再刷新快照并重建
cr code-build ../geointel --owner greatbeing --out runs/code-assets-geointel
cr code-build ../stockintel --owner greatbeing --out runs/code-assets-stockintel
cr code-build ../modellens-repo --owner greatbeing --out runs/code-assets-modellens
python site/refresh_data.py runs/code-assets-geointel/code-assets.json \
    runs/code-assets-stockintel/code-assets.json runs/code-assets-modellens/code-assets.json
python site/build.py

# 本地预览
python -m http.server 8790 --bind 127.0.0.1 --directory site
# 打开 http://127.0.0.1:8790/
```

`site/index.html` 是生成物，也是 GitHub Pages 实际托管的自包含单页（内联 CSS / JS / 数据，约 185 KB；不加载任何 CDN、外部字体或图片）。

### 目录

```text
site/
├─ index.html            # 生成物：自包含单页（Pages 发布产物）
├─ data/site-data.json   # 已提交的数据快照（元数据 + 断言片段，无源码）
├─ build.py              # 构建脚本：快照 + 模板/CSS/JS → 单页
├─ refresh_data.py       # 从 cr code-build 输出刷新快照（保留 measurements 与实验记录）
├─ data/experiments/     # 重建对照的原始结果与 IAS 摘要（真实实验记录）
├─ src/
│  ├─ index.html         # 语义化 HTML 模板（占位 __CR_SITE_DATA__ / CSS / JS）
│  ├─ style.css          # 设计系统、暗/亮双主题章节、响应式、动效
│  └─ app.js             # 交互：粒子 canvas、回收仪、计数、实验剧场、资产检索+档案弹层、工序/终端
├─ docs/                 # 界面截图（README 预览用）
└─ .nojekyll
```

发布工作流在仓库根目录：`.github/workflows/pages.yml`（推送到 `main` 时把 `site/` 上传并部署到 GitHub Pages）。

## 部署

- 仓库 Settings → Pages → Source: **GitHub Actions**。
- `main` 上的每次改动触发 `Deploy site to GitHub Pages`，发布 `site/` 目录。
- 可将 `site/index.html` 直接投到任意静态托管。

## 许可

MIT · 与本仓库一致。
