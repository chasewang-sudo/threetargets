#!/usr/bin/env python3
import argparse
import csv
import math
import random
import statistics
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, List

from simulator import build_seed_pool, difficulty_rank, load_seed_cases, parse_difficulty, simulate
from score_mode_selector import load_seed_case_from_path, simulate_score_mode as simulate_score_mode_fast


def stable_name_hash(name: str) -> int:
    x = 2166136261
    for ch in name:
        x ^= ord(ch)
        x = (x * 16777619) & 0xFFFFFFFF
    return x


def mean(values: List[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def percentile(values: List[float], p: float) -> float:
    if not values:
        return 0.0
    arr = sorted(values)
    if len(arr) == 1:
        return float(arr[0])
    pos = (len(arr) - 1) * p
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(arr) - 1)
    frac = pos - lo
    return float(arr[lo] * (1.0 - frac) + arr[hi] * frac)


def choose_sample(seed_cases: List[dict], sample_size: int) -> List[dict]:
    ordered = sorted(seed_cases, key=lambda item: stable_name_hash(item["name"]))
    return ordered[:sample_size] if sample_size > 0 else ordered


def matches_difficulty(seed_name: str, difficulty: str) -> bool:
    diff = (difficulty or "ALL").strip().upper()
    parsed = parse_difficulty(seed_name)
    if diff in ("ALL", "*"):
        return parsed != "Unknown"
    if diff in (">6", "D7+", "GTE_D7"):
        return difficulty_rank(parsed) >= 7
    if diff in ("EASY", "DE"):
        return parsed == "Easy"
    return parsed == diff


def load_sample_seed_cases(seeds_dir: Path, difficulty: str, sample_size: int) -> List[dict]:
    if seeds_dir.name != "ExportSeeds" and (seeds_dir / "ExportSeeds").is_dir():
        seeds_dir = seeds_dir / "ExportSeeds"
    paths = [path for path in seeds_dir.glob("*.jsonl") if matches_difficulty(path.stem, difficulty)]
    paths.sort(key=lambda path: stable_name_hash(path.stem))
    if sample_size > 0:
        paths = paths[:sample_size]
    return [case for case in (load_seed_case_from_path(path) for path in paths) if case is not None]


def simulate_seed_runs(task: Dict) -> List[dict]:
    seed_case = task["seed_case"]
    runs = int(task["runs"])
    action_seconds = float(task["action_seconds"])
    max_actions = int(task["max_actions"])
    policy = str(task["policy"])
    game_mode = str(task["game_mode"])
    base_seed = int(task["base_seed"])
    engine = str(task.get("engine", "fast_selector"))

    rows = []
    name_hash = stable_name_hash(seed_case["name"])
    for run_idx in range(runs):
        rng = random.Random(base_seed + name_hash + (run_idx * 1000003))
        if engine == "simulator":
            row = simulate(
                seed_case,
                rng,
                0.0,
                action_seconds,
                max_actions,
                policy=policy,
                game_mode=game_mode,
            )
        else:
            row = simulate_score_mode_fast(
                seed_case,
                rng,
                policy=policy,
                max_actions=max_actions,
                action_seconds=action_seconds,
            )
            row.setdefault("templateId", "")
            row.setdefault("stake", 0.0)
            row.setdefault("earned", 0.0)
            row.setdefault("rtp", 0.0)
            row.setdefault("policy", policy)
            row.setdefault("policyKey", policy)
        row["runIndex"] = run_idx + 1
        row["sampleGroup"] = f"{task['difficulty']}:{task['sample_size']}"
        rows.append(row)
    return rows


def aggregate_seed(rows: List[dict], early_blocks_threshold: int) -> dict:
    seed = rows[0]["seed"]
    difficulty = rows[0]["difficulty"]
    scores = [float(r.get("score", 0.0) or 0.0) for r in rows]
    blocks = [float(r.get("blocksPlaced", 0.0) or 0.0) for r in rows]
    peaks = [float(r.get("peakStreak", 0.0) or 0.0) for r in rows]
    clears = [float(r.get("clearEvents", 0.0) or 0.0) for r in rows]
    placement = [float(r.get("scoreFromPlacement", 0.0) or 0.0) for r in rows]
    line_scores = [float(r.get("scoreFromLines", 0.0) or 0.0) for r in rows]
    streak_bonus = [float(r.get("scoreFromStreakBonus", 0.0) or 0.0) for r in rows]
    results = [str(r.get("result", "")) for r in rows]
    early_deaths = [
        1
        if str(r.get("result", "")) == "NoMoves" and float(r.get("blocksPlaced", 0.0) or 0.0) <= early_blocks_threshold
        else 0
        for r in rows
    ]
    no_moves = [1 if result == "NoMoves" else 0 for result in results]
    action_limits = [1 if result == "ActionLimit" else 0 for result in results]

    avg_score = mean(scores)
    avg_blocks = mean(blocks)
    avg_peak = mean(peaks)
    avg_clears = mean(clears)
    score_std = statistics.pstdev(scores) if len(scores) > 1 else 0.0
    score_cv = (score_std / avg_score) if avg_score > 0 else 0.0
    early_death_rate = mean(early_deaths)
    no_move_rate = mean(no_moves)
    action_limit_rate = mean(action_limits)
    challenge_score = (
        avg_score * 0.020
        + avg_peak * 8.0
        + avg_clears * 12.0
        + min(avg_blocks, 30.0) * 5.5
        - early_death_rate * 180.0
        - score_cv * 45.0
    )

    return {
        "seed": seed,
        "difficulty": difficulty,
        "difficultyRank": difficulty_rank(difficulty),
        "runs": len(rows),
        "avgScore": round(avg_score, 3),
        "minScore": round(min(scores), 3),
        "maxScore": round(max(scores), 3),
        "scoreStd": round(score_std, 3),
        "scoreCV": round(score_cv, 4),
        "avgBlocksPlaced": round(avg_blocks, 3),
        "minBlocksPlaced": round(min(blocks), 3),
        "maxBlocksPlaced": round(max(blocks), 3),
        "avgPeakStreak": round(avg_peak, 3),
        "avgClearEvents": round(avg_clears, 3),
        "avgPlacementScore": round(mean(placement), 3),
        "avgLineScore": round(mean(line_scores), 3),
        "avgStreakBonus": round(mean(streak_bonus), 3),
        "earlyDeathRate": round(early_death_rate, 4),
        "noMoveRate": round(no_move_rate, 4),
        "actionLimitRate": round(action_limit_rate, 4),
        "challengeScore": round(challenge_score, 3),
    }


def classify_good(summary: dict, score_p55: float, score_p90: float) -> bool:
    diff_rank = int(summary["difficultyRank"])
    avg_score = float(summary["avgScore"])
    avg_blocks = float(summary["avgBlocksPlaced"])
    early_rate = float(summary["earlyDeathRate"])
    no_move_rate = float(summary["noMoveRate"])
    score_cv = float(summary["scoreCV"])
    avg_peak = float(summary["avgPeakStreak"])

    return (
        diff_rank >= 7
        and diff_rank <= 12
        and early_rate <= 0.0
        and no_move_rate <= 0.34
        and avg_blocks >= 24.0
        and avg_score >= score_p55
        and avg_score <= score_p90
        and score_cv <= 0.38
        and avg_peak >= 6.0
    )


def classify_bad(summary: dict, score_p25: float) -> bool:
    avg_score = float(summary["avgScore"])
    avg_blocks = float(summary["avgBlocksPlaced"])
    early_rate = float(summary["earlyDeathRate"])
    no_move_rate = float(summary["noMoveRate"])
    return (
        early_rate >= 0.67
        or (early_rate >= 0.34 and avg_blocks <= 15.0)
        or (no_move_rate >= 1.0 and avg_blocks <= 16.0)
        or (avg_score <= score_p25 and avg_blocks <= 14.0)
    )


def recommendation(summary: dict) -> str:
    early_rate = float(summary["earlyDeathRate"])
    avg_blocks = float(summary["avgBlocksPlaced"])
    avg_peak = float(summary["avgPeakStreak"])
    score_cv = float(summary["scoreCV"])
    if early_rate >= 0.67:
        return "开局很容易卡死，不适合每日挑战"
    if avg_blocks < 18.0:
        return "中前段空间偏紧，容错较低"
    if avg_peak >= 10.0 and score_cv <= 0.30:
        return "连消潜力稳定，适合作为偏竞技向挑战"
    if avg_peak >= 7.0:
        return "有明显连消上限，难度和挑战性比较均衡"
    return "整体较稳，但连消上限一般"


def write_csv(path: Path, rows: List[dict], field_order: List[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=field_order, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds-dir", default="ExportSeeds")
    ap.add_argument("--difficulty", default=">6")
    ap.add_argument("--sample-size", type=int, default=10000)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--action-seconds", type=float, default=3.0)
    ap.add_argument("--max-actions", type=int, default=30)
    ap.add_argument("--policy", default="score_chain")
    ap.add_argument("--game-mode", default="score")
    ap.add_argument("--engine", default="fast_selector", choices=["fast_selector", "simulator"])
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--base-seed", type=int, default=20260331)
    ap.add_argument("--early-blocks-threshold", type=int, default=12)
    ap.add_argument("--out-dir", default="analysis/score_gt6_10000x3")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    chosen = load_sample_seed_cases(Path(args.seeds_dir), args.difficulty, args.sample_size)

    tasks = [
        {
            "seed_case": seed_case,
            "runs": args.runs,
            "action_seconds": args.action_seconds,
            "max_actions": args.max_actions,
            "policy": args.policy,
            "game_mode": args.game_mode,
            "base_seed": args.base_seed,
            "difficulty": args.difficulty,
            "sample_size": len(chosen),
            "engine": args.engine,
        }
        for seed_case in chosen
    ]

    detail_rows: List[dict] = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for idx, chunk in enumerate(pool.map(simulate_seed_runs, tasks, chunksize=20), start=1):
            detail_rows.extend(chunk)
            if idx % 250 == 0 or idx == len(tasks):
                print(f"progress {idx}/{len(tasks)} seeds")

    detail_rows.sort(key=lambda row: (row["seed"], int(row["runIndex"])))
    by_seed: Dict[str, List[dict]] = {}
    for row in detail_rows:
        by_seed.setdefault(str(row["seed"]), []).append(row)

    summary_rows = [aggregate_seed(rows, args.early_blocks_threshold) for rows in by_seed.values()]
    summary_rows.sort(key=lambda row: (float(row["challengeScore"]), float(row["avgScore"])), reverse=True)

    avg_scores = [float(row["avgScore"]) for row in summary_rows]
    score_p25 = percentile(avg_scores, 0.25)
    score_p55 = percentile(avg_scores, 0.55)
    score_p90 = percentile(avg_scores, 0.90)

    good_rows = []
    bad_rows = []
    for row in summary_rows:
        row["recommendation"] = recommendation(row)
        row["isGoodCandidate"] = 1 if classify_good(row, score_p55, score_p90) else 0
        row["isBadCandidate"] = 1 if classify_bad(row, score_p25) else 0
        if row["isGoodCandidate"]:
            good_rows.append(row)
        if row["isBadCandidate"]:
            bad_rows.append(row)

    def good_rank_key(row: dict):
        diff_rank = int(row["difficultyRank"])
        diff_center_penalty = abs(diff_rank - 10) * 16.0
        return (
            float(row["challengeScore"])
            + float(row["avgPeakStreak"]) * 5.0
            - float(row["scoreCV"]) * 30.0
            - diff_center_penalty
        )

    good_rows = sorted(good_rows, key=good_rank_key, reverse=True)
    daily_rows = good_rows[:366]
    bad_rows = sorted(
        bad_rows,
        key=lambda row: (
            float(row["earlyDeathRate"]),
            -float(row["avgBlocksPlaced"]),
            -float(row["avgScore"]),
        ),
        reverse=True,
    )

    detail_path = out_dir / "detail_runs.csv"
    summary_path = out_dir / "seed_summary.csv"
    daily_path = out_dir / "daily_challenge_366.csv"
    bad_path = out_dir / "bad_seed_watchlist.csv"
    report_path = out_dir / "report.md"

    detail_fields = [
        "seed",
        "templateId",
        "difficulty",
        "mode",
        "result",
        "score",
        "scoreFromPlacement",
        "scoreFromLines",
        "scoreFromStreakBonus",
        "blocksPlaced",
        "clearEvents",
        "rowsCleared",
        "colsCleared",
        "remainingTime",
        "peakStreak",
        "stake",
        "earned",
        "rtp",
        "policy",
        "policyKey",
        "runIndex",
        "sampleGroup",
    ]
    summary_fields = [
        "seed",
        "difficulty",
        "difficultyRank",
        "runs",
        "avgScore",
        "minScore",
        "maxScore",
        "scoreStd",
        "scoreCV",
        "avgBlocksPlaced",
        "minBlocksPlaced",
        "maxBlocksPlaced",
        "avgPeakStreak",
        "avgClearEvents",
        "avgPlacementScore",
        "avgLineScore",
        "avgStreakBonus",
        "earlyDeathRate",
        "noMoveRate",
        "actionLimitRate",
        "challengeScore",
        "isGoodCandidate",
        "isBadCandidate",
        "recommendation",
    ]
    write_csv(detail_path, detail_rows, detail_fields)
    write_csv(summary_path, summary_rows, summary_fields)
    write_csv(daily_path, daily_rows, summary_fields)
    write_csv(bad_path, bad_rows[:366], summary_fields)

    report_lines = [
        "# 分数模式 seed 筛选报告",
        "",
        f"- 筛选范围: difficulty {args.difficulty}",
        f"- 样本量: {len(chosen)} seeds",
        f"- 每个 seed 运行: {args.runs} 遍",
        f"- 策略: {args.policy}",
        f"- 模式: {args.game_mode}",
        f"- 评估引擎: {args.engine}",
        f"- 动作上限: {args.max_actions}",
        f"- 早死判定: NoMoves 且 blocksPlaced <= {args.early_blocks_threshold}",
        "",
        "## 总体统计",
        "",
        f"- 种子数: {len(summary_rows)}",
        f"- 明细局数: {len(detail_rows)}",
        f"- 平均 avgScore: {mean(avg_scores):.2f}",
        f"- good 候选数: {len(good_rows)}",
        f"- bad 候选数: {len(bad_rows)}",
        "",
        "## 推荐 seed（前 40）",
        "",
        "| seed | 难度 | avgScore | avgBlocks | avgPeak | 早死率 | 建议 |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in daily_rows[:40]:
        report_lines.append(
            f"| {row['seed']} | {row['difficulty']} | {row['avgScore']:.1f} | {row['avgBlocksPlaced']:.1f} | "
            f"{row['avgPeakStreak']:.1f} | {row['earlyDeathRate']:.0%} | {row['recommendation']} |"
        )

    report_lines.extend(
        [
            "",
            "## 高风险 seed（前 40）",
            "",
            "| seed | 难度 | avgScore | avgBlocks | 早死率 | noMove率 | 建议 |",
            "| --- | --- | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for row in bad_rows[:40]:
        report_lines.append(
            f"| {row['seed']} | {row['difficulty']} | {row['avgScore']:.1f} | {row['avgBlocksPlaced']:.1f} | "
            f"{row['earlyDeathRate']:.0%} | {row['noMoveRate']:.0%} | {row['recommendation']} |"
        )

    report_lines.extend(
        [
            "",
            "## 366 个每日挑战 seed",
            "",
            "| # | seed | 难度 | avgScore | avgBlocks | avgPeak |",
            "| ---: | --- | --- | ---: | ---: | ---: |",
        ]
    )
    for idx, row in enumerate(daily_rows, start=1):
        report_lines.append(
            f"| {idx} | {row['seed']} | {row['difficulty']} | {row['avgScore']:.1f} | "
            f"{row['avgBlocksPlaced']:.1f} | {row['avgPeakStreak']:.1f} |"
        )

    report_path.write_text("\n".join(report_lines), encoding="utf-8")

    print(f"saved detail: {detail_path}")
    print(f"saved summary: {summary_path}")
    print(f"saved daily: {daily_path}")
    print(f"saved bad: {bad_path}")
    print(f"saved report: {report_path}")


if __name__ == "__main__":
    main()
