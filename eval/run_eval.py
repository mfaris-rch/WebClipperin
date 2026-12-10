"""ClipKu AI v3.0 — Reproducible Moment Retrieval Eval Harness.

Mengukur akurasi nyata rekomendasi Top-3 clip pada 10 video contoh / 20 pertanyaan momen.
Hasil disimpan ke data/eval.json agar dibaca langsung oleh endpoint GET /api/eval.

Cara pakai:
  python eval/run_eval.py                 # eval mode Lite (tanpa API key)
  python eval/run_eval.py --mode gemini   # eval dengan Gemini 4 Hydrogen (butuh GEMINI_API_KEY)
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import ai, analyzer, config  # noqa: E402


def _build_signals(video):
    dur = float(video["duration"])
    hots = video.get("hot_windows") or []
    energy = []
    heatmap = []
    t = 0.0
    while t < dur:
        rms = 320.0
        for s, e, _, h_rms in hots:
            if s <= t <= e:
                rms = max(rms, float(h_rms))
        energy.append((t, rms))
        t += 0.5
    for idx in range(0, int(dur), 10):
        s0, e0 = float(idx), min(dur, float(idx + 10))
        val = 0.18
        for hs, he, hval, _ in hots:
            if he > s0 and hs < e0:
                val = max(val, float(hval))
        heatmap.append({"start_time": s0, "end_time": e0, "value": round(val, 2)})
    return energy, heatmap


def _overlap(a0, a1, b0, b1):
    return max(0.0, min(a1, b1) - max(a0, b0))


def _iou(a0, a1, b0, b1):
    inter = _overlap(a0, a1, b0, b1)
    union = max(1e-6, max(a1, b1) - min(a0, b0))
    return inter / union


def run_eval(mode="lite", dataset_path=None, out_path=None):
    dataset_path = Path(dataset_path or (ROOT / "eval" / "dataset.json"))
    out_path = Path(out_path or (ROOT / "data" / "eval.json"))
    ds = json.loads(dataset_path.read_text(encoding="utf-8"))

    use_gemini = (mode == "gemini") and config.ai_configured()
    effective_mode = f"full ({config.ai_model()})" if use_gemini else "lite (4-factor heuristic)"

    total_queries = 0
    top1_hits = 0
    top3_hits = 0
    best_overlaps = []
    best_ious = []
    per_video = []

    for v in ds["videos"]:
        segs = [(float(s), float(e), str(tx)) for s, e, tx in v["segments"]]
        dur = float(v["duration"])
        energy, heatmap = _build_signals(v)
        clips = analyzer.find_clips(segs, energy, dur, max_clips=6, target=36.0, step=4.0, heatmap=heatmap)
        if use_gemini and clips:
            reranked = ai.rerank_clips(clips)
            if reranked:
                prov = config.ai_provider() or "gemini"
                for i, c in enumerate(clips):
                    r = reranked.get(i)
                    if r:
                        analyzer.compute_viral_score(c, llm_score=r["score"], mode=prov)
                        c["category"] = r["category"]
                        if r.get("reason"):
                            c["viral_reason"] = r["reason"]
                clips.sort(key=lambda c: (-c["score"], c["start"]))

        top3 = clips[:3]
        v_hits = 0
        q_results = []
        for q in v["queries"]:
            total_queries += 1
            gs, ge = float(q["gt_start"]), float(q["gt_end"])
            ov_top1 = _overlap(top3[0]["start"], top3[0]["end"], gs, ge) if top3 else 0.0
            iou_top1 = _iou(top3[0]["start"], top3[0]["end"], gs, ge) if top3 else 0.0
            hit1 = (ov_top1 >= 10.0) or (iou_top1 >= 0.30)

            best_ov, best_iou, matched_rank = 0.0, 0.0, None
            for rank, c in enumerate(top3, 1):
                ov = _overlap(c["start"], c["end"], gs, ge)
                iu = _iou(c["start"], c["end"], gs, ge)
                if iu > best_iou:
                    best_iou = iu
                    best_ov = ov
                    matched_rank = rank
            hit3 = (best_ov >= 10.0) or (best_iou >= 0.30)

            if hit1:
                top1_hits += 1
            if hit3:
                top3_hits += 1
                v_hits += 1
            best_overlaps.append(best_ov)
            best_ious.append(best_iou)
            q_results.append({
                "id": q["id"],
                "question": q["question"],
                "gt": [gs, ge],
                "hit_top1": hit1,
                "hit_top3": hit3,
                "matched_rank": matched_rank if hit3 else None,
                "best_overlap_sec": round(best_ov, 1),
                "best_iou": round(best_iou, 3),
            })

        per_video.append({
            "video_id": v["id"],
            "title": v["title"],
            "top3_clips": [
                {"start": c["start"], "end": c["end"], "score": c["score"], "category": c["category"]}
                for c in top3
            ],
            "queries_hit_top3": v_hits,
            "queries_total": len(v["queries"]),
            "queries": q_results,
        })

    result = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "mode": effective_mode,
        "dataset": dataset_path.name,
        "dataset_type": "synthetic_fixture",
        "dataset_note": "Fixture sintetis: transkrip dan sinyal audio/heatmap buatan untuk regression test logika find_clips (bukan video YouTube nyata).",
        "hit_criterion": "overlap >= 10.0s OR IoU >= 0.30 against Top-3 clips",
        "summary": {
            "total_videos": len(ds["videos"]),
            "total_queries": total_queries,
            "top1_hits": top1_hits,
            "top1_hit_rate_pct": round(100.0 * top1_hits / max(1, total_queries), 1),
            "top3_hits": top3_hits,
            "top3_hit_rate_pct": round(100.0 * top3_hits / max(1, total_queries), 1),
            "mean_best_overlap_sec": round(sum(best_overlaps) / max(1, len(best_overlaps)), 1),
            "mean_best_iou": round(sum(best_ious) / max(1, len(best_ious)), 3),
        },
        "videos": per_video,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["lite", "gemini"], default="lite")
    args = ap.parse_args()
    res = run_eval(mode=args.mode)
    s = res["summary"]
    print(f"Eval mode       : {res['mode']}")
    print(f"Videos / Queries: {s['total_videos']} / {s['total_queries']}")
    print(f"Top-1 Hit Rate  : {s['top1_hits']}/{s['total_queries']} ({s['top1_hit_rate_pct']}%)")
    print(f"Top-3 Hit Rate  : {s['top3_hits']}/{s['total_queries']} ({s['top3_hit_rate_pct']}%)")
    print(f"Mean Best IoU   : {s['mean_best_iou']} (overlap {s['mean_best_overlap_sec']}s)")
