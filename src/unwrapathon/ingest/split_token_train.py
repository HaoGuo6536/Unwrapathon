"""Review-grouped token-student training; reuse the established v2 custody helpers.

The CLI supplies its helper namespace explicitly, avoiding an import of scripts
or a second implementation of source loading, rating policy and receipt guards.
"""

import gc
import json
import os
from time import time

import numpy as np

from unwrapathon.ingest import split_token as token
from unwrapathon.ingest.split import (
    boundary_counts,
    cut_parts,
    fit_polarity,
    predict_polarity,
)
from unwrapathon.ingest.split_stage import (
    SPACE_RULE,
    V2_DATASETS,
    V2_SOURCES,
    SplitCache,
    load_params,
    space_payload,
)
from unwrapathon.themes.groups import grouping_algorithm

THRESHOLDS = sorted({i / 100 for i in range(5, 101)} | {i / 1000 for i in range(981, 1000)}
                    | {1 - m * 10. ** -k for m in (5, 2, 1) for k in range(3, 8)})
THRESHOLDS += [float(np.nextafter(1., np.inf))]


def predictions(reviews, predictor):
    result = []
    for review in reviews:
        gaps, probability, excluded = predictor.probabilities(review["content"])
        result.append(review | {"features": token.probability_features(gaps, probability, excluded)})
    return result


def score(api, reviews, threshold):
    counts, false, singles, cuts = np.zeros(3, dtype=int), 0, 0, []
    for review in reviews:
        offsets = token.token_cuts(review["content"], review["features"], {"threshold": threshold})
        counts += boundary_counts(review["content"], offsets, review["boundaries"])
        if review["selection_half"] == "random" and len(review["points"]) == 1:
            singles += 1
            false += bool(offsets)
        cuts.append({"record_id": review["record_id"], "cuts": offsets})
    return {"boundary": api.counts_metrics(counts), "false_splits": false, "single_reviews": singles,
            "false_split_rate": false / singles if singles else None, "outcomes": cuts,
            "held_reviews": len(reviews), "cut_reviews": sum(bool(row["cuts"]) for row in cuts),
            "cut_share": sum(bool(row["cuts"]) for row in cuts) / len(reviews) if reviews else None}


def choose_threshold(api, reviews):
    api.require_train(reviews)
    curve = []
    for threshold in THRESHOLDS:
        result = score(api, reviews, threshold)
        if not result["single_reviews"]:
            raise ValueError("No random single-point inner reviews for token calibration")
        curve.append({"threshold": threshold, **{k: v for k, v in result.items() if k != "outcomes"}})
    eligible = [row for row in curve if row["false_split_rate"] <= .035]
    chosen = max(eligible, key=lambda row: (row["boundary"]["f1"], -row["threshold"]))
    return chosen["threshold"], curve


def inner_selection(api, reviews, recipe, fit_log):
    api.require_train(reviews)
    oof, folds = [None] * len(reviews), []
    for fitting_ids, held_ids in api.source_folds(reviews, 4):
        fitting, held = [reviews[i] for i in fitting_ids], [reviews[i] for i in held_ids]
        model, timing = token.fit(fitting, recipe)
        fit_log.append(timing)
        for i, row in zip(held_ids, predictions(held, model), strict=True):
            oof[i] = row
        folds.append({"fit_review_ids": [r["record_id"] for r in fitting],
                      "held_review_ids": [r["record_id"] for r in held], "fit": timing})
        del model
        gc.collect()
    threshold, curve = choose_threshold(api, oof)
    return threshold, {"folds": folds, "curve": curve}


def fitted_fold(api, fitting, held, recipe, fit_log):
    threshold, inner = inner_selection(api, fitting, recipe, fit_log)
    model, timing = token.fit(fitting, recipe)
    fit_log.append(timing)
    result = score(api, predictions(held, model), threshold)
    del model
    gc.collect()
    return {**result, "threshold": threshold, "inner": inner, "fit": timing,
            "fit_review_ids": [r["record_id"] for r in fitting],
            "held_review_ids": [r["record_id"] for r in held]}


def cross_validate(api, reviews, recipe, *, outer=5):
    api.require_train(reviews)
    folds, fit_log = [], []
    for number, (fit_ids, held_ids) in enumerate(api.source_folds(reviews, outer), 1):
        result = fitted_fold(api, [reviews[i] for i in fit_ids], [reviews[i] for i in held_ids], recipe, fit_log)
        folds.append(result)
        print("TOKEN OUTER " + str(number) + ": " + json.dumps({k: result[k] for k in
              ("boundary", "false_splits", "single_reviews", "threshold")}), flush=True)
    counts = [sum(f["boundary"][key] for f in folds) for key in ("tp", "fp", "fn")]
    false, singles = sum(f["false_splits"] for f in folds), sum(f["single_reviews"] for f in folds)
    return {"boundary": api.counts_metrics(counts), "false_splits": false, "single_reviews": singles,
            "false_split_rate": false / singles if singles else None, "folds": folds, "fits": fit_log}


def identity(api, sources):
    import torch
    import transformers

    return api.source_fingerprints(sources) | {
        "features": token.FEATURES, "token_recipe": token.RECIPE,
        "torch_version": torch.__version__, "transformers_version": transformers.__version__,
        "tokenizer_sha256": token.tokenizer_hash(token.tokenizer_for(token.RECIPE)),
        "initial_encoder_sha256": token.encoder_hash(),
    }


def artifacts(api, args):
    label = api.v2_label(args.label)
    result = [args.output_dir / f"{kind}_v3_{label}.{extension}" for kind, extension in
              (("params", "json"), ("development", "json"), ("weights", "safetensors"))]
    if any(path.exists() for path in result):
        raise FileExistsError("v3 label already exists; artifacts are never overwritten")
    return result


def source_rows(api, loaded, split, memo=None):
    reviews, mapping = [], {}
    for source in loaded:
        rows, mapping[source.spec.name] = api.source_reviews(source, split)
        if not rows:
            raise ValueError("Empty token source")
        if memo is not None:
            rows = [r | {"span_vectors": memo.encode([p["span"] for p in r["points"]])} for r in rows]
        reviews.extend(rows)
    return reviews, mapping


def train(api, args, sources, fingerprint, loaded, memo):
    api.check_v2_receipt(args.output_dir)
    params_path, development_path, weights_path = artifacts(api, args)
    reviews, mapping = source_rows(api, loaded, "train")
    development = cross_validate(api, reviews, token.RECIPE)
    transfer, fit_log = {}, []
    for name in sorted({r["source"] for r in reviews}):
        fitting, held = [r for r in reviews if r["source"] != name], [r for r in reviews if r["source"] == name]
        result = fitted_fold(api, fitting, held, token.RECIPE, fit_log)
        result["passed"] = bool(result["single_reviews"] > 0 and result["false_split_rate"] <= .05
                                and result["boundary"]["tp"] > 0)
        transfer[name] = result
        print("TOKEN LOSO " + name + ": " + json.dumps({k: result[k] for k in
              ("boundary", "false_splits", "single_reviews", "cut_share", "passed")}), flush=True)
    threshold, selection = inner_selection(api, reviews, token.RECIPE, fit_log)
    predictor, final_fit = token.fit(reviews, token.RECIPE)
    policy = api.training_rating_policy(reviews)
    spans, _ = source_rows(api, loaded, "train", memo)
    polarity = fit_polarity(*api.polarity_data(api.impute_reviews(spans, policy)))
    promoted = bool({s.spec.name for s in loaded} == set(V2_SOURCES)
                    and development["boundary"]["f1"] >= .7 and development["single_reviews"] > 0
                    and development["false_split_rate"] <= .05 and all(r["passed"] for r in transfer.values()))
    space_rule = {"rule": SPACE_RULE, "dimension": len(loaded[0].space.corpus_mean),
                  "accepted_datasets": list(V2_DATASETS), "grouping_algorithm": grouping_algorithm(),
                  "training_spaces": {s.spec.name: api.digest(space_payload(s.space)) for s in loaded},
                  "loso": {name: {k: row[k] for k in ("boundary", "false_splits", "single_reviews", "passed",
                                                     "cut_reviews", "held_reviews", "cut_share")}
                           for name, row in transfer.items()}}
    named = named_cases(api, predictor, threshold)
    stats = {"kind": "TRAIN development, NOT E8", "identity": fingerprint, "train": mapping,
             "cv": development, "loso": transfer, "final_selection": selection,
             "final_fit": final_fit, "fits": fit_log, "threshold": threshold, "recipe": token.RECIPE,
             "rating_policy": policy, "promoted": promoted, "named_train_fit": named, "test": "NOT SCORED"}
    if identity(api, sources) != fingerprint:
        raise ValueError("Source inputs changed during token training; no params published")
    api.check_v2_receipt(args.output_dir)
    artifacts(api, args)
    boundary = token.artifact_boundary(predictor, weights_path, threshold)
    params = {"identity": fingerprint, "features": token.FEATURES, "candidate_limit": None, "m": 0,
              "boundary": boundary, "polarity": polarity, "rating_policy": policy, "space_policy": space_rule,
              "promoted": promoted, "promotion_cv": {k: development[k] for k in
                ("boundary", "false_splits", "single_reviews", "false_split_rate")},
              "test_receipt": (args.output_dir / api.V2_RECEIPT).resolve().as_posix(),
              "membership_snapshot": "multi-source-pass1", "v1_test": "retired; never scored"}
    api.exclusive_json(development_path, stats)
    api.exclusive_json(params_path, params)
    print("V3 TRAIN RESULT: " + json.dumps({"params": str(params_path), "promoted": promoted,
          "cv": params["promotion_cv"], "threshold": threshold}), flush=True)
    return params, stats


def named_cases(api, predictor, threshold):
    result = []
    for text, expected in api.NAMED:
        gaps, probability, excluded = predictor.probabilities(text)
        cuts = token.token_cuts(text, token.probability_features(gaps, probability, excluded), {"threshold": threshold})
        result.append({"content": text, "cuts": cuts, "parts": cut_parts(text, cuts),
                       "expected_cut": expected, "passed": bool(cuts) == expected})
    return result


def score_test(api, args, sources, fingerprint, loaded, memo):
    api.check_v2_receipt(args.output_dir)
    if args.output_dir.resolve() != api.OUTPUT.resolve():
        raise ValueError("v2 TEST scoring requires production data/cache/splitter output root")
    params, pin = load_params(args.params, args.params_sha256)
    if (params["features"] != token.FEATURES or params["identity"] != fingerprint
            or params["test_receipt"] != (args.output_dir / api.V2_RECEIPT).resolve().as_posix()):
        raise ValueError("Token params inputs or experiment receipt path changed")
    path = args.output_dir / f"test_results_v3_{api.v2_label(args.label)}.json"
    if path.exists():
        raise FileExistsError("Token TEST result exists")
    predictor = token.load_predictor(args.params, params["boundary"])
    if identity(api, sources) != fingerprint or api.file_hash(args.params) != pin:
        raise ValueError("Inputs changed before receipt")
    api.claim_v2_receipt(args.output_dir, {"started_unix": time(), "params_sha256": pin, "identity": fingerprint})
    rows, mapping = source_rows(api, loaded, "test", memo)
    rows = predictions(api.impute_reviews(rows, params["rating_policy"]), predictor)
    threshold = params["boundary"]["threshold"]
    result = score(api, rows, threshold)
    vectors, ratings, truth = api.polarity_data(rows)
    predicted = predict_polarity(vectors, ratings, params["polarity"])
    result.update(polarity_accuracy=float(api.accuracy_score(truth, predicted)),
                  polarity_macro_f1=float(api.f1_score(truth, predicted, labels=api.POLARITIES,
                                                      average="macro", zero_division=0)))
    per_source, synthetic, named = {}, [], []
    for source in loaded:
        subset = [r for r in rows if r["source"] == source.spec.name]
        per_source[source.spec.name] = score(api, subset, threshold)
        cases, generator = api.synthetic_joins(subset, source.memberships)
        per_source[source.spec.name]["synthetic_generator"] = generator
        for case in cases:
            gaps, probability, excluded = predictor.probabilities(case["content"])
            cuts = token.token_cuts(case["content"], token.probability_features(gaps, probability, excluded),
                                   params["boundary"])
            hits, extras, _ = boundary_counts(case["content"], cuts, [case["join"]])
            synthetic.append(case | {"source": source.spec.name, "cuts": cuts, "hit": bool(hits), "extras": extras})
        named.extend(row | {"source": source.spec.name} for row in named_cases(api, predictor, threshold))
    subsets = {"pooled": synthetic, "punctuation": [c for c in synthetic if c["punctuation"]],
               "no_punctuation": [c for c in synthetic if not c["punctuation"]]}
    subsets.update({s.spec.name: [c for c in synthetic if c["source"] == s.spec.name] for s in loaded})
    summaries = {key: {"cases": len(cases), "hits": sum(c["hit"] for c in cases),
                       "recall": sum(c["hit"] for c in cases) / len(cases) if cases else None}
                 for key, cases in subsets.items()}
    passed = (result["boundary"]["f1"] >= .7 and result["single_reviews"] > 0 and result["false_split_rate"] <= .05
              and summaries["pooled"]["cases"] > 0 and summaries["pooled"]["recall"] >= .8)
    result.update(per_source=per_source, mapping=mapping, synthetic=summaries, synthetic_cases=synthetic,
                  named=named, pooled_boundary_checks_passed=passed,
                  full_e8="PENDING mixed themes and final attribution")
    if (identity(api, sources) != fingerprint or api.file_hash(args.params) != pin
            or api.file_hash(token.weight_path(args.params, params["boundary"])) != params["boundary"]["weights_sha256"]):
        raise ValueError("Inputs changed during scoring; receipt retained, results not published")
    api.exclusive_json(path, result)
    return result


def run(api, args):
    api.check_v2_receipt(args.output_dir)
    if args.score_test and args.output_dir.resolve() != api.OUTPUT.resolve():
        raise ValueError("v2 TEST scoring requires production data/cache/splitter output root")
    if not args.source or args.retrain_recipe:
        raise ValueError("Token v3 needs --source inputs, never --retrain-recipe")
    if args.train:
        artifacts(api, args)
    elif not args.params or not args.params_sha256 or not args.label:
        raise ValueError("Token scoring requires explicit params, SHA-256 and label")
    lock = args.output_dir / "v2.active.json"
    api.exclusive_json(lock, {"pid": os.getpid(), "mode": "train" if args.train else "score-test"})
    memo = None
    try:
        api.check_v2_receipt(args.output_dir)
        sources = api.source_specs(args.source)
        fingerprint = identity(api, sources)
        loaded = api.load_sources(sources)
        token.configure(token.RECIPE)
        memo = SplitCache(api.Embedder(model_name=fingerprint["model_name"], fallback=None, batch_size=1), args.output_dir / "v3_cache")
        if args.train:
            train(api, args, sources, fingerprint, loaded, memo)
        else:
            score_test(api, args, sources, fingerprint, loaded, memo)
    finally:
        if memo is not None:
            memo.close()
        lock.unlink()
    return 0
