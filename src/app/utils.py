
from app.verify_lipids import match_lipidspecie
from app.exceptions import FileFormat
import pandas as pd
import re
import unicodedata


def _normalize_column_key(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(value))
    normalized = normalized.replace("\ufeff", "")
    normalized = normalized.encode("ascii", "ignore").decode("ascii")
    normalized = normalized.strip().lower()
    return re.sub(r"[^a-z0-9]+", "", normalized)


def calc_limits(df):
    limit_dict = {}

    for (idx, column_name) in enumerate(df.columns):
        matched = match_lipidspecie(column_name)
        
        if not matched:
            raise Exception(FileFormat.INVALID_COLUMNS)

        family_name = matched['family_name']

        if limit_dict.get(family_name) == None:
            limit_dict[family_name] = []

        limit_dict[family_name].append(idx)

    return limit_dict


def _read_massomics_dataframe(file_path: str) -> tuple[pd.DataFrame, str, str, str]:
    df = pd.read_csv(file_path, sep=None, engine="python")
    df.columns = [str(c).replace("\ufeff", "").strip() for c in df.columns]

    required_columns = {
        "samples": "Samples",
        "experimentalgroup": "Experimental_group",
        "biologicalmaterial": "Biological_material",
    }
    normalized_columns = {_normalize_column_key(c): c for c in df.columns}
    missing = [c for c in required_columns if c not in normalized_columns]
    if missing:
        raise Exception(
            "Invalid file format: required columns are Samples, "
            "Experimental_group, Biological_material"
        )

    samples_col = normalized_columns["samples"]
    exp_group_col = normalized_columns["experimentalgroup"]
    biological_material_col = normalized_columns["biologicalmaterial"]

    if len(df.columns) <= 3:
        raise Exception("Invalid file format: no molecule columns found after metadata columns")

    return df, samples_col, exp_group_col, biological_material_col


def get_sample_annotations_from_file(file_path: str) -> dict[str, list[str]]:
    (
        df,
        samples_col,
        exp_group_col,
        biological_material_col,
    ) = _read_massomics_dataframe(file_path)

    return {
        "sample_names": df[samples_col].astype(str).tolist(),
        "experimental_groups": df[exp_group_col].astype(str).tolist(),
        "biological_materials": df[biological_material_col].astype(str).tolist(),
    }

def get_metadata_from_file(file_path):
    # Auto-detect delimiter to support both ';' and ',' CSV exports.
    (
        df,
        samples_col,
        exp_group_col,
        biological_material_col,
    ) = _read_massomics_dataframe(file_path)

    try:
        boundaries = calc_limits(df.iloc[:, 3:])
    except Exception as err:
        raise Exception(err)

    encoded_lipid_fams = str(list(boundaries.keys()))
    encoded_biolog_materials = str(
        pd.unique(df[biological_material_col]).tolist())
    encoded_sample_names = str(df[samples_col].astype(str).tolist())
    encoded_exp_groups = str(df[exp_group_col].astype(str).tolist())
    encoded_boundaries = str(boundaries)
    encoded_data_matrix = str(df.iloc[:, 3:].values.tolist())

    return (
        encoded_lipid_fams,
        encoded_biolog_materials,
        encoded_sample_names,
        encoded_exp_groups,
        encoded_boundaries,
        encoded_data_matrix,
    )