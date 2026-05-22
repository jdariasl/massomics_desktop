import ast
import base64
import io
from typing import Any

import matplotlib

matplotlib.use("Agg", force=True)
import matplotlib.pyplot as plt
from matplotlib import colors as mcolors
import numpy as np
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler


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
        groups = []

    if len(groups) == n_samples:
        return [str(g) for g in groups]

    if len(groups) == 1 and n_samples > 1:
        return [str(groups[0])] * n_samples

    if len(groups) < n_samples:
        padded = [str(g) for g in groups]
        padded.extend(["Unknown"] * (n_samples - len(groups)))
        return padded

    return [str(g) for g in groups[:n_samples]]


def get_project_lipid_families(project) -> list[str]:
    families = _safe_literal_eval(getattr(project, "lipid_families", None), [])
    if not isinstance(families, list):
        return []
    return [str(item) for item in families]


def get_project_group_color_map(project) -> list[tuple[str, str]]:
    matrix = _parse_matrix(getattr(project, "data_matrix", None))
    n_samples = matrix.shape[0]
    groups = _prepare_groups(getattr(project, "experimental_groups", None), n_samples)
    unique_groups = sorted(set(groups))
    cmap = plt.get_cmap("tab10")

    color_map: list[tuple[str, str]] = []
    for idx, group in enumerate(unique_groups):
        hex_color = mcolors.to_hex(cmap(idx % 10), keep_alpha=False)
        color_map.append((group, hex_color))

    return color_map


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
) -> tuple[list[str], str]:
    if selected_families:
        selected = [family for family in selected_families if family in boundaries]
        return selected, "user-selected"

    selected = [family for family in all_families if family in boundaries]
    return selected, "all available"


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
    n_components: int,
) -> tuple[str, str, str]:
    if n_components not in [2, 3]:
        raise ValueError("PCA supports only 2 or 3 components.")

    boundaries = _safe_literal_eval(getattr(project, "boundaries", None), {})
    if not isinstance(boundaries, dict) or not boundaries:
        raise ValueError("Project does not contain valid lipid-family boundaries.")

    matrix = _parse_matrix(getattr(project, "data_matrix", None))
    if matrix.size == 0:
        raise ValueError("Project does not contain a data matrix to analyze.")

    all_families = get_project_lipid_families(project)
    if not all_families:
        all_families = [str(k) for k in boundaries.keys()]

    selected, selection_source = _resolve_selected_families(
        boundaries,
        all_families,
        selected_families,
    )
    if not selected:
        raise ValueError("No valid lipid families selected for PCA.")

    selected_columns: list[int] = []
    for family in selected:
        cols = boundaries.get(family, [])
        selected_columns.extend(int(c) for c in cols)

    selected_columns = sorted(set(selected_columns))
    if not selected_columns:
        raise ValueError("Selected lipid families do not map to matrix columns.")

    x = matrix[:, selected_columns]
    imputer = SimpleImputer(strategy="mean")
    x = imputer.fit_transform(x)

    scaler = StandardScaler()
    x_scaled = scaler.fit_transform(x)

    pca = PCA(n_components=n_components)
    transformed = pca.fit_transform(x_scaled)

    groups = _prepare_groups(getattr(project, "experimental_groups", None), transformed.shape[0])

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
        selected_columns,
    )
    loadings_image_base64 = _plot_family_loadings(selected, family_scores_pct)

    message = (
        "PCA completed with "
        f"{len(selected)} lipid families and {len(selected_columns)} variables "
        f"({selection_source} families used)."
    )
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
