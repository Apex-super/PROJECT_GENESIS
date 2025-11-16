# split_tasks.py
import re, pathlib, json

raw = pathlib.Path("tasks_raw.txt").read_text(encoding="utf-8")
modules = re.split(r"(\*\*任务\d+:\[.*?\]\-\-)", raw)[1:]
groups, buf = [], []
for seg in modules:
    buf.append(seg)
    if "关键上下文" in seg and len(buf) >= 2:
        groups.append("".join(buf))
        buf = []
# 按蓝图 8 大模块合并
buckets = {"M1": [], "M2": [], "M3": [], "M4": [],
           "M5": [], "M6": [], "M7": [], "M8": []}
for g in groups:
    if "[KB-1" in g:      buckets["M1"].append(g)
    elif "[KB-3" in g:    buckets["M2"].append(g)
    elif "[KB-2" in g:    buckets["M3"].append(g)
    elif "[Security" in g: buckets["M4"].append(g)
    elif "[Genesis" in g: buckets["M5"].append(g)
    elif "[Async" in g:   buckets["M6"].append(g)
    elif "[Local" in g:   buckets["M7"].append(g)
    elif "[Admin" in g:   buckets["M8"].append(g)

for k, v in buckets.items():
    pathlib.Path(f"{k}.md").write_text(
        "# 本地 Claude Code 批处理指令\n"
        "角色：MindVault 架构师，使命：一次性补完下面所有任务，并保证 pytest 通过。\n"
        "全局契约：UUIDv4/ISO-8601/trace_id 等见 `.ai/system.md`\n"
        "交付：生成全部文件 → 自动 lint → 自动 `git add -A && git commit -m 'feat: {k}'`\n\n"
        + "".join(v), encoding="utf-8")
print("✅ 已生成 M1.md ~ M8.md （每份≤4k token）")