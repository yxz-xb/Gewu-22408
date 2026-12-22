# -*- coding: utf-8 -*-
"""公共课（数学二 / 英语二 / 政治）精讲视频种子数据。"""

VIDEOS_PUBLIC = [
    {
        "id": "v-math-01", "subject": "math", "subSubject": "calculus",
        "title": "高数 · 极限计算七大方法：先定型，再选法",
        "instructor": "武忠祥", "instructorTag": "考研高等数学主讲",
        "durationMin": 32, "difficulty": "基础", "rating": 9.9, "learners": 28600,
        "tags": ["极限", "等价无穷小", "泰勒展开"],
        "description": "极限是数二高数的地基。本课把极限题分为七类未定式，给出「先定型、再化简、后选法」的固定流程，重点讲透等价无穷小、泰勒展开、洛必达与幂指函数的处理。",
        "bilibiliUrl": "https://search.bilibili.com/all?keyword=%E6%AD%A6%E5%BF%A0%E7%A5%A5%20%E9%AB%98%E6%95%B0%20%E6%9E%81%E9%99%90",
        "scenes": [
            {"kicker": "01 / 总原则", "title": "拿到极限题，先做两件事", "narration": "很多同学一上来就洛必达，结果越求越复杂。做极限题的第一步是定型，看清是哪种未定式；第二步是化简，把非零因子、常数先处理掉。",
             "formula": "先定型 → 再化简 → 后选法",
             "bullets": ["七种未定式：0/0、∞/∞、0·∞、∞-∞、1^∞、0^0、∞^0", "化简优先：提出非零因子、有理化、通分、利用三角恒等式", "选择题可以用特值法或排除法快速验证，但大题必须写过程"],
             "tip": "非零因子先算出来，不要把它卷进洛必达", "duration": 380},
            {"kicker": "02 / 等价与泰勒", "title": "等价无穷小与泰勒展开", "narration": "等价无穷小是乘除里的利器，加减里要慎用。遇到加减混合，最稳妥的办法是泰勒展开到合适阶数。",
             "formula": "x→0: sin x ~ x, 1−cos x ~ x²/2, ln(1+x) ~ x, e^x−1 ~ x",
             "bullets": ["乘除因子可以直接替换；加减项替换需要同阶且不抵消", "泰勒常用展开：e^x = 1+x+x²/2!+x³/3!+o(x³)", "sin x = x−x³/3!+o(x³)，cos x = 1−x²/2!+x⁴/4!+o(x⁴)", "展开阶数：上下同阶，抵消后再补阶"],
             "tip": "加减法里拿不准时，用泰勒展开而不是硬套等价", "duration": 540},
            {"kicker": "03 / 洛必达与幂指", "title": "洛必达法则与 1^∞ 型", "narration": "洛必达不是万能的：先确认是 0/0 或 ∞/∞，求导后极限要存在或为无穷。幂指函数统一用取对数或重要极限。",
             "formula": "u^v (u→1, v→∞): lim u^v = e^{lim v(u−1)}",
             "bullets": ["洛必达前先化简，求导后及时整理，避免循环", "1^∞ 三步：写成 e^{v ln u} 或直接套 e^{lim v(u−1)}", "0·∞、∞−∞ 先化成分式，再转成 0/0 或 ∞/∞"],
             "tip": "1^∞ 的结果一定是 e 的某次方，不要写成 1", "duration": 520},
            {"kicker": "04 / 真题演练", "title": "三个典型易错点", "narration": "真题里的极限题往往不难，失分在于跳步和想当然。我们看三个最常见的坑。",
             "bullets": ["加减中随意替换等价无穷小，导致首项抵消后答案错误", "泰勒展开阶数不够，余项被错误忽略", "分段函数在分段点求极限，忘记分别计算左右极限"],
             "tip": "写完后代回原式检查量级，养成验算习惯", "duration": 480}
        ],
        "quiz": [
            {"id": "v-math-01-q1", "type": "single", "stem": "极限 lim(x→0) (tan x − sin x) / x³ 的值为（ ）。", "options": ["0", "1/2", "1", "1/6"], "answer": "B",
             "explanation": {"answer": "B", "approach": "tan x − sin x 是加减形式，先提取公因子 tan x(1 − cos x)，再用等价无穷小替换。", "process": "tan x − sin x = tan x(1 − cos x)。x→0 时 tan x ~ x，1 − cos x ~ x²/2，故原式 = lim x·(x²/2)/x³ = 1/2。", "pitfalls": "把 tan x − sin x 直接替换成 x − x = 0，得到错误答案 0。加减项不能直接做等价替换。"}},
            {"id": "v-math-01-q2", "type": "single", "stem": "极限 lim(x→0) (1 − 2x)^(1/x) 的值为（ ）。", "options": ["e⁻²", "e²", "1", "e"], "answer": "A",
             "explanation": {"answer": "A", "approach": "这是 1^∞ 型，套用公式 lim u^v = e^{lim v(u−1)}。", "process": "u = 1 − 2x → 1，v = 1/x → ∞。lim v(u−1) = lim (1/x)(−2x) = −2，所以原式 = e⁻²。", "pitfalls": "把 (1−2x)^(1/x) 与重要极限 (1+x)^(1/x) → e 混淆，忽略系数 −2。"}},
            {"id": "v-math-01-q3", "type": "single", "stem": "极限 lim(x→0) (e^x − 1 − x) / x² 的值为（ ）。", "options": ["0", "1/2", "1", "不存在"], "answer": "B",
             "explanation": {"answer": "B", "approach": "分子是加减形式，且 e^x − 1 ~ x 会与 −x 抵消，必须用泰勒展开到 x² 项。", "process": "e^x = 1 + x + x²/2 + o(x²)，故分子 = x²/2 + o(x²)，除以 x² 后极限为 1/2。", "pitfalls": "只展开到一阶得到分子为 0，误选 A；或直接用洛必达一次后得到 (e^x−1)/(2x)，此时可继续得 1/2。"}}
        ]
    },
    {
        "id": "v-math-02", "subject": "math", "subSubject": "calculus",
        "title": "高数 · 中值定理证明题：辅助函数构造十二型",
        "instructor": "武忠祥", "instructorTag": "考研高等数学主讲",
        "durationMin": 28, "difficulty": "较难", "rating": 9.8, "learners": 19300,
        "tags": ["中值定理", "罗尔定理", "辅助函数"],
        "description": "证明题是数二高数的分水岭。本课从罗尔、拉格朗日、柯西三大定理的条件与结论出发，归纳辅助函数构造的常见模型，给出证明题的规范书写步骤。",
        "bilibiliUrl": "https://search.bilibili.com/all?keyword=%E6%AD%A6%E5%BF%A0%E7%A5%A5%20%E4%B8%AD%E5%80%BC%E5%AE%9A%E7%90%86%20%E8%BE%85%E5%8A%A9%E5%87%BD%E6%95%B0",
        "scenes": [
            {"kicker": "01 / 三大定理", "title": "条件、结论与使用信号", "narration": "罗尔、拉格朗日、柯西是证明题的三大工具。看到结论里出现导数等于 0、差商或两个导数之比，就要想到对应定理。",
             "bullets": ["罗尔：闭区间连续、开区间可导、端点相等 ⇒ 存在 ξ 使 f'(ξ)=0", "拉格朗日：f(b)−f(a) = f'(ξ)(b−a)", "柯西：[f(b)−f(a)]/[g(b)−g(a)] = f'(ξ)/g'(ξ)", "看到 f(ξ)=0 或 f'(ξ)+g(ξ)f(ξ)=0 时，优先考虑构造辅助函数用罗尔"],
             "tip": "先用端点值判断用哪个定理，再决定辅助函数", "duration": 400},
            {"kicker": "02 / 辅助函数", "title": "由结论反推辅助函数", "narration": "辅助函数不是猜出来的，而是由要证的等式反推。把结论中的 ξ 换成 x，移项成等于 0 的形式，再乘积分因子。",
             "formula": "f'(ξ) + f(ξ) = 0  ⇒  F(x) = e^x f(x)",
             "bullets": ["f'(x) + g'(x)f(x) = 0 ⇒ F(x) = e^{g(x)} f(x)", "f'(x) − f(x) = 0 ⇒ F(x) = e^{−x} f(x)", "x f'(x) + n f(x) = 0 ⇒ F(x) = x^n f(x)", "f'(x)g(x) − f(x)g'(x) = 0 ⇒ F(x) = f(x)/g(x)"],
             "tip": "把要证的式子凑成某个乘积的导数，辅助函数自然出现", "duration": 520},
            {"kicker": "03 / 双中值点", "title": "含两个中值点的证明", "narration": "当结论中出现 ξ、η 两个点，通常需要把区间分成两段，或者对两个函数分别用拉格朗日、柯西。",
             "bullets": ["结论形如 f'(ξ) + f'(η) = k：找分点 c，在两段上分别用拉格朗日", "结论形如 f'(ξ)/g'(η) = A：先找分点，再用柯西或拉格朗日", "分点常取中点、端点或由题设确定的点"],
             "tip": "双中值点题先看能否拆成两个独立等式，再决定分点", "duration": 440},
            {"kicker": "04 / 书写规范", "title": "大题怎样写才不丢步骤分", "narration": "证明题按步给分：设辅助函数、验证条件、应用定理、得出结论，每一步都要写清楚。",
             "bullets": ["写出辅助函数并说明其在闭区间连续、开区间可导", "验证端点函数值相等（罗尔）或写出差商（拉格朗日）", "得出结论后回扣原题要证的等式", "不要用「显然」「易知」跳过关键条件验证"],
             "tip": "不会做也要把辅助函数和条件写上去，步骤分很值钱", "duration": 320}
        ],
        "quiz": [
            {"id": "v-math-02-q1", "type": "single", "stem": "函数 f(x) = x(x−1)(x−2) 在区间 [0, 2] 上满足罗尔定理条件，则方程 f'(x) = 0 在 (0, 2) 内实根的个数为（ ）。", "options": ["0", "1", "2", "3"], "answer": "C",
             "explanation": {"answer": "C", "approach": "罗尔定理只保证至少存在一个 ξ，具体个数需要求出导数后判断。", "process": "f(x)=x³−3x²+2x，f'(x)=3x²−6x+2。令 f'(x)=0 得 x = 1 ± √3/3，两根约为 0.423 和 1.577，均落在 (0,2) 内，故有 2 个实根。", "pitfalls": "把“至少一个”当成“恰好一个”而误选 B。"}},
            {"id": "v-math-02-q2", "type": "single", "stem": "要证明存在 ξ∈(a,b)，使得 f'(ξ) + f(ξ) = 0，通常构造的辅助函数是（ ）。", "options": ["F(x) = e^(−x) f(x)", "F(x) = e^x f(x)", "F(x) = x f(x)", "F(x) = f(x)/x"], "answer": "B",
             "explanation": {"answer": "B", "approach": "把结论中的 ξ 换成 x：f'(x)+f(x)=0，两边乘积分因子 e^x，得 e^x f'(x)+e^x f(x)=0，即 (e^x f(x))'=0。", "process": "令 F(x)=e^x f(x)，则 F'(x)=e^x[f'(x)+f(x)]。对 F 在 [a,b] 上用罗尔定理，若 f(a)=f(b)，则存在 ξ 使 F'(ξ)=0，从而 f'(ξ)+f(ξ)=0。", "pitfalls": "选 A 对应的是 f'(x)−f(x)=0；积分因子符号由结论中 f' 与 f 的系数符号决定。"}},
            {"id": "v-math-02-q3", "type": "single", "stem": "下列条件中，是函数 f(x) 在 [a, b] 上满足拉格朗日中值定理的充分条件的是（ ）。", "options": ["f(x) 在 [a, b] 上连续，在 (a, b) 内可导", "f(x) 在 (a, b) 内连续且可导", "f(x) 在 [a, b] 上可导且 f(a)=f(b)", "f(x) 在 [a, b] 上连续且 f(a)=f(b)"], "answer": "A",
             "explanation": {"answer": "A", "approach": "拉格朗日中值定理的条件是闭区间连续、开区间可导，不要求端点函数值相等。", "process": "A 完全符合定理条件。C、D 多了 f(a)=f(b)，那是罗尔定理的条件；B 缺少闭区间连续。", "pitfalls": "把罗尔定理的端点相等条件误加到拉格朗日定理上。"}}
        ]
    },
    {
        "id": "v-math-03", "subject": "math", "subSubject": "linear",
        "title": "线代 · 特征值、相似对角化与实对称矩阵",
        "instructor": "李永乐", "instructorTag": "考研线性代数主讲",
        "durationMin": 26, "difficulty": "中等", "rating": 9.8, "learners": 21400,
        "tags": ["特征值", "相似对角化", "实对称矩阵"],
        "description": "线代大题的核心章节。从特征值与特征向量的定义出发，讲清相似对角化的充要条件、实对称矩阵的正交对角化，以及由特征值反推矩阵的常见考法。",
        "bilibiliUrl": "https://search.bilibili.com/all?keyword=%E6%9D%8E%E6%B0%B8%E4%B9%90%20%E7%89%B9%E5%BE%81%E5%80%BC%20%E7%9B%B8%E4%BC%BC%E5%AF%B9%E8%A7%92%E5%8C%96",
        "scenes": [
            {"kicker": "01 / 特征值", "title": "定义、求法与性质", "narration": "特征值是满足 Ax = λx 的标量 λ。求特征值就是解特征方程 |λE − A| = 0。",
             "formula": "|λE − A| = 0；  Σλᵢ = tr(A)；  Πλᵢ = |A|",
             "bullets": ["特征值之和等于矩阵的迹（主对角线元素之和）", "特征值之积等于矩阵的行列式", "属于不同特征值的特征向量线性无关", "A 可逆 ⇔ 所有特征值都不为 0"],
             "tip": "求出特征值后，先用迹与行列式验算", "duration": 360},
            {"kicker": "02 / 相似对角化", "title": "什么时候能对角化", "narration": "n 阶矩阵 A 能相似对角化，等价于它有 n 个线性无关的特征向量。这是线代大题的绝对高频考点。",
             "bullets": ["充要条件：n 阶矩阵有 n 个线性无关的特征向量", "充分条件：n 个特征值互不相同", "对每个特征值 λᵢ，几何重数 n−r(λᵢE−A) 必须等于代数重数", "若 A 可对角化，则 A = PΛP⁻¹，P 的列是特征向量，Λ 对角线是特征值"],
             "tip": "重根处一定要检查特征向量个数是否够", "duration": 460},
            {"kicker": "03 / 实对称矩阵", "title": "正交对角化与谱分解", "narration": "实对称矩阵是最特殊、也最好处理的一类矩阵：特征值全为实数，不同特征值的特征向量正交，一定能正交相似对角化。",
             "formula": "A = QΛQᵀ，其中 Q 为正交矩阵（QᵀQ = E）",
             "bullets": ["实对称矩阵的特征值都是实数，特征向量可取为实向量", "不同特征值对应的特征向量相互正交", "重特征值处用施密特正交化，再单位化得到正交矩阵 Q", "若 Q 的列是标准正交特征向量，则 Q⁻¹ = Qᵀ"],
             "tip": "题目说“正交变换化二次型为标准形”，本质就是实对称矩阵的正交对角化", "duration": 420},
            {"kicker": "04 / 真题易错", "title": "由特征值反推矩阵与参数", "narration": "大题第二问经常给出特征值或特征向量，反求矩阵中的参数，或者求 Aⁿ、A⁻¹ 与行列式。",
             "bullets": ["利用特征值之和 = 迹、之积 = 行列式列方程求参数", "A = PΛP⁻¹ ⇒ Aⁿ = PΛⁿP⁻¹，注意 Λⁿ 只是对角线元素取 n 次方", "A 的特征值为 λ ⇒ A⁻¹ 的特征值为 1/λ，A* 的特征值为 |A|/λ"],
             "tip": "先求特征值和特征向量，再把所求量用 P、Λ 表示", "duration": 360}
        ],
        "quiz": [
            {"id": "v-math-03-q1", "type": "single", "stem": "矩阵 A = [[2, 1], [1, 2]] 的两个特征值为（ ）。", "options": ["1 和 3", "2 和 2", "−1 和 5", "0 和 4"], "answer": "A",
             "explanation": {"answer": "A", "approach": "二阶矩阵可直接用特征方程 |λE − A| = 0，或利用迹与行列式。", "process": "tr(A)=4，|A|=4−1=3。设特征值为 λ₁、λ₂，则 λ₁+λ₂=4，λ₁λ₂=3，解得 1 和 3。", "pitfalls": "只算对角线得到 2 和 2；非对角元素会影响特征值。"}},
            {"id": "v-math-03-q2", "type": "single", "stem": "设 3 阶矩阵 A 的特征值为 1、2、3，则行列式 |A| =（ ）。", "options": ["0", "5", "6", "11"], "answer": "C",
             "explanation": {"answer": "C", "approach": "矩阵的行列式等于其全部特征值之积。", "process": "|A| = 1 × 2 × 3 = 6。", "pitfalls": "把特征值之和（迹）与特征值之积（行列式）的计算混淆；本题二者数值恰好都为 6，但概念不同。"}},
            {"id": "v-math-03-q3", "type": "single", "stem": "关于实对称矩阵，下列说法正确的是（ ）。", "options": ["一定可以相似对角化，但不一定能正交相似对角化", "属于不同特征值的特征向量一定正交", "特征值一定是正数", "特征向量一定是标准正交的"], "answer": "B",
             "explanation": {"answer": "B", "approach": "实对称矩阵的核心性质：特征值为实数、不同特征值对应特征向量正交、一定存在正交矩阵 Q 使其对角化。", "process": "B 正确。A 错在实对称矩阵一定可以正交相似对角化；C 错在特征值可以是负数或零；D 错在同一特征值的特征向量未必正交，需要施密特正交化。", "pitfalls": "把“可以正交对角化”误解为“任意特征向量都正交”。"}}
        ]
    },
    {
        "id": "v-eng-01", "subject": "english", "subSubject": "reading",
        "title": "英语二阅读 · 主旨题、段落逻辑与干扰项特征",
        "instructor": "唐迟", "instructorTag": "考研英语阅读主讲",
        "durationMin": 28, "difficulty": "中等", "rating": 9.8, "learners": 24500,
        "tags": ["阅读理解", "主旨题", "同义替换"],
        "description": "阅读是英语二的主战场。本课给出「题干定位—原文比对—排除干扰」的稳定流程，拆解主旨题与段落逻辑题的解法，并系统总结四类干扰项特征。",
        "bilibiliUrl": "https://search.bilibili.com/all?keyword=%E5%94%90%E8%BF%9F%20%E9%98%85%E8%AF%BB%E7%9A%84%E9%80%BB%E8%BE%91%20%E8%8B%B1%E8%AF%AD%E4%BA%8C",
        "scenes": [
            {"kicker": "01 / 做题流程", "title": "先题干，后原文，再比对", "narration": "阅读理解不是翻译比赛。先读题干抓关键词，再带着问题回原文定位，最后把选项与原文逐词比对。",
             "bullets": ["读题干：划出定位词（人名、地名、数字、专有名词、核心名词）", "回原文：定位到句，再扩展到句群与段落主旨", "比选项：正确答案往往是原文的同义改写，而不是原词照搬", "遇到生词先跳过，利用上下文与句间逻辑猜词"],
             "tip": "题干顺序通常与文章行文顺序一致", "duration": 420},
            {"kicker": "02 / 主旨题", "title": "主旨题：抓首尾、转折与重复词", "narration": "主旨题问的是整篇文章或某一段的中心。首段、尾段、转折句和高频重复词是最可靠的线索。",
             "bullets": ["首段转折句（but/however/yet）之后常是全文主旨", "各段首句串联，检查是否围绕同一个中心展开", "选项判断：过窄（只覆盖一段）、过宽（超出文章范围）、偷换概念都要排除", "段落主旨题优先看段首句与段末总结句"],
             "tip": "主旨题的正确选项通常具有概括性，但不会无限扩大", "duration": 460},
            {"kicker": "03 / 同义替换", "title": "正确选项的四种改写方式", "narration": "考研阅读几乎不会让你直接选原文原句。正确选项通常通过同义词、词性转换、句式转换或上下位词概括来改写原文。",
             "bullets": ["同义词替换：important → crucial / significant", "词性与句式转换：名词化、主动变被动、肯定变双重否定", "上下位概括：apples and oranges → fruit", "正话反说：not fail to → succeed in"],
             "tip": "看到与原文一模一样的句子要警惕，可能是干扰项", "duration": 440},
            {"kicker": "04 / 干扰项", "title": "四类干扰项：绝对化、反向、无中生有、过度推断", "narration": "命题人设置干扰项是有套路的。识别套路，比逐词翻译更能提高正确率。",
             "bullets": ["绝对化：all、never、only、must 等词使表述过于绝对", "反向干扰：与原文意思相反，或把原因说成结果", "无中生有：原文没提，或只提了 A 却编造了 A 与 B 的因果", "过度推断：原文说“可能”，选项说成“必然”"],
             "tip": "排除法不是猜，必须回原文找到排除依据", "duration": 400}
        ],
        "quiz": [
            {"id": "v-eng-01-q1", "type": "single", "stem": "Read the excerpt: \"The rise of remote work has not merely changed where people work; it has quietly rewritten the rules of office politics. Visibility, once tied to physical presence, is now manufactured through digital rituals—prompt replies, public calendars, and carefully timed status updates.\" What is the main idea of the excerpt?", "options": ["Remote work has made employees less productive.", "Remote work has fundamentally changed how workplace visibility and politics operate.", "Digital rituals are replacing all face-to-face communication.", "Office politics no longer exists in remote workplaces."], "answer": "B",
             "explanation": {"answer": "B", "approach": "主旨题抓转折与重复词。首句 not merely... has quietly rewritten 是递进，核心词 visibility、office politics 在第二句继续展开。", "process": "原文说远程办公不仅改变工作地点，还改写了办公室政治的规则：可见性从依赖“在场”变成靠数字仪式来制造。B 是准确的同义概括。A 原文未提；C 中 all 过于绝对；D 与原文相反。", "pitfalls": "D 属于反向干扰；C 属于绝对化 + 过度推断；A 属于无中生有。"}},
            {"id": "v-eng-01-q2", "type": "single", "stem": "In the sentence \"The pace of change was staggering, leaving even veteran managers struggling to keep up,\" the word \"staggering\" most probably means（ ）。", "options": ["surprisingly impressive", "rather slow", "completely predictable", "somewhat annoying"], "answer": "A",
             "explanation": {"answer": "A", "approach": "词义题看上下文逻辑。后半句“连资深经理都难以跟上”说明变化的速度是惊人的、令人震撼的。", "process": "staggering 本义为“令人震惊的、压倒性的”。与 leaving even veteran managers struggling to keep up 语义一致，对应 surprisingly impressive。", "pitfalls": "B 与“难以跟上”矛盾；C 与 struggling 相反；D 是主观情绪，原文没有依据。"}},
            {"id": "v-eng-01-q3", "type": "single", "stem": "Which of the following is the LEAST likely to be a correct option in a reading comprehension test?", "options": ["A restatement of the passage using synonyms.", "A conclusion that is cautiously supported by the text.", "A claim that uses the word \"never\" although the passage only says \"rarely\".", "A summary that covers the main point of several paragraphs."], "answer": "C",
             "explanation": {"answer": "C", "approach": "本题考查干扰项特征。原文说 rarely（很少），选项改成 never（从不），属于绝对化与偷换程度。", "process": "A 是同义改写，B 是合理推断，D 是概括性主旨，都是正确选项的常见形式；C 把“很少”绝对化为“从不”，最不可能是正确答案。", "pitfalls": "看到选项里有原文词汇就以为是答案；never 这类绝对词要高度警惕。"}}
        ]
    },
    {
        "id": "v-eng-02", "subject": "english", "subSubject": "grammar",
        "title": "英语二语法 · 长难句拆解：从句与非谓语",
        "instructor": "田静", "instructorTag": "考研英语语法主讲",
        "durationMin": 24, "difficulty": "基础", "rating": 9.8, "learners": 22100,
        "tags": ["长难句", "定语从句", "非谓语动词"],
        "description": "长难句不是单词的堆砌，而是有层次的结构。本课教你三步找主干：先找谓语、再切分从句与非谓语、最后按中文习惯重组，配套考研真题长句演练。",
        "bilibiliUrl": "https://search.bilibili.com/all?keyword=%E7%94%B0%E9%9D%99%20%E9%95%BF%E9%9A%BE%E5%8F%A5%20%E8%AF%AD%E6%B3%95",
        "scenes": [
            {"kicker": "01 / 找主干", "title": "先找谓语，再找主语和宾语", "narration": "一个句子只有一个主句。先把从句和非谓语动词括起来，剩下的谓语对应的就是主句的主干。",
             "bullets": ["谓语动词的标志：时态变化、情态动词、三单、过去式", "从句引导词：that、which、who、when、because、although 等", "非谓语：to do、doing、done，不能单独作谓语", "把从句与非谓语括号化后，主干自然浮现"],
             "tip": "先数谓语个数：有几个谓语，就有几个分句", "duration": 360},
            {"kicker": "02 / 从句", "title": "定语从句与名词性从句", "narration": "定语从句修饰前面的名词，翻译时通常前置；名词性从句在句中作主语、宾语、表语或同位语，按成分翻译。",
             "bullets": ["定语从句：找先行词，判断关系词在从句中作什么成分", "非限制性定语从句用逗号隔开，常表补充说明或结果", "名词性从句：that 不作成分，what 作成分，whether/if 表“是否”", "同位语从句解释抽象名词的内容，that 不作成分"],
             "tip": "which 引导定语从句时，先行词通常是物或整句话", "duration": 420},
            {"kicker": "03 / 非谓语", "title": "doing、done 与 to do 的逻辑", "narration": "非谓语是长难句的“压缩包”。判断主动/被动、进行/完成、目的/将来，就能准确理解它的意思。",
             "bullets": ["doing：主动、进行；done：被动、完成；to do：目的、将来", "Having done 表示动作发生在主句谓语之前", "非谓语作状语时，其逻辑主语通常与主句主语一致", "独立主格：非谓语有自己独立的逻辑主语"],
             "tip": "看到句首的 doing/done，先问：谁在做这个动作？", "duration": 440},
            {"kicker": "04 / 翻译重组", "title": "拆完还要会组装", "narration": "理解结构只是第一步。翻译时要按中文习惯调整语序：定语前置、状语提前、长句拆成短句。",
             "bullets": ["英文后置定语长，中文常前置或用“的”字结构", "英文被动多，中文可转为主动或无主句", "长句可拆成 2—3 个短句，用代词或连词衔接", "先直译主干，再逐层补修饰成分，最后通读调整"],
             "tip": "翻译不是逐词对应，先准确再通顺", "duration": 340}
        ],
        "quiz": [
            {"id": "v-eng-02-q1", "type": "single", "stem": "The idea that remote work inevitably weakens company culture is not supported by the evidence. 该句的主干是（ ）。", "options": ["The idea is not supported by the evidence.", "Remote work inevitably weakens company culture.", "The idea that remote work weakens culture.", "Evidence supports remote work."], "answer": "A",
             "explanation": {"answer": "A", "approach": "先找谓语：is not supported 是主句谓语；that 引导同位语从句解释 idea，不是主干。", "process": "主语 The idea，谓语 is not supported，状语 by the evidence。that 从句是同位语从句，解释 idea 的具体内容。因此主干为 A。", "pitfalls": "把同位语从句误当主干而选 B；同位语从句只是解释 idea 的内容。"}},
            {"id": "v-eng-02-q2", "type": "single", "stem": "Having finished the report, she turned off the computer and left the office. 句中 Having finished 表示的动作（ ）。", "options": ["与主句动作同时发生", "发生在主句动作之前", "发生在主句动作之后", "由主句主语被动承受"], "answer": "B",
             "explanation": {"answer": "B", "approach": "Having done 是现在分词的完成式，表示该动作先于主句谓语发生，且与逻辑主语是主动关系。", "process": "逻辑主语 she 主动完成报告，然后才关电脑离开，因此 Having finished 发生在 turned off / left 之前。", "pitfalls": "把 Having finished 当作与主句同时发生；同时发生用 finishing。"}},
            {"id": "v-eng-02-q3", "type": "single", "stem": "Which of the following is the best translation of \"The policy, which was introduced to reduce costs, ended up raising prices for ordinary consumers\"?", "options": ["这项旨在降低成本的政策最终却推高了普通消费者的价格。", "这项政策最终降低了成本，却提高了普通消费者的价格。", "为了降低成本，普通消费者最终推高了价格。", "这项政策提高了普通消费者的价格，因此降低了成本。"], "answer": "A",
             "explanation": {"answer": "A", "approach": "主干：The policy ended up raising prices for ordinary consumers；非限制性定语从句 which was introduced to reduce costs 补充说明政策初衷。", "process": "政策初衷是降低成本（定语从句），结果却推高了普通消费者的价格（主干）。A 准确表达“初衷—结果”的转折。", "pitfalls": "B 把定语从句的目的说成结果；C 主语错位；D 因果颠倒。"}}
        ]
    },
    {
        "id": "v-eng-03", "subject": "english", "subSubject": "writing",
        "title": "英语二写作 · 小作文书信框架与高频句型",
        "instructor": "石雷鹏", "instructorTag": "考研英语写作主讲",
        "durationMin": 22, "difficulty": "基础", "rating": 9.7, "learners": 17800,
        "tags": ["小作文", "书信", "模板"],
        "description": "小作文 10 分，是英语二最确定的提分项。本课把建议信、感谢信、道歉信、邀请信、投诉信、通知等类型压缩成「三段式 + 功能句」，背完就能写。",
        "bilibiliUrl": "https://search.bilibili.com/all?keyword=%E7%9F%B3%E9%9B%B7%E9%B9%8F%20%E5%B0%8F%E4%BD%9C%E6%96%87%20%E8%8B%B1%E8%AF%AD%E4%BA%8C",
        "scenes": [
            {"kicker": "01 / 格式与结构", "title": "三段式：目的、展开、礼貌收尾", "narration": "小作文不需要文采，需要的是格式正确、要点齐全、语言得体。三段式是最稳妥的结构。",
             "bullets": ["称呼：Dear Sir or Madam, / Dear Li Ming, 顶格写，后接逗号", "第一段：自我介绍 + 写信目的（I am writing to...）", "第二段：展开 2—3 个要点，用 First / Besides / Finally 衔接", "第三段：表达感谢/期待回复；落款 Yours sincerely, / Li Ming"],
             "tip": "字数 100 词左右，卷面整洁，不要涂改", "duration": 320},
            {"kicker": "02 / 八类书信", "title": "按功能分类，而不是按题目背", "narration": "把书信按功能分为建议、感谢、道歉、邀请、投诉、咨询、申请、推荐八类，每类准备 2—3 个功能句即可迁移。",
             "bullets": ["建议信：I would like to offer some suggestions regarding...", "感谢信：I am writing to express my sincere gratitude for...", "道歉信：I sincerely apologize for any inconvenience caused.", "邀请信：On behalf of..., I would be honored to invite you to..."],
             "tip": "同一功能句可以服务多类书信，减少记忆负担", "duration": 420},
            {"kicker": "03 / 高频句型", "title": "开头、展开与结尾的功能句", "narration": "考场上最怕卡在第一句。把开头、展开、结尾的句型背到自动化，写作就能稳定输出。",
             "bullets": ["开头：I am writing to inform you of / invite you to / complain about...", "展开：It would be advisable if you could... / What matters most is that...", "结尾：I would appreciate it if you could take my suggestions into consideration.", "落款：Yours sincerely, 换行写 Li Ming（题目给定名字）"],
             "tip": "不要写真实姓名，严格按题目要求的署名", "duration": 380},
            {"kicker": "04 / 避坑指南", "title": "格式与语言常见错误", "narration": "小作文的扣分点很集中：格式错误、要点遗漏、语气不得体、语法错误扎堆。",
             "bullets": ["称呼后必须用逗号，不能用冒号", "落款 Yours sincerely 后逗号，署名另起一行", "投诉信语气坚定但礼貌，避免辱骂和感叹号堆砌", "检查时态、主谓一致、单复数与拼写"],
             "tip": "考前至少完整默写 8 篇不同题型的小作文", "duration": 260}
        ],
        "quiz": [
            {"id": "v-eng-03-q1", "type": "single", "stem": "You are asked to write a letter to your university library suggesting improvements to its services. Which opening is most appropriate?", "options": ["I am writing to offer several suggestions regarding the services of our university library.", "I want to complain that your library is terrible.", "I am writing to apply for a job in the library.", "Thank you for your letter, and I will reply soon."], "answer": "A",
             "explanation": {"answer": "A", "approach": "建议信开头要直接点明写信目的，语气礼貌、正式。", "process": "A 使用 I am writing to offer several suggestions regarding...，目的明确、得体。B 语气过激且不礼貌；C 是申请信；D 是回信，均不符合建议信语境。", "pitfalls": "把建议信写成投诉信；开头绕圈子，没有直接说明写信目的。"}},
            {"id": "v-eng-03-q2", "type": "single", "stem": "关于英语小作文书信的格式，下列做法正确的是（ ）。", "options": ["称呼 Dear Sir or Madam 后使用冒号", "落款 Yours sincerely 后使用逗号，署名另起一行", "署名使用自己的真实姓名", "正文第一段必须写满 80 词"], "answer": "B",
             "explanation": {"answer": "B", "approach": "英文书信格式：称呼顶格加逗号；落款 Yours sincerely 加逗号；署名另起一行，使用题目指定名字。", "process": "B 符合规范。A 错在称呼后用逗号；C 错在不能写真实姓名；D 错在第一段只需点明目的，无需写满 80 词。", "pitfalls": "受中文书信影响在称呼后加冒号；落款与署名写在同一行。"}},
            {"id": "v-eng-03-q3", "type": "single", "stem": "Which sentence is most suitable for ending a letter of complaint?", "options": ["I would appreciate it if you could look into this matter and take prompt action.", "I will never shop here again and I will tell everyone.", "Thank you for your kind invitation.", "Please find my resume attached for your reference."], "answer": "A",
             "explanation": {"answer": "A", "approach": "投诉信结尾应表达希望问题得到处理，语气坚定但礼貌、正式。", "process": "A 用 I would appreciate it if you could... 礼貌地要求对方调查并采取行动，符合投诉信结尾功能。B 情绪化且威胁；C 是感谢邀请；D 是求职信。", "pitfalls": "把投诉信写成情绪宣泄；结尾缺少明确的诉求。"}}
        ]
    },
    {
        "id": "v-pol-01", "subject": "politics", "subSubject": "marxism",
        "title": "马原 · 唯物辩证法：两大特征、三大规律与五对范畴",
        "instructor": "徐涛", "instructorTag": "考研政治马原主讲",
        "durationMin": 26, "difficulty": "基础", "rating": 9.8, "learners": 20700,
        "tags": ["唯物辩证法", "对立统一", "量变质变"],
        "description": "马原是政治中最需要理解的部分。本课用一张图串起唯物辩证法的两大特征、三大规律与五对范畴，并讲清选择题最爱考的古语与原理对应。",
        "bilibiliUrl": "https://search.bilibili.com/all?keyword=%E5%BE%90%E6%B6%9B%20%E5%94%AF%E7%89%A9%E8%BE%A8%E8%AF%81%E6%B3%95",
        "scenes": [
            {"kicker": "01 / 两大特征", "title": "联系与发展：辩证法的总观点", "narration": "世界是普遍联系和永恒发展的。联系具有客观性、普遍性、多样性、条件性；发展是前进上升的运动，实质是新事物产生、旧事物灭亡。",
             "bullets": ["联系的特征：客观性、普遍性、多样性、条件性", "整体与部分：整体统率部分，部分影响整体，关键部分可对整体起决定作用", "发展的实质：新事物的产生和旧事物的灭亡", "新事物不等于新出现的事物，而是符合历史前进方向的事物"],
             "tip": "“部分决定整体”只在“关键部分”且条件具备时成立", "duration": 380},
            {"kicker": "02 / 三大规律", "title": "对立统一、量变质变、否定之否定", "narration": "三大规律是辩证法的骨架。对立统一规律是实质和核心，量变质变揭示发展的状态，否定之否定揭示发展的方向和道路。",
             "bullets": ["对立统一：同一性与斗争性；矛盾是事物发展的源泉和动力", "量变质变：量变是质变的必要准备，质变是量变的必然结果，二者相互渗透", "否定之否定：辩证否定是扬弃，发展是前进性与曲折性的统一", "内因是事物发展的根据，外因是条件，外因通过内因起作用"],
             "tip": "看到“度”“循序渐进”“水滴石穿”想量变质变；看到“既…又…”“相反相成”想对立统一", "duration": 480},
            {"kicker": "03 / 五对范畴", "title": "原因结果、必然偶然、可能现实、现象本质、内容形式", "narration": "五对范畴是选择题的高频出题点。核心是理解每对范畴的辩证关系，并能识别古语、成语背后的哲学寓意。",
             "bullets": ["原因与结果：引起与被引起，相互依存、相互转化", "必然与偶然：必然寓于偶然之中，偶然背后隐藏着必然", "可能与现实：区分现实可能性与抽象可能性", "现象与本质：现象是外部表现，本质是内在联系；假象也是本质的表现", "内容与形式：内容决定形式，形式反作用于内容"],
             "tip": "“假象”不是主观错觉，而是客观存在的、歪曲表现本质的现象", "duration": 440},
            {"kicker": "04 / 易错点", "title": "选择题最爱设的四个陷阱", "narration": "马原选择题的陷阱通常很隐蔽：偷换“决定”与“影响”、混淆“普遍性”与“特殊性”、把“扬弃”说成“全盘否定”。",
             "bullets": ["矛盾的普遍性寓于特殊性之中，不是特殊性寓于普遍性之中", "主要矛盾决定事物发展进程，次要矛盾也会影响", "辩证否定是既克服又保留，不是全盘肯定或全盘否定", "意识具有能动作用，但不能决定物质、不能创造规律"],
             "tip": "看到“决定”“创造”“消灭规律”等词，先警惕唯心主义倾向", "duration": 300}
        ],
        "quiz": [
            {"id": "v-pol-01-q1", "type": "single", "stem": "“事物发展的根本原因，不是在事物的外部而是在事物的内部。”这一观点体现的哲学原理是（ ）。", "options": ["内因是事物发展的根据，外因通过内因起作用", "外因是事物发展的根本动力", "矛盾的特殊性决定事物的性质", "意识对物质具有决定作用"], "answer": "A",
             "explanation": {"answer": "A", "approach": "题干强调“根本原因在内部”，对应内外因辩证关系原理。", "process": "唯物辩证法认为，内因是事物发展的根据和第一位原因，外因是条件，外因通过内因起作用。因此选 A。", "pitfalls": "B 颠倒内外因地位；D 是唯心主义观点，均错误。"}},
            {"id": "v-pol-01-q2", "type": "single", "stem": "“水滴石穿”“不积跬步，无以至千里”共同体现的辩证法原理是（ ）。", "options": ["对立统一规律", "量变与质变的辩证关系", "否定之否定规律", "现象与本质的辩证关系"], "answer": "B",
             "explanation": {"answer": "B", "approach": "水滴石穿、积跬步至千里都强调持续的量变积累最终引起质变。", "process": "量变是质变的必要准备，质变是量变的必然结果。题干中的“滴”“积”是量变，“石穿”“至千里”是质变，故选 B。", "pitfalls": "误选 A；若题干强调“快与慢”“进与退”的相互依存，才更贴近对立统一。"}},
            {"id": "v-pol-01-q3", "type": "single", "stem": "关于矛盾的普遍性与特殊性的关系，下列说法正确的是（ ）。", "options": ["特殊性寓于普遍性之中，普遍性包含特殊性", "普遍性寓于特殊性之中，并通过特殊性表现出来", "普遍性与特殊性是相互孤立的", "特殊性就是普遍性"], "answer": "B",
             "explanation": {"answer": "B", "approach": "矛盾的普遍性是共性，特殊性是个性。共性不能脱离个性而存在，只能寓于个性之中。", "process": "普遍性寓于特殊性之中，并通过特殊性表现出来；特殊性也离不开普遍性。B 正确，A 把关系说反，C、D 错误。", "pitfalls": "A 是高频干扰项，把“寓于”的方向写反了。"}}
        ]
    },
    {
        "id": "v-pol-02", "subject": "politics", "subSubject": "marxism",
        "title": "马原 · 政治经济学：剩余价值与资本有机构成",
        "instructor": "徐涛", "instructorTag": "考研政治马原主讲",
        "durationMin": 22, "difficulty": "中等", "rating": 9.6, "learners": 14300,
        "tags": ["剩余价值", "不变资本", "资本有机构成"],
        "description": "政治经济学是马原中最像“计算题”的部分。本课从商品二因素与劳动二重性出发，讲清不变资本与可变资本的划分、剩余价值率的计算、绝对与相对剩余价值，以及资本有机构成。",
        "bilibiliUrl": "https://search.bilibili.com/all?keyword=%E5%BE%90%E6%B6%9B%20%E5%89%A9%E4%BD%99%E4%BB%B7%E5%80%BC%20%E6%94%BF%E6%B2%BB%E7%BB%8F%E6%B5%8E%E5%AD%A6",
        "scenes": [
            {"kicker": "01 / 商品与劳动", "title": "商品二因素与劳动二重性", "narration": "商品具有使用价值和价值二因素，生产商品的劳动具有具体劳动和抽象劳动二重性。具体劳动创造使用价值，抽象劳动形成价值。",
             "bullets": ["使用价值：商品能满足人们某种需要的属性，是自然属性", "价值：凝结在商品中的无差别的一般人类劳动，是社会属性", "具体劳动创造使用价值，抽象劳动形成价值", "劳动二重性理论是理解马克思主义政治经济学的枢纽"],
             "tip": "使用价值是价值的物质承担者，二者对立统一", "duration": 340},
            {"kicker": "02 / 不变与可变资本", "title": "c 与 v：谁带来了剩余价值", "narration": "资本家投入的资本分为不变资本 c 和可变资本 v。不变资本转移旧价值，可变资本购买劳动力，是剩余价值的唯一源泉。",
             "formula": "商品价值 W = c + v + m；剩余价值率 m' = m / v",
             "bullets": ["不变资本 c：厂房、机器、原材料等，价值转移到新产品中", "可变资本 v：用于购买劳动力，能带来价值增殖", "剩余价值 m 是雇佣工人剩余劳动的凝结，被资本家无偿占有", "剩余价值率 m' = m/v = 剩余劳动时间/必要劳动时间"],
             "tip": "区分“不变/可变资本”的依据是资本在剩余价值生产中的作用，不是物的形态", "duration": 460},
            {"kicker": "03 / 剩余价值生产", "title": "绝对、相对与超额剩余价值", "narration": "绝对剩余价值靠延长工作日，相对剩余价值靠提高社会劳动生产率、缩短必要劳动时间；超额剩余价值是个别企业率先提高效率获得的。",
             "bullets": ["绝对剩余价值：必要劳动时间不变，延长工作日", "相对剩余价值：工作日长度不变，缩短必要劳动时间", "超额剩余价值：个别企业商品个别价值低于社会价值", "相对剩余价值是各企业追逐超额剩余价值的结果"],
             "tip": "相对剩余价值以全社会劳动生产率提高为前提；超额剩余价值是个别企业现象", "duration": 420},
            {"kicker": "04 / 资本积累", "title": "资本有机构成与相对过剩人口", "narration": "资本有机构成用 c:v 表示。它提高意味着不变资本比重上升、可变资本比重下降，从而形成相对过剩人口。",
             "formula": "资本有机构成 = c : v",
             "bullets": ["资本技术构成：生产资料数量与劳动力数量之比", "资本价值构成：不变资本与可变资本之比", "资本有机构成：由技术构成决定并反映技术构成变化的价值构成", "资本有机构成提高 → 可变资本比重下降 → 相对过剩人口"],
             "tip": "资本有机构成提高不等于利润率提高；通常会导致平均利润率下降", "duration": 380}
        ],
        "quiz": [
            {"id": "v-pol-02-q1", "type": "single", "stem": "某工人工作日为 8 小时，其中必要劳动时间为 4 小时，剩余劳动时间为 4 小时，则剩余价值率为（ ）。", "options": ["50%", "100%", "200%", "25%"], "answer": "B",
             "explanation": {"answer": "B", "approach": "剩余价值率 m' = 剩余劳动时间 / 必要劳动时间，也等于 m/v。", "process": "m' = 4 / 4 = 100%。", "pitfalls": "误用剩余劳动时间 / 工作日总长度 = 4/8 = 50%；剩余价值率的分母是必要劳动时间（即可变资本）。"}},
            {"id": "v-pol-02-q2", "type": "single", "stem": "在必要劳动时间不变的条件下，通过延长工作日长度而生产的剩余价值是（ ）。", "options": ["绝对剩余价值", "相对剩余价值", "超额剩余价值", "平均利润"], "answer": "A",
             "explanation": {"answer": "A", "approach": "绝对剩余价值依靠延长工作日或提高劳动强度；相对剩余价值依靠缩短必要劳动时间。", "process": "题干明确“必要劳动时间不变，延长工作日”，符合绝对剩余价值的定义。", "pitfalls": "混淆绝对剩余价值与相对剩余价值的前提条件；超额剩余价值是个别企业率先提高劳动生产率获得的。"}},
            {"id": "v-pol-02-q3", "type": "single", "stem": "资本有机构成提高意味着（ ）。", "options": ["不变资本在总资本中的比重上升，可变资本比重下降", "可变资本在总资本中的比重上升", "剩余价值率必然下降", "资本对劳动力的需求同比例增加"], "answer": "A",
             "explanation": {"answer": "A", "approach": "资本有机构成用 c:v 表示，其提高即 c 相对 v 增大。", "process": "资本有机构成提高表现为不变资本比重上升、可变资本比重下降，导致相对过剩人口形成。剩余价值率不一定下降，资本对劳动力需求也不一定同比例增加。", "pitfalls": "把资本有机构成提高与剩余价值率下降混为一谈；二者没有必然同向关系。"}}
        ]
    },
    {
        "id": "v-pol-03", "subject": "politics", "subSubject": "history",
        "title": "史纲 · 一条时间轴串起 1840—1949",
        "instructor": "陆寓丰（腿姐）", "instructorTag": "考研政治冲刺主讲",
        "durationMin": 20, "difficulty": "基础", "rating": 9.7, "learners": 16600,
        "tags": ["史纲", "时间轴", "重要会议"],
        "description": "史纲不是死记硬背。用一条时间轴串起旧民主主义革命、新民主主义革命、抗日战争与解放战争，标注关键节点与重要会议，帮你建立清晰的历史坐标。",
        "bilibiliUrl": "https://search.bilibili.com/all?keyword=%E8%85%BF%E5%A7%90%20%E5%8F%B2%E7%BA%B2%20%E6%97%B6%E9%97%B4%E8%BD%B4",
        "scenes": [
            {"kicker": "01 / 1840—1919", "title": "旧民主主义革命：探索与失败", "narration": "从鸦片战争到五四运动，中国逐步沦为半殖民地半封建社会。太平天国、洋务运动、戊戌变法、辛亥革命依次登场，却都未能改变中国的命运。",
             "bullets": ["1840 鸦片战争：中国近代史的起点，社会性质开始变为半殖民地半封建", "洋务运动：学习西方器物，甲午战败宣告破产", "戊戌变法：资产阶级维新派的改良尝试", "1911 辛亥革命：推翻帝制，但没有完成反帝反封建任务"],
             "tip": "旧民主主义革命由资产阶级领导，新民主主义革命由无产阶级领导", "duration": 360},
            {"kicker": "02 / 1919—1937", "title": "新民主主义革命的开端与道路探索", "narration": "五四运动是新民主主义革命的开端；1921 年中国共产党成立，中国革命有了坚强领导核心。此后经历国民革命、土地革命与长征。",
             "bullets": ["1919 五四运动：新民主主义革命的开端，无产阶级登上政治舞台", "1921 中共一大：中国共产党成立", "1927 八七会议：确定土地革命和武装反抗国民党反动派的总方针", "1935 遵义会议：生死攸关的转折点，确立毛泽东在党中央和红军的领导地位"],
             "tip": "遵义会议是中国共产党第一次独立自主地解决中国革命实际问题的会议", "duration": 400},
            {"kicker": "03 / 1937—1949", "title": "抗日战争与解放战争", "narration": "抗日战争是近代以来中国人民反抗外敌入侵第一次取得完全胜利的民族解放战争；解放战争推翻国民党反动统治，建立新中国。",
             "bullets": ["1937 七七事变：全民族抗战开始", "1945 中共七大：确立毛泽东思想为党的指导思想", "1949 中共七届二中全会：工作重心由乡村转移到城市", "1949 新中国成立：新民主主义革命取得基本胜利"],
             "tip": "注意区分“全民族抗战开始”（七七事变）与“局部抗战开始”（九一八事变）", "duration": 380},
            {"kicker": "04 / 易混点", "title": "选择题最爱考的时间与会议", "narration": "史纲选择题的关键是时间、会议、内容的准确对应。把易混点成对记忆，效果最好。",
             "bullets": ["中共一大（1921，建党）vs 中共二大（1922，提出反帝反封建民主革命纲领）", "八七会议（1927，土地革命方针）vs 古田会议（1929，思想建党、政治建军）", "遵义会议（1935，转折点）vs 瓦窑堡会议（1935，抗日民族统一战线）", "中共七大（1945，毛泽东思想写入党章）vs 七届二中全会（1949，工作重心转移）"],
             "tip": "把会议按时间顺序默写三遍，比零散背诵更牢", "duration": 320}
        ],
        "quiz": [
            {"id": "v-pol-03-q1", "type": "single", "stem": "中国近代史的起点是（ ）。", "options": ["1840 年鸦片战争", "1894 年甲午中日战争", "1911 年辛亥革命", "1919 年五四运动"], "answer": "A",
             "explanation": {"answer": "A", "approach": "近代史起点对应中国社会性质开始发生根本变化的标志性事件。", "process": "1840 年鸦片战争后，中国开始沦为半殖民地半封建社会，标志着中国近代史的开端。", "pitfalls": "五四运动（1919）是新民主主义革命的开端，不是近代史起点；甲午战争大大加深了民族危机，但不是起点。"}},
            {"id": "v-pol-03-q2", "type": "single", "stem": "标志着中国新民主主义革命开端的事件是（ ）。", "options": ["辛亥革命", "五四运动", "中国共产党成立", "南昌起义"], "answer": "B",
             "explanation": {"answer": "B", "approach": "新民主主义革命与旧民主主义革命的根本区别在于领导阶级。", "process": "1919 年五四运动中，中国无产阶级开始登上政治舞台并发挥主力军作用，标志着新民主主义革命的开端。", "pitfalls": "中国共产党成立（1921）使中国革命有了坚强领导核心，但新民主主义革命的开端是五四运动。"}},
            {"id": "v-pol-03-q3", "type": "single", "stem": "中国共产党历史上第一次独立自主地解决中国革命实际问题的会议是（ ）。", "options": ["八七会议", "古田会议", "遵义会议", "中共七大"], "answer": "C",
             "explanation": {"answer": "C", "approach": "抓住关键词“第一次独立自主地解决中国革命实际问题”。", "process": "1935 年遵义会议集中解决了当时具有决定意义的军事问题和组织问题，确立了毛泽东在党中央和红军的领导地位，是党的历史上生死攸关的转折点。", "pitfalls": "八七会议确定了土地革命和武装反抗国民党反动派的总方针；古田会议确立思想建党、政治建军原则；中共七大确立毛泽东思想为党的指导思想。"}}
        ]
    }
]
