#!/usr/bin/env python3
import argparse
import csv
import html
import json
import mimetypes
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4
from urllib.parse import parse_qs, urlparse, unquote

from simulator import (
    DEFAULT_GAME_MODE,
    DEFAULT_POLICY,
    DEFAULT_MOLE_MODE,
    GAME_MODE_MOLE,
    GAME_MODE_SCORE,
    GAME_MODES,
    MOLE_MODE_CONFIG_FIXED,
    MOLE_MODE_CONFIG_FIXED_UNIFORM30,
    MOLE_MODES,
    MOLE_REWARD_RATE,
    build_run_seed_list,
    build_seed_pool,
    load_seed_mole_config,
    load_seed_cases,
    parse_difficulty,
    normalize_policy,
    policy_for_game_mode,
    policy_display_name,
    simulate,
)


LAST_CSV = b""
LAST_CSV_NAME = "sim_results.csv"
RUN_JOBS = {}
RUN_JOBS_LOCK = threading.Lock()
SEED_POOL_NORMAL = "normal"
SEED_POOL_DAILY = "daily366"
SEED_POOLS = {SEED_POOL_NORMAL, SEED_POOL_DAILY}
DAILY_CHALLENGE_CSV = Path(__file__).resolve().parent / "analysis" / "score_gt6_10000x3" / "daily_challenge_366.csv"
SEED_SUMMARY_CSV = Path(__file__).resolve().parent / "analysis" / "score_gt6_10000x3" / "seed_summary.csv"
SCORE_REPLAY_ACTION_SECONDS = 2.0
SEED_NOTES = {
    "B_197-V4_B_197_D10_028": "实战备注：后段容易连续遇到两个 5x1 大条，提前给长条留通道会稳很多。",
}


def build_seed_file_index(seeds_dir: Path):
    files_by_diff = {}
    all_files = []
    files_by_name = {}
    for p in seeds_dir.glob("*.jsonl"):
        diff = parse_difficulty(p.stem).upper()
        files_by_diff.setdefault(diff, []).append(p)
        all_files.append(p)
        files_by_name[p.stem] = p
        if p.stem.endswith("-export"):
            files_by_name[p.stem[:-7]] = p
    return {"all": all_files, "by_diff": files_by_diff, "by_name": files_by_name}


def read_seed_case_from_file(path: Path):
    with path.open("r", encoding="utf-8") as f:
        line = f.readline().strip()
        if not line:
            return None
        d = json.loads(line)
    return {
        "file": path.name,
        "name": d.get("case_hash", path.stem),
        "initialGrid": d.get("initial_grid", [0] * 8),
        "blockIds": [x.get("block_id") for x in d.get("block_sequence", []) if x.get("block_id")],
        "difficulty": parse_difficulty(path.stem).upper(),
    }


def load_daily_seed_names(path: Path) -> set:
    if not path.is_file():
        return set()
    names = set()
    with path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = str(row.get("seed", "")).strip()
            if name:
                names.add(name)
    return names


def canonical_seed_name_from_path(path: Path) -> str:
    stem = path.stem
    return stem[:-7] if stem.endswith("-export") else stem


def load_seed_summary_index(path: Path) -> dict:
    if not path.is_file():
        return {}
    out = {}
    with path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            seed = str(row.get("seed", "")).strip()
            if seed:
                out[seed] = row
    return out


def filter_seed_cases_by_pool(seed_cases: list, seed_pool: str, daily_seed_names: set) -> list:
    if seed_pool != SEED_POOL_DAILY:
        return list(seed_cases)
    if not daily_seed_names:
        return []
    return [case for case in seed_cases if str(case.get("name", "")).strip() in daily_seed_names]

FIELD_LABELS_ZH = {
    "seed": "种子名",
    "templateId": "模板ID",
    "difficulty": "难度",
    "level": "关卡",
    "mode": "模式",
    "score": "总分",
    "scoreFromPlacement": "放置得分",
    "scoreFromLines": "消除得分",
    "scoreFromStreakBonus": "streak加成得分",
    "peakStreak": "峰值streak",
    "stake": "下注金额",
    "returnMultiplier": "返奖倍率",
    "goalTarget": "过关目标(地鼠数)",
    "maxMolesCap": "最大奖励上限(地鼠数)",
    "moleSpawnRate": "鼹鼠覆盖率(0~1)",
    "moleMode": "覆盖率模式",
    "moleCoverage": "鼹鼠覆盖率(0~1)",
    "moleRewardRate": "单鼠奖励系数",
    "rewardPerMoleDollar": "单鼠奖励金额($)",
    "maxReward": "最大奖励金额($)",
    "maxRewardDollar": "最大奖励金额($)",
    "totalBlocksInSeed": "种子总块数",
    "blocksPlaced": "放置块数",
    "clearEvents": "消除次数",
    "rowsCleared": "消除行数",
    "colsCleared": "消除列数",
    "clearedCells": "消除格子数",
    "molesSpawned": "生成鼹鼠数",
    "molesCaptured": "捕获鼹鼠数",
    "maxAliveMoles": "场上同时未消除鼹鼠峰值",
    "maxNoMolePlaceStreak": "连续未放置带鼠块次数峰值",
    "earned": "本局收益",
    "goalReached": "是否达成Goal",
    "maxRewardReached": "是否达到最大奖励",
    "remainingTime": "剩余时间(秒/∞=-1)",
    "result": "比赛结果",
    "policy": "策略版本",
    "policyKey": "策略键",
    "rtp": "返奖率",
}

PREFERRED_FIELD_ORDER = [
    "startedAt",
    "endedAt",
    "seed",
    "templateId",
    "difficulty",
    "level",
    "mode",
    "score",
    "scoreFromPlacement",
    "scoreFromLines",
    "scoreFromStreakBonus",
    "peakStreak",
    "stake",
    "returnMultiplier",
    "goalTarget",
    "maxMolesCap",
    "moleCoverage",
    "moleSpawnRate",
    "moleMode",
    "moleRewardRate",
    "rewardPerMoleDollar",
    "maxRewardDollar",
    "maxReward",
    "totalBlocksInSeed",
    "blocksPlaced",
    "clearEvents",
    "rowsCleared",
    "colsCleared",
    "clearedCells",
    "molesSpawned",
    "molesCaptured",
    "maxAliveMoles",
    "maxNoMolePlaceStreak",
    "earned",
    "goalReached",
    "maxRewardReached",
    "remainingTime",
    "result",
    "policy",
    "policyKey",
    "rtp",
]

CONCISE_FIELDS = [
    "seed",
    "templateId",
    "difficulty",
    "mode",
    "score",
    "blocksPlaced",
    "peakStreak",
    "molesCaptured",
    "maxAliveMoles",
    "maxNoMolePlaceStreak",
    "earned",
    "remainingTime",
    "result",
]


def to_int(val: str, default: int) -> int:
    try:
        return int(val)
    except Exception:
        return default


def to_float(val: str, default: float) -> float:
    try:
        return float(val)
    except Exception:
        return default


def ordered_fields(rows, concise_report: bool = False):
    if not rows:
        return []
    if concise_report:
        keys = list(rows[0].keys())
        return [k for k in CONCISE_FIELDS if k in keys]
    keys = list(rows[0].keys())
    ordered = [k for k in PREFERRED_FIELD_ORDER if k in keys]
    ordered.extend([k for k in keys if k not in ordered])
    return ordered


def build_csv(rows, concise_report: bool = False):
    if not rows:
        return b""
    header = ordered_fields(rows, concise_report)
    zh = [FIELD_LABELS_ZH.get(k, k) for k in header]
    lines = [",".join(header), ",".join(zh)]
    money_fields = {"stake", "earned", "rewardPerMoleDollar", "maxRewardDollar", "maxReward"}
    ratio_fields = {"rtp", "moleSpawnRate", "moleCoverage", "moleRewardRate"}
    for row in rows:
        parts = []
        for k in header:
            value = row.get(k, "")
            if isinstance(value, (int, float)):
                if k in money_fields:
                    v = f"{value:.2f}"
                elif k in ratio_fields:
                    v = f"{value:.4f}".rstrip("0").rstrip(".")
                else:
                    v = str(value)
            else:
                v = str(value)
            if "," in v or '"' in v:
                v = '"' + v.replace('"', '""') + '"'
            parts.append(v)
        lines.append(",".join(parts))
    return ("\n".join(lines) + "\n").encode("utf-8")


def summarize(rows, duration_seconds: float = 0.0):
    if not rows:
        return {
            "matches": 0,
            "win_rate": 0.0,
            "rtp": 0.0,
            "stake": 0.0,
            "earned": 0.0,
            "duration_seconds": duration_seconds,
            "by_difficulty": [],
        }
    mode = str(rows[0].get("mode", GAME_MODE_MOLE))
    if mode == GAME_MODE_SCORE:
        scores = [float(r.get("score", 0.0) or 0.0) for r in rows]
        by_diff = {}
        for row in rows:
            diff = str(row.get("difficulty", "Unknown"))
            by_diff.setdefault(diff, []).append(row)
        by_difficulty = []
        for diff in sorted(by_diff.keys()):
            diff_rows = by_diff[diff]
            diff_scores = [float(r.get("score", 0.0) or 0.0) for r in diff_rows]
            diff_blocks = sum(float(r.get("blocksPlaced", 0.0) or 0.0) for r in diff_rows)
            by_difficulty.append(
                {
                    "difficulty": diff,
                    "matches": len(diff_rows),
                    "win_rate": 0.0,
                    "rtp": 0.0,
                    "stake": 0.0,
                    "earned": 0.0,
                    "avg_score": (sum(diff_scores) / len(diff_scores)) if diff_scores else 0.0,
                    "best_score": max(diff_scores) if diff_scores else 0.0,
                    "avg_blocks": (diff_blocks / len(diff_rows)) if diff_rows else 0.0,
                }
            )
        return {
            "matches": len(rows),
            "win_rate": 0.0,
            "rtp": 0.0,
            "stake": 0.0,
            "earned": 0.0,
            "avg_score": (sum(scores) / len(scores)) if scores else 0.0,
            "best_score": max(scores) if scores else 0.0,
            "duration_seconds": duration_seconds,
            "by_difficulty": by_difficulty,
        }
    stake = sum(r["stake"] for r in rows)
    earned = sum(r["earned"] for r in rows)
    win = sum(1 for r in rows if r["result"] != "Fail")
    by_diff = {}
    for row in rows:
        diff = str(row.get("difficulty", "Unknown"))
        by_diff.setdefault(diff, []).append(row)
    by_difficulty = []
    for diff in sorted(by_diff.keys()):
        diff_rows = by_diff[diff]
        diff_stake = sum(r["stake"] for r in diff_rows)
        diff_earned = sum(r["earned"] for r in diff_rows)
        diff_win = sum(1 for r in diff_rows if r["result"] != "Fail")
        by_difficulty.append(
            {
                "difficulty": diff,
                "matches": len(diff_rows),
                "win_rate": (diff_win / len(diff_rows)) if diff_rows else 0.0,
                "rtp": (diff_earned / diff_stake) if diff_stake > 0 else 0.0,
                "stake": diff_stake,
                "earned": diff_earned,
            }
        )
    return {
        "matches": len(rows),
        "win_rate": win / len(rows),
        "rtp": (earned / stake) if stake > 0 else 0.0,
        "stake": stake,
        "earned": earned,
        "duration_seconds": duration_seconds,
        "by_difficulty": by_difficulty,
    }


def render_progress_page(defaults, job_id: str):
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>Simulator Progress</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 0; background: #f5f6f8; color: #111; }}
    .wrap {{ max-width: 760px; margin: 32px auto; padding: 0 16px 32px; }}
    .card {{ background: #fff; border-radius: 16px; padding: 20px; box-shadow: 0 6px 24px rgba(0,0,0,.08); }}
    .meta {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 14px; font-size: 14px; color: #445; }}
    .bar {{ margin-top: 18px; height: 14px; border-radius: 999px; background: #e7ebf0; overflow: hidden; }}
    .bar-fill {{ height: 100%; width: 0%; background: linear-gradient(90deg, #32b46c, #0d6efd); transition: width .18s ease; }}
    .status {{ margin-top: 14px; font-size: 15px; font-weight: 600; color: #223; }}
    .sub {{ margin-top: 8px; font-size: 13px; color: #667; }}
    .timing {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 12px; font-size: 13px; color: #556; }}
    .error {{ margin-top: 14px; padding: 12px 14px; border-radius: 12px; background: #ffe7e7; color: #b00020; display:none; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <h2>模拟进行中</h2>
      <div class="sub">任务 ID: {html.escape(job_id)}</div>
      <div class="meta">
        <div>难度: <b>{html.escape(str(defaults.get("difficulty", "D5")))}</b></div>
        <div>种子池: <b>{html.escape(str(defaults.get("seed_pool", SEED_POOL_NORMAL)))}</b></div>
        <div>模式: <b>{html.escape(str(defaults.get("game_mode", DEFAULT_GAME_MODE)))}</b></div>
        <div>runs: <b>{html.escape(str(defaults.get("runs", 0)))}</b></div>
        <div>策略: <b>{html.escape(str(defaults.get("policy", DEFAULT_POLICY)))}</b></div>
      </div>
      <div class="bar"><div id="bar-fill" class="bar-fill"></div></div>
      <div id="status" class="status">准备中...</div>
      <div id="sub" class="sub">0 / 0</div>
      <div class="timing">
        <div>已耗时: <b id="elapsed">00:00</b></div>
        <div>预计结束: <b id="eta">计算中...</b></div>
      </div>
      <div id="error" class="error"></div>
    </div>
  </div>
<script>
(() => {{
  const jobId = {json.dumps(job_id)};
  const fillEl = document.getElementById('bar-fill');
  const statusEl = document.getElementById('status');
  const subEl = document.getElementById('sub');
  const elapsedEl = document.getElementById('elapsed');
  const etaEl = document.getElementById('eta');
  const errEl = document.getElementById('error');

  const fmtSeconds = (sec) => {{
    const total = Math.max(0, Math.floor(Number(sec || 0)));
    const h = Math.floor(total / 3600);
    const m = Math.floor((total % 3600) / 60);
    const s = total % 60;
    if (h > 0) return `${{String(h).padStart(2, '0')}}:${{String(m).padStart(2, '0')}}:${{String(s).padStart(2, '0')}}`;
    return `${{String(m).padStart(2, '0')}}:${{String(s).padStart(2, '0')}}`;
  }};
  const fmtClock = (epochSec) => {{
    if (!epochSec) return '计算中...';
    const d = new Date(Number(epochSec) * 1000);
    return d.toLocaleTimeString([], {{ hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false }});
  }};

  const tick = async () => {{
    try {{
      const resp = await fetch(`/api/run-status?id=${{encodeURIComponent(jobId)}}`, {{ cache: 'no-store' }});
      if (!resp.ok) throw new Error(`HTTP ${{resp.status}}`);
      const data = await resp.json();
      const total = Math.max(0, Number(data.total || 0));
      const current = Math.max(0, Number(data.current || 0));
      const pct = total > 0 ? Math.max(0, Math.min(100, current / total * 100)) : 0;
      fillEl.style.width = `${{pct}}%`;
      statusEl.textContent = data.status_text || '运行中...';
      subEl.textContent = `${{current}} / ${{total}}`;
      elapsedEl.textContent = fmtSeconds(data.elapsed_seconds || 0);
      etaEl.textContent = fmtClock(data.eta_epoch || 0);
      if (data.state === 'done') {{
        fillEl.style.width = '100%';
        etaEl.textContent = '已完成';
        window.location.href = `/result?id=${{encodeURIComponent(jobId)}}`;
        return;
      }}
      if (data.state === 'error') {{
        errEl.style.display = 'block';
        errEl.textContent = data.error || '模拟失败';
        statusEl.textContent = '运行失败';
        etaEl.textContent = '--';
        return;
      }}
      setTimeout(tick, 250);
    }} catch (err) {{
      errEl.style.display = 'block';
      errEl.textContent = String(err);
      statusEl.textContent = '状态查询失败';
      etaEl.textContent = '--';
    }}
  }};
  tick();
}})();
</script>
</body>
</html>"""


def render_page(defaults, summary=None, rows=None, error=""):
    rows = rows or []
    diff_val = str(defaults.get("difficulty", "D5")).upper()
    game_mode_val = str(defaults.get("game_mode", DEFAULT_GAME_MODE))
    policy_val = policy_for_game_mode(str(defaults.get("policy", DEFAULT_POLICY)), game_mode_val)
    diff_options = [
        ("D5", "D5"),
        (">6", ">6"),
        ("Easy", "Easy"),
        ("D0", "D0"),
        ("D1", "D1"),
        ("D2", "D2"),
        ("D3", "D3"),
        ("D4", "D4"),
        ("D6", "D6"),
        ("D7", "D7"),
        ("D8", "D8"),
        ("D9", "D9"),
        ("D10", "D10"),
        ("D11", "D11"),
        ("D12", "D12"),
        ("R13", "R13"),
        ("R14", "R14"),
        ("ALL", "全难度(ALL)"),
    ]
    diff_select = "".join(
        f'<option value="{val}" {"selected" if diff_val == val.upper() else ""}>{label}</option>' for val, label in diff_options
    )
    if game_mode_val == GAME_MODE_SCORE:
        policy_options = [
            ("score_chain", policy_display_name("score_chain")),
            ("score_chain_v2", policy_display_name("score_chain_v2")),
            ("score_chain_v3", policy_display_name("score_chain_v3")),
        ]
    else:
        policy_options = [
            ("survival_mobility", policy_display_name("survival_mobility")),
            ("lookahead_2ply", policy_display_name("lookahead_2ply")),
            ("triplet_beam", policy_display_name("triplet_beam")),
        ]
    policy_select = "".join(
        f'<option value="{v}" {"selected" if policy_val == v else ""}>{label}</option>' for v, label in policy_options
    )
    mole_mode_options = [
        (MOLE_MODE_CONFIG_FIXED, "config_fixed"),
        (MOLE_MODE_CONFIG_FIXED_UNIFORM30, "config_fixed_uniform30"),
    ]
    mole_mode_val = str(defaults.get("mole_mode", DEFAULT_MOLE_MODE))
    mole_mode_select = "".join(
        f'<option value="{v}" {"selected" if mole_mode_val == v else ""}>{label}</option>' for v, label in mole_mode_options
    )
    game_mode_select = "".join(
        f'<option value="{v}" {"selected" if game_mode_val == v else ""}>{v}</option>' for v in sorted(GAME_MODES)
    )
    seed_pool_val = str(defaults.get("seed_pool", SEED_POOL_NORMAL)).strip().lower()
    if seed_pool_val not in SEED_POOLS:
        seed_pool_val = SEED_POOL_NORMAL
    seed_pool_select = "".join(
        f'<option value="{v}" {"selected" if seed_pool_val == v else ""}>{label}</option>'
        for v, label in [
            (SEED_POOL_NORMAL, "正常种子"),
            (SEED_POOL_DAILY, "每日挑战 366"),
        ]
    )
    summary_html = ""
    if summary:
        if game_mode_val == GAME_MODE_SCORE:
            by_diff_rows = "".join(
                (
                    "<tr>"
                    f"<td>{html.escape(str(item['difficulty']))}</td>"
                    f"<td>{item['matches']}</td>"
                    f"<td>{item.get('avg_score', 0.0):.2f}</td>"
                    f"<td>{item.get('best_score', 0.0):.2f}</td>"
                    f"<td>{item.get('avg_blocks', 0.0):.2f}</td>"
                    "</tr>"
                )
                for item in summary.get("by_difficulty", [])
            )
            by_diff_html = ""
            if by_diff_rows:
                by_diff_html = f"""
                <div style="margin-top:14px">
                  <h4 style="margin:0 0 8px">分难度得分表现</h4>
                  <div class="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>difficulty</th>
                          <th>对局数</th>
                          <th>平均分</th>
                          <th>最高分</th>
                          <th>平均放置</th>
                        </tr>
                      </thead>
                      <tbody>{by_diff_rows}</tbody>
                    </table>
                  </div>
                </div>
                """
            summary_html = f"""
            <div class="card">
              <h3>结果总览</h3>
              <div class="stats">
                <div class="stat"><small>对局数</small><b>{summary['matches']}</b></div>
                <div class="stat"><small>平均分</small><b>{summary.get('avg_score', 0.0):.2f}</b></div>
                <div class="stat"><small>最高分</small><b>{summary.get('best_score', 0.0):.2f}</b></div>
                <div class="stat"><small>模拟耗时</small><b>{summary.get('duration_seconds', 0.0):.3f}s</b></div>
              </div>
              {by_diff_html}
              <a class="btn" href="/download">下载CSV</a>
            </div>
            """
        else:
            by_diff_rows = "".join(
                (
                    "<tr>"
                    f"<td>{html.escape(str(item['difficulty']))}</td>"
                    f"<td>{item['matches']}</td>"
                    f"<td>{item['win_rate']:.2%}</td>"
                    f"<td>{item['rtp']:.3f}</td>"
                    f"<td>${item['stake']:.2f}</td>"
                    f"<td>${item['earned']:.2f}</td>"
                    "</tr>"
                )
                for item in summary.get("by_difficulty", [])
            )
            by_diff_html = ""
            if by_diff_rows:
                by_diff_html = f"""
                <div style="margin-top:14px">
                  <h4 style="margin:0 0 8px">分难度返奖率</h4>
                  <div class="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>difficulty</th>
                          <th>对局数</th>
                          <th>胜率</th>
                          <th>RTP</th>
                          <th>总下注</th>
                          <th>总返奖</th>
                        </tr>
                      </thead>
                      <tbody>{by_diff_rows}</tbody>
                    </table>
                  </div>
                </div>
                """
            summary_html = f"""
            <div class="card">
              <h3>结果总览</h3>
              <div class="stats">
                <div class="stat"><small>对局数</small><b>{summary['matches']}</b></div>
                <div class="stat"><small>胜率</small><b>{summary['win_rate']:.2%}</b></div>
                <div class="stat"><small>RTP</small><b>{summary['rtp']:.3f}</b></div>
                <div class="stat"><small>总下注</small><b>${summary['stake']:.2f}</b></div>
                <div class="stat"><small>总返奖</small><b>${summary['earned']:.2f}</b></div>
                <div class="stat"><small>模拟耗时</small><b>{summary.get('duration_seconds', 0.0):.3f}s</b></div>
              </div>
              {by_diff_html}
              <a class="btn" href="/download">下载CSV</a>
            </div>
            """

    concise_report = True
    table_html = ""
    if rows:
        header_fields = ordered_fields(rows, concise_report)
        head = "".join(
            f"<th>{html.escape(k)}<br><small>{html.escape(FIELD_LABELS_ZH.get(k, ''))}</small></th>"
            for k in header_fields
        )
        body = []
        for row in rows[:300]:
            tds = "".join(f"<td>{html.escape(str(row.get(k, '')))}</td>" for k in header_fields)
            body.append(f"<tr>{tds}</tr>")
        table_html = f"""
        <div class="card">
          <h3>明细（最多显示300行）</h3>
          <div class="table-wrap">
            <table>
              <thead><tr>{head}</tr></thead>
              <tbody>{''.join(body)}</tbody>
            </table>
          </div>
        </div>
        """

    err_html = f'<div class="err">{html.escape(error)}</div>' if error else ""

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>Simulator UI</title>
  <style>
    :root {{ --bg: linear-gradient(180deg, #eef4ff 0%, #f7f2ea 100%); --card:#ffffffee; --border:rgba(36,53,77,.10); --text:#16202b; --muted:#667085; --blue:#1d4ed8; --shadow:0 16px 40px rgba(17,24,39,.08); }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 0; background: var(--bg); color: var(--text); }}
    .wrap {{ max-width: 1180px; margin: 24px auto; padding: 0 18px 40px; }}
    .hero {{ display:flex; justify-content:space-between; align-items:flex-end; gap:16px; margin-bottom:16px; }}
    .hero h1 {{ margin:0; font-size:28px; line-height:1.1; }}
    .hero p {{ margin:8px 0 0; color:var(--muted); font-size:14px; }}
    .hero-badge {{ display:inline-flex; align-items:center; gap:8px; padding:10px 14px; border-radius:999px; background:#eff6ff; border:1px solid rgba(29,78,216,.12); color:var(--blue); font-size:13px; font-weight:700; }}
    .card {{ background: var(--card); border:1px solid var(--border); border-radius: 18px; padding: 18px; box-shadow: var(--shadow); margin-bottom: 16px; backdrop-filter: blur(10px); }}
    .grid {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }}
    .field {{ padding:12px; border-radius:14px; background:rgba(248,250,252,.95); border:1px solid rgba(148,163,184,.18); }}
    .field.is-hidden {{ display:none; }}
    label {{ font-size: 12px; color: var(--muted); display: block; margin-bottom: 6px; font-weight:600; }}
    input, select {{ width: 100%; box-sizing: border-box; height: 40px; border: 1px solid #d7dbe2; border-radius: 10px; padding: 0 12px; background:#fff; }}
    input:focus, select:focus {{ outline:none; border-color:#93c5fd; box-shadow:0 0 0 3px rgba(59,130,246,.15); }}
    .btn {{ display: inline-flex; align-items: center; justify-content: center; height: 42px; border-radius: 12px; background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%); color: #fff; border: 0; padding: 0 18px; text-decoration: none; cursor: pointer; font-weight:700; box-shadow: 0 10px 20px rgba(37,99,235,.18); }}
    .actions {{ margin-top: 14px; display: flex; gap: 10px; justify-content:flex-end; }}
    .toggles {{ margin-top:14px; display:grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap:10px; }}
    .toggle {{ display:flex; align-items:center; gap:10px; font-size:14px; color:var(--text); padding:12px 14px; border-radius:14px; background:rgba(248,250,252,.95); border:1px solid rgba(148,163,184,.18); }}
    .toggle input {{ width:auto; height:auto; }}
    .stats {{ display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }}
    .stat {{ padding:14px; border-radius:14px; background:linear-gradient(180deg, #ffffff 0%, #f8fafc 100%); border:1px solid rgba(148,163,184,.16); }}
    .stat small {{ display:block; color:var(--muted); margin-bottom:6px; }}
    .stat b {{ font-size:20px; }}
    .err {{ background: #fff1f2; color: #b42318; border:1px solid rgba(180,35,24,.12); border-radius: 12px; padding: 10px 12px; margin: 10px 0; }}
    table {{ border-collapse: collapse; width: max-content; min-width: 100%; font-size: 12px; }}
    th, td {{ border-bottom: 1px solid #eceff3; text-align: left; padding: 10px 8px; white-space: nowrap; }}
    thead th {{ position: sticky; top: 0; background: #f8fafc; z-index: 1; }}
    .table-wrap {{ overflow: auto; border-radius:14px; border:1px solid rgba(148,163,184,.16); background:#fff; }}
    @media (max-width: 980px) {{ .grid, .stats, .toggles {{ grid-template-columns: 1fr 1fr; }} .hero {{ flex-direction:column; align-items:flex-start; }} }}
    @media (max-width: 640px) {{ .grid, .stats, .toggles {{ grid-template-columns: 1fr; }} .wrap {{ padding:0 12px 28px; }} }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hero">
      <div>
        <h1>Simulator Panel</h1>
        <p>用于快速验证固定模板下的胜率、RTP、空窗和模板差异。</p>
      </div>
      <div class="hero-badge">Local :8899</div>
    </div>
    <div class="card">
      <h2>运行配置</h2>
      {err_html}
      <form method="post" action="/run">
        <div class="grid">
          <div class="field"><label>game_mode</label><select name="game_mode">{game_mode_select}</select></div>
          <div class="field"><label>seed_pool</label><select name="seed_pool">{seed_pool_select}</select></div>
          <div class="field"><label>Seeds目录</label><input name="seeds_dir" value="{html.escape(defaults['seeds_dir'])}" /></div>
          <div class="field"><label>runs (0=每个seed跑1次)</label><input name="runs" value="{defaults['runs']}" /></div>
          <div class="field"><label>max_seeds (0=全部)</label><input name="max_seeds" value="{defaults['max_seeds']}" /></div>
          <div class="field"><label>entry_fee</label><input name="entry_fee" value="{defaults['entry_fee']}" /></div>
          <div class="field mole-only"><label>goal_target</label><input name="goal_target" value="{defaults['goal_target']}" /></div>
          <div class="field mole-only"><label>max_moles (最大奖励对应地鼠数)</label><input name="max_moles" value="{defaults['max_moles']}" /></div>
          <div class="field mole-only"><label>mole_mode</label><select id="mole-mode-select" name="mole_mode">{mole_mode_select}</select></div>
          <div class="field mole-only"><label>mole_reward_rate (单鼠奖励系数)</label><input name="mole_reward_rate" value="{defaults['mole_reward_rate']}" /></div>
          <div class="field"><label>difficulty</label><select name="difficulty">{diff_select}</select></div>
          <div class="field"><label>策略版本</label><select name="policy">{policy_select}</select></div>
          <div class="field"><label>action_seconds</label><input name="action_seconds" value="{defaults['action_seconds']}" /></div>
          <div class="field"><label>max_actions</label><input name="max_actions" value="{defaults['max_actions']}" /></div>
          <div class="field"><label>rng_seed</label><input name="rng_seed" value="{defaults['rng_seed']}" /></div>
        </div>
        <div class="toggles">
          <label class="toggle">
            <input type="checkbox" name="prefer_unique" value="1" {"checked" if defaults.get("prefer_unique") else ""} />
            优先不同初始牌面（不强制）
          </label>
          <label class="toggle">
            <input type="checkbox" name="all_balanced" value="1" {"checked" if defaults.get("all_balanced", True) else ""} />
            ALL难度时按难度均衡采样
          </label>
          <label class="toggle">
            <input type="checkbox" name="concise_report" value="1" checked disabled />
            页面固定显示精简报表
          </label>
        </div>
        <div class="actions">
          <button class="btn" type="submit" name="mode" value="batch">运行模拟</button>
        </div>
      </form>
    </div>
    {summary_html}
    {table_html}
  </div>
  <script>
    (() => {{
      const gameModeSelect = document.querySelector('select[name="game_mode"]');
      const policySelect = document.querySelector('select[name="policy"]');
      const moleOnlyFields = [...document.querySelectorAll('.mole-only')];
      const scorePolicyOptions = [
        '<option value="score_chain">S1-分数连消</option>',
        '<option value="score_chain_v2">S2-分数续链</option>',
        '<option value="score_chain_v3">S3-分数组束</option>'
      ].join('');
      const molePolicyOptions = [
        '<option value="survival_mobility">V2-生存机动</option>',
        '<option value="lookahead_2ply">V3-双步前瞻</option>',
        '<option value="triplet_beam">V4-三块束搜索</option>'
      ].join('');
      const syncModeUI = () => {{
        const isScore = (gameModeSelect?.value || '').toLowerCase() === 'score';
        moleOnlyFields.forEach((el) => el.classList.toggle('is-hidden', isScore));
        if (policySelect) {{
          if (isScore) {{
            const current = policySelect.value;
            policySelect.innerHTML = scorePolicyOptions;
            if (current === 'score_chain' || current === 'score_chain_v2' || current === 'score_chain_v3') {{
              policySelect.value = current;
            }} else {{
              policySelect.value = 'score_chain_v3';
            }}
          }} else {{
            const current = policySelect.value;
            policySelect.innerHTML = molePolicyOptions;
            if (current && current !== 'score_chain' && current !== 'score_chain_v2' && current !== 'score_chain_v3') policySelect.value = current;
          }}
        }}
      }};
      gameModeSelect?.addEventListener('change', syncModeUI);
      syncModeUI();
    }})();
  </script>
</body>
</html>"""


def run_simulation_job(job_id: str, defaults: dict):
    global LAST_CSV, LAST_CSV_NAME
    try:
        with RUN_JOBS_LOCK:
            RUN_JOBS[job_id]["state"] = "running"
            RUN_JOBS[job_id]["status_text"] = "读取种子..."
            started_at = float(RUN_JOBS[job_id].get("started_at", time.time()))
        t0 = time.perf_counter()
        seed_cases = load_seed_cases(Path(defaults["seeds_dir"]), defaults["max_seeds"])
        seed_cases = build_seed_pool(seed_cases, defaults["difficulty"], defaults["prefer_unique"])
        seed_cases = filter_seed_cases_by_pool(
            seed_cases,
            defaults.get("seed_pool", SEED_POOL_NORMAL),
            load_daily_seed_names(DAILY_CHALLENGE_CSV),
        )
        if not seed_cases:
            raise ValueError("没有可用seed（请检查目录/难度筛选）")

        rng = random.Random(defaults["rng_seed"])
        rows = []
        runs = defaults["runs"]
        if runs > 0:
            balance_all = defaults["all_balanced"] and str(defaults["difficulty"]).strip().upper() == "ALL"
            run_list = build_run_seed_list(seed_cases, runs, rng, balance_all)
        else:
            run_list = list(seed_cases)

        total = len(run_list)
        with RUN_JOBS_LOCK:
            RUN_JOBS[job_id]["total"] = total
            RUN_JOBS[job_id]["status_text"] = "开始模拟..."

        for idx, sc in enumerate(run_list, start=1):
            rows.append(
                simulate(
                    sc,
                    rng,
                    defaults["entry_fee"],
                    defaults["action_seconds"],
                    defaults["max_actions"],
                    defaults["goal_target"],
                    defaults["max_moles"],
                    defaults["policy"],
                    False,
                    defaults["mole_reward_rate"],
                    defaults["mole_mode"],
                    defaults["game_mode"],
                )
            )
            if idx == 1 or idx == total or idx % 5 == 0:
                with RUN_JOBS_LOCK:
                    if job_id in RUN_JOBS:
                        elapsed_now = max(0.0, time.time() - started_at)
                        eta_epoch = 0.0
                        if idx > 0 and total > 0:
                            eta_epoch = time.time() + max(0.0, elapsed_now * (total - idx) / idx)
                        RUN_JOBS[job_id]["current"] = idx
                        RUN_JOBS[job_id]["status_text"] = f"模拟中... ({idx}/{total})"
                        RUN_JOBS[job_id]["elapsed_seconds"] = elapsed_now
                        RUN_JOBS[job_id]["eta_epoch"] = eta_epoch

        elapsed = max(time.perf_counter() - t0, time.time() - started_at)
        concise_report = True
        csv_bytes = build_csv(rows, concise_report)
        csv_name = "sim_results_concise.csv" if concise_report else "sim_results.csv"
        summary = summarize(rows, elapsed)

        with RUN_JOBS_LOCK:
            RUN_JOBS[job_id].update({
                "state": "done",
                "current": total,
                "total": total,
                "status_text": "模拟完成",
                "elapsed_seconds": elapsed,
                "eta_epoch": 0.0,
                "rows": rows,
                "summary": summary,
                "csv_bytes": csv_bytes,
                "csv_name": csv_name,
            })
        LAST_CSV = csv_bytes
        LAST_CSV_NAME = csv_name
    except Exception as e:
        with RUN_JOBS_LOCK:
            if job_id in RUN_JOBS:
                RUN_JOBS[job_id]["state"] = "error"
                RUN_JOBS[job_id]["error"] = str(e)
                RUN_JOBS[job_id]["status_text"] = "模拟失败"
                RUN_JOBS[job_id]["eta_epoch"] = 0.0


class Handler(BaseHTTPRequestHandler):
    defaults = {}
    seed_index = None
    seed_index_dir = None
    daily_seed_names = None
    daily_seed_path = None
    seed_summary_index = None
    seed_summary_path = None
    workspace_dir = Path(__file__).resolve().parent

    def send_html(self, body: str, status=200):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, payload, status=200):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    @classmethod
    def get_seed_index(cls):
        seeds_dir = Path(cls.defaults.get("seeds_dir", cls.workspace_dir / "ExportSeeds"))
        if seeds_dir.name != "ExportSeeds" and (seeds_dir / "ExportSeeds").is_dir():
            seeds_dir = seeds_dir / "ExportSeeds"
        if cls.seed_index is None or cls.seed_index_dir != seeds_dir:
            cls.seed_index = build_seed_file_index(seeds_dir)
            cls.seed_index_dir = seeds_dir
        return cls.seed_index

    @classmethod
    def get_daily_seed_names(cls):
        daily_path = cls.workspace_dir / "analysis" / "score_gt6_10000x3" / "daily_challenge_366.csv"
        if cls.daily_seed_names is None or cls.daily_seed_path != daily_path:
            cls.daily_seed_names = load_daily_seed_names(daily_path)
            cls.daily_seed_path = daily_path
        return cls.daily_seed_names

    @classmethod
    def get_seed_summary_index(cls):
        summary_path = cls.workspace_dir / "analysis" / "score_gt6_10000x3" / "seed_summary.csv"
        if cls.seed_summary_index is None or cls.seed_summary_path != summary_path:
            cls.seed_summary_index = load_seed_summary_index(summary_path)
            cls.seed_summary_path = summary_path
        return cls.seed_summary_index

    def do_GET(self):
        global LAST_CSV, LAST_CSV_NAME
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/run-status":
            q = parse_qs(parsed.query or "")
            job_id = (q.get("id", [""])[0] or "").strip()
            with RUN_JOBS_LOCK:
                job = RUN_JOBS.get(job_id)
            if not job:
                self.send_json({"error": "job not found"}, status=404)
                return
            self.send_json({
                "id": job_id,
                "state": job.get("state", "queued"),
                "current": job.get("current", 0),
                "total": job.get("total", 0),
                "status_text": job.get("status_text", ""),
                "elapsed_seconds": job.get("elapsed_seconds", max(0.0, time.time() - float(job.get("started_at", time.time())))),
                "eta_epoch": job.get("eta_epoch", 0.0),
                "error": job.get("error", ""),
            })
            return
        if path == "/result":
            q = parse_qs(parsed.query or "")
            job_id = (q.get("id", [""])[0] or "").strip()
            with RUN_JOBS_LOCK:
                job = RUN_JOBS.get(job_id)
            if not job:
                self.send_html(render_page(self.defaults, error="任务不存在"), status=404)
                return
            if job.get("state") == "error":
                self.send_html(render_page(job.get("defaults", self.defaults), error=job.get("error", "模拟失败")), status=400)
                return
            if job.get("state") != "done":
                self.send_html(render_progress_page(job.get("defaults", self.defaults), job_id))
                return
            self.send_html(render_page(job.get("defaults", self.defaults), job.get("summary"), job.get("rows")))
            return
        if path == "/download":
            if not LAST_CSV:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{LAST_CSV_NAME}"')
            self.send_header("Content-Length", str(len(LAST_CSV)))
            self.end_headers()
            self.wfile.write(LAST_CSV)
            return
        if path == "/api/seed/random":
            q = parse_qs(parsed.query or "")
            difficulty = (q.get("difficulty", ["D5"])[0] or "D5").strip().upper()
            seed_pool = (q.get("pool", [SEED_POOL_NORMAL])[0] or SEED_POOL_NORMAL).strip().lower()
            if seed_pool not in SEED_POOLS:
                seed_pool = SEED_POOL_NORMAL
            try:
                idx = self.get_seed_index()
                daily_names = self.get_daily_seed_names() if seed_pool == SEED_POOL_DAILY else None
                if difficulty == "ALL":
                    diffs = []
                    for diff_name, arr in idx["by_diff"].items():
                        if diff_name == "UNKNOWN" or not arr:
                            continue
                        if daily_names is not None:
                            arr = [p for p in arr if canonical_seed_name_from_path(p) in daily_names]
                        if arr:
                            diffs.append(diff_name)
                    if diffs:
                        pick_diff = random.choice(diffs)
                        files = idx["by_diff"].get(pick_diff, [])
                    else:
                        files = idx["all"]
                else:
                    files = idx["by_diff"].get(difficulty, [])
                if daily_names is not None:
                    files = [p for p in files if canonical_seed_name_from_path(p) in daily_names]
                if not files:
                    files = [p for p in idx["all"] if daily_names is None or canonical_seed_name_from_path(p) in daily_names]
                if not files:
                    self.send_json({"error": "no seed files"}, status=404)
                    return
                pick = random.choice(files)
                case = read_seed_case_from_file(pick)
                if not case:
                    self.send_json({"error": "empty seed file"}, status=404)
                    return
                self.send_json(case)
                return
            except Exception as e:
                self.send_json({"error": str(e)}, status=500)
                return
        if path == "/api/seed":
            q = parse_qs(parsed.query or "")
            seed_name = (q.get("name", [""])[0] or "").strip()
            seed_pool = (q.get("pool", [SEED_POOL_NORMAL])[0] or SEED_POOL_NORMAL).strip().lower()
            if seed_pool not in SEED_POOLS:
                seed_pool = SEED_POOL_NORMAL
            if not seed_name:
                self.send_json({"error": "missing name"}, status=400)
                return
            try:
                idx = self.get_seed_index()
                if seed_pool == SEED_POOL_DAILY and seed_name not in self.get_daily_seed_names():
                    self.send_json({"error": "seed not in daily366 pool"}, status=404)
                    return
                pick = idx["by_name"].get(seed_name)
                if not pick:
                    self.send_json({"error": "seed not found"}, status=404)
                    return
                case = read_seed_case_from_file(pick)
                if not case:
                    self.send_json({"error": "empty seed file"}, status=404)
                    return
                self.send_json(case)
                return
            except Exception as e:
                self.send_json({"error": str(e)}, status=500)
                return
        if path == "/api/seed-summary":
            q = parse_qs(parsed.query or "")
            seed_name = (q.get("name", [""])[0] or "").strip()
            if not seed_name:
                self.send_json({"error": "missing name"}, status=400)
                return
            try:
                summary = dict(self.get_seed_summary_index().get(seed_name) or {})
                if not summary:
                    self.send_json({"error": "seed summary not found"}, status=404)
                    return
                summary["note"] = SEED_NOTES.get(seed_name, "")
                self.send_json(summary)
                return
            except Exception as e:
                self.send_json({"error": str(e)}, status=500)
                return
        if path == "/api/seed-replay":
            q = parse_qs(parsed.query or "")
            seed_name = (q.get("name", [""])[0] or "").strip()
            policy = normalize_policy((q.get("policy", ["score_chain_v3"])[0] or "score_chain_v3").strip().lower())
            max_actions = int((q.get("max_actions", ["120"])[0] or "120").strip() or "120")
            if not seed_name:
                self.send_json({"error": "missing name"}, status=400)
                return
            try:
                idx = self.get_seed_index()
                pick = idx["by_name"].get(seed_name)
                if not pick:
                    self.send_json({"error": "seed not found"}, status=404)
                    return
                case = read_seed_case_from_file(pick)
                if not case:
                    self.send_json({"error": "empty seed file"}, status=404)
                    return
                rng = random.Random(20260331)
                result = simulate(
                    case,
                    rng,
                    0.0,
                    SCORE_REPLAY_ACTION_SECONDS,
                    max_actions,
                    policy=policy,
                    collect_trace=True,
                    game_mode=GAME_MODE_SCORE,
                )
                self.send_json({
                    "seed": seed_name,
                    "policy": result.get("policyKey", policy),
                    "score": result.get("score", 0),
                    "blocksPlaced": result.get("blocksPlaced", 0),
                    "peakStreak": result.get("peakStreak", 0),
                    "result": result.get("result", ""),
                    "remainingTime": result.get("remainingTime", 0),
                    "actionSeconds": SCORE_REPLAY_ACTION_SECONDS,
                    "trace": result.get("trace", []),
                })
                return
            except Exception as e:
                self.send_json({"error": str(e)}, status=500)
                return
        if path == "/api/seed-moles":
            q = parse_qs(parsed.query or "")
            seed_name = (q.get("seed", [""])[0] or "").strip()
            mole_mode = (q.get("mode", [DEFAULT_MOLE_MODE])[0] or DEFAULT_MOLE_MODE).strip()
            if mole_mode not in MOLE_MODES:
                mole_mode = DEFAULT_MOLE_MODE
            if not seed_name:
                self.send_json({"error": "missing seed"}, status=400)
                return
            try:
                seq_map = load_seed_mole_config(mole_mode).get(seed_name, {})
                items = [f"{seq},{pos}" for seq, pos in sorted(seq_map.items())]
                template_id = "seed_moles_uniform30" if mole_mode == MOLE_MODE_CONFIG_FIXED_UNIFORM30 else "seed_moles_config"
                self.send_json({"seed": seed_name, "moles": items, "templateId": template_id})
                return
            except Exception as e:
                self.send_json({"error": str(e)}, status=500)
                return
        if path in ("/game", "/index.html"):
            game_file = self.workspace_dir / "index.html"
            if not game_file.exists():
                self.send_response(404)
                self.end_headers()
                return
            data = game_file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if path in ("/score-mode", "/score_mode.html"):
            game_file = self.workspace_dir / "score_mode.html"
            if not game_file.exists():
                self.send_response(404)
                self.end_headers()
                return
            data = game_file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if path.startswith("/"):
            rel = unquote(path.lstrip("/"))
            if rel:
                target = (self.workspace_dir / rel).resolve()
                if str(target).startswith(str(self.workspace_dir)) and target.is_file():
                    mime, _ = mimetypes.guess_type(str(target))
                    data = target.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", mime or "application/octet-stream")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
        self.send_html(render_page(self.defaults))

    def do_POST(self):
        global LAST_CSV, LAST_CSV_NAME
        if self.path != "/run":
            self.send_response(404)
            self.end_headers()
            return
        size = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(size).decode("utf-8")
        form = {k: v[0] for k, v in parse_qs(raw).items()}

        defaults = {
            "game_mode": ((form.get("game_mode", self.defaults["game_mode"]) or DEFAULT_GAME_MODE).strip()),
            "seed_pool": ((form.get("seed_pool", self.defaults.get("seed_pool", SEED_POOL_NORMAL)) or SEED_POOL_NORMAL).strip().lower()),
            "seeds_dir": form.get("seeds_dir", self.defaults["seeds_dir"]),
            "runs": to_int(form.get("runs", str(self.defaults["runs"])), self.defaults["runs"]),
            "max_seeds": to_int(form.get("max_seeds", str(self.defaults["max_seeds"])), self.defaults["max_seeds"]),
            "entry_fee": to_float(form.get("entry_fee", str(self.defaults["entry_fee"])), self.defaults["entry_fee"]),
            "goal_target": to_int(form.get("goal_target", str(self.defaults["goal_target"])), self.defaults["goal_target"]),
            "max_moles": to_int(form.get("max_moles", str(self.defaults["max_moles"])), self.defaults["max_moles"]),
            "mole_mode": ((form.get("mole_mode", self.defaults["mole_mode"]) or DEFAULT_MOLE_MODE).strip()),
            "mole_reward_rate": to_float(form.get("mole_reward_rate", str(self.defaults["mole_reward_rate"])), self.defaults["mole_reward_rate"]),
            "difficulty": (form.get("difficulty", self.defaults["difficulty"]) or "D5").strip(),
            "policy": normalize_policy((form.get("policy", self.defaults["policy"]) or DEFAULT_POLICY).strip().lower()),
            "action_seconds": to_float(form.get("action_seconds", str(self.defaults["action_seconds"])), self.defaults["action_seconds"]),
            "max_actions": to_int(form.get("max_actions", str(self.defaults["max_actions"])), self.defaults["max_actions"]),
            "rng_seed": to_int(form.get("rng_seed", str(self.defaults["rng_seed"])), self.defaults["rng_seed"]),
            "prefer_unique": form.get("prefer_unique", "0") == "1",
            "all_balanced": form.get("all_balanced", "0") == "1",
            "concise_report": True,
        }
        if defaults["game_mode"] not in GAME_MODES:
            defaults["game_mode"] = DEFAULT_GAME_MODE
        if defaults["seed_pool"] not in SEED_POOLS:
            defaults["seed_pool"] = SEED_POOL_NORMAL
        defaults["policy"] = policy_for_game_mode(defaults["policy"], defaults["game_mode"])
        if defaults["mole_mode"] not in MOLE_MODES:
            defaults["mole_mode"] = DEFAULT_MOLE_MODE
        self.defaults = defaults

        try:
            job_id = uuid4().hex
            with RUN_JOBS_LOCK:
                RUN_JOBS[job_id] = {
                    "state": "queued",
                    "current": 0,
                    "total": 0,
                    "status_text": "排队中...",
                    "started_at": time.time(),
                    "elapsed_seconds": 0.0,
                    "eta_epoch": 0.0,
                    "error": "",
                    "defaults": dict(defaults),
                    "rows": [],
                    "summary": None,
                    "csv_bytes": b"",
                    "csv_name": "sim_results.csv",
                }
            worker = threading.Thread(target=run_simulation_job, args=(job_id, dict(defaults)), daemon=True)
            worker.start()
            self.send_html(render_progress_page(defaults, job_id))
        except Exception as e:
            self.send_html(render_page(defaults, error=str(e)), status=400)


def main():
    ap = argparse.ArgumentParser(description="Simple local web UI for simulator.py")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8899)
    ap.add_argument("--seeds-dir", default="/Users/chase.wang/Documents/New project 13/ExportSeeds")
    ap.add_argument("--game-mode", default=DEFAULT_GAME_MODE, choices=sorted(GAME_MODES))
    ap.add_argument("--runs", type=int, default=100)
    ap.add_argument("--max-seeds", type=int, default=10000)
    ap.add_argument("--entry-fee", type=float, default=1.0)
    ap.add_argument("--goal-target", type=int, default=12)
    ap.add_argument("--max-moles", type=int, default=20)
    ap.add_argument("--mole-mode", default=DEFAULT_MOLE_MODE, choices=sorted(MOLE_MODES))
    ap.add_argument("--mole-reward-rate", type=float, default=MOLE_REWARD_RATE)
    ap.add_argument("--difficulty", default="D5")
    ap.add_argument("--policy", default=DEFAULT_POLICY)
    ap.add_argument(
        "--prefer-unique",
        dest="prefer_unique",
        action=argparse.BooleanOptionalAction,
        default=True,
    )
    ap.add_argument("--action-seconds", type=float, default=2.0)
    ap.add_argument("--max-actions", type=int, default=150)
    ap.add_argument("--rng-seed", type=int, default=20260302)
    ap.add_argument(
        "--all-balanced",
        dest="all_balanced",
        action=argparse.BooleanOptionalAction,
        default=True,
    )
    args = ap.parse_args()

    Handler.defaults = {
        "game_mode": args.game_mode,
        "seed_pool": SEED_POOL_NORMAL,
        "seeds_dir": args.seeds_dir,
        "runs": args.runs,
        "max_seeds": args.max_seeds,
        "entry_fee": args.entry_fee,
        "goal_target": args.goal_target,
        "max_moles": args.max_moles,
        "mole_mode": args.mole_mode,
        "mole_reward_rate": args.mole_reward_rate,
        "difficulty": args.difficulty,
        "policy": normalize_policy(args.policy),
        "action_seconds": args.action_seconds,
        "max_actions": args.max_actions,
        "rng_seed": args.rng_seed,
        "prefer_unique": args.prefer_unique,
        "all_balanced": args.all_balanced,
        "concise_report": True,
    }
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Simulator UI: http://{args.host}:{args.port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
