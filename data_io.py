"""Load and validate bibliographic spreadsheet files."""

from __future__ import annotations

from pathlib import Path
from typing import Union

import pandas as pd
from pandas_ods_reader import read_ods

from analysis import COLUMN_ALIASES, REQUIRED_COLUMNS

PathLike = Union[str, Path]


def normalize_columns(columns) -> dict[str, str]:
    """Map original column names to canonical REQUIRED_COLUMNS names."""
    mapping: dict[str, str] = {}
    used_targets: set[str] = set()

    for original in columns:
        key = str(original).strip().lower()
        target = COLUMN_ALIASES.get(key)
        if target is None:
            for required in REQUIRED_COLUMNS:
                if required.lower() == key:
                    target = required
                    break
        if target and target not in used_targets:
            mapping[original] = target
            used_targets.add(target)
    return mapping


def missing_required_columns(columns) -> list[str]:
    normalized = set(normalize_columns(columns).values())
    return [col for col in REQUIRED_COLUMNS if col not in normalized]


def validate_columns(columns) -> None:
    missing = missing_required_columns(columns)
    if missing:
        raise ValueError(
            "File is not compatible. Missing columns: {}".format(", ".join(missing))
        )


def load_dataframe(file_path: PathLike) -> pd.DataFrame:
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".xlsx":
        df = pd.read_excel(path)
    elif suffix == ".csv":
        df = pd.read_csv(path)
    elif suffix == ".ods":
        df = read_ods(str(path))
    else:
        raise ValueError(f"Unsupported file type: {suffix}")

    validate_columns(df.columns)
    rename_map = normalize_columns(df.columns)
    return df.rename(columns=rename_map)
