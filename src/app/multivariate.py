import ast
import base64
import io
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg", force=True)
import matplotlib.pyplot as plt
import numpy as np
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.cross_decomposition import PLSRegression
from sklearn.preprocessing import StandardScaler

from app.utils import get_metadata_from_file, get_sample_annotations_from_file


def _safe_literal_eval(value: str | None, default: Any):
    if value in [None, "", "None"]:
        return default
    try:
        return ast.literal_eval(value)
    except Exception:
        return default


def _to_float(value: Any) -> float:
    if value is None:
        return np.nan
    if isinstance(value, (int, float)):
        return float(value)

    text = str(value).strip()
    if text == "":
        return np.nan
    text = text.replace(".", "").replace(",", ".") if text.count(",") == 1 and text.count(".") > 1 else text.replace(",", ".")

    try:
        return float(text)
    except ValueError:
        return np.nan


def _parse_matrix(encoded_matrix: str | None) -> np.ndarray:
    raw = _safe_literal_eval(encoded_matrix, [])
    if not raw:
        return np.empty((0, 0), dtype=float)

    converted = [[_to_float(cell) for cell in row] for row in raw]
    return np.array(converted, dtype=float)


def _prepare_groups(encoded_groups: str | None, n_samples: int) -> list[str]:
    groups = _safe_literal_eval(encoded_groups, [])
    if not isinstance(groups, list):
        raise ValueError("Project experimental groups are invalid.")

    if len(groups) != n_samples:
        raise ValueError(
            "Project experimental groups do not match the number of samples."
        )

    normalized_groups = [str(group).strip() for group in groups]
    if any(group in ["", "None", "nan", "NaN"] for group in normalized_groups):
        raise ValueError("Every sample must have an experimental group.")

    return normalized_groups


def _load_groups_from_csv(project, n_samples: int) -> list[str] | None:
    annotations = _load_sample_annotations_from_csv(project)
    if not annotations:
        return None

    try:
        return _prepare_groups(str(annotations["experimental_groups"]), n_samples)
    except ValueError:
        return None


def _iter_project_csv_candidates(project) -> list[Path]:
    csv_file_path = getattr(project, "csv_file_path", None)
    if not csv_file_path:
        return []

    original_path = Path(str(csv_file_path)).expanduser()
    candidate_paths: list[Path] = [original_path]

    basename = original_path.name
    if basename:
        candidate_paths.extend(
            [
                Path.cwd() / basename,
                Path(__file__).resolve().parents[2] / basename,
            ]
        )

    unique_candidates: list[Path] = []
    seen: set[Path] = set()
    for candidate_path in candidate_paths:
        resolved_candidate = candidate_path.resolve(strict=False)
        if resolved_candidate in seen:
            continue
        seen.add(resolved_candidate)
        unique_candidates.append(candidate_path)

    return unique_candidates


def _load_sample_annotations_from_csv(project) -> dict[str, list[str]] | None:
    for candidate_path in _iter_project_csv_candidates(project):
        if not candidate_path.exists():
            continue

        try:
            return get_sample_annotations_from_file(str(candidate_path))
        except Exception:
            continue

    return None


def _resolve_project_groups(project, n_samples: int) -> tuple[list[str], str]:
    try:
        groups = _prepare_groups(getattr(project, "experimental_groups", None), n_samples)
        return groups, "project"
    except ValueError as original_error:
        recovered_groups = _load_groups_from_csv(project, n_samples)
        if recovered_groups is not None:
            return recovered_groups, "csv"
        raise original_error


def get_project_biological_materials(project) -> list[str]:
    materials = _safe_literal_eval(getattr(project, "biological_materials", None), [])
    if not isinstance(materials, list):
        return []
    return [str(item) for item in materials]


def get_project_experimental_groups(project) -> list[str]:
    try:
        groups, _ = _resolve_project_groups(project, _parse_matrix(getattr(project, "data_matrix", None)).shape[0])
    except ValueError:
        groups = []

    unique_groups: list[str] = []
    seen: set[str] = set()
    for group in groups:
        if group not in seen:
            unique_groups.append(group)
            seen.add(group)
    return unique_groups


def get_project_lipid_families(project) -> list[str]:
    families = _safe_literal_eval(getattr(project, "lipid_families", None), [])
    if not isinstance(families, list):
        return []
    return [str(item) for item in families]


def _to_png_base64(figure: plt.Figure) -> str:
    buffer = io.BytesIO()
    figure.tight_layout()
    figure.savefig(buffer, format="png", bbox_inches="tight")
    plt.close(figure)
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def _resolve_selected_families(
    boundaries: dict[str, list[int]],
    all_families: list[str],
    selected_families: list[str] | None,
) -> list[str]:
    if not selected_families:
        return []

    selected: list[str] = []
    seen: set[str] = set()
    for family in selected_families:
        if family in boundaries and family not in seen and family in all_families:
            selected.append(family)
            seen.add(family)

    return selected


def _resolve_selected_columns(
    boundaries: dict[str, list[int]],
    all_families: list[str],
    selected_families: list[str] | None,
) -> tuple[list[str], list[int]]:
    selected = _resolve_selected_families(boundaries, all_families, selected_families)
    if not selected:
        raise ValueError("Select at least one lipid family before running the analysis.")

    selected_columns: list[int] = []
    for family in selected:
        cols = boundaries.get(family, [])
        selected_columns.extend(int(col) for col in cols)

    selected_columns = sorted(set(selected_columns))
    if not selected_columns:
        raise ValueError("Selected lipid families do not map to matrix columns.")

    return selected, selected_columns


def _resolve_selected_materials(
    project,
    n_samples: int,
    selected_materials: list[str] | None,
) -> tuple[list[str], np.ndarray, str]:
    if not selected_materials:
        raise ValueError("Select at least one biological material before running the analysis.")

    annotations = _load_sample_annotations_from_csv(project)
    if not annotations:
        raise ValueError("Biological material annotations could not be loaded from the source CSV.")

    materials = [str(item).strip() for item in annotations.get("biological_materials", [])]
    if len(materials) != n_samples:
        raise ValueError("Biological material annotations do not match the number of samples.")

    chosen = {str(item).strip() for item in selected_materials if str(item).strip()}
    if not chosen:
        raise ValueError("Select at least one biological material before running the analysis.")

    mask = np.array([material in chosen for material in materials], dtype=bool)
    if not mask.any():
        raise ValueError("Selected biological materials do not match any samples.")

    matched_materials = sorted(set(material for material in materials if material in chosen))
    return materials, mask, ", ".join(matched_materials)


def _prepare_analysis_matrix(
    project,
    selected_families: list[str] | None,
    selected_materials: list[str] | None,
) -> tuple[np.ndarray, list[str], list[str], str, str]:
    boundaries = _safe_literal_eval(getattr(project, "boundaries", None), {})
    if not isinstance(boundaries, dict) or not boundaries:
        raise ValueError("Project does not contain valid lipid-family boundaries.")

    matrix = _parse_matrix(getattr(project, "data_matrix", None))
    if matrix.size == 0:
        raise ValueError("Project does not contain a data matrix to analyze.")

    all_families = get_project_lipid_families(project)
    if not all_families:
        all_families = [str(key) for key in boundaries.keys()]

    selected_families_resolved, selected_columns = _resolve_selected_columns(
        boundaries,
        all_families,
        selected_families,
    )

    groups, groups_source = _resolve_project_groups(project, matrix.shape[0])
    _, materials_mask, materials_summary = _resolve_selected_materials(
        project,
        matrix.shape[0],
        selected_materials,
    )

    x = matrix[:, selected_columns]
    x = x[materials_mask]
    groups = [group for idx, group in enumerate(groups) if materials_mask[idx]]

    if x.shape[0] < 2:
        raise ValueError("The selected filters leave fewer than two samples for analysis.")

    imputer = SimpleImputer(strategy="mean")
    x = imputer.fit_transform(x)

    scaler = StandardScaler()
    x_scaled = scaler.fit_transform(x)

    return x_scaled, groups, selected_families_resolved, groups_source, materials_summary


def _build_family_loadings_matrix(
    pca_components: np.ndarray,
    selected_families: list[str],
    boundaries: dict[str, list[int]],
    selected_columns: list[int],
) -> np.ndarray:
    column_to_local_idx = {col: idx for idx, col in enumerate(selected_columns)}
    n_components = pca_components.shape[0]
    family_scores = np.zeros((n_components, len(selected_families)), dtype=float)

    for family_idx, family in enumerate(selected_families):
        family_cols = boundaries.get(family, [])
        local_indices = [
            column_to_local_idx[col] for col in family_cols if col in column_to_local_idx
        ]

        if not local_indices:
            continue

        family_component_loadings = np.abs(pca_components[:, local_indices]).sum(axis=1)
        family_scores[:, family_idx] = family_component_loadings

    for comp_idx in range(n_components):
        total = family_scores[comp_idx, :].sum()
        if total > 0:
            family_scores[comp_idx, :] = (family_scores[comp_idx, :] / total) * 100.0

    return family_scores


def _plot_family_loadings(
    selected_families: list[str],
    family_scores_pct: np.ndarray,
) -> str:
    n_components = family_scores_pct.shape[0]
    figure, axes = plt.subplots(
        n_components,
        1,
        figsize=(9.5, 3.4 * n_components),
        dpi=120,
        squeeze=False,
    )

    for comp_idx in range(n_components):
        ax = axes[comp_idx, 0]
        values = family_scores_pct[comp_idx, :]
        order = np.argsort(values)[::-1]
        sorted_values = values[order]
        sorted_labels = [selected_families[idx] for idx in order]

        ax.bar(range(len(sorted_labels)), sorted_values, color="#4C78A8", alpha=0.9)
        ax.set_title(f"PC{comp_idx + 1} family contribution (%)", fontsize=11)
        ax.set_ylabel("Contribution %")
        ax.set_xticks(range(len(sorted_labels)))
        ax.set_xticklabels(sorted_labels, rotation=35, ha="right", fontsize=9)
        ax.grid(axis="y", alpha=0.25)

    figure.suptitle("Loadings by lipid family", fontsize=14)
    return _to_png_base64(figure)


def run_project_pca(
    project,
    selected_families: list[str] | None,
    selected_materials: list[str] | None,
    n_components: int,
) -> tuple[str, str, str]:
    if n_components not in [2, 3]:
        raise ValueError("PCA supports only 2 or 3 components.")

    boundaries = _safe_literal_eval(getattr(project, "boundaries", None), {})
    x_scaled, groups, selected, groups_source, materials_summary = _prepare_analysis_matrix(
        project,
        selected_families,
        selected_materials,
    )

    pca = PCA(n_components=n_components)
    transformed = pca.fit_transform(x_scaled)

    figure = plt.figure(figsize=(8.5, 6), dpi=120)

    if n_components == 2:
        ax = figure.add_subplot(111)
        _plot_2d(ax, transformed, groups)
        ax.set_xlabel("PC1")
        ax.set_ylabel("PC2")
    else:
        ax = figure.add_subplot(111, projection="3d")
        _plot_3d(ax, transformed, groups)
        ax.set_xlabel("PC1")
        ax.set_ylabel("PC2")
        ax.set_zlabel("PC3")

    explained = pca.explained_variance_ratio_ * 100
    title = f"PCA ({n_components} components)"
    subtitle = " | ".join(
        [f"PC{i + 1}: {round(value, 1)}%" for i, value in enumerate(explained)]
    )
    figure.suptitle(title)
    ax.set_title(subtitle, fontsize=10)

    handles, labels = ax.get_legend_handles_labels()
    if handles:
        ax.legend(handles, labels, loc="best", fontsize=8)

    score_image_base64 = _to_png_base64(figure)

    family_scores_pct = _build_family_loadings_matrix(
        pca.components_,
        selected,
        boundaries,
        _resolve_selected_columns(boundaries, get_project_lipid_families(project) or [str(k) for k in boundaries.keys()], selected_families)[1],
    )
    loadings_image_base64 = _plot_family_loadings(selected, family_scores_pct)

    message = (
        "PCA completed with "
        f"{len(selected)} lipid families and {x_scaled.shape[1]} variables "
        f"for biological material(s): {materials_summary}."
    )
    if groups_source == "csv":
        message += " Experimental groups were reloaded from the source CSV."
    return score_image_base64, loadings_image_base64, message


def _validate_analysis_groups(
    groups: list[str],
    class_a_groups: list[str],
    class_b_groups: list[str],
) -> tuple[np.ndarray, list[str], list[str]]:
    if not class_a_groups or not class_b_groups:
        raise ValueError("Configure both analysis groups before running PLS-DA.")

    overlap = set(class_a_groups) & set(class_b_groups)
    if overlap:
        raise ValueError("An experimental group cannot belong to both analysis groups.")

    allowed = set(class_a_groups) | set(class_b_groups)
    sample_mask = np.array([group in allowed for group in groups], dtype=bool)
    if not sample_mask.any():
        raise ValueError("The selected analysis groups do not match any samples.")

    filtered_groups = [group for idx, group in enumerate(groups) if sample_mask[idx]]
    class_labels = ["Group 1" if group in class_a_groups else "Group 2" for group in filtered_groups]

    if len(set(class_labels)) != 2:
        raise ValueError("PLS-DA requires samples from both configured analysis groups.")

    return sample_mask, filtered_groups, class_labels


def _plot_supervised_scores(ax, transformed: np.ndarray, class_labels: list[str]) -> None:
    unique_labels = [label for label in ["Group 1", "Group 2"] if label in class_labels]
    cmap = plt.get_cmap("Set1")

    for idx, label in enumerate(unique_labels):
        mask = np.array([item == label for item in class_labels])
        ax.scatter(
            transformed[mask, 0],
            transformed[mask, 1],
            label=label,
            alpha=0.85,
            s=40,
            color=cmap(idx % 9),
        )


def run_project_pls_da(
    project,
    selected_families: list[str] | None,
    selected_materials: list[str] | None,
    class_a_groups: list[str],
    class_b_groups: list[str],
) -> tuple[str, str, str]:
    boundaries = _safe_literal_eval(getattr(project, "boundaries", None), {})
    all_families = get_project_lipid_families(project)
    if not all_families:
        all_families = [str(key) for key in boundaries.keys()]

    x_scaled, groups, selected, groups_source, materials_summary = _prepare_analysis_matrix(
        project,
        selected_families,
        selected_materials,
    )
    _, selected_columns = _resolve_selected_columns(boundaries, all_families, selected_families)
    sample_mask, _, class_labels = _validate_analysis_groups(
        groups,
        class_a_groups,
        class_b_groups,
    )

    x_selected = x_scaled[sample_mask]
    y = np.array([0 if label == "Group 1" else 1 for label in class_labels], dtype=float)

    pls = PLSRegression(n_components=2)
    transformed = pls.fit_transform(x_selected, y)[0]

    figure = plt.figure(figsize=(8.5, 6), dpi=120)
    ax = figure.add_subplot(111)
    _plot_supervised_scores(ax, transformed[:, :2], class_labels)
    ax.set_xlabel("LV1")
    ax.set_ylabel("LV2")
    figure.suptitle("PLS-DA (2 latent variables)")
    ax.set_title("Configured analysis groups", fontsize=10)

    handles, labels = ax.get_legend_handles_labels()
    if handles:
        ax.legend(handles, labels, loc="best", fontsize=8)

    score_image_base64 = _to_png_base64(figure)

    family_scores_pct = _build_family_loadings_matrix(
        pls.x_weights_.T[:2, :],
        selected,
        boundaries,
        selected_columns,
    )
    loadings_image_base64 = _plot_family_loadings(selected, family_scores_pct)

    message = (
        "PLS-DA completed with "
        f"{len(selected)} lipid families and {x_selected.shape[0]} samples "
        f"for biological material(s): {materials_summary}."
    )
    if groups_source == "csv":
        message += " Experimental groups were reloaded from the source CSV."
    return score_image_base64, loadings_image_base64, message


def _plot_2d(ax, transformed: np.ndarray, groups: list[str]) -> None:
    unique_groups = sorted(set(groups))
    cmap = plt.get_cmap("tab10")

    for idx, group in enumerate(unique_groups):
        mask = np.array([g == group for g in groups])
        ax.scatter(
            transformed[mask, 0],
            transformed[mask, 1],
            label=group,
            alpha=0.85,
            s=36,
            color=cmap(idx % 10),
        )


def _plot_3d(ax, transformed: np.ndarray, groups: list[str]) -> None:
    unique_groups = sorted(set(groups))
    cmap = plt.get_cmap("tab10")

    for idx, group in enumerate(unique_groups):
        mask = np.array([g == group for g in groups])
        ax.scatter(
            transformed[mask, 0],
            transformed[mask, 1],
            transformed[mask, 2],
            label=group,
            alpha=0.85,
            s=36,
            color=cmap(idx % 10),
        )
