from bisect import bisect_right
from fractions import Fraction

import pandas as pd

from gria.genetics import is_heterozygous, is_palindromic
from gria.schema import CHECK_MARKER
from gria.tools import Dataset, error, roundup, warning

COLUMNS = ["sample_id", "feature_code", "feature_name", "score", "inputs_used", "level", "conclusion"]
OUTCOME_COLUMNS = COLUMNS[3:]


def analyze(dataset: Dataset) -> pd.DataFrame:
    variants = {}
    for variant in dataset["variants"].itertuples(index=False):
        variants[variant.rsid] = variant 
    contributions = {}
    for row in dataset["contributions"].itertuples(index=False):
        contributions[(row.feature_code, row.rsid, row.genotype)] = row.contribution
    thresholds = index_thresholds(dataset["thresholds"])
    features = list(dataset["features"].itertuples(index=False))
    rows = []
    for sample in dataset["samples"].to_dict("records"):
        for feature in features:
            outcome = analyze_dimension(sample, feature, variants, contributions, thresholds)
            rows.append({
                "sample_id": sample["sample_id"],
                "feature_code": feature.feature_code,
                "feature_name": feature.name,
                **dict(zip(OUTCOME_COLUMNS, outcome or (None,) * len(OUTCOME_COLUMNS))),
            })
    return pd.DataFrame(rows, columns=COLUMNS)


def index_thresholds(thresholds: pd.DataFrame) -> dict[str, tuple[list[Fraction], list]]:
    grouped: dict[str, list] = {}
    for threshold in sorted(thresholds.itertuples(index=False), key=lambda t: t.lower_bound):
        grouped.setdefault(threshold.feature_code, []).append(threshold)
    return {code: ([t.lower_bound for t in items], items) for code, items in grouped.items()}


def analyze_dimension(sample: dict, feature, variants: dict, contributions: dict, thresholds: dict) -> tuple | None:
    sample_id, feature_code = sample["sample_id"], feature.feature_code
    total = Fraction(0)
    inputs_used = 0
    no_mandatory_genotype = False
    for rsid in feature.variants:
        variant = variants[rsid]
        genotype_column = f"{variant.gene} {rsid}"
        genotype = sample[genotype_column]
        if pd.isna(genotype):
            continue  # validator already reported
        elif genotype == CHECK_MARKER:
            warning(f"Genotype {CHECK_MARKER!r} in {genotype_column!r} of sample {sample_id!r}. "
                    f"Feature {feature_code!r} is insufficient")
            no_mandatory_genotype = True
            continue
        elif is_palindromic(variant.alleles) and not is_heterozygous(genotype):
            warning(f"Genotype {genotype!r} in {genotype_column!r} of sample {sample_id!r} is not heterozygous, "
                    f"and alleles {variant.alleles!r} are palindromic: strand cannot be determined. "
                    f"Excluded from calculation of feature {feature_code!r}")
            continue
        contribution = contributions.get((feature_code, rsid, genotype))
        if contribution is None:
            error(f"Contribution not found for {genotype_column} of sample {sample_id}, genotype: {genotype}. "
                  f"Feature {feature_code!r} is insufficient")
            return None
        total += contribution
        inputs_used += 1
    if no_mandatory_genotype:
        return None
    if inputs_used < feature.min_inputs:
        warning(f"Not enough inputs: {inputs_used} of {feature.min_inputs} required. "
                f"sample: {sample_id}, feature: {feature_code}")
        return None
    score = total / inputs_used
    threshold = find_threshold(thresholds, feature_code, score)
    return float(roundup(score)), inputs_used, threshold.level, threshold.conclusion


def find_threshold(thresholds: dict, feature_code: str, score: Fraction):
    bounds, items = thresholds.get(feature_code, ([], []))
    position = bisect_right(bounds, roundup(score)) - 1  # last threshold с lower_bound <= score
    if position < 0:
        raise ValueError(f"No threshold for score {score!r}")
    return items[position]
