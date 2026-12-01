from pathlib import Path
from fractions import Fraction
import pandas as pd
from gria import schema
from gria.tools import error, Dataset, excel_row


class ParseError(Exception):
    pass


def parse(path) -> Dataset:
    path = Path(path)
    raw_dataset = load_raw_data(path)
    dataset = build_dataset(raw_dataset)
    clear_dataset(dataset)
    convert_values(dataset)
    format_values(dataset)
    validate_values(dataset)
    drop_invalid_rows(dataset)
    remove_duplicates(dataset)
    return dataset


def load_raw_data(path: Path) -> Dataset:
    if not path.is_file():
        raise FileNotFoundError(f"File not found: '{path}'")
    extension = schema.get_extension()
    if path.suffix.casefold() != extension.casefold():
        raise ParseError(f"Wrong file extension: expected '{extension}', got '{path.suffix}'")
    try:
        data = pd.read_excel(path, sheet_name=None, dtype=object, engine="openpyxl")
    except Exception as exc:
        raise ParseError(f"Failed to read '{path}': {exc}") from exc
    return data


def build_dataset(raw_dataset: Dataset) -> Dataset:
    check_duplicate_columns(raw_dataset)
    dataset = {}
    for table_name in schema.get_table_names():
        table_caption = schema.get_table_caption(table_name)
        if table_caption not in raw_dataset:
            raise ParseError(f"Table '{table_caption}' is missing")
        raw_table = raw_dataset[table_caption]
        dataset[table_name] = pd.DataFrame(index=raw_table.index)
        for column_name in schema.get_column_names(table_name):
            column_caption = schema.get_column_caption(table_name, column_name)
            if column_caption not in raw_table.columns:
                raise ParseError(f"Column '{column_caption}' is missing in table '{table_caption}'")
            dataset[table_name][column_name] = raw_table[column_caption]  # duplicate checking is above
        for group_name in schema.get_dynamic_column_group_names(table_name):
            caption_regex = schema.get_dynamic_column_caption_regex(table_name, group_name)
            caption2name = schema.get_dynamic_column_caption2name(table_name, group_name)
            dynamic_columns = [column_caption for column_caption in raw_table.columns if caption_regex.fullmatch(column_caption)]
            if not dynamic_columns:
                raise ParseError(f"No dynamic columns found for group '{group_name}' in table '{table_caption}'")
            for column_caption in dynamic_columns:
                column_name = caption2name(column_caption)
                dataset[table_name][column_name] = raw_table[column_caption]  # duplicate checking is above
    return dataset


def check_duplicate_columns(raw_dataset: Dataset) -> None:
    for table_caption, raw_table in raw_dataset.items():
        duplicates = raw_table.columns[raw_table.columns.duplicated()].unique().tolist()
        if duplicates:
            raise ParseError(f"Duplicate columns in table '{table_caption}': {duplicates}")


def clear_dataset(dataset: Dataset) -> None:
    for name, table in dataset.items():
        dataset[name] = (
            table
            .replace(r"^\s*$", None, regex=True)
            .dropna(axis=0, how="all")
            .reset_index(drop=True)
        )


def convert_values(dataset: Dataset) -> None:
    for table_name, table in dataset.items():
        for column_name in table.columns:
            column_type = schema.get_column_type(table_name, column_name)
            delimiter = schema.get_column_schema(table_name, column_name).get("delimiter", ",")
            for i, value in table[column_name].items():
                try:
                    table.at[i, column_name] = convert_value(value, column_type, delimiter)
                except Exception as exc:
                    error(f"Failed to convert value '{value}' into '{column_type}'. "
                          f"Table: '{table_name}', column: '{column_name}', index: '{excel_row(i)}'. "
                          f"Value was replaced by 'None'. "
                          f"Error: {exc}")
                    table.at[i, column_name] = None


def convert_value(value, column_type, delimiter=","):
    if pd.isna(value):
        return None
    elif column_type is Fraction and isinstance(value, float):
        return Fraction(repr(value))
    elif column_type is list:
        return [item.strip() for item in str(value).split(delimiter) if item.strip()]
    elif column_type is str:
        return str(value).strip()
    elif column_type is int and isinstance(value, float) and not value.is_integer():
        raise ValueError(f"{value} is not an integer")
    else:
        return column_type(value)


def format_values(dataset: Dataset) -> None:
    for table_name, table in dataset.items():
        for column_name in table.columns:
            formatter = schema.get_column_schema(table_name, column_name).get("formatter")
            if formatter:
                for i, value in table[column_name].items():
                    if value is None:
                        continue
                    try:
                        table.at[i, column_name] = formatter(value)
                    except Exception as exc:
                        error(f"Failed to format value '{value}'. "
                            f"Table: '{table_name}', column: '{column_name}', index: '{excel_row(i)}'. "
                            f"Value was replaced by 'None'. "
                            f"Error: {exc}")
                        table.at[i, column_name] = None


def validate_values(dataset: Dataset) -> None:
    for table_name, table in dataset.items():
        for column_name in table.columns:
            column_schema = schema.get_column_schema(table_name, column_name)
            for i, value in table[column_name].items():
                if value is not None:
                    try:
                        table.at[i, column_name] = check_value(column_schema, value)
                    except ValueError as exc:
                        error(f"Failed to validate value '{value}'. "
                              f"Table: '{table_name}', column: '{column_name}', index: '{excel_row(i)}'. "
                              f"Value was replaced by 'None'. "
                              f"Error: {exc}")
                        table.at[i, column_name] = None


def check_value(column_schema: dict, value):
    value_regex = column_schema.get("value_regex")
    if value_regex is not None and not value_regex.fullmatch(str(value)):
        raise ValueError(f"does not match '{value_regex.pattern}'")

    allowed = column_schema.get("allowed")
    if allowed is not None and value not in allowed:
        raise ValueError("is not an allowed value")

    min_value = column_schema.get("min_value")
    if min_value is not None and value < min_value:
        raise ValueError(f"is less than {min_value}")

    max_value = column_schema.get("max_value")
    if max_value is not None and value > max_value:
        raise ValueError(f"is greater than {max_value}")

    precision = column_schema.get("precision")
    if precision is not None and (value * 10 ** precision).denominator != 1:
        raise ValueError(f"has more than {precision} decimal places")

    item_regex = column_schema.get("item_regex")
    if item_regex is not None:
        for item in value:
            if not item_regex.fullmatch(item):
                raise ValueError(f"item '{item}' does not match '{item_regex.pattern}'")

    return value


def drop_invalid_rows(dataset: Dataset) -> None:
    for table_name, table in dataset.items():
        invalid = table[schema.get_column_names(table_name)].isna().any(axis=1)
        indexes = list(table.index[invalid])
        if indexes:
            dataset[table_name] = table.loc[~invalid].reset_index(drop=True)
            for i in indexes:
                error(f"Row was dropped because of invalid or missing values: '{schema.get_table_caption(table_name)}', index: '{excel_row(i)}'")


def remove_duplicates(dataset: Dataset) -> None:
    for table_name, table in dataset.items():
        duplicate_mask = table.duplicated(subset=schema.get_unique_key(table_name))
        if duplicate_mask.any():
            table_caption = schema.get_table_caption(table_name)
            for _, row in table.loc[duplicate_mask].iterrows():
                error(f"Duplicate is found, table: '{table_caption}', row: {row.to_dict()}")
            dataset[table_name] = table.loc[~duplicate_mask].reset_index(drop=True)
