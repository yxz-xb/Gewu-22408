# -*- coding: utf-8 -*-
"""重建 videos.json：真实 B 站课程目录、讲次映射、精品课程与 12 环节图文精讲。"""
import json
import os
import re
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "backend-java", "src", "main", "resources", "data", "videos.json")
TODAY = "2026-12-16"

COURSE_SPECS = [
    dict(id="wkd-ds", bvid="BV1b7411N798", subject="408", subSubject="ds",
         edition="王道官方完整版（2020 年发布）", qualityTag="官方完整课 · 408 数据结构口碑第一",
         intro="王道计算机考研官方数据结构完整课程，覆盖线性表、栈队列、树、图、查找与排序，408 选择题与算法题主流复习课。",
         chapters={1: "第1章 绪论", 2: "第2章 线性表", 3: "第3章 栈、队列和数组", 4: "第4章 串",
                   5: "第5章 树与二叉树", 6: "第6章 图", 7: "第7章 查找", 8: "第8章 排序"}),
    dict(id="wkd-co", bvid="BV1ps4y1d73V", subject="408", subSubject="co",
         edition="王道官方完整版（2023 年发布）", qualityTag="官方完整课 · 组成原理高播放",
         intro="王道计算机考研官方计算机组成原理完整课程，按 408 考纲系统讲解数据表示、存储、指令、CPU 与 I/O。",
         chapters={1: "第1章 计算机系统概述", 2: "第2章 数据的表示和运算", 3: "第3章 存储系统", 4: "第4章 指令系统",
                   5: "第5章 中央处理器", 6: "第6章 总线", 7: "第7章 输入/输出系统"}),
    dict(id="wkd-os", bvid="BV1YE411D7nH", subject="408", subSubject="os",
         edition="王道官方完整版（2019 年发布）", qualityTag="官方完整课 · 操作系统高口碑",
         intro="王道计算机考研官方操作系统完整课程，覆盖进程与线程、PV 同步、内存管理、文件系统与 I/O。",
         chapters={1: "第1章 计算机系统概述", 2: "第2章 进程与线程", 3: "第3章 内存管理",
                   4: "第4章 文件管理", 5: "第5章 输入/输出管理"}),
    dict(id="wkd-cn", bvid="BV19E411D78Q", subject="408", subSubject="cn",
         edition="王道官方完整版（2019 年发布）", qualityTag="官方完整课 · 计算机网络热门",
         intro="王道计算机考研官方计算机网络完整课程，按分层体系讲解数据链路层、网络层、传输层与应用层。",
         chapters={1: "第1章 计算机网络体系结构", 2: "第2章 物理层", 3: "第3章 数据链路层",
                   4: "第4章 网络层", 5: "第5章 传输层", 6: "第6章 应用层"}),
    dict(id="wzx-gs", bvid="BV1gA411j7Ta", subject="math", subSubject="calculus",
         title="武忠祥 高等数学 0 基础课（28 考研直播版）", edition="28 考研直播版（高数经典课）",
         qualityTag="高数名师经典 · 2711 万播放",
         intro="武忠祥老师高等数学 0 基础课程（28 考研直播版），从函数极限到多元积分逐节讲解，适合打基础与查漏补缺。",
         chapters={1: "第1章 函数与极限", 2: "第2章 导数与微分", 3: "第3章 微分中值定理与导数应用",
                   4: "第4章 不定积分", 5: "第5章 定积分", 6: "第6章 定积分的应用", 7: "第7章 微分方程",
                   8: "第8章 多元函数微分法及其应用", 9: "第9章 重积分", 10: "第10章 曲线积分与曲面积分", 11: "第11章 无穷级数"}),
    dict(id="lyl-xd", bvid="BV1GjfvBvEKc", subject="math", subSubject="linear",
         title="李永乐《线性代数基础篇》（27 考研版）配套视频", edition="27 考研版（2026 年发布）",
         qualityTag="2027 最新版 · 李永乐团队官方课",
         intro="李永乐考研团队《线性代数基础篇》（27 考研版）官方配套视频，覆盖行列式、矩阵、向量、线性方程组、特征值与二次型。",
         chapters={1: "第1章 行列式", 2: "第2章 矩阵", 3: "第3章 向量", 4: "第4章 线性方程组",
                   5: "第5章 特征值和特征向量", 6: "第6章 二次型"}),
    dict(id="tc-yd", bvid="BV1rVNY63Egd", subject="english", subSubject="reading",
         title="唐迟《阅读的逻辑》（27 考研版）配套视频课程", edition="27 考研版（2026 年发布）",
         qualityTag="27 考研官方版 · 阅读方法论",
         intro="唐迟《阅读的逻辑》（27 考研版）官方配套视频课程，讲解句间/段间逻辑、主旨与干扰项识别，阅读提分主流课程。",
         chapterFn="tc"),
    dict(id="tj-yy", bvid="BV1K7kZBLE7d", subject="english", subSubject="grammar",
         title="田静《句句真研》语法与长难句（2027 考研 · 英语二）", edition="2027 考研版",
         qualityTag="2027 最新版 · 田静句句真研（英语二）",
         intro="2027 考研英语田静《句句真研》语法与长难句课程（英语二），从简单句、谓语动词到三大从句逐讲精讲。",
         chapterFn="tj"),
    dict(id="slp-xz", bvid="BV11m41167VZ", subject="english", subSubject="writing",
         title="石雷鹏《30 个写作功能句》最新版精讲带练（功能句 1—30）", edition="25 考研最新版（官方精讲）",
         qualityTag="官方最新精讲 · 140 万+播放",
         intro="石雷鹏老师《30 个写作功能句》最新版精讲带练，分为功能句 1—15 与 16—30 两讲，配套小蓝书使用。",
         virtualPages=[
             dict(bvid="BV11m41167VZ", page=1, part="第 1 讲 · 25 考研最新版 30 个写作功能句 1—15（精讲带练）", duration=6060,
                  chapter="30 个写作功能句精讲带练"),
             dict(bvid="BV1f1421S7MX", page=2, part="第 2 讲 · 25 考研最新版 30 个写作功能句 16—30（精讲带练）", duration=5056,
                  chapter="30 个写作功能句精讲带练"),
         ]),
    dict(id="xt-my", bvid="BV1CE411o7x3", subject="politics", subSubject="marxism",
         title="徐涛 马克思主义基本原理串讲（8 讲完整版）", edition="官方完整串讲（2019 年发布）",
         qualityTag="官方经典 · 671 万播放",
         intro="研途考研官方徐涛《马克思主义基本原理串讲》，8 讲串起唯物论、辩证法、认识论、唯物史观与政治经济学。",
         chapter="马克思主义基本原理串讲（第 1—8 讲）"),
    dict(id="tj-sg", bvid="BV18F2vBAEdy", subject="politics", subSubject="history",
         title="大牙 全网最强史纲串讲：考研政治史纲时间轴", edition="2025 最新版（1 讲全）",
         qualityTag="2025 最新 · 185 万播放 · 高效串讲",
         intro="大牙考研《全网最强史纲串讲》：用一条时间轴串起 1840—1949 近代史纲要，适合史纲快速记忆与冲刺。",
         chapter="史纲时间轴串讲"),
]

# 每个视频对应课程内第几页（B 站真实 page 号）
VIDEO_PAGE = {
    "v-ds-01": 8, "v-ds-02": 46, "v-ds-03": 67,
    "v-co-01": 47, "v-co-02": 29, "v-co-03": 75,
    "v-os-01": 32, "v-os-02": 55, "v-os-03": 20,
    "v-cn-01": 79, "v-cn-02": 48,
    "v-math-01": 10, "v-math-02": 22, "v-math-03": 10,
    "v-eng-01": 16, "v-eng-02": 23, "v-eng-03": 1,
    "v-pol-01": 2, "v-pol-02": 6, "v-pol-03": 1,
}

# 20 节微课补充的 2 个精讲环节（典型例题 + 易错清单），使每节图文精讲达到 12 个环节
EXTRA_SCENES = {
    "v-ds-01": [
        dict(kicker="11 / 典型例题", title="单链表就地逆置与快慢指针", duration=160,
             narration="算法题不是背代码，而是把「先接后断」与三指针协作练成本能：头插法逆置、快慢指针找中点，是链表大题的通用起手式。",
             bullets=["头插逆置：p=L->next; L->next=NULL; 逐个把 p 插到 L 之后，时间 O(n)、空间 O(1)",
                      "快慢指针：slow 走 1 步、fast 走 2 步，fast 到尾时 slow 恰在中间（可定位中点/倒数第 k 个）",
                      "删除倒数第 k 个：先让 fast 先走 k 步，再同步走到 fast 到尾，slow 指向待删结点前驱"],
             tip="链表代码先判空、再画图、后动指针；任何「断链」操作前先保存后继"),
        dict(kicker="12 / 易错清单", title="线性表高频陷阱自查", duration=140,
             narration="这一节用四句话收束：判空看头结点、插删看顺序、查找看存储、复杂度看清对象。",
             bullets=["带头结点：L->next == NULL 为空；不带头结点：L == NULL 为空，两种约定不能混用",
                      "顺序表按位置插入平均移动 n/2 个，按位置删除平均移动 (n-1)/2 个",
                      "链表「已知前驱」插删 O(1)；「按序号/按值查找」必须从头遍历 O(n)",
                      "静态链表用数组下标模拟指针，容量固定，插删只改游标"],
             tip="做题前先圈出「带头结点 / 不带头结点」「第 i 个结点 / 第 i 个位置」"),
    ],
    "v-ds-02": [
        dict(kicker="11 / 典型例题", title="由遍历序列还原二叉树与线索找前驱后继", duration=170,
             narration="先序定根、中序分左右、后序定根；线索二叉树则把空的左链指向前驱、空的右链指向后继，先中后序线索的判空与遍历方式要逐一区分。",
             bullets=["先序 + 中序（或后序 + 中序）可唯一确定二叉树；先序 + 后序不能唯一确定",
                      "层次遍历 + 中序也可唯一确定；做题先在草稿上写出根与左右子树区间",
                      "n 个结点的二叉链表共有 n+1 个空链域，线索化后正好用于 n-1 个线索 + 1 个头结点相关指针",
                      "中序线索找中序前驱/后继最方便；先序线索求前驱、后序线索求后继通常需辅助结构"],
             tip="序列还原题按「根—左区间—右区间」递归切分，别在脑子里同时维护多层区间"),
        dict(kicker="12 / 易错清单", title="树与二叉树高频陷阱自查", duration=150,
             narration="把性质记成前提条件：完全二叉树、满二叉树、线索二叉树、哈夫曼树各有各的计数公式。",
             bullets=["n0 = n2 + 1 对任意非空二叉树成立；完全二叉树 n1 只取 0 或 1",
                      "完全二叉树编号为 i 的结点：左孩子 2i、右孩子 2i+1、父结点 ⌊i/2⌋（i>1）",
                      "哈夫曼树是带权路径长度最小的二叉树，n 个叶结点共 2n-1 个结点，无度为 1 的结点",
                      "线索二叉树：左空指前驱、右空指后继；先序/后序线索的遍历不能直接照搬中序模式"],
             tip="树题先数结点、再列等式：结点总数 n = n0 + n1 + n2；叶结点 n0 = n2 + 1"),
    ],
    "v-ds-03": [
        dict(kicker="11 / 典型例题", title="Dijkstra、Floyd 与拓扑排序手算", duration=170,
             narration="图算法题能不能拿分，取决于会不会画表：Dijkstra 每轮从尚未确定的顶点里选距离最小者并松弛邻接点，Floyd 以 k 为中间点做动态规划。",
             bullets=["Dijkstra：单源、非负权；每轮选 dist 最小未确定顶点加入 S，再松弛其邻边；时间 O(n²)",
                      "Floyd：三重循环 k 在外层，A^k[i][j] = min(A^{k-1}[i][j], A^{k-1}[i][k] + A^{k-1}[k][j])，时间 O(n³)",
                      "拓扑排序：每次输出入度为 0 的顶点并删除其出边；输出数小于顶点数说明有环",
                      "AOE 网关键路径：事件最早发生时间 ve 正向取 max，最迟发生时间 vl 反向取 min，关键活动 e = l"],
             tip="Dijkstra 不允许负权边；Floyd 允许负权但不能有负环"),
        dict(kicker="12 / 易错清单", title="图论高频陷阱自查", duration=150,
             narration="图题易错点集中在权值、顶点数和有向/无向三个限定上。",
             bullets=["BFS 求无权图单源最短路径；DFS 产生深度优先生成树，BFS 产生广度优先生成树",
                      "Prim 按点扩张 O(n²) 适合稠密图；Kruskal 按边排序 O(e log e) 适合稀疏图",
                      "无向图邻接矩阵第 i 行非零元素个数 = 顶点 i 的度；有向图为出度",
                      "n 个顶点的连通图至少 n-1 条边；强连通有向图至少 n 条边"],
             tip="看到「权值最小」先分清是生成树（n-1 条边）还是最短路径（两顶点之间）"),
    ],
    "v-co-01": [
        dict(kicker="11 / 典型例题", title="Cache 地址划分与命中率计算", duration=160,
             narration="无论直接映射、全相联还是组相联，主存地址都拆成标记 + 组号/行号 + 块内偏移；组相联时组数 = 总行数 ÷ 路数。",
             bullets=["组相联：主存地址 = 标记 tag | 组号 set | 块内地址 offset；组号位数 = log₂(Cache 行数 / 路数)",
                      "块内地址位数 = log₂(块大小)；标记位数 = 主存地址位数 − 组号位数 − 块内地址位数",
                      "平均访问时间 EAT = H × Tc + (1 − H) × Tm；命中率 H 由访问序列与替换算法决定",
                      "直接映射行号位数 = log₂(Cache 行数)；全相联没有组号，整个块地址作为标记"],
             tip="先统一单位（块大小/地址按字节还是按字），再逐段数位数"),
        dict(kicker="12 / 易错清单", title="Cache 高频陷阱自查", duration=140,
             narration="Cache 题只考三件事：地址怎么切、缺失怎么换、写入怎么同步。",
             bullets=["替换算法：FIFO、LRU、随机；LRU 用栈或计数器维护最近访问顺序",
                      "写策略：全写法（写直达）同步写主存；回写法只改 Cache，换出时写回并置脏位",
                      "多级 Cache 通常采用「全写法 + 非写分配」配合主存；写缺失时按策略决定是否分配行",
                      "地址映射由硬件实现，替换算法可能由硬件或操作系统实现，注意题干问法"],
             tip="算命中率一定要按访问序列逐步模拟，别用「块数 × 命中率」直接猜"),
    ],
    "v-co-02": [
        dict(kicker="11 / 典型例题", title="十进制小数转 IEEE 754 单精度", duration=160,
             narration="以 −5.75 为例：先化为二进制 −101.11，规格化为 −1.0111 × 2²；符号位 1、阶码 127+2=129、尾数补 0 到 23 位。",
             bullets=["单精度：1 位符号 + 8 位阶码 + 23 位尾数；偏置值 127（双精度偏置 1023）",
                      "−5.75 = −101.11₂ = −1.0111₂ × 2²，e = 129 = 1000 0001₂，尾数 = 0111 000…0",
                      "拼接：1 10000001 01110000000000000000000 → 十六进制 C0B80000H",
                      "规格化数的真值：(-1)^s × 1.f × 2^(e−127)，尾数隐藏最高位 1"],
             tip="先定符号，再规格化定阶码，最后尾数去掉前导 1、右侧补 0"),
        dict(kicker="12 / 易错清单", title="浮点数特殊值与运算陷阱", duration=140,
             narration="IEEE 754 的特殊编码几乎每年都出选择题，记住全 0 与全 1 两类。",
             bullets=["e = 0 且 f = 0：±0（符号位决定 +0/−0）；e = 0 且 f ≠ 0：非规格化数 (-1)^s × 0.f × 2^(−126)",
                      "e = 255 且 f = 0：±∞；e = 255 且 f ≠ 0：NaN",
                      "浮点加减：对阶（小阶向大阶看齐）→ 尾数加减 → 规格化 → 舍入 → 判溢出",
                      "阶码用移码/偏置表示，比较阶码大小时可直接按无符号比较"],
             tip="先看阶码是否为全 0 或全 1，再判断是不是规格化数"),
    ],
    "v-co-03": [
        dict(kicker="11 / 典型例题", title="流水线性能计算：T、吞吐率、加速比与效率", duration=165,
             narration="k 段流水线、每段耗时 Δt、连续执行 n 条指令：总时间 T = (k + n − 1)Δt，这是所有公式的出发点。",
             bullets=["吞吐率 TP = n / [(k + n − 1)Δt]；最大吞吐率 TPmax = 1/Δt",
                      "加速比 S = n·k / (k + n − 1)（相对非流水线顺序执行）",
                      "效率 E = n / (k + n − 1)（每段时间相等时等于有效面积 / 总时空区面积）",
                      "优化：流水段均衡（取最慢段为瓶颈）、减少段数、消除冒险可提升实际吞吐率"],
             tip="记住 T=(k+n−1)Δt，吞吐率、加速比、效率都能现场推导，不必死背"),
        dict(kicker="12 / 易错清单", title="流水线冒险与转发陷阱", duration=150,
             narration="三类冒险对应三种处理：结构冒险靠资源分离/暂停，数据冒险靠转发/阻塞，控制冒险靠分支预测/延迟槽。",
             bullets=["LOAD 之后的「取数-使用」冒险仅靠转发通常无法解决，需要插入一个气泡（阻塞）",
                      "数据旁路/转发解决写后读（RAW）等数据冒险，但无法解决 load-use 的访存延迟",
                      "结构冒险：同一周期争用同一硬件资源；控制冒险：分支指令改变 PC",
                      "超标量/动态调度（乱序执行、寄存器重命名）可提高并行度，但需保证程序语义正确"],
             tip="先判断哪两条指令、在哪个周期争什么资源或等什么数据，再决定转发还是阻塞"),
    ],
    "v-os-01": [
        dict(kicker="11 / 典型例题", title="生产者—消费者与读者—写者 PV 模板", duration=170,
             narration="PV 题先找互斥资源与同步关系：互斥信号量初值 1，同步信号量初值看「已有多少资源/需要等谁先做」。",
             bullets=["生产者—消费者：mutex=1，empty=n，full=0；生产者先 P(empty) 再 P(mutex)，V(mutex) 后 V(full)",
                      "消费者先 P(full) 再 P(mutex)；互斥 P 必须在资源 P 之后，否则可能死锁",
                      "读者—写者：count、mutex、rw；读进程先互斥修改 count，第一个读者 P(rw)，最后一个读者 V(rw)",
                      "前驱图：为每条前驱边设初值 0 的信号量，前驱完成后 V，后继开始前 P"],
             tip="先写模板再套题：互斥锁成对出现，资源信号量 P/V 顺序与初值必须和语义对应"),
        dict(kicker="12 / 易错清单", title="PV 与进程同步高频陷阱", duration=145,
             narration="PV 操作题最常见的错误不是不会，而是顺序错、初值错、漏锁导致死锁或数据竞争。",
             bullets=["P 操作：信号量减 1，若 <0 则阻塞；V 操作：加 1，若 ≤0 则唤醒一个等待进程",
                      "同一进程不能先把两个互斥资源以相反顺序加锁，否则形成循环等待",
                      "临界区只包住共享变量操作，尽量短；阻塞型 P 不能在关中断状态下长时间忙等",
                      "管程：条件变量 wait/signal 只能在管程内调用，wait 会释放管程锁"],
             tip="检查两件事：信号量初值是否符合资源数；互斥锁是否在每次 P 之后都有对应 V"),
    ],
    "v-os-02": [
        dict(kicker="11 / 典型例题", title="请求分页与页面置换手算", duration=170,
             narration="先看页表项：有效位/访问位/修改位/外存地址；缺页时按置换算法从驻留集选一页换出，再更新页表与快表。",
             bullets=["页表项：有效位（是否在主存）、访问位、修改位（脏位）、外存地址；TLB 存近期页表项",
                      "缺页中断属于内中断；缺页处理由操作系统完成，一条指令可能触发多次缺页",
                      "FIFO：按进入主存先后淘汰（可能 Belady 异常）；LRU：淘汰最久未使用页；OPT：淘汰未来最久不用页",
                      "手算题画「页号→物理块号」表与驻留集，逐次访问更新，注意初始装入是否算缺页"],
             tip="先明确驻留集大小与初始状态，再按访问序列一步步模拟，别直接写答案"),
        dict(kicker="12 / 易错清单", title="虚拟内存高频陷阱", duration=150,
             narration="虚拟内存的考点集中在「谁在快表、谁在内存、谁在磁盘」以及「缺页后做了什么」。",
             bullets=["Belady 异常发生在 FIFO 与 CLOCK 等非堆栈算法；LRU 与 OPT 是堆栈算法，不会出现",
                      "快表 TLB 命中则无需访问主存页表；未命中先查主存页表，必要时再修改 TLB",
                      "有效访问时间 EAT = 命中率 × (TLB+内存) + 未命中部分 × (TLB+两次内存) 等，按题干单位计算",
                      "抖动/颠簸：进程频繁缺页，根本原因是多道程序度过高或内存不足；工作集用于控制驻留集"],
             tip="注意区别「页面大小」「有效地址位数」「页框大小」和「页表项长度」的单位换算"),
    ],
    "v-os-03": [
        dict(kicker="11 / 典型例题", title="调度指标与银行家算法", duration=165,
             narration="调度题三张表：到达时间、服务时间、完成时间；指标都从这里算。银行家算法则用 Max、Allocation、Need 与 Work 走安全性检查。",
             bullets=["完成时间 → 周转时间 = 完成时间 − 到达时间；带权周转时间 = 周转时间 ÷ 服务时间",
                      "FCFS 按到达顺序；SJF 分非抢占（选当前最短）与抢占（SRTF，按剩余时间）；RR 按时间片轮转",
                      "非抢占式调度响应比 = 1 + 等待时间 / 服务时间；多级反馈队列越往下时间片越大、优先级越低",
                      "银行家算法：Need = Max − Allocation；每轮找 Need ≤ Work 的进程，完成回收 Allocation 并继续"],
             tip="画 Gantt 图时标清到达与切换时刻，RR 时间片耗尽排到队尾，新到达进程先入就绪队列"),
        dict(kicker="12 / 易错清单", title="调度与死锁高频陷阱", duration=145,
             narration="死锁四个必要条件缺一不可；银行家算法求的是「安全性」而不是「预防死锁」。",
             bullets=["死锁必要条件：互斥、请求并保持、不剥夺、循环等待；破坏任一即可预防",
                      "死锁避免：银行家算法（资源分配前判断安全性）；死锁检测：资源分配图化简",
                      "安全状态一定无死锁，但不安全状态不一定立刻死锁；安全序列可能不唯一",
                      "同一进程可多个资源时，计算最小资源数用「最坏情况下每个进程都占 n-1 个」累加再加 1"],
             tip="计算「一定不会死锁的最少资源数」：m(n−1)+1（m 个进程各需 n 个资源）"),
    ],
    "v-cn-01": [
        dict(kicker="11 / 典型例题", title="TCP 握手、挥手与拥塞窗口演化", duration=170,
             narration="三次握手：SYN(seq=x) → SYN+ACK(seq=y, ack=x+1) → ACK(seq=x+1, ack=y+1)；四次挥手：FIN、ACK、FIN、ACK，男方/女方分别进入半关闭。",
             bullets=["SYN 报文消耗一个序号；纯 ACK 不消耗序号；第三次 ACK 可携带数据",
                      "TIME_WAIT 持续 2MSL，确保最后 ACK 到达并让旧报文在网内消失",
                      "拥塞控制：慢开始 cwnd 指数增长；达到 ssthresh 后拥塞避免线性 +1；超时 ssthresh=cwnd/2、cwnd=1",
                      "收到 3 个冗余 ACK：快重传重传丢失段，快恢复令 ssthresh=cwnd/2、cwnd=ssthresh"],
             tip="画 cwnd 随 RTT 的折线图：标注初始 ssthresh、阈值更新与超时点"),
        dict(kicker="12 / 易错清单", title="传输层高频陷阱自查", duration=145,
             narration="TCP 题必须区分「可靠传输」与「流量控制/拥塞控制」：滑动窗口 rwnd 由接收方通告，cwnd 由发送方根据网络拥塞维护。",
             bullets=["发送窗口 = min(rwnd, cwnd)；流量控制针对接收方缓存，拥塞控制针对网络负载",
                      "三次握手防止已失效的连接请求突然又传到服务器造成资源浪费；两次无法确认双方收发能力",
                      "GBN 累积确认、回退 N 帧；SR 选择重传、逐帧确认，接收窗口大于 1 时需缓存失序帧",
                      "UDP 无连接、不保证可靠；首部 8 字节，校验和计算需伪首部"],
             tip="注意握手/挥手箭头的序号、确认号各自属于哪一方，别把 seq 与 ack 加错"),
    ],
    "v-cn-02": [
        dict(kicker="11 / 典型例题", title="给定 IP/掩码计算网络地址与可用主机数", duration=165,
             narration="方法固定：把掩码写成连续 1 前缀，IP 与掩码按位与得网络地址，主机位全 0 为网络地址、全 1 为广播地址，其余为可分配地址。",
             bullets=["例：192.168.1.100/26 → 掩码 255.255.255.192，网络地址 192.168.1.64，广播 192.168.1.127，可用主机数 2⁶−2 = 62",
                      "CIDR 聚合：把网络地址写成二进制，找最长公共前缀，聚合成一个超网；最长前缀匹配转发",
                      "子网划分：借 h 位主机位划 2^h 个子网（传统子网可全0/全1或按题目要求），每子网主机数 2^(8-h)−2",
                      "/30 只有 2 个可用地址，常用于点对点链路；/31 用于特殊点对点（RFC 3021）"],
             tip="一律先写二进制再按位与，别心算十进制借位；算完检查网络号与广播号是否同网段"),
        dict(kicker="12 / 易错清单", title="网络层与链路层高频陷阱", duration=150,
             narration="网络层抓「IP 地址、子网掩码、路由表、ARP/ICMP」，链路层抓「帧封装、CSMA/CD、交换机自学习」。",
             bullets=["ARP 把 IP 地址解析为 MAC 地址，广播请求、单播应答，ARP 表有生存时间；跨网段通信解析网关 MAC",
                      "路由器隔离广播域/冲突域，交换机隔离冲突域但不隔离广播域；集线器不隔离冲突域",
                      "IP 数据报分片：DF=1 禁分片；MF=1 表示后面还有分片；片偏移以 8 字节为单位",
                      "CSMA/CD 争用期 2τ，最短帧长 = 带宽 × 2τ；以太网 MAC 地址 48 位，帧间最小间隔 9.6 μs"],
             tip="记住「同网段看掩码、跨网段找网关」；计算分片时偏移量、MF、总长度三者一起更新"),
    ],
    "v-math-01": [
        dict(kicker="11 / 典型例题", title="七种未定式：定型后选方法", duration=170,
             narration="极限题第一步永远是代入定型：0/0、∞/∞、0·∞、∞−∞、1^∞、0^0、∞^0；每种未定式对应固定的化简路径。",
             bullets=["0/0 与 ∞/∞：等价无穷小替换（仅乘除因子可直接替换）、洛必达、泰勒展开到同阶",
                      "0·∞ 化成分式 0/(1/∞)；∞−∞ 通分、有理化或提公因式；1^∞ 用 lim u^v = e^{lim v·ln u}",
                      "常用等价无穷小（x→0）：sin x ~ x，tan x ~ x，arcsin x ~ x，1−cos x ~ x²/2，e^x−1 ~ x，ln(1+x) ~ x",
                      "泰勒展开原则：分子分母展开到同阶非零项；sin x = x − x³/6 + o(x³)，e^x = 1 + x + x²/2 + o(x²)"],
             tip="加减法中不能随意用等价无穷小替换；先通分/展开，保留到最低阶非零项"),
        dict(kicker="12 / 易错清单", title="极限计算高频陷阱", duration=150,
             narration="极限计算丢分多数不是不会，而是「该展开只展开一半」「把非零因子与零因子一起替换」「忘记左右极限不同」。",
             bullets=["加减项替换会丢高阶项：如 sin x − x 若把 sin x 换成 x 会得到错结果",
                      "|x|、e^{1/x}、arctan(1/x) 在 x=0 处需分左右极限；分段函数在分界点必须分别求左右极限",
                      "数列极限用单调有界准则（先证单调、再证有界）或夹逼准则；x→0 与 x→∞ 的等价关系不同",
                      "洛必达使用前确认 0/0 或 ∞/∞，求导后极限不存在不代表原极限不存在（需另选方法）"],
             tip="写出每一步依据：等价替换只用于乘除；泰勒展开写清阶数 o(x^n)"),
    ],
    "v-math-02": [
        dict(kicker="11 / 典型例题", title="辅助函数构造：从结论倒推", duration=170,
             narration="证明 f'(ξ)=... 时先看结论需要哪个 F'(x)；常见构造：F(x)=x^n f(x)、e^{λx}f(x)、积分变限函数、乘积的导数。",
             bullets=["罗尔定理：闭区间连续、开区间可导、端点相等 → 存在 f'(ξ)=0；先验证三条件",
                      "拉格朗日中值定理：f(b)−f(a)=f'(ξ)(b−a)；柯西中值定理处理两个函数之比",
                      "构造口诀：要证 f'(ξ)+g'(ξ)f(ξ)=0，尝试 F(x)=e^{g(x)}f(x)；要证 xf'(x)+nf(x)=0，尝试 F(x)=x^n f(x)",
                      "含积分上限的方程：把变限积分看作函数，移项构造 F(x)，验证 F(a)=F(b) 后用罗尔/零点定理"],
             tip="先翻译结论为「某个函数的导数等于 0/常数」，再倒推辅助函数，别盲试"),
        dict(kicker="12 / 易错清单", title="中值定理证明高频陷阱", duration=150,
             narration="中值定理证明的评分点是条件验证与逻辑链条；漏写「连续、可导」直接丢分。",
             bullets=["双中值 ξ、η：通常分区间用两次拉格朗日，或一次拉格朗日 + 一次柯西；注意 ξ、η 所在区间不同",
                      "泰勒公式证明题：选展开点（端点或极值点）与展开阶数，余项形式写清",
                      "不等式证明：先移项构造辅助函数，求导判单调性；端点或驻点值定符号",
                      "积分中值定理：f 连续则存在 ξ∈[a,b] 使 ∫f = f(ξ)(b−a)；推广的中值定理需 f、g 变号条件"],
             tip="写清「由…定理，存在 ξ∈(a,b) 使得…」；区间开闭与连续性条件逐条核对"),
    ],
    "v-math-03": [
        dict(kicker="11 / 典型例题", title="特征值、迹、行列式与相似对角化", duration=165,
             narration="特征多项式 |λE − A| = 0 的根是特征值；n 阶矩阵可相似对角化 ⇔ 有 n 个线性无关特征向量，充要条件按重数逐一检验。",
             bullets=["性质：Σλ_i = tr(A)，Πλ_i = |A|；A 可逆 ⇔ 所有特征值非 0；A^k 的特征值为 λ_i^k",
                      "k 重特征值 λ 的几何重数 = n − r(λE − A) ≤ k；几何重数等于代数重数时才可对角化",
                      "实对称矩阵必可正交相似对角化：存在正交矩阵 Q 使 Q^T A Q = Λ，不同特征值的特征向量已正交",
                      "相似不变量：迹、行列式、特征多项式、秩；合同（实对称）看正负惯性指数"],
             tip="先算特征值（能因式分解先因式分解），再逐特征值解 (λE−A)x=0 与判断重数"),
        dict(kicker="12 / 易错清单", title="线性代数高频陷阱", duration=150,
             narration="线代概念题最容易在「充分必要」「可对角化条件」「实对称 vs 一般矩阵」上设陷阱。",
             bullets=["AB 与 BA 特征值不一定相同（同阶方阵时特征多项式可不同，非零特征值相同但 0 的重数可能不同）",
                      "A 可对角化 ⇔ 对每个特征值，几何重数 = 代数重数；有 n 个不同特征值是充分非必要条件",
                      "正交矩阵满足 Q^TQ = E、|Q| = ±1；正交变换保持向量长度与内积",
                      "二次型标准形：配方法或正交变换法；惯性指数由正负特征值个数确定（惯性定理）"],
             tip="证明相似/对角化时写清 P 的列向量来源与可逆性；正交化用施密特正交化再单位化"),
    ],
    "v-eng-01": [
        dict(kicker="11 / 典型例题", title="主旨题、细节题、态度题与例证题打法", duration=165,
             narration="阅读先题干后原文：主旨看首尾段与各段首句，细节靠关键词定位到句，态度看作者用词，例证题问的是例子服务的主旨而不是例子本身。",
             bullets=["主旨题：首段转折句（however/but/yet）+ 尾段结论 + 各段主题句；选项要覆盖全文而非某段",
                      "细节题：用题干专有名词/数字/大写定位，正确选项多为原文同义替换；警惕偷换范围与程度",
                      "态度题：作者态度通常明确（positive/critical/skeptical），indifferent/biased/unconcerned 常为干扰项",
                      "例证题：例子的作用是为了证明其前的观点句；问例子本身内容的选项是陷阱"],
             tip="选项中出现 all/only/never/must 等绝对词先警惕；回原文找依据，不凭常识"),
        dict(kicker="12 / 易错清单", title="阅读干扰项六种套路", duration=150,
             narration="命题人改写的六种方式：正反混淆、无中生有、以偏概全、张冠李戴、过度推断、偷换概念。",
             bullets=["正反混淆：原文说 decline，选项说 increase；注意否定词与转折词",
                      "以偏概全：把某一段或某个例子说成全文主旨；主旨题尤其常见",
                      "张冠李戴：把 A 的观点安到 B 身上；注意人名、机构与指代（it/they/this）",
                      "过度推断：原文只是可能/部分，选项说必然/所有；优选项通常措辞更克制"],
             tip="先排除明显违背原文的选项，再比较剩余两个选项的限定词与范围"),
    ],
    "v-eng-02": [
        dict(kicker="11 / 典型例题", title="三步拆长难句：找谓语、去修饰、定主干", duration=170,
             narration="一个简单句只有一个谓语动词（并列谓语句除外）。先把从句、非谓语和介词短语括起来，剩下的主谓宾就是主干。",
             bullets=["第一步：标出所有谓语动词，区分主句谓语与从句谓语；从句由连接词引导",
                      "第二步：去修饰——介词短语、非谓语短语、插入语、同位语先括号括起",
                      "第三步：连回从句——定语从句修饰先行词，名词性从句作主/宾/表/同位语，状语从句表时间/原因/让步等",
                      "翻译：先抓主干直译，再把定语提前或分句，按中文因果/时间顺序重排"],
             tip="看到 that 先判断引导从句还是指示代词；看到逗号+doing/done 多半是状语或伴随"),
        dict(kicker="12 / 易错清单", title="从句与非谓语高频陷阱", duration=150,
             narration="长难句题最常考三种结构：定语从句关系词省略、非谓语的主被动、并列句与从句混淆。",
             bullets=["定语从句：that/which 在从句作宾语时可省略；where/when 表地点/时间状语；whose 表所属",
                      "非谓语：doing 表主动/进行，done 表被动/完成，to do 表目的/将来；逻辑主语要与主句主语一致",
                      "主谓一致：主语后接 with/together with/as well as 等短语时，谓语与前面的主语一致",
                      "虚拟语气：if 条件句、should/would/could/might + have done 表与过去事实相反"],
             tip="先判断空格处是否需要谓语：句子已有谓语，空格填非谓语或从句引导词；缺谓语才填谓语动词"),
    ],
    "v-eng-03": [
        dict(kicker="11 / 典型例题", title="小作文三段式：交代目的—展开细节—期待回应", duration=160,
             narration="英语二小作文固定约 100 词的应用文：书信、邮件、通知、备忘录。书信按「称呼 + 三段正文 + 落款」展开，要点全覆盖优先于华丽词句。",
             bullets=["开头段：I am writing to... / I am writing this email to extend my...（直接点明目的）",
                      "主体段：按题干 1) 2) 两个要点展开，每个要点 1—2 句并补一个具体细节",
                      "结尾段：I would appreciate it if you could... / I am looking forward to your reply.",
                      "落款：Yours sincerely, / Best wishes, + Li Ming（题目指定署名，不能写真实姓名）"],
             tip="先审题圈出文体、收信人、身份、两个要点与字数，再套框架；三段比例约 2:4:2 句"),
        dict(kicker="12 / 易错清单", title="写作高频失分点自查", duration=150,
             narration="小作文丢分多在格式与要点，大作文丢分多在图表数据描述不准与语法错误。",
             bullets=["书信格式：称呼顶格加逗号，落款与正文空行；邮件不写地址；通知需标题与日期/落款",
                      "要点遗漏或跑题：题干两个要点必须各成段或各写足 2 句，不能只写一个",
                      "语法：主谓一致、时态一致、单复数、冠词；避免长句套长句导致结构断裂",
                      "大作文：描述数据用 As is shown in the chart...；分析原因用 This trend can be attributed to...；结尾给建议/展望"],
             tip="写完后用 1 分钟专查：要点是否全、时态是否一致、字数是否达标、格式是否完整"),
    ],
    "v-pol-01": [
        dict(kicker="11 / 典型例题", title="辩证法题干关键词对应原理", duration=165,
             narration="马原选择题先看题干关键词：出现「既…又…」「相互依存/转化」→ 矛盾同一性；「过程/积累/度」→ 量变质变；「螺旋上升/自己否定自己」→ 否定之否定。",
             bullets=["唯物论：物质决定意识，意识具有能动作用；规律客观性与主观能动性统一",
                      "辩证法两大特征：普遍联系（客观性/普遍性/多样性/条件性）与永恒发展（实质是新事物产生、旧事物灭亡）",
                      "三大规律：对立统一（源泉动力）、量变质变（状态形式）、否定之否定（方向道路）",
                      "五对范畴：原因与结果、必然与偶然、可能与现实、现象与本质、内容与形式；常考「现象与本质」「必然与偶然」"],
             tip="原理表述要完整：先写原理 + 方法论，再结合材料关键词，避免只给结论"),
        dict(kicker="12 / 易错清单", title="马原辩证法高频陷阱", duration=150,
             narration="辩证法选择题的陷阱集中在「主次矛盾」「矛盾主次方面」「普遍性与特殊性」「联系客观性」的偷换。",
             bullets=["主要矛盾用于「办事情抓重点」；矛盾的主要方面用于「看问题定性质/主流」，二者别混",
                      "矛盾普遍性是共性、特殊性是个性；共性寓于个性之中，普遍性通过特殊性表现",
                      "联系是客观的，但人们可以根据事物固有联系建立新的具体联系；不能「创造联系」",
                      "发展不是简单循环，也不是直线前进：总趋势前进上升，道路曲折（前进性与曲折性统一）"],
             tip="先判断题干在问「做事情（主次矛盾）」还是「看问题（主次方面）」，再对应方法论"),
    ],
    "v-pol-02": [
        dict(kicker="11 / 典型例题", title="剩余价值率、资本构成与垄断利润", duration=165,
             narration="政经计算题只围绕几个公式：剩余价值率 m' = m/v；资本有机构成 = c:v；利润率 p' = m/(c+v)。先分清不变资本 c 与可变资本 v。",
             bullets=["商品二因素：使用价值与价值；劳动二重性：具体劳动创造使用价值、抽象劳动形成价值",
                      "不变资本 c 转移价值；可变资本 v 购买劳动力并带来剩余价值；剩余价值率 m' = m/v",
                      "绝对剩余价值靠延长工作日；相对剩余价值靠缩短必要劳动时间（全社会生产力提高）；超额剩余价值是个别企业率先提高生产率",
                      "垄断利润 = 垄断价格 − 成本价格；垄断价格 = 成本价格 + 平均利润 + 垄断利润；利润转化为平均利润后价值转化为生产价格"],
             tip="计算先列 c、v、m 三个量，再套公式；注意「有机构成提高」意味着 c/v 增大，利润率未必提高"),
        dict(kicker="12 / 易错清单", title="政经高频陷阱自查", duration=145,
             narration="马原政经最爱考概念配对：具体劳动/抽象劳动、不变资本/可变资本、绝对/相对/超额剩余价值。",
             bullets=["具体劳动与抽象劳动不是两种劳动，而是同一劳动的两方面；具体劳动创造使用价值，抽象劳动创造价值",
                      "劳动力成为商品的两个基本条件：人身自由 + 一无所有；劳动力商品使用价值是价值的源泉",
                      "价值量由社会必要劳动时间决定，与劳动生产率成反比；个别企业提高生产率获超额剩余价值",
                      "资本积累是资本主义扩大再生产的源泉；资本有机构成提高导致相对过剩人口"],
             tip="看到「生产率提高」先判断是社会还是个别：社会→相对剩余价值，个别→超额剩余价值"),
    ],
    "v-pol-03": [
        dict(kicker="11 / 典型例题", title="重要会议与历史事件一一对应", duration=165,
             narration="史纲题最爱把会议与关键词互换：八七会议「枪杆子」、古田会议「思想建党」、遵义会议「生死攸关转折」、瓦窑堡会议「抗日民族统一战线」、七届二中全会「工作重心转移」。",
             bullets=["1840 鸦片战争→1842《南京条约》：中国开始沦为半殖民地半封建社会；近代两大历史任务",
                      "1911 辛亥革命：推翻帝制、建立共和，但未改变半殖民地半封建性质；1919 五四运动是新民主主义开端",
                      "1921 中共一大：中国共产党成立；1927 八七会议：土地革命和武装反抗国民党反动派总方针",
                      "1935 遵义会议：确立毛泽东领导地位、生死攸关的转折点；1945 中共七大：毛泽东思想写入党章"],
             tip="画时间轴按「事件—时间—意义—会议/文献」四栏记，选择题常考意义对应"),
        dict(kicker="12 / 易错清单", title="史纲高频陷阱自查", duration=150,
             narration="史纲时间线题注意时间先后与「第一次/标志/转折」等定性词，容易张冠李戴。",
             bullets=["旧民主主义革命（1840—1919）与新民主主义革命（1919—1949）分界是五四运动",
                      "近代中国社会主要矛盾：帝国主义和中华民族的矛盾、封建主义和人民大众的矛盾（前者最主要）",
                      "洋务运动指导思想「中体西用」，失败标志是甲午战争北洋水师覆灭；戊戌变法仅持续 103 天",
                      "中共七大（1945）确立毛泽东思想为指导思想；七届二中全会（1949）提出工作重心由乡村转移到城市"],
             tip="遇到「标志/开端/转折」先想对应事件，再核对时间是否与题干时期一致"),
    ],
}


def fetch_view(bvid):
    url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com"})
    for attempt in range(3):
        try:
            j = json.load(urllib.request.urlopen(req, timeout=20))
            if j.get("code") == 0 and j.get("data"):
                return j["data"]
        except Exception as e:
            print("retry", bvid, e)
        time.sleep(0.6)
    raise RuntimeError(f"无法获取 B 站视频信息: {bvid}")


def clean_part(s):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s


def chapter_for(spec, page, course_idx, total):
    if spec.get("chapter"):
        return spec["chapter"]
    p = page["page"]
    part = page["part"]
    fn = spec.get("chapterFn")
    if fn == "tc":
        if p <= 3:
            return "带学导入（01—03）"
        if p <= 13:
            return "《阅读的逻辑》配套课程 Lesson 3—12"
        if p <= 15:
            return "综合运用 · 真题实战"
        return "新版配套 · 句间与段间逻辑"
    if fn == "tj":
        if p <= 6:
            return "第一部分 简单句与谓语时态"
        if p <= 13:
            return "第一部分 谓语动词的变化"
        if p <= 22:
            return "第二部分 简单句的扩展"
        if p <= 27:
            return "第三部分 非谓语动词"
        if p <= 35:
            return "第四部分 并列句与名词性从句"
        if p <= 40:
            return "第四部分 定语从句"
        return "第四部分 状语从句"
    chapters = spec.get("chapters")
    if chapters:
        m = re.match(r"^\s*(\d{1,2})(?:[\.\-、_ ]|$)", part)
        if m and int(m.group(1)) in chapters:
            return chapters[int(m.group(1))]
    return "课程目录"


def build():
    with open(OUT, encoding="utf-8") as f:
        old = json.load(f)
    courses = []
    course_map = {}
    for spec in COURSE_SPECS:
        bvid = spec["bvid"]
        data = fetch_view(bvid)
        owner = (data.get("owner") or {}).get("name", "")
        pubdate = data.get("pubdate") or 0
        year = time.strftime("%Y", time.localtime(pubdate)) if pubdate else ""
        stat = data.get("stat") or {}
        views = int(stat.get("view") or 0)
        pages = []
        if spec.get("virtualPages"):
            pages = [dict(p) for p in spec["virtualPages"]]
        else:
            for p in data.get("pages") or []:
                part = clean_part(p.get("part"))
                if re.search(r"三连关注|持续更新|广告|福利|抽奖", part):
                    continue
                if re.search(r"^0\.0\s*课程白嫖指南", part):
                    continue
                pages.append({"page": int(p.get("page", len(pages) + 1)), "part": part, "duration": int(p.get("duration") or 0)})
        for i, p in enumerate(pages):
            p["lectureNo"] = i + 1
            p["chapter"] = chapter_for(spec, p, i, len(pages))
        course = {
            "id": spec["id"],
            "subject": spec["subject"],
            "subSubject": spec["subSubject"],
            "bvid": bvid,
            "title": spec.get("title") or data.get("title", ""),
            "owner": spec.get("owner") or owner,
            "cover": data.get("pic", ""),
            "pubdate": time.strftime("%Y-%m-%d", time.localtime(pubdate)) if pubdate else "",
            "year": int(year) if year else 0,
            "edition": spec.get("edition") or (f"{year} 年版" if year else ""),
            "qualityTag": spec["qualityTag"],
            "curated": True,
            "intro": spec["intro"],
            "stats": {"views": views, "likes": int(stat.get("like") or 0), "favorites": int(stat.get("favorite") or 0)},
            "popularityLabel": f"{views / 10000:.1f} 万播放" if views >= 10000 else f"{views} 播放",
            "pageCount": len(pages),
            "url": f"https://www.bilibili.com/video/{bvid}",
            "pages": pages,
        }
        courses.append(course)
        course_map[course["id"]] = course

    # 按课程固定顺序重排全局顺序与课内讲次
    group_order = [
        ("408", "ds"), ("408", "co"), ("408", "os"), ("408", "cn"),
        ("math", "calculus"), ("math", "linear"),
        ("english", "reading"), ("english", "grammar"), ("english", "writing"),
        ("politics", "marxism"), ("politics", "history"),
    ]
    order_map = {}
    lesson_map = {}
    idx = 0
    for subj, ss in group_order:
        vs = [v for v in old["videos"] if v["subject"] == subj and v.get("subSubject") == ss]
        vs.sort(key=lambda v: (v.get("order", 0), v["id"]))
        for n, v in enumerate(vs, 1):
            idx += 1
            order_map[v["id"]] = idx
            lesson_map[v["id"]] = (idx, n)

    videos = []
    for v in old["videos"]:
        vid = v["id"]
        c = course_map.get(v.get("biliCourseId"))
        if not c:
            continue
        target_page = VIDEO_PAGE.get(vid)
        pages = c["pages"]
        page_idx = next((i for i, p in enumerate(pages) if p["page"] == target_page), None)
        if page_idx is None:
            page_idx = 0
        p = pages[page_idx]
        src_bvid = p.get("bvid") or c["bvid"]
        v["biliStart"] = page_idx
        v["biliPage"] = p["page"]
        v["bilibiliUrl"] = f"https://www.bilibili.com/video/{src_bvid}?p={p['page']}"
        v["order"] = order_map.get(vid, v.get("order", 0))
        _, lesson_no = lesson_map.get(vid, (v.get("order", 0), 1))
        v["lessonNo"] = lesson_no
        v["lectureLabel"] = f"第 {lesson_no} 讲"
        v["courseTitle"] = c["title"]
        v["courseOwner"] = c["owner"]
        v["courseEdition"] = c["edition"]
        v["coursePageCount"] = c["pageCount"]
        v["coursePopularity"] = c["popularityLabel"]
        v["courseQualityTag"] = c["qualityTag"]
        v["curated"] = True
        v["biliPagePart"] = p["part"]
        scenes = list(v.get("scenes") or [])
        extra = EXTRA_SCENES.get(vid, [])
        # 避免重复追加
        existing_titles = {s.get("title") for s in scenes}
        for sc in extra:
            if sc["title"] not in existing_titles:
                scenes.append(dict(sc))
        for i, sc in enumerate(scenes, 1):
            if not sc.get("kicker"):
                sc["kicker"] = f"{i:02d} / {sc.get('title', '')}"
        v["scenes"] = scenes
        v["lessonCount"] = len(scenes)
        dur_sec = sum(max(3, int(sc.get("duration") or 0)) for sc in scenes)
        v["durationMin"] = max(1, round(dur_sec / 60))
        v["durationLabel"] = f"{v['durationMin']} 分钟"
        videos.append(v)
    videos.sort(key=lambda x: x["order"])

    meta = {
        "title": "22408 精品课程与微课",
        "updatedAt": TODAY,
        "note": (
            "课程目录通过 B 站公开接口逐门核对（标题、UP 主、分 P 目录、时长、播放量），均为各科高口碑/高播放精品课；"
            "课程目录在视频页右侧展示，点击可跳转 B 站原课程对应分 P；每节微课含 12 个图文精讲环节与 5 道专属课后练习。"
        ),
        "biliCourses": courses,
    }
    out = {"meta": meta, "videos": videos}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("wrote", OUT)
    for c in courses:
        print(c["id"], c["bvid"], c["title"][:36], c["owner"], "pages", len(c["pages"]), c["edition"], c["popularityLabel"])
    for v in videos:
        c = course_map[v["biliCourseId"]]
        print(v["id"], v["order"], v["lectureLabel"], v["title"][:24], "scenes", len(v["scenes"]), "quiz", len(v["quiz"]),
              "->", c["id"], "p", v["biliPage"], c["pages"][v["biliStart"]]["part"][:28], v["bilibiliUrl"])


if __name__ == "__main__":
    build()
