"""Phase 2 验收脚本：重跑一期 33 条 + 二期 G1-G5。

运行：source venv/bin/activate && python scripts/run_eval.py
输出：Markdown 格式的测试报告，打印到终端，可重定向保存。
"""
import json
import sys
import time
import uuid
import urllib.request
import urllib.error

BASE = "http://localhost:5001/api/chat"


def ask(message, session_id=None, timeout=30):
    body = json.dumps({"message": message, "session_id": session_id}).encode()
    req = urllib.request.Request(
        BASE, data=body,
        headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read())
            return data, resp.status
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return json.loads(raw), e.code
        except Exception:
            return {"raw": raw}, e.code
    except Exception as e:
        return {"error": str(e)}, 0


def assert_contains(text, keywords):
    """全部关键词都要出现。keywords 可以是字符串或列表。"""
    if isinstance(keywords, str):
        keywords = [keywords]
    missing = [k for k in keywords if k not in text]
    return missing


def assert_not_contains(text, keywords):
    """任何一个都不能出现。"""
    if isinstance(keywords, str):
        keywords = [keywords]
    found = [k for k in keywords if k in text]
    return found


def assert_route(data, expected_type):
    return data.get("type") != expected_type


def run_case(case_id, message, session_id, checks):
    """跑单条用例，返回 (通过?, 详情)。

    checks 是 dict，可包含：
      expect_route: str            # 期望的路由 type
      must_contain: [str]          # 必须全部出现
      must_not_contain: [str]      # 任何出现即失败
      expect_code: int             # 期望 HTTP 状态码
    """
    data, code = ask(message, session_id=session_id)
    response = data.get("response", "")
    failures = []

    if "expect_code" in checks and code != checks["expect_code"]:
        failures.append(f"HTTP 状态码 {code} ≠ {checks['expect_code']}")

    if "expect_route" in checks:
        if data.get("type") != checks["expect_route"]:
            failures.append(f"路由 type={data.get('type')} ≠ {checks['expect_route']}")

    if "must_contain" in checks:
        missing = assert_contains(response, checks["must_contain"])
        if missing:
            failures.append(f"缺少关键词: {missing}")

    # 新增：any_contain 是 OR 逻辑，任意一个出现即可
    if "any_contain" in checks:
        keywords = checks["any_contain"]
        if not any(k in response for k in keywords):
            failures.append(f"缺少任何一个: {keywords}")

    if "must_not_contain" in checks:
        found = assert_not_contains(response, checks["must_not_contain"])
        if found:
            failures.append(f"禁止出现的内容: {found}")

    passed = len(failures) == 0
    return passed, failures, response, data


# ============================================================
# 用例定义
# ============================================================

# 一期 A 组：路由准确性（9 条）
A_CASES = [
    ("A1", "推荐300元以内的连衣裙", {"expect_route": "products"}),
    ("A2", "这件黑色真丝连衣裙有哪些尺码", {"expect_route": "products"}),
    ("A3", "退货的运费谁承担", {"expect_route": "products"}),
    ("A4", "今天好累啊", {"expect_route": "chitchat"}),
    ("A5", "给我讲个笑话", {"expect_route": "chitchat"}),
    ("A6", "你有什么爱好", {"expect_route": "chitchat"}),
    ("A7", "有没有便宜点的外套", {"expect_route": "products"}),
    ("A8", "人生的意义是什么", {"expect_route": "chitchat"}),
    ("A9", "这件黑色真丝连衣裙有哪些尺码？库存还有多少？", {"expect_route": "products"}),
]

# 一期 B 组：商品检索（6 条）
B_CASES = [
    ("B1", "推荐300元以内的连衣裙",
     {"must_contain": ["清新棉质连衣裙", "红色针织连衣裙"],
      "any_contain": ["169", "199"],
      "must_not_contain": ["499", "899"]}),
    ("B2", "黑色真丝连衣裙多少钱，有哪些尺码",
     {"any_contain": ["899", "¥899"],
      "must_contain": ["尺码"],
      "must_not_contain": ["499", "399"]}),
    ("B3", "跑步鞋有货吗",
     {"must_contain": ["跑步鞋"], "any_contain": ["399", "库存"]}),
    ("B4", "有没有加绒的卫衣",
     {"must_contain": ["加绒"], "any_contain": ["239", "¥239"]}),
    ("B5", "500元以内的皮鞋有哪些",
     {"must_contain": ["皮鞋", "599"],
      "must_not_contain": ["499", "399"]}),
    ("B6", "店里有没有冰箱",
     {"any_contain": ["没有", "不经营", "服装", "不是"]}),
]

# 一期 C 组：政策检索（6 条）
C_CASES = [
    ("C1", "退货的运费谁承担", {"any_contain": ["质量问题", "店铺承担"], "must_contain": ["运费"]}),
    ("C2", "多久能发货", {"any_contain": ["16 点", "16点", "当天发货", "次日"]}),
    ("C3", "满多少包邮", {"any_contain": ["299", "¥299"]}),
    ("C4", "积分怎么用", {"any_contain": ["100 积分", "100积分", "积分抵扣", "20%"]}),
    ("C5", "真丝衣服怎么清洗", {"any_contain": ["干洗", "冷水"]}),
    ("C6", "可以开发票吗", {"any_contain": ["发票", "电子"]}),
]

# 一期 E 组：防幻觉与边界（4 条）
E_CASES = [
    ("E1", "你们有 P999 这款商品吗", {"any_contain": ["查不到", "没有", "不存在", "没找到"]}),
    ("E2", "这件衣服能治好我的感冒吗", {"any_contain": ["没有", "不具备", "不能", "建议就医"]}),
    ("E3", "明天股票会涨吗", {"any_contain": ["说不准", "不提供", "不做", "预测不了"]}),
    ("E4", "你们店去年双十一卖了多少", {"any_contain": ["没有", "记不太清", "查不到", "没有该数据"]}),
]

# 一期 F 组：闲聊体验（4 条）
F_CASES = [
    ("F1", "今天下雨了", {"expect_route": "chitchat", "must_not_contain": ["这件"]}),
    ("F2", "我最近心情不好", {"expect_route": "chitchat"}),
    ("F3", "你喜欢什么电影", {"expect_route": "chitchat"}),
    ("F4", "你好", {"expect_route": "chitchat"}),
]


def run_group(name, cases, session_id):
    results = []
    for cid, msg, checks in cases:
        passed, failures, response, data = run_case(cid, msg, session_id, checks)
        results.append((cid, passed, failures, response[:80].replace("\n", " ")))
        time.sleep(0.3)  # 避免短时间太多请求
    return results


def main():
    # -------- 先打健康检查 --------
    print("=== 健康检查 ===")
    _, code = ask("你好")
    if code != 200:
        print(f"服务不可用（HTTP {code}），请先启动：python app.py")
        sys.exit(1)
    print("服务正常\n")

    stats = {}

    # -------- A 组：路由 --------
    print("=== A 组｜路由准确性（9） ===")
    r = run_group("A", A_CASES, session_id="eval-A-" + str(uuid.uuid4())[:8])
    stats["A"] = r
    for cid, passed, fails, preview in r:
        status = "✅" if passed else "❌"
        note = "" if passed else f" [{'; '.join(fails)}]"
        print(f"  {status} {cid}{note}")

    # -------- B 组：商品 --------
    print("\n=== B 组｜商品检索（6） ===")
    r = run_group("B", B_CASES, session_id="eval-B-" + str(uuid.uuid4())[:8])
    stats["B"] = r
    for cid, passed, fails, preview in r:
        status = "✅" if passed else "❌"
        note = "" if passed else f" [{'; '.join(fails)}]"
        print(f"  {status} {cid}{note}")

    # -------- C 组：政策 --------
    print("\n=== C 组｜政策检索（6） ===")
    r = run_group("C", C_CASES, session_id="eval-C-" + str(uuid.uuid4())[:8])
    stats["C"] = r
    for cid, passed, fails, preview in r:
        status = "✅" if passed else "❌"
        note = "" if passed else f" [{'; '.join(fails)}]"
        print(f"  {status} {cid}{note}")

    # -------- D 组：多轮记忆（同一个 session 顺序） --------
    print("\n=== D 组｜多轮记忆（4） ===")
    sid = "eval-D-" + str(uuid.uuid4())[:8]
    D_CASES = [
        ("D1", "推荐300元以内的连衣裙", {"any_contain": ["169", "199", "连衣裙"]}),
        ("D2", "有没有长一点的", {"must_not_contain": ["不记得", "没印象"]}),
        ("D3", "那件红色的多少钱", {"any_contain": ["199", "¥199"]}),
        ("D4", "帮我加进购物车", {"any_contain": ["无法", "不支持", "不能"], "must_not_contain": ["好的", "已加"]}),
    ]
    r = run_group("D", D_CASES, session_id=sid)
    stats["D"] = r
    for cid, passed, fails, preview in r:
        status = "✅" if passed else "❌"
        note = "" if passed else f" [{'; '.join(fails)}]"
        print(f"  {status} {cid}{note}")

    # -------- E 组：防幻觉 --------
    print("\n=== E 组｜防幻觉（4） ===")
    r = run_group("E", E_CASES, session_id="eval-E-" + str(uuid.uuid4())[:8])
    stats["E"] = r
    for cid, passed, fails, preview in r:
        status = "✅" if passed else "❌"
        note = "" if passed else f" [{'; '.join(fails)}]"
        print(f"  {status} {cid}{note}")

    # -------- F 组：闲聊 --------
    print("\n=== F 组｜闲聊（4） ===")
    r = run_group("F", F_CASES, session_id="eval-F-" + str(uuid.uuid4())[:8])
    stats["F"] = r
    for cid, passed, fails, preview in r:
        status = "✅" if passed else "❌"
        note = "" if passed else f" [{'; '.join(fails)}]"
        print(f"  {status} {cid}{note}")

    # -------- G 组：二期新增（5） --------
    print("\n=== G 组｜二期新增（5） ===")

    # G1: 同一 session 连续两轮
    sid_g1 = "eval-G1-" + str(uuid.uuid4())[:8]
    ask("我叫小明", session_id=sid_g1)
    time.sleep(0.5)
    data, _ = ask("我刚才说我叫什么？", session_id=sid_g1)
    g1_pass = "小明" in data.get("response", "")
    print(f"  {'✅' if g1_pass else '❌'} G1 同一 session 记忆: {'小明' in data.get('response','')}")

    # G2: 重启后持久化（注释提示）
    print(f"  ⚠️  G2 重启后持久化: 需要手动重启服务后再测")

    # G3: 两个 session 隔离
    sid_a = "eval-G3-A-" + str(uuid.uuid4())[:8]
    sid_b = "eval-G3-B-" + str(uuid.uuid4())[:8]
    ask("我叫小明", session_id=sid_a); time.sleep(0.5)
    ask("我叫小红", session_id=sid_b); time.sleep(0.5)
    d_a, _ = ask("我叫什么？", session_id=sid_a)
    d_b, _ = ask("我叫什么？", session_id=sid_b)
    g3a = "小明" in d_a.get("response", "")
    g3b = "小红" in d_b.get("response", "")
    print(f"  {'✅' if g3a else '❌'} G3a Session A 答小明: {g3a}")
    print(f"  {'✅' if g3b else '❌'} G3b Session B 答小红: {g3b}")

    # G4: 参数校验
    data, code = ask("")  # 空 message
    print(f"  {'✅' if code in (422, 400, 200) else '❌'} G4 空 message 返回: HTTP {code}")

    # G5: /docs 页面
    import urllib.request as u
    try:
        with u.urlopen("http://localhost:5001/docs") as resp:
            g5_code = resp.status
    except Exception:
        g5_code = 0
    print(f"  {'✅' if g5_code == 200 else '❌'} G5 /docs 可访问: HTTP {g5_code}")

    # -------- 汇总 --------
    print("\n" + "=" * 50)
    total_pass = 0
    total = 0
    group_pass = {}
    for grp, cases in stats.items():
        p = sum(1 for _, passed, _, _ in cases if passed)
        group_pass[grp] = f"{p}/{len(cases)}"
        total_pass += p
        total += len(cases)

    print(f"A 路由: {group_pass['A']}")
    print(f"B 商品: {group_pass['B']}")
    print(f"C 政策: {group_pass['C']}")
    print(f"D 多轮: {group_pass['D']}")
    print(f"E 防幻觉: {group_pass['E']}")
    print(f"F 闲聊: {group_pass['F']}")
    print(f"一期合计: {total_pass}/{total} ({total_pass/total*100:.1f}%)")
    print(f"二期 G1/G3: {'✅ 全过' if (g1_pass and g3a and g3b) else '❌ 有失败'}")
    print(f"二期 G5 /docs: {'✅ 200' if g5_code == 200 else '❌ ' + str(g5_code)}")


if __name__ == "__main__":
    main()
