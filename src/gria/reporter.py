import pandas as pd
from gria.tools import info, warning


INSUFFICIENT_DATA = "Недостаточно данных"

DASH = "-"

COLUMN_ALIGNMENT = ("left",   "left",   "center", "center", "left")
HEADER_ALIGNMENT = ("center", "center", "center", "center", "center")


def report(dimensions: pd.DataFrame) -> None:
    if dimensions.empty:
        warning("No results")
    else:
        report = build_report(dimensions)
        info(report.to_markdown(
            index=False,
            colalign=COLUMN_ALIGNMENT,
            headersalign=HEADER_ALIGNMENT,
            disable_numparse=True),
        )


def build_report(dimensions: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "Образец": dimensions["sample_id"],
        "Признак": dimensions["feature_name"],
        "Балл": dimensions["score"].map(format_score),
        "Уровень": fill_missing(dimensions["level"], DASH),
        "Заключение": fill_missing(dimensions["conclusion"], INSUFFICIENT_DATA),
    })


def fill_missing(column: pd.Series, default: str) -> pd.Series:
    return column.map(lambda value: default if pd.isna(value) else value)


def format_score(score: float | None) -> str:
    return DASH if pd.isna(score) else f"{score:.2f}"
