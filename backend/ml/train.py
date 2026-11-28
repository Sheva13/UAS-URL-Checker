"""Latih model URL dan teks PhishLens, lalu tulis artefak runtime.

Jalankan dari folder ``backend`` setelah ``ml.prepare_data``:

    python -m ml.train --model text
    python -m ml.train --model url
    python -m ml.train --model all

Model teks menerima teks mentah (Pipeline TF-IDF + LogisticRegression). Model
URL menerima 28 fitur dari ``app.analyzers.features`` agar sama persis dengan
inferensi. Threshold dipilih dari validation set; test set tidak dipakai untuk
menyetel apa pun.
"""

import argparse
import gc
import hashlib
import json
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold, StratifiedKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import StandardScaler

from app.analyzers.features import FEATURE_NAMES, registered_domain, url_feature_vector

ML_DIR = Path(__file__).resolve().parent
DEFAULT_PROCESSED_DIR = ML_DIR / "datasets" / "processed"
DEFAULT_ARTIFACTS_DIR = ML_DIR / "artifacts"
SPLIT_NAMES = ("train", "val", "test")
MODEL_FILES = {"url": "url_model.pkl", "text": "text_model.pkl"}
MAX_ARTIFACT_BYTES = 25 * 1024 * 1024


def _today() -> str:
    return date.today().isoformat()


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")
    tmp.replace(path)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    records: list[dict] = []
    with path.open("r", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: JSON tidak valid ({exc})") from exc
            if not isinstance(payload, dict):
                raise ValueError(f"{path}:{line_no}: baris JSONL harus objek")
            records.append(payload)
    return records


def _positive_proba(model: Any, samples: Any) -> np.ndarray:
    """Probabilitas kelas 1, mengikuti kontrak ``ml_runtime``."""
    proba = model.predict_proba(samples)
    classes = list(getattr(model, "classes_", []))
    if len(classes) == 1:
        # Model satu kelas hanya punya satu kolom; jangan salah membacanya
        # sebagai P(kelas 1) ketika kelas satu-satunya adalah 0.
        value = 1.0 if classes[0] == 1 else 0.0
        return np.full(proba.shape[0], value, dtype=float)
    index = classes.index(1) if 1 in classes else (1 if proba.shape[1] == 2 else 0)
    return np.asarray(proba[:, index], dtype=float)


def binary_metrics(y_true: Any, proba: Any, threshold: float) -> dict:
    y_true = np.asarray(y_true, dtype=int)
    proba = np.asarray(proba, dtype=float)
    y_pred = (proba >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    metrics: dict[str, Any] = {
        "threshold": round(float(threshold), 6),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 6),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 6),
        "f1": round(float(_f1(y_true, y_pred)), 6),
        "roc_auc": None,
        "pr_auc": None,
        "n": int(y_true.size),
        "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }
    if np.unique(y_true).size == 2:
        metrics["roc_auc"] = round(float(roc_auc_score(y_true, proba)), 6)
        metrics["pr_auc"] = round(float(average_precision_score(y_true, proba)), 6)
    return metrics


def _f1(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    tp = int(((y_true == 1) & (y_pred == 1)).sum())
    fp = int(((y_true == 0) & (y_pred == 1)).sum())
    fn = int(((y_true == 1) & (y_pred == 0)).sum())
    denominator = 2 * tp + fp + fn
    return 0.0 if denominator == 0 else 2 * tp / denominator


def choose_threshold(y_true: Any, proba: Any) -> float:
    """Threshold dengan F1 terbaik pada validation set."""
    y_true = np.asarray(y_true, dtype=int)
    proba = np.asarray(proba, dtype=float)
    if np.unique(y_true).size < 2:
        return 0.5
    precision, recall, thresholds = precision_recall_curve(y_true, proba)
    if thresholds.size == 0:
        return 0.5
    numerator = 2 * precision[:-1] * recall[:-1]
    denominator = np.maximum(precision[:-1] + recall[:-1], 1e-12)
    scores = numerator / denominator
    return float(thresholds[int(np.argmax(scores))])


def summarize_cv(fold_metrics: list[dict]) -> dict:
    summary: dict[str, Any] = {"folds": len(fold_metrics)}
    for key in ("precision", "recall", "f1", "roc_auc", "pr_auc"):
        values = [item[key] for item in fold_metrics if item.get(key) is not None]
        if values:
            summary[f"{key}_mean"] = round(float(np.mean(values)), 6)
            summary[f"{key}_std"] = round(float(np.std(values)), 6)
    return summary


def _text_features() -> FeatureUnion:
    return FeatureUnion(
        [
            (
                "word",
                TfidfVectorizer(
                    lowercase=True,
                    ngram_range=(1, 2),
                    min_df=2,
                    max_features=100_000,
                    sublinear_tf=True,
                    dtype=np.float32,
                ),
            ),
            (
                "char",
                TfidfVectorizer(
                    lowercase=True,
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    min_df=3,
                    max_features=50_000,
                    sublinear_tf=True,
                    dtype=np.float32,
                ),
            ),
        ]
    )


def build_text_pipeline(seed: int) -> Pipeline:
    return Pipeline(
        [
            ("features", _text_features()),
            (
                "clf",
                LogisticRegression(
                    class_weight="balanced",
                    max_iter=2000,
                    C=1.0,
                    solver="liblinear",
                    random_state=seed,
                ),
            ),
        ]
    )


def build_text_baseline() -> Pipeline:
    return Pipeline(
        [
            ("features", _text_features()),
            ("clf", MultinomialNB(alpha=1.0)),
        ]
    )


def _label_of(record: dict) -> int:
    label = record.get("label")
    if not isinstance(label, int) or isinstance(label, bool) or label not in (0, 1):
        source = record.get("source", "unknown")
        record_id = record.get("id", "?")
        raise SystemExit(f"Label tidak valid (source={source}, id={record_id}); harus int 0/1.")
    return label


def _text_labels(records: list[dict]) -> np.ndarray:
    return np.asarray([_label_of(record) for record in records], dtype=int)


def _text_values(records: list[dict]) -> list[str]:
    return [str(record["text"]) for record in records]


def cross_validate_text(records: list[dict], folds: int, seed: int) -> dict | None:
    texts = np.asarray(_text_values(records), dtype=object)
    labels = _text_labels(records)
    class_counts = np.bincount(labels, minlength=2)
    usable_folds = min(folds, int(class_counts.min()))
    if usable_folds < 2:
        print("[train] teks: kelas terlalu sedikit untuk CV; CV dilewati.")
        return None
    folds = usable_folds
    splitter = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    scores: list[dict] = []
    for index, (train_idx, val_idx) in enumerate(splitter.split(texts, labels), 1):
        model = build_text_pipeline(seed)
        model.fit(texts[train_idx].tolist(), labels[train_idx])
        proba = _positive_proba(model, texts[val_idx].tolist())
        metrics = binary_metrics(labels[val_idx], proba, 0.5)
        scores.append(metrics)
        print(
            f"[train]   CV teks fold {index}/{folds}: "
            f"F1={metrics['f1']:.4f} ROC-AUC={metrics['roc_auc']}"
        )
        del model
        gc.collect()
    return summarize_cv(scores)


def per_source_metrics(records: list[dict], proba: np.ndarray, threshold: float) -> dict:
    grouped: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for record, probability in zip(records, proba, strict=True):
        grouped[str(record.get("source", "unknown"))].append(
            (int(record["label"]), float(probability))
        )
    result: dict[str, dict] = {}
    for source, items in sorted(grouped.items()):
        labels = np.asarray([item[0] for item in items], dtype=int)
        probabilities = np.asarray([item[1] for item in items], dtype=float)
        if np.unique(labels).size == 2:
            result[source] = binary_metrics(labels, probabilities, threshold)
        else:
            result[source] = {
                "n": int(labels.size),
                "n_pos": int((labels == 1).sum()),
                "n_neg": int((labels == 0).sum()),
                "mean_probability": round(float(probabilities.mean()), 6),
                "note": "hanya satu kelas; metrik klasifikasi tidak dihitung",
            }
    return result


def text_error_examples(
    records: list[dict], proba: np.ndarray, threshold: float, limit: int = 20
) -> dict:
    false_positives: list[dict] = []
    false_negatives: list[dict] = []
    for record, probability in zip(records, proba, strict=True):
        item = {
            "source": record.get("source", "unknown"),
            "label": int(record["label"]),
            "probability": round(float(probability), 6),
            "text_preview": str(record["text"])[:200],
        }
        if item["label"] == 0 and probability >= threshold:
            false_positives.append(item)
        elif item["label"] == 1 and probability < threshold:
            false_negatives.append(item)
    false_positives.sort(key=lambda item: item["probability"], reverse=True)
    false_negatives.sort(key=lambda item: item["probability"])
    return {
        "threshold": round(float(threshold), 6),
        "false_positives": false_positives[:limit],
        "false_negatives": false_negatives[:limit],
    }


def _source_counts(records: list[dict]) -> dict[str, int]:
    return dict(sorted(Counter(str(record.get("source", "unknown")) for record in records).items()))


def train_text(processed_dir: Path, artifacts_dir: Path, args: argparse.Namespace) -> dict:
    data = {name: load_jsonl(processed_dir / f"text_{name}.jsonl") for name in SPLIT_NAMES}
    for name, records in data.items():
        if not records:
            raise SystemExit(f"text_{name}.jsonl kosong; jalankan ml.prepare_data --dataset text.")
        for record in records:
            _label_of(record)
            if not str(record.get("text", "")).strip():
                raise SystemExit(f"text_{name}.jsonl: ada record tanpa teks.")
    if len(set(_text_labels(data["train"]))) < 2:
        raise SystemExit("Data train teks hanya punya satu kelas; periksa label dataset.")

    train_texts = _text_values(data["train"])
    val_texts = _text_values(data["val"])
    test_texts = _text_values(data["test"])
    train_labels = _text_labels(data["train"])
    val_labels = _text_labels(data["val"])
    test_labels = _text_labels(data["test"])
    print(f"[train] teks: train={len(train_texts)} val={len(val_texts)} test={len(test_texts)}")

    cv = None
    if not args.no_cv:
        print(f"[train] teks: validasi silang {args.cv_folds}-fold ...")
        cv = cross_validate_text(data["train"], args.cv_folds, args.seed)

    print("[train] teks: latih model utama (TF-IDF + LogisticRegression) ...")
    model = build_text_pipeline(args.seed)
    model.fit(train_texts, train_labels)
    threshold = choose_threshold(val_labels, _positive_proba(model, val_texts))
    print(f"[train] teks: threshold dari validation = {threshold:.4f}")
    del model
    gc.collect()

    print("[train] teks: latih baseline (MultinomialNB) ...")
    baseline = build_text_baseline()
    baseline.fit(train_texts, train_labels)
    baseline_threshold = choose_threshold(val_labels, _positive_proba(baseline, val_texts))
    baseline_test = binary_metrics(
        test_labels, _positive_proba(baseline, test_texts), baseline_threshold
    )
    del baseline
    gc.collect()

    print("[train] teks: refit pada train+val ...")
    final = build_text_pipeline(args.seed)
    final.fit(train_texts + val_texts, np.concatenate([train_labels, val_labels]))
    test_proba = _positive_proba(final, test_texts)
    test_metrics = binary_metrics(test_labels, test_proba, threshold)

    errors_path = artifacts_dir / "errors_text.json"
    _write_json(errors_path, text_error_examples(data["test"], test_proba, threshold))

    artifact_path = artifacts_dir / MODEL_FILES["text"]
    size = save_model(final, artifact_path)

    payload = {
        "version": f"text-lr-{_today()}",
        "trained_on": _today(),
        "dataset": {
            "source": (
                "Kaggle phishing-email-dataset (CEAS_08, Nazario, Nigerian_Fraud, "
                "SpamAssasin; Enron/Ling tokenized tidak dipakai) + "
                "SMS Spam Collection + sintetis ID (opsional)"
            ),
            "label_note": "1 = phishing/spam (termasuk spam komersial), 0 = ham/aman.",
            "n_train": len(train_texts),
            "n_val": len(val_texts),
            "n_test": len(test_texts),
            "sources_train": _source_counts(data["train"]),
        },
        "metrics": test_metrics,
        "cv": cv,
        "baseline": {
            "model": "MultinomialNB",
            "threshold": round(float(baseline_threshold), 6),
            "metrics": baseline_test,
        },
        "per_source": per_source_metrics(data["test"], test_proba, threshold),
        "errors_file": errors_path.name,
        "artifact": {
            "file": artifact_path.name,
            "sha256": _sha256_file(artifact_path),
            "bytes": size,
        },
    }
    update_metrics(artifacts_dir, "text", payload)
    write_checksums(artifacts_dir)
    print(
        f"[train] teks selesai: F1={test_metrics['f1']:.4f} "
        f"precision={test_metrics['precision']:.4f} recall={test_metrics['recall']:.4f}"
    )
    return payload


def build_url_model(args: argparse.Namespace) -> RandomForestClassifier:
    # Batas kedalaman/leaf menjaga artefak tetap < 25 MB (batas commit proyek).
    max_depth = args.rf_max_depth if args.rf_max_depth > 0 else None
    return RandomForestClassifier(
        n_estimators=args.rf_trees,
        max_depth=max_depth,
        min_samples_leaf=args.rf_min_samples_leaf,
        class_weight="balanced",
        random_state=args.seed,
        n_jobs=-1,
    )


def _url_values(records: list[dict]) -> list[str]:
    return [str(record["url"]) for record in records]


def url_matrix(records: list[dict]) -> np.ndarray:
    return np.asarray([url_feature_vector(url) for url in _url_values(records)], dtype=float)


def url_groups(records: list[dict]) -> np.ndarray:
    groups = []
    for record in records:
        group = str(record.get("group") or "").strip()
        if not group:
            host = (urlsplit(str(record["url"])).hostname or "").lower()
            group = registered_domain(host)
        groups.append(group)
    return np.asarray(groups, dtype=object)


def cross_validate_url(
    records: list[dict], features: np.ndarray, labels: np.ndarray, args: argparse.Namespace
) -> dict | None:
    groups = url_groups(records)
    unique_groups = np.unique(groups)
    folds = min(args.cv_folds, len(unique_groups))
    if folds < 2:
        print("[train] URL: group terlalu sedikit untuk CV; CV dilewati.")
        return None
    splitter = GroupKFold(n_splits=folds)
    scores: list[dict] = []
    for index, (train_idx, val_idx) in enumerate(splitter.split(features, labels, groups), 1):
        if np.unique(labels[train_idx]).size < 2:
            print(f"[train]   CV URL fold {index}/{folds}: train satu kelas, dilewati.")
            continue
        model = build_url_model(args)
        model.fit(features[train_idx], labels[train_idx])
        metrics = binary_metrics(labels[val_idx], _positive_proba(model, features[val_idx]), 0.5)
        scores.append(metrics)
        print(
            f"[train]   CV URL fold {index}/{folds}: "
            f"F1={metrics['f1']:.4f} ROC-AUC={metrics['roc_auc']}"
        )
        del model
        gc.collect()
    return summarize_cv(scores)


def build_url_baseline(seed: int) -> Pipeline:
    return Pipeline(
        [
            ("scale", StandardScaler()),
            (
                "clf",
                LogisticRegression(
                    class_weight="balanced",
                    max_iter=2000,
                    random_state=seed,
                ),
            ),
        ]
    )


def url_error_examples(
    records: list[dict], proba: np.ndarray, threshold: float, limit: int = 20
) -> dict:
    false_positives: list[dict] = []
    false_negatives: list[dict] = []
    for record, probability in zip(records, proba, strict=True):
        item = {
            "url": str(record["url"])[:300],
            "group": record.get("group", ""),
            "label": int(record["label"]),
            "probability": round(float(probability), 6),
        }
        if item["label"] == 0 and probability >= threshold:
            false_positives.append(item)
        elif item["label"] == 1 and probability < threshold:
            false_negatives.append(item)
    false_positives.sort(key=lambda item: item["probability"], reverse=True)
    false_negatives.sort(key=lambda item: item["probability"])
    return {
        "threshold": round(float(threshold), 6),
        "false_positives": false_positives[:limit],
        "false_negatives": false_negatives[:limit],
    }


def external_url_metrics(model: Any, threshold: float, records: list[dict]) -> dict | None:
    if not records:
        return None
    proba = _positive_proba(model, url_matrix(records))
    return {
        "source": "OpenPhish",
        "n": len(records),
        "threshold": round(float(threshold), 6),
        "recall_at_threshold": round(float((proba >= threshold).mean()), 6),
        "mean_probability": round(float(proba.mean()), 6),
        "note": "Semua label 1; hanya recall yang bisa diukur.",
    }


def train_url(processed_dir: Path, artifacts_dir: Path, args: argparse.Namespace) -> dict:
    data = {name: load_jsonl(processed_dir / f"url_{name}.jsonl") for name in SPLIT_NAMES}
    for name, records in data.items():
        if not records:
            raise SystemExit(f"url_{name}.jsonl kosong; jalankan ml.prepare_data --dataset url.")
        for record in records:
            _label_of(record)
            if not str(record.get("url", "")).strip():
                raise SystemExit(f"url_{name}.jsonl: ada record tanpa URL.")

    train_labels = _text_labels(data["train"])
    val_labels = _text_labels(data["val"])
    test_labels = _text_labels(data["test"])
    if len(set(train_labels)) < 2:
        raise SystemExit("Data train URL hanya punya satu kelas; periksa label dataset.")

    print("[train] URL: hitung fitur lexical ...")
    train_features = url_matrix(data["train"])
    val_features = url_matrix(data["val"])
    test_features = url_matrix(data["test"])
    print(
        f"[train] URL: train={len(train_features)} val={len(val_features)} "
        f"test={len(test_features)} fitur={len(FEATURE_NAMES)}"
    )

    cv = None
    if not args.no_cv:
        print(f"[train] URL: validasi silang {args.cv_folds}-fold per domain ...")
        cv = cross_validate_url(data["train"], train_features, train_labels, args)

    print(f"[train] URL: latih RandomForest ({args.rf_trees} pohon) ...")
    model = build_url_model(args)
    model.fit(train_features, train_labels)
    threshold = choose_threshold(val_labels, _positive_proba(model, val_features))
    print(f"[train] URL: threshold dari validation = {threshold:.4f}")
    del model
    gc.collect()

    print("[train] URL: latih baseline (LogisticRegression) ...")
    baseline = build_url_baseline(args.seed)
    baseline.fit(train_features, train_labels)
    baseline_threshold = choose_threshold(val_labels, _positive_proba(baseline, val_features))
    baseline_test = binary_metrics(
        test_labels, _positive_proba(baseline, test_features), baseline_threshold
    )
    del baseline
    gc.collect()

    print("[train] URL: refit pada train+val ...")
    final = build_url_model(args)
    final.fit(
        np.vstack([train_features, val_features]),
        np.concatenate([train_labels, val_labels]),
    )
    test_proba = _positive_proba(final, test_features)
    test_metrics = binary_metrics(test_labels, test_proba, threshold)

    errors_path = artifacts_dir / "errors_url.json"
    _write_json(errors_path, url_error_examples(data["test"], test_proba, threshold))

    external_path = processed_dir / "url_external.jsonl"
    external = None
    if external_path.exists():
        external = external_url_metrics(final, threshold, load_jsonl(external_path))

    artifact_path = artifacts_dir / MODEL_FILES["url"]
    size = save_model(final, artifact_path)

    payload = {
        "version": f"url-rf-{_today()}",
        "trained_on": _today(),
        "dataset": {
            "source": "Phishing.Database ACTIVE + Tranco top-1m (external: OpenPhish)",
            "n_train": len(train_features),
            "n_val": len(val_features),
            "n_test": len(test_features),
            "n_groups_train": int(np.unique(url_groups(data["train"])).size),
            "features": list(FEATURE_NAMES),
        },
        "metrics": test_metrics,
        "cv": cv,
        "baseline": {
            "model": "LogisticRegression",
            "threshold": round(float(baseline_threshold), 6),
            "metrics": baseline_test,
        },
        "external": external,
        "errors_file": errors_path.name,
        "artifact": {
            "file": artifact_path.name,
            "sha256": _sha256_file(artifact_path),
            "bytes": size,
        },
    }
    update_metrics(artifacts_dir, "url", payload)
    write_checksums(artifacts_dir)
    print(
        f"[train] URL selesai: F1={test_metrics['f1']:.4f} "
        f"precision={test_metrics['precision']:.4f} recall={test_metrics['recall']:.4f}"
    )
    return payload


def save_model(model: Any, path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    joblib.dump(model, tmp, compress=3)
    size = tmp.stat().st_size
    if size > MAX_ARTIFACT_BYTES:
        tmp.unlink(missing_ok=True)
        raise SystemExit(
            f"Artefak {path.name} berukuran {size:,} byte (> 25 MB). "
            "Kurangi --rf-trees/--rf-max-depth atau max_features teks, lalu ulangi."
        )
    tmp.replace(path)
    print(f"[train] artefak: {path} ({size:,} byte)")
    return size


def _backup_corrupt_metrics(path: Path) -> None:
    backup = path.with_name(f"{path.name}.corrupt-{int(time.time())}")
    try:
        path.replace(backup)
    except OSError:
        return
    print(f"[train] metrics.json lama rusak; disimpan sebagai {backup.name}")


def update_metrics(artifacts_dir: Path, kind: str, payload: dict) -> None:
    path = artifacts_dir / "metrics.json"
    data: dict = {}
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            _backup_corrupt_metrics(path)
        else:
            if isinstance(loaded, dict):
                data = loaded
            else:
                _backup_corrupt_metrics(path)
    data[kind] = payload
    _write_json(path, data)


def write_checksums(artifacts_dir: Path) -> None:
    lines = []
    for filename in MODEL_FILES.values():
        path = artifacts_dir / filename
        if path.exists():
            lines.append(f"{_sha256_file(path)}  {filename}")
    tmp = artifacts_dir / "checksums.txt.tmp"
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tmp.replace(artifacts_dir / "checksums.txt")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Latih model ML PhishLens.")
    parser.add_argument(
        "--model",
        choices=("text", "url", "all"),
        default="all",
        help="Model yang dilatih (default: all).",
    )
    parser.add_argument(
        "--no-cv",
        action="store_true",
        help="Lewati validasi silang agar training lebih cepat.",
    )
    parser.add_argument("--cv-folds", type=int, default=5, help="Jumlah fold CV (default: 5).")
    parser.add_argument(
        "--rf-trees", type=int, default=200, help="Jumlah pohon RandomForest (default: 200)."
    )
    parser.add_argument(
        "--rf-max-depth",
        type=int,
        default=16,
        help="Kedalaman maksimum RandomForest; 0 = tidak dibatasi (default: 16).",
    )
    parser.add_argument(
        "--rf-min-samples-leaf",
        type=int,
        default=10,
        help="Minimum sampel per leaf RandomForest (default: 10).",
    )
    parser.add_argument("--seed", type=int, default=42, help="Seed training (default: 42).")
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=DEFAULT_PROCESSED_DIR,
        help=f"Folder dataset processed (default: {DEFAULT_PROCESSED_DIR}).",
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=DEFAULT_ARTIFACTS_DIR,
        help=f"Folder artefak (default: {DEFAULT_ARTIFACTS_DIR}).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.cv_folds < 2:
        raise SystemExit("--cv-folds harus >= 2.")
    if args.rf_trees < 1:
        raise SystemExit("--rf-trees harus >= 1.")
    if args.rf_max_depth < 0:
        raise SystemExit("--rf-max-depth harus >= 0 (0 = tidak dibatasi).")
    if args.rf_min_samples_leaf < 1:
        raise SystemExit("--rf-min-samples-leaf harus >= 1.")

    args.processed_dir = args.processed_dir.resolve()
    args.artifacts_dir = args.artifacts_dir.resolve()
    args.artifacts_dir.mkdir(parents=True, exist_ok=True)

    required: list[Path] = []
    if args.model in {"text", "all"}:
        required.extend(args.processed_dir / f"text_{name}.jsonl" for name in SPLIT_NAMES)
    if args.model in {"url", "all"}:
        required.extend(args.processed_dir / f"url_{name}.jsonl" for name in SPLIT_NAMES)
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise SystemExit(
            "Dataset processed belum lengkap:\n  "
            + "\n  ".join(missing)
            + "\nJalankan ml.prepare_data terlebih dahulu."
        )

    if args.model in {"text", "all"}:
        print("[train] === model teks ===")
        train_text(args.processed_dir, args.artifacts_dir, args)
    if args.model in {"url", "all"}:
        print("[train] === model URL ===")
        train_url(args.processed_dir, args.artifacts_dir, args)

    print(f"[train] selesai. Artefak: {args.artifacts_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
