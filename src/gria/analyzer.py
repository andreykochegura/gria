from fractions import Fraction
import pandas as pd
from gria.genetics import is_heterozygous, is_palindromic
from gria.schema import CHECK_MARKER
from gria.tools import Dataset, error, warning, roundup


def build_dimensions(samples: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame([{
            "sample_id": sample.sample_id,
            "feature_code": feature.feature_code,
            "feature_name": feature.name,
            "score": None,
            "inputs_used": None,
            "level": None,
            "conclusion": None,
        }
        for sample in samples.itertuples(index=False)
        for feature in features.itertuples(index=False)
    ])


def analyze(dataset: Dataset) -> pd.DataFrame:
    dimensions = build_dimensions(dataset["samples"], dataset["features"])
    for i in dimensions.index:
        if outcome := analyze_dimension(dataset, dimensions.at[i, "sample_id"], dimensions.at[i, "feature_code"]):
            dimensions.loc[i, ["score", "inputs_used", "level", "conclusion"]] = outcome
    return dimensions


def select(table: pd.DataFrame, **conditions) -> pd.DataFrame:
    mask = pd.Series(True, index=table.index)
    for column, value in conditions.items():
        mask &= table[column] == value
    return table[mask]


def analyze_dimension(dataset: Dataset, sample_id: str, feature_code: str) -> list | None:
    sample = select(dataset["samples"], sample_id=sample_id).iloc[0]
    feature = select(dataset["features"], feature_code=feature_code).iloc[0]
    total = Fraction(0)
    inputs_used = 0
    for rsid in feature["variants"]:
        variant = select(dataset["variants"], rsid=rsid).iloc[0]
        genotype_column = f"{variant['gene']} {rsid}"
        genotype = sample[genotype_column]
        if pd.isna(genotype):
            continue  # validator already reported
        elif genotype == CHECK_MARKER:
            warning(f"Genotype '{CHECK_MARKER}' in '{genotype_column}' of sample '{sample_id}'. "
                    f"Feature '{feature_code}' is insufficient")
            return None
        elif is_palindromic(variant["alleles"]) and not is_heterozygous(genotype):
            warning(f"Genotype '{genotype}' in '{genotype_column}' of sample '{sample_id}' is not heterozygous, "
                    f"and alleles '{variant['alleles']}' are palindromic: strand cannot be determined. "
                    f"Excluded from calculation of feature '{feature_code}'")
            continue
        contribution = select(dataset["contributions"], feature_code=feature_code, rsid=rsid, genotype=genotype)
        if contribution.empty:
            error(f"Contribution not found for {genotype_column} of sample {sample_id}, genotype: {genotype}. "
                  f"Feature '{feature_code}' is insufficient")
            return None
        total += contribution.iloc[0]["contribution"]
        inputs_used += 1
    if inputs_used < feature["min_inputs"]:
        warning(f"Not enough inputs: {inputs_used} of {feature['min_inputs']} required. "
                f"sample: {sample_id}, feature: {feature_code}")
        return None
    score = total / inputs_used
    threshold = find_threshold(dataset["thresholds"], feature_code, score)
    return [float(roundup(score)), inputs_used, threshold["level"], threshold["conclusion"]]


def find_threshold(thresholds: pd.DataFrame, feature_code: str, score: Fraction) -> pd.Series:
    rounded = roundup(score)
    applicable = select(thresholds, feature_code=feature_code)
    applicable = applicable[applicable["lower_bound"] <= rounded]
    if applicable.empty:
        raise ValueError(f"No threshold for score '{score}'")  # raise because validator must guarantee that thresholds cover every score
    return applicable.sort_values("lower_bound").iloc[-1]
