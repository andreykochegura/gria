import re
from fractions import Fraction
from collections.abc import Callable
from gria.genetics import normalize_genotype
from gria.tools import identity


class SchemaError(Exception):
    pass


def get_schema() -> dict:
    return SCHEMA


def get_extension() -> str:
    try:
        return get_schema()["extension"]
    except KeyError as exc:
        raise SchemaError("Extension not found") from exc


def get_table_schemas() -> dict:
    try:
        return get_schema()["tables"]
    except KeyError as exc:
        raise SchemaError("Table schemas not found") from exc


def get_table_names() -> list[str]:
    return list(get_table_schemas().keys())


def get_table_schema(table_name: str) -> dict:
    try:
        return get_table_schemas()[table_name]
    except KeyError as exc:
        raise SchemaError(f"Table schema not found for '{table_name}'") from exc


def get_table_caption(table_name: str) -> str:
    try:
        return get_table_schema(table_name)["caption"]
    except KeyError as exc:
        raise SchemaError(f"Table caption not found for table with name '{table_name}'") from exc


def get_table_name(table_caption: str) -> str:
    for table_name in get_table_names():
        if get_table_caption(table_name) == table_caption:
            return table_name
    else:
        raise SchemaError(f"Table name not found for table with caption '{table_caption}'")


def get_table_column_schemas(table_name: str) -> dict:
    try:
        return get_table_schema(table_name)["columns"]
    except KeyError as exc:
        raise SchemaError(f"Column schemas not found for table '{table_name}'") from exc


def get_column_schema(table_name: str, column_name: str) -> dict:
    try:
        return get_table_column_schemas(table_name)[column_name]
    except KeyError as exc:
        for dynamic_schema in get_dynamic_column_groups(table_name).values():
            if dynamic_schema["caption_regex"].fullmatch(dynamic_schema["name2caption"](column_name)):
                return dynamic_schema
        raise SchemaError(f"Schema not found for column '{column_name}' in table '{table_name}'") from exc


def get_column_names(table_name: str) -> list[str]:
    return list(get_table_column_schemas(table_name).keys())


def get_column_caption(table_name: str, column_name: str) -> str:
    try:
        return get_column_schema(table_name, column_name)["caption"]
    except KeyError as exc:
        raise SchemaError(f"Caption not found for column '{column_name}' in table '{table_name}'") from exc


def get_dynamic_column_groups(table_name: str) -> dict:
    return get_table_schema(table_name).get("dynamic_columns", {})


def get_dynamic_column_group_names(table_name: str) -> list[str]:
    return list(get_dynamic_column_groups(table_name).keys())


def get_dynamic_column_schema(table_name: str, group_name: str) -> dict:
    try:
        return get_dynamic_column_groups(table_name)[group_name]
    except KeyError as exc:
        raise SchemaError(f"Dynamic schema not found for group '{group_name}' in table '{table_name}") from exc


def get_dynamic_column_caption_regex(table_name: str, group_name: str) -> re.Pattern:
    try:
        return get_dynamic_column_schema(table_name, group_name)["caption_regex"]
    except KeyError as exc:
        raise SchemaError(f"Dynamic column group '{group_name}' (or its caption_regex) not found in table '{table_name}'") from exc


def get_dynamic_column_caption2name(table_name: str, group_name: str) -> Callable:
    try:
        return get_dynamic_column_schema(table_name, group_name)["caption2name"]
    except KeyError as exc:
        raise SchemaError(f"Dynamic column group '{group_name}' (or its caption2name) not found in table '{table_name}'") from exc


def get_column_type(table_name: str, column_name: str) -> type:
    table_schema = get_table_schema(table_name)

    if column_type := table_schema.get("columns", {}).get(column_name, {}).get("type"):
        return column_type

    for dynamic_schema in table_schema.get("dynamic_columns", {}).values():
        if "type" in dynamic_schema and dynamic_schema["caption_regex"].fullmatch(dynamic_schema["name2caption"](column_name)):
            return dynamic_schema["type"]

    raise SchemaError(f"Type not found for column '{column_name}' in table '{table_name}'")


def get_unique_key(table_name: str) -> list[str]:
    try:
        return get_table_schema(table_name)["unique_key"]
    except KeyError as exc:
        raise SchemaError(f"Unique key not found for table {table_name}") from exc


GENOTYPE_VALUES = {
    "A/A", "A/C", "A/G", "A/T",
    "C/A", "C/C", "C/G", "C/T",
    "G/A", "G/C", "G/G", "G/T",
    "T/A", "T/C", "T/G", "T/T",
    "A", "C", "G", "T",
}


CHROMOSOME_VALUES = {
    "1",  "2",  "3",  "4",  "5",  "6",  "7",  "8",
    "9",  "10", "11", "12", "13", "14", "15", "16",
    "17", "18", "19", "20", "21", "22", "X",  "Y",
}


CHECK_MARKER = "ПРОВЕРИТЬ"  # mandatory genotype marker


GENE_REGEX = re.compile(r"^[A-Z][A-Z0-9_-]*$")

RSID_REGEX = re.compile(r"^rs[0-9]+$")

CHROMOSOME_REGEX = re.compile(r"^(?:[1-9]|1[0-9]|2[0-2]|X|Y)$")

ALLELES_REGEX = re.compile(r"^[ACGT]/[ACGT]$")

SAMPLE_REGEX = re.compile(r"^[A-Z][0-9]+$")

GENOTYPE_COLUMN_REGEX = re.compile(r"^[A-Z][A-Z0-9_-]*\s+rs[0-9]+$")


SCHEMA = {
    "extension": ".xlsx",
    "tables": {
        "variants": {
            "caption": "Варианты",
            "unique_key": ["rsid"],
            "columns": {
                "gene": {
                    "caption": "Ген",
                    "type": str,
                    "value_regex": GENE_REGEX,
                },
                "rsid": {
                    "caption": "rsID",
                    "type": str,
                    "value_regex": RSID_REGEX,
                },
                "chromosome": {
                    "caption": "Хромосома",
                    "type": str,
                    "value_regex": CHROMOSOME_REGEX,
                    "allowed": CHROMOSOME_VALUES,
                },
                "alleles": {
                    "caption": "Аллели",
                    "type": str,
                    "value_regex": ALLELES_REGEX,
                    "formatter": normalize_genotype,
                },
            },
        },
        "features": {
            "unique_key": ["feature_code"],
            "caption": "Признаки",
            "columns": {
                "feature_code": {
                    "caption": "Код признака",
                    "type": str,
                },
                "name": {
                    "caption": "Название",
                    "type": str,
                },
                "variants": {
                    "caption": "Варианты",
                    "type": list,
                    "delimiter": ",",
                    "item_regex": RSID_REGEX,
                },
                "min_inputs": {
                    "caption": "Минимум входов",
                    "type": int,
                    "min_value": 1,
                },
            },
        },
        "contributions": {
            "caption": "Вклады",
            "unique_key": ["feature_code", "gene", "rsid", "genotype"],
            "columns": {
                "feature_code": {
                    "caption": "Код признака",
                    "type": str,
                },
                "gene": {
                    "caption": "Ген",
                    "type": str,
                    "value_regex": GENE_REGEX,
                },
                "rsid": {
                    "caption": "rsID",
                    "type": str,
                    "value_regex": RSID_REGEX,
                },
                "genotype": {
                    "caption": "Генотип",
                    "type": str,
                    "allowed": GENOTYPE_VALUES,
                    "formatter": normalize_genotype,
                },
                "contribution": {
                    "caption": "Вклад",
                    "type": Fraction,
                    "min_value": Fraction("-1"),
                    "max_value": Fraction("1"),
                    "precision": 2,
                },
            },
        },
        "thresholds": {
            "caption": "Пороги",
            "unique_key": ["feature_code", "lower_bound"],
            "columns": {
                "feature_code": {
                    "caption": "Код признака",
                    "type": str,
                },
                "lower_bound": {
                    "caption": "Нижняя граница",
                    "type": Fraction,
                    "min_value": Fraction("-1"),
                    "max_value": Fraction("1"),
                    "precision": 2,
                },
                "level": {
                    "caption": "Уровень",
                    "type": str,
                    "allowed": {"high", "medium", "low", "protective"},
                },
                "conclusion": {
                    "caption": "Заключение",
                    "type": str,
                },
            },
        },
        "samples": {
            "caption": "Образцы",
            "unique_key": ["sample_id"],
            "columns": {
                "sample_id": {
                    "caption": "Образец",
                    "type": str,
                    "value_regex": SAMPLE_REGEX,
                },
                "sex": {
                    "caption": "Пол",
                    "type": str,
                    "allowed": {"male", "female"},
                    "formatter": str.lower,
                },
            },
            "dynamic_columns": {
                "genotypes": {
                    "caption_regex": GENOTYPE_COLUMN_REGEX,
                    "type": str,
                    "caption2name": identity,
                    "name2caption": identity,
                    "formatter": normalize_genotype,
                    # genotypes are checked per sample and variant in the validator
                },
            },
        },
    },
}
