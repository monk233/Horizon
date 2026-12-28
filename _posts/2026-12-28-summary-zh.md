---
layout: default
title: "Horizon Summary: 2026-12-28 (ZH)"
date: 2026-12-28
lang: zh
---

{% raw %}
> 从 43 条内容中筛选出 5 条重要资讯。

---

**科技新闻**
1. [OpenAI 称其 AI 已证明 BSD 猜想更强形式](#item-tech-news-1) ⭐️ 9.0/10
2. [Asahi Linux 7.4 进展报告：Apple Silicon 驱动与触控板逆向](#item-tech-news-2) ⭐️ 8.0/10
3. [SHA-512 缩减轮碰撞攻击成本大幅下降](#item-tech-news-3) ⭐️ 7.0/10
4. [JSON Huang：在 GPU 上解析 JSON 的算法](#item-tech-news-4) ⭐️ 7.0/10
5. [dav1d 1.6.0“Concorde”发布：重写线程调度](#item-tech-news-5) ⭐️ 7.0/10

---

## 科技新闻

<a id="item-tech-news-1"></a>
### [OpenAI 称其 AI 已证明 BSD 猜想更强形式](https://the-decoder.com/openai-says-its-ai-has-now-solved-the-stronger-version-of-a-millennium-prize-problem/) ⭐️ 9.0/10

OpenAI 称其内部 AI 已证明伯奇和斯温纳顿-戴尔猜想（BSD 猜想）的更强形式，该猜想是七大千禧年大奖难题之一。据 The Decoder 报道，相关证明已发布在 GitHub 上，距其 12 月 19 日提出较弱形式的证明仅隔 6 天；另有报道称，OpenAI 于 12 月 25 日在官方 GitHub 数学仓库上传多篇预印本，宣称证明了强 BSD 猜想以及数域上阿贝尔簇版本的 BSD 猜想，并附有 Lean 形式化证明文件。这些证明仍需独立审查和验证，目前属于未经确认的声明。

telegram · zaihuapd · 12月27日 13:53

**「背景」** BSD 猜想涉及椭圆曲线和阿贝尔簇，其更强形式包含曲线秩的等式以及所谓首项系数的精确公式。

**「影响」** 由于证明尚未经过独立审查，数学界目前无法据此确认该结果；在验证完成前，相关预印本和 Lean 文件只能作为待检验的声明看待。

<details><summary>参考链接</summary>
<ul>
<li><a href="https://cryptobriefing.com/openai-ai-birch-swinnerton-dyer-stronger-proof/">OpenAI says its AI proved the stronger Birch and Swinnerton - Dyer ...</a></li>

</ul>
</details>

**标签**: `#AI for mathematics`, `#OpenAI`, `#research breakthrough`, `#proof verification`, `#BSD conjecture`

---

<a id="item-tech-news-2"></a>
### [Asahi Linux 7.4 进展报告：Apple Silicon 驱动与触控板逆向](https://asahilinux.org/2026/12/progress-report-7-4/) ⭐️ 8.0/10

Asahi Linux 发布 Linux 7.4 进展报告，介绍本周期针对 Apple Silicon 硬件的逆向工程与驱动开发工作，其中对 Apple 触控板及 Taptic Engine 的拆解尤为详细。报告还提到上游化进展：Yureka 提交了 M5 系列设备的初始 DeviceTree，足以启动到帧缓冲下的企鹅画面。该报告属于增量式进展更新，而非新版本发布公告。

hackernews · hjun1052 · 12月27日 10:13 · [社区讨论](https://news.ycombinator.com/item?id=51072336)

**「背景」** Asahi Linux 长期致力于将 Linux 移植到 Apple Silicon 平台，并定期随内核版本发布进展报告。据 Asahi Linux 官网，Linux 7.4 已发布，本周期团队继续向内核邮件列表提交补丁，包括 M5 系列设备的初始 DeviceTree。

**「影响」** 对 Apple Silicon 上的 Linux 用户而言，M5 设备目前仅能启动到帧缓冲画面，距离完整可用仍有差距；触控板与 Taptic Engine 的逆向成果则关系到现有设备的输入体验改进。

**「社区讨论」** 有评论者称赞报告信息量丰富，认为其对 Apple 触控板的拆解比此前所见都更深入，并特别提到 Taptic Engine 振动波前干涉的细节。另有用户表示在 M1 Pro 上使用 NixOS 时更偏好 Asahi Linux，但在 Touch ID 支持前暂不安装；也有人询问其他“Linux on ARM Mac”项目的现状，认为 Asahi 在较新硬件上的支持仍有限。

<details><summary>参考链接</summary>
<ul>
<li><a href="https://asahilinux.org/2026/12/progress-report-7-4/">Progress Report: Linux 7.4 - Asahi Linux</a></li>

</ul>
</details>

**标签**: `#linux`, `#apple-silicon`, `#open-source`, `#hardware`, `#drivers`

---

<a id="item-tech-news-3"></a>
### [SHA-512 缩减轮碰撞攻击成本大幅下降](https://eprint.iacr.org/2026/3595) ⭐️ 7.0/10

一项新的密码分析工作将 38 步 SHA-512 碰撞攻击的成本从约 2^99 降至约 2^53.58，并称该方法可扩展到 38–39 步 SHA-256。该结果针对的是大幅缩减轮数的变体，完整的 80 步 SHA-512 并未被攻破，因此属于研究进展而非对已部署 SHA-2 的实际破解。

hackernews · quantumauditlab · 12月27日 11:10 · [社区讨论](https://news.ycombinator.com/item?id=51072633)

**「背景」** SHA-512 是 NIST SHA-2 哈希家族中的 64 位成员，完整版本共 80 步；评估缩减步数版本的碰撞抗性，是衡量其剩余安全裕度的常用方法。历史上 MD5 和 SHA-1 的碰撞攻击曾促使 NIST 发起哈希函数竞赛，而 SHA-2 至今未被实际攻破。

**「影响」** 对使用 SHA-512 或 SHA-256 的系统而言，这一结果不构成需要立即更换算法的理由，因为攻击仅适用于远低于完整轮数的缩减版本；但它缩小了研究者对 SHA-2 安全裕度的估计，值得密码学社区持续跟踪。

**「社区讨论」** 有评论者指出，过去两年缩减轮碰撞攻击的进展显著，38 步碰撞成本在一年内从 2^99 降至 2^53.58，并提到论文作者之一 Hongbo Yu 也曾参与 2005 年攻破 MD5 和 SHA-1 的工作。另有评论强调，38 步远低于 SHA-512 的 80 步，不应将其误读为完整算法被攻破，并建议在安全参数上留出更大裕度。

<details><summary>参考链接</summary>
<ul>
<li><a href="https://en.wikipedia.org/wiki/Collision_attack">Collision attack - Wikipedia</a></li>
<li><a href="https://eprint.iacr.org/2026/3595">New Collision Attacks on SHA - 512 | IACR Cryptology ePrint Archive</a></li>

</ul>
</details>

**标签**: `#cryptography`, `#SHA-512`, `#collision attacks`, `#hash functions`, `#security research`

---

<a id="item-tech-news-4"></a>
### [JSON Huang：在 GPU 上解析 JSON 的算法](http://chunkofcoal.com/posts/gpu-json/) ⭐️ 7.0/10

作者在博客中介绍了一种基于 GPU 的 JSON 解析算法，核心是用前缀和（prefix sum）配合状态机来并行处理输入，并把状态机以 monad 的形式应用。作者表示，这一系列文章的目的是分享 GPU 上解析 JSON 的底层算法，同时顺带展示自己开发的 \`pleasant\` 项目。作者称正在本地优化该解析器，目标是让它在原始吞吐量和能效上都超过 simdjson，并用 \`graph.profile\(\)\` 观察计算图中各阶段的 GPU 耗时；但截至目前，与 simdjson 的基准测试结果尚未公布。

hackernews · matthewmatthew · 12月27日 16:51 · [社区讨论](https://news.ycombinator.com/item?id=51075712)

**「背景」** JSON 解析通常被视为难以并行化的任务，因为语法状态依赖前一个字符的结果；前缀和可以把这类依赖转化为可并行计算的扫描操作，从而让状态机在 GPU 上分块推进。simdjson 是 CPU 上广泛使用的 SIMD JSON 解析器，因此它自然成为 GPU 解析方案的对比基准。

**「实际影响」** 评论者指出，小文档上 GPU 解析不太可能带来收益，因为数据传输等开销会吃掉全部加速；更有意义的是确定大文件或批量场景下的阈值，尤其是解析结果能留在 GPU 上时。在包含数据传输开销的测量结果出现之前，该算法目前更适合作为并行扫描的演示，而非可直接替换 simdjson 的方案。

**「社区讨论」** 有评论者表示自己确实有 GPU 解析 JSON 的使用场景：StringZilla v6 的候选版本已在主分支上提供 NVIDIA、AMD 和 Apple 的 SIMD CPU 与 GPU 后端，并被用于 UStore 数据库引擎中，把行式 JSON 文档经 io\_uring/SPDK/cuFile 暂存到 GPU 内存以做分析。另一位评论者分享了 Apple Metal 上的实验，称在 256 MiB 合成访问日志中搜索 256 个请求 ID 时，其 Metal 实现比原生 ripgrep 快 3.4–3.8 倍（选择性负载）。也有读者认为这篇文章对前缀和的讲解很好，把 monad 用于状态机的做法很有意思。

**标签**: `#GPU computing`, `#JSON parsing`, `#parallel algorithms`, `#performance engineering`, `#simdjson`

---

<a id="item-tech-news-5"></a>
### [dav1d 1.6.0“Concorde”发布：重写线程调度](https://jbkempf.com/blog/2026/dav1d-1.6.0/) ⭐️ 7.0/10

VideoLAN 社区发布了 AV1 解码器 dav1d 1.6.0，代号“Concorde”，这是 Concorde 系列的首个版本。该版本的重点是线程与调度效率：据社区评论，1.5.5 中线程每领取一个任务就会唤醒另一个线程，被唤醒者加锁检查队列后往往无事可做又回去睡眠；1.6.0 的调度器重写避免了这类无效唤醒。有评论称，在 1080p、64 线程下，1.6.0 相比 1.5.5 仍获得约 40% 的提升，尽管 1.5.5 已主要使用汇编实现。

hackernews · ksec · 12月27日 06:48 · [社区讨论](https://news.ycombinator.com/item?id=51071146)

**「背景」** dav1d 是 VideoLAN 社区开发的 AV1 解码器，定位为小巧、快速、可移植且正确。AV1 由开放媒体联盟（AOM）推出，其继任者 AV2 已进入开发阶段，但 dav1d 目前仍是 AV1 解码器。

**「社区讨论」** 有评论者指出，dav1d 1.5.5 的无效唤醒问题与 PostgreSQL 19 之前 LISTEN/NOTIFY 中因上下文切换而唤醒线程、结果线程无事可做的情况类似。另有评论者认为这是精细的工程工作，并希望更多流媒体平台采用 AV1；也有人询问是否计划扩展到 AV2。

<details><summary>参考链接</summary>
<ul>
<li><a href="https://en.wikipedia.org/wiki/AV1">AV 1 - Wikipedia</a></li>
<li><a href="https://jbkempf.com/blog/2026/dav1d-1.6.0/">dav 1 d 1 . 6 . 0 Concorde | Jean-Baptiste Kempf</a></li>

</ul>
</details>

**标签**: `#AV1`, `#video codecs`, `#multithreading`, `#performance optimization`, `#open source`

---
{% endraw %}
