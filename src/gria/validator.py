from fractions import Fraction

import pandas as pd

from gria import schema
from gria.genetics import (
    complement,
    expected_ploidy,
    is_within_alleles,
    ploidy,
    possible_ploidies,
)
from gria.schema import CHECK_MARKER
from gria.tools import Dataset, error, excel_row, warning


def validate(dataset: Dataset) -> None:
    validate_variants(dataset)
    validate_features(dataset)
    validate_contributions(dataset)
    validate_thresholds(dataset)
    validate_samples(dataset)


def drop_rows(dataset: Dataset, table_name: str, reasons: dict[int, str]) -> None:
    if reasons:
        table_caption = schema.get_table_caption(table_name)
        for i, reason in reasons.items():
            error(f"{reason}. Row was dropped. Table: {table_caption!r}, index: {excel_row(i)!r}")
        dataset[table_name] = dataset[table_name].drop(index=list(reasons)).reset_index(drop=True)


def validate_variants(dataset: Dataset) -> None:
    reasons = {}
    for i, variant in dataset["variants"].iterrows():
        first, second = variant["alleles"].split("/")
        if first == second:
            reasons[i] = f"Variant alleles must be different. Variant: {variant['rsid']!r}, alleles: {variant['alleles']!r}"
    drop_rows(dataset, "variants", reasons)


def validate_features(dataset: Dataset) -> None:
    known_rsids = set(dataset["variants"]["rsid"])
    reasons = {}
    features = dataset["features"]
    for i, feature in features.iterrows():
        feature_code = feature["feature_code"]
        seen = []
        for rsid in feature["variants"]:
            if rsid not in known_rsids:
                error(f"Variant {rsid!r} of feature {feature_code!r} is unknown or invalid. Variant was removed from the feature")
            elif rsid in seen:
                error(f"Variant {rsid!r} is repeated in feature {feature_code!r}. Repeat was removed")
            else:
                seen.append(rsid)
        features.at[i, "variants"] = seen
        if not seen:
            reasons[i] = f"Feature {feature_code!r} has no valid variants"
        elif feature["min_inputs"] > len(seen):
            reasons[i] = f"Feature {feature_code!r} requires {feature['min_inputs']} inputs, but has only {len(seen)} valid variants"
    drop_rows(dataset, "features", reasons)


def validate_contributions(dataset: Dataset) -> None:
    variants = {variant.rsid: variant for variant in dataset["variants"].itertuples(index=False)}
    features = {feature.feature_code: feature.variants for feature in dataset["features"].itertuples(index=False)}
    reasons = {}
    for i, contribution in dataset["contributions"].iterrows():
        if reason := find_contribution_problem(contribution, variants, features):
            reasons[i] = reason
    drop_rows(dataset, "contributions", reasons)


def find_contribution_problem(contribution, variants: dict, feature_variants: dict) -> str | None:
    feature_code = contribution["feature_code"]
    rsid = contribution["rsid"]
    genotype = contribution["genotype"]
    if feature_code not in feature_variants:
        return f"Unknown feature {feature_code!r}"
    elif rsid not in variants:
        return f"Unknown or invalid variant {rsid!r}"
    variant = variants[rsid]
    if variant.gene != contribution["gene"]:
        return f"Gene mismatch for variant {rsid!r}: expected {variant.gene!r}, got {contribution['gene']!r}"
    elif rsid not in feature_variants[feature_code]:
        return f"Variant {rsid!r} is not defined in feature {feature_code!r}"
    elif not is_within_alleles(genotype, variant.alleles):
        return f"Genotype {genotype!r} is not matched on alleles {variant.alleles!r} of variant {rsid!r}"
    elif ploidy(genotype) not in possible_ploidies(variant.chromosome):
        return f"Genotype {genotype!r} is impossible on chromosome {variant.chromosome!r} (variant {rsid!r})"
    else:
        return None


def validate_thresholds(dataset: Dataset) -> None:
    feature_codes = set(dataset["features"]["feature_code"])
    reasons = {}
    for i, threshold in dataset["thresholds"].iterrows():
        if threshold["feature_code"] not in feature_codes:
            reasons[i] = f"Unknown feature {threshold['feature_code']!r}"
    drop_rows(dataset, "thresholds", reasons)
    validate_threshold_coverage(dataset)


def validate_threshold_coverage(dataset: Dataset) -> None:
    lowest = {}
    for threshold in dataset["thresholds"].itertuples(index=False):
        code = threshold.feature_code
        lowest[code] = min(lowest.get(code, threshold.lower_bound), threshold.lower_bound)
    reasons = {
        i: f"Feature {code!r} has no threshold with lower bound -1: some scores would have no level"
        for i, code in dataset["features"]["feature_code"].items()
        if lowest.get(code, Fraction(0)) > -1
    }
    drop_rows(dataset, "features", reasons)


def validate_samples(dataset: Dataset) -> None:
    variants = {variant.rsid: variant for variant in dataset["variants"].itertuples(index=False)}
    possible_columns = {f"{variant.gene} {rsid}": rsid for rsid, variant in variants.items()}
    used_rsids = {rsid for rsids in dataset["features"]["variants"] for rsid in rsids}
    samples = dataset["samples"]
    static_columns = schema.get_column_names("samples")
    unknown = [column for column in samples.columns if column not in static_columns and column not in possible_columns]
    for column in unknown:
        error(f"Unknown genotype column {column!r}: there is no valid variant with this gene and rsID. Column was dropped")
    samples = samples.drop(columns=unknown)
    for rsid in used_rsids:
        variant = variants[rsid]
        column = f"{variant.gene} {rsid}"
        if column not in samples.columns:
            error(f"Genotype column {column!r} is missing. Variant {rsid!r} is excluded from calculation for all samples")
            samples[column] = None
            continue
        alleles = variant.alleles
        chromosome = variant.chromosome
        for i, sample_id, sex, genotype in zip(samples.index, samples["sample_id"], samples["sex"], samples[column]):
            samples.at[i, column] = validate_genotype(genotype, alleles, chromosome, sample_id, sex, column)
    dataset["samples"] = samples


def validate_genotype(genotype: str, alleles: str, chromosome: str, sample_id: str, sex: str, column: str) -> str | None:
    where = f"in {column!r} of sample {sample_id!r}"
    if pd.isna(genotype) or not str(genotype).strip():
        error(f"Empty genotype {where}. Excluded from calculation")
        return None
    if genotype == CHECK_MARKER:
        return genotype  # analyzator makes features of this variant insufficient
    if not is_within_alleles(genotype, alleles):
        opposite_strand = complement(genotype)
        if not is_within_alleles(opposite_strand, alleles):
            error(f"Wrong genotype {genotype!r} {where}: alleles of the variant are {alleles!r}. Excluded from calculation")
            return None
        warning(f"Strand orientation mismatch: {genotype!r} {where}. Complementing genotype to {opposite_strand!r}")
        genotype = opposite_strand
    if ploidy(genotype) != expected_ploidy(sex, chromosome):
        error(f"Wrong ploidy for genotype {genotype!r} {where}. Excluded from calculation")
        return None
    return genotype
