#!/usr/bin/env python3
import argparse
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from simulator import DEFAULT_POLICY, GRID_SIZE, SHAPE_BY_ID, can_place, count_active_cells, full_rows_cols, normalize_policy, parse_difficulty


@dataclass
class Piece:
    shape_id: str
    shape: List[List[int]]
    seq_index: int


def difficulty_rank(diff: str) -> int:
    token = (diff or "").strip().upper()
    if token == "EASY":
        return 0
    if token.startswith("D"):
        try:
            return int(token[1:])
        except Exception:
            return -1
    if token.startswith("R"):
        try:
            return 100 + int(token[1:])
        except Exception:
            return 100
    return -1


def is_d7_or_harder(seed_name: str) -> bool:
    return difficulty_rank(parse_difficulty(seed_name)) >= 7


def stable_name_hash(name: str) -> int:
    x = 2166136261
    for ch in name:
        x ^= ord(ch)
        x = (x * 16777619) & 0xFFFFFFFF
    return x


def percentile(values: List[float], p: float) -> float:
    if not values:
        return 0.0
    arr = sorted(values)
    if len(arr) == 1:
        return float(arr[0])
    pos = (len(arr) - 1) * p
    lo = int(pos)
    hi = min(lo + 1, len(arr) - 1)
    frac = pos - lo
    return float(arr[lo] * (1.0 - frac) + arr[hi] * frac)


def mean(values: List[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def build_initial_grid(seed_case: dict) -> List[List[int]]:
    grid = [[0] * GRID_SIZE for _ in range(GRID_SIZE)]
    initial = seed_case["initialGrid"]
    for r in range(GRID_SIZE):
        bits = initial[r] if r < len(initial) else 0
        for c in range(GRID_SIZE):
            grid[r][c] = 1 if ((bits >> (GRID_SIZE - 1 - c)) & 1) else 0
    return grid


def load_seed_case_from_path(path: Path) -> Optional[dict]:
    with path.open("r", encoding="utf-8") as f:
        line = f.readline().strip()
        if not line:
            return None
        data = json.loads(line)
    return {
        "file": path.name,
        "name": data.get("case_hash", path.stem),
        "initialGrid": data.get("initial_grid", [0] * GRID_SIZE),
        "blockIds": [x.get("block_id") for x in data.get("block_sequence", []) if x.get("block_id")],
    }


def collect_candidate_paths(seeds_dir: Path, sample_per_difficulty: int) -> List[Path]:
    if seeds_dir.name != "ExportSeeds" and (seeds_dir / "ExportSeeds").is_dir():
        seeds_dir = seeds_dir / "ExportSeeds"

    buckets: Dict[str, List[Path]] = {}
    for path in seeds_dir.glob("*.jsonl"):
        diff = parse_difficulty(path.stem)
        if difficulty_rank(diff) < 7:
            continue
        buckets.setdefault(diff, []).append(path)

    selected: List[Path] = []
    for diff in sorted(buckets.keys(), key=difficulty_rank):
        paths = sorted(buckets[diff], key=lambda p: stable_name_hash(p.name))
        if sample_per_difficulty > 0:
            paths = paths[:sample_per_difficulty]
        selected.extend(paths)
    return selected


def apply_shape_and_clear(base_grid: List[List[int]], shape: List[List[int]], rr: int, cc: int):
    temp = [row[:] for row in base_grid]
    for i, row in enumerate(shape):
        for j, v in enumerate(row):
            if v:
                temp[rr + i][cc + j] = 1
    rows, cols = full_rows_cols(temp)
    if rows or cols:
        for r in rows:
            for c in range(GRID_SIZE):
                temp[r][c] = 0
        for c in cols:
            for r in range(GRID_SIZE):
                temp[r][c] = 0
    return temp, rows, cols


def has_any_placement(base_grid: List[List[int]], shape: List[List[int]]) -> bool:
    for rr in range(GRID_SIZE):
        for cc in range(GRID_SIZE):
            if can_place(base_grid, shape, rr, cc):
                return True
    return False


def compute_move_points(fill_cells: int, line_count: int, streak: int, gap_since_clear: int) -> Tuple[int, int, int]:
    if line_count <= 0:
        return fill_cells, streak, gap_since_clear + 1 if streak > 0 else 0

    base_points = fill_cells + (10 * line_count)
    active_chain = streak > 0 and gap_since_clear <= 3
    multiplier = streak if active_chain else 1
    scored = base_points * multiplier
    next_streak = (streak + 1) if active_chain else 1
    return scored, next_streak, 0


def expire_streak(streak: int, gap_since_clear: int) -> Tuple[int, int]:
    if streak > 0 and gap_since_clear > 3:
        return 0, 0
    return streak, gap_since_clear


def base_move_detail(
    base_grid: List[List[int]],
    pieces: List[Optional[Piece]],
    pick_idx: int,
    rr: int,
    cc: int,
    streak: int,
    gap_since_clear: int,
) -> dict:
    piece = pieces[pick_idx]
    assert piece is not None
    fill_cells = count_active_cells(piece.shape)
    grid_after, rows, cols = apply_shape_and_clear(base_grid, piece.shape, rr, cc)
    lines = len(rows) + len(cols)
    move_points, next_streak, next_gap = compute_move_points(fill_cells, lines, streak, gap_since_clear)
    next_streak, next_gap = expire_streak(next_streak, next_gap)

    remain = [pp for idx, pp in enumerate(pieces) if idx != pick_idx and pp is not None]
    fit_count = sum(1 for rp in remain if has_any_placement(grid_after, rp.shape))
    free_after = sum(1 for r in range(GRID_SIZE) for c in range(GRID_SIZE) if grid_after[r][c] == 0)
    return {
        "grid_after": grid_after,
        "rows": rows,
        "cols": cols,
        "lines": lines,
        "fill": fill_cells,
        "move_points": move_points,
        "next_streak": next_streak,
        "next_gap": next_gap,
        "free_after": free_after,
        "fit_count": fit_count,
    }


def score_survival(detail: dict) -> float:
    return (
        (detail["move_points"] * 16.0)
        + (detail["lines"] * 140.0)
        + (detail["fit_count"] * 80.0)
        + detail["free_after"]
        - (detail["fill"] * 1.5)
    )


def top_piece_moves(
    base_grid: List[List[int]],
    pieces: List[Optional[Piece]],
    pick_idx: int,
    streak: int,
    gap_since_clear: int,
    limit: int,
):
    out = []
    piece = pieces[pick_idx]
    assert piece is not None
    for rr in range(GRID_SIZE):
        for cc in range(GRID_SIZE):
            if not can_place(base_grid, piece.shape, rr, cc):
                continue
            detail = base_move_detail(base_grid, pieces, pick_idx, rr, cc, streak, gap_since_clear)
            score = score_survival(detail)
            out.append((score, rr, cc, detail))
    out.sort(key=lambda x: x[0], reverse=True)
    return out[:limit]


def best_second_step(first_detail: dict, remain_pieces: List[Optional[Piece]]) -> float:
    second_best = -1e18
    live_pieces = [p for p in remain_pieces if p is not None]
    if not live_pieces:
        return 0.0

    for pick_idx, piece in enumerate(remain_pieces):
        if piece is None:
            continue
        moves = top_piece_moves(
            first_detail["grid_after"],
            remain_pieces,
            pick_idx,
            first_detail["next_streak"],
            first_detail["next_gap"],
            limit=8,
        )
        if not moves:
            continue
        second_best = max(second_best, moves[0][0])
    return second_best


def choose_move(
    grid: List[List[int]],
    pieces: List[Optional[Piece]],
    streak: int,
    gap_since_clear: int,
    rng: random.Random,
    policy_mode: str,
):
    moves = []
    for i, piece in enumerate(pieces):
        if piece is None:
            continue
        for rr in range(GRID_SIZE):
            for cc in range(GRID_SIZE):
                if not can_place(grid, piece.shape, rr, cc):
                    continue
                detail = base_move_detail(grid, pieces, i, rr, cc, streak, gap_since_clear)
                score = score_survival(detail)
                moves.append({"score": score, "tie": rng.random(), "i": i, "r": rr, "c": cc, "detail": detail})

    if not moves:
        return None

    if policy_mode == "survival_mobility":
        moves.sort(key=lambda m: (m["score"], m["tie"]), reverse=True)
        return moves[0]

    moves.sort(key=lambda m: (m["score"], m["tie"]), reverse=True)
    top = moves[: min(24, len(moves))]
    for move in top:
        first = move["detail"]
        remain = [pp if idx != move["i"] else None for idx, pp in enumerate(pieces)]
        second_best = best_second_step(first, remain)
        if second_best < -1e17:
            second_best = first["free_after"] + (first["fit_count"] * 40.0)
        if policy_mode == "lookahead_2ply":
            move["score"] = move["score"] + (0.68 * second_best) + (first["fit_count"] * 12.0)
        else:
            move["score"] = move["score"] + (0.82 * second_best) + (first["fit_count"] * 16.0)

    top.sort(key=lambda m: (m["score"], m["tie"]), reverse=True)
    return top[0]


def simulate_score_mode(
    seed_case: dict,
    rng: random.Random,
    policy: str = DEFAULT_POLICY,
    max_actions: int = 150,
    action_seconds: float = 3.0,
) -> dict:
    grid = build_initial_grid(seed_case)
    block_ids = seed_case["blockIds"]
    if not block_ids:
        raise ValueError(f"seed has empty sequence: {seed_case['name']}")

    seq_cursor = 0
    placed = 0
    clear_events = 0
    rows_cleared = 0
    cols_cleared = 0
    total_score = 0
    score_from_placement = 0
    score_from_lines = 0
    score_from_streak_bonus = 0
    streak = 0
    gap_since_clear = 0
    peak_streak = 0

    def next_piece_triplet() -> List[Optional[Piece]]:
        nonlocal seq_cursor
        pieces: List[Optional[Piece]] = []
        for _ in range(3):
            idx = seq_cursor % len(block_ids)
            sid = block_ids[idx]
            pieces.append(Piece(shape_id=sid, shape=SHAPE_BY_ID[sid], seq_index=seq_cursor))
            seq_cursor += 1
        return pieces

    pieces = next_piece_triplet()
    actions = 0
    policy_mode = normalize_policy(policy)
    while actions < max_actions:
        choice = choose_move(grid, pieces, streak, gap_since_clear, rng, policy_mode)
        if choice is None:
            break

        piece = pieces[choice["i"]]
        assert piece is not None
        detail = choice["detail"]
        lines = detail["lines"]
        fill = detail["fill"]

        grid = detail["grid_after"]
        placed += 1
        actions += 1
        total_score += detail["move_points"]
        if lines > 0:
            clear_events += 1
            rows_cleared += len(detail["rows"])
            cols_cleared += len(detail["cols"])
            active_chain = streak > 0 and gap_since_clear <= 3
            multiplier = streak if active_chain else 1
            base_move = fill + (10 * lines)
            score_from_placement += fill
            score_from_lines += 10 * lines
            score_from_streak_bonus += base_move * max(0, multiplier - 1)
            streak = detail["next_streak"]
            gap_since_clear = 0
            peak_streak = max(peak_streak, streak)
        else:
            score_from_placement += fill
            if streak > 0:
                gap_since_clear += 1
                streak, gap_since_clear = expire_streak(streak, gap_since_clear)

        pieces[choice["i"]] = None
        if all(p is None for p in pieces):
            pieces = next_piece_triplet()

        if choose_move(grid, pieces, streak, gap_since_clear, rng, policy_mode) is None:
            break

    result = "ActionLimit" if actions >= max_actions else "NoMoves"
    remaining_time = max(0.0, 180.0 - (actions * action_seconds))
    return {
        "seed": seed_case["name"],
        "difficulty": parse_difficulty(seed_case["name"]),
        "mode": "score",
        "result": result,
        "score": total_score,
        "blocksPlaced": placed,
        "clearEvents": clear_events,
        "rowsCleared": rows_cleared,
        "colsCleared": cols_cleared,
        "scoreFromPlacement": score_from_placement,
        "scoreFromLines": score_from_lines,
        "scoreFromStreakBonus": score_from_streak_bonus,
        "peakStreak": peak_streak,
        "endedByNoMoves": actions < max_actions,
        "remainingTime": remaining_time,
    }


def select_candidates(rows: List[dict], top_k: int) -> Tuple[List[dict], Dict[str, float]]:
    score_cut = percentile([r["avgScore"] for r in rows], 0.60)
    blocks_cut = percentile([r["avgBlocksPlaced"] for r in rows], 0.45)
    early_cut = percentile([r["earlyDeathRate"] for r in rows], 0.50)
    streak_cut = percentile([r["avgPeakStreak"] for r in rows], 0.50)

    filtered = [
        r
        for r in rows
        if r["avgScore"] >= score_cut
        and r["avgBlocksPlaced"] >= blocks_cut
        and r["earlyDeathRate"] <= early_cut
        and r["avgPeakStreak"] >= streak_cut
    ]
    if len(filtered) < top_k:
        filtered = [
            r for r in rows if r["avgScore"] >= score_cut and r["avgBlocksPlaced"] >= blocks_cut and r["earlyDeathRate"] <= early_cut
        ]

    filtered.sort(
        key=lambda r: (
            r["compositeScore"],
            r["avgScore"],
            r["avgBlocksPlaced"],
            r["avgPeakStreak"],
        ),
        reverse=True,
    )
    return filtered[:top_k], {
        "score_cut": score_cut,
        "blocks_cut": blocks_cut,
        "early_cut": early_cut,
        "streak_cut": streak_cut,
    }


def main():
    ap = argparse.ArgumentParser(description="Select suitable D7+ seeds for score mode.")
    ap.add_argument("--seeds-dir", default="/Users/chase.wang/Documents/New project 13/ExportSeeds")
    ap.add_argument("--policy", default=DEFAULT_POLICY)
    ap.add_argument("--max-actions", type=int, default=150)
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--rng-seed", type=int, default=20260330)
    ap.add_argument("--top-k", type=int, default=20)
    ap.add_argument("--sample-per-difficulty", type=int, default=120)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    candidate_paths = collect_candidate_paths(Path(args.seeds_dir), args.sample_per_difficulty)
    seed_cases = [case for case in (load_seed_case_from_path(path) for path in candidate_paths) if case is not None]
    if not seed_cases:
        raise SystemExit("No D7+ seeds found.")

    aggregates = []
    for seed_case in seed_cases:
        runs = []
        for rep in range(max(1, args.repeats)):
            seed_rng = random.Random(args.rng_seed + (rep * 1000003) + stable_name_hash(seed_case["name"]))
            runs.append(simulate_score_mode(seed_case, seed_rng, args.policy, args.max_actions))

        avg_score = mean([r["score"] for r in runs])
        avg_blocks = mean([r["blocksPlaced"] for r in runs])
        avg_clears = mean([r["clearEvents"] for r in runs])
        avg_peak_streak = mean([r["peakStreak"] for r in runs])
        early_death_rate = sum(1 for r in runs if r["blocksPlaced"] < 20) / len(runs)
        ended_by_nomoves_rate = sum(1 for r in runs if r["endedByNoMoves"]) / len(runs)
        aggregates.append(
            {
                "seed": seed_case["name"],
                "difficulty": parse_difficulty(seed_case["name"]),
                "avgScore": round(avg_score, 2),
                "avgBlocksPlaced": round(avg_blocks, 2),
                "avgClearEvents": round(avg_clears, 2),
                "avgPeakStreak": round(avg_peak_streak, 2),
                "earlyDeathRate": round(early_death_rate, 3),
                "endedByNoMovesRate": round(ended_by_nomoves_rate, 3),
            }
        )

    score_values = [r["avgScore"] for r in aggregates]
    block_values = [r["avgBlocksPlaced"] for r in aggregates]
    streak_values = [r["avgPeakStreak"] for r in aggregates]
    for row in aggregates:
        score_norm = row["avgScore"] / max(1.0, percentile(score_values, 0.95))
        block_norm = row["avgBlocksPlaced"] / max(1.0, percentile(block_values, 0.95))
        streak_norm = row["avgPeakStreak"] / max(1.0, percentile(streak_values, 0.95))
        stability_norm = 1.0 - row["earlyDeathRate"]
        row["compositeScore"] = round(
            (score_norm * 0.50) + (block_norm * 0.28) + (streak_norm * 0.12) + (stability_norm * 0.10),
            4,
        )

    picks, cuts = select_candidates(aggregates, args.top_k)
    print(f"D7+ seeds evaluated: {len(seed_cases)}")
    print(f"sample_per_difficulty: {args.sample_per_difficulty}")
    print(
        "thresholds:",
        f"score>={cuts['score_cut']:.2f}",
        f"blocks>={cuts['blocks_cut']:.2f}",
        f"earlyDeath<={cuts['early_cut']:.3f}",
        f"peakStreak>={cuts['streak_cut']:.2f}",
    )
    print("")
    for idx, row in enumerate(picks, start=1):
        print(
            f"{idx:02d}. {row['seed']}  diff={row['difficulty']}  "
            f"score={row['avgScore']:.2f}  blocks={row['avgBlocksPlaced']:.2f}  "
            f"clears={row['avgClearEvents']:.2f}  peakStreak={row['avgPeakStreak']:.2f}  "
            f"earlyDeath={row['earlyDeathRate']:.3f}  composite={row['compositeScore']:.4f}"
        )

    if args.out:
        out_path = Path(args.out)
        out_path.write_text(
            "\n".join(
                [
                    "seed,difficulty,avgScore,avgBlocksPlaced,avgClearEvents,avgPeakStreak,earlyDeathRate,endedByNoMovesRate,compositeScore"
                ]
                + [
                    ",".join(
                        [
                            row["seed"],
                            row["difficulty"],
                            str(row["avgScore"]),
                            str(row["avgBlocksPlaced"]),
                            str(row["avgClearEvents"]),
                            str(row["avgPeakStreak"]),
                            str(row["earlyDeathRate"]),
                            str(row["endedByNoMovesRate"]),
                            str(row["compositeScore"]),
                        ]
                    )
                    for row in sorted(aggregates, key=lambda x: x["compositeScore"], reverse=True)
                ]
            )
            + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
