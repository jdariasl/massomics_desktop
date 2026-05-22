import asyncio

import flet as ft

from app.multivariate import (
    get_project_biological_materials,
    get_project_experimental_groups,
    get_project_lipid_families,
    run_project_pls_da,
    run_project_pca,
)
from database import Project


def _refresh_selected_families_text(
    selected_analysis_families: list[str],
    available_families: list[str],
    analysis_selected_families_text: ft.Text,
) -> None:
    if selected_analysis_families:
        if len(selected_analysis_families) == len(available_families):
            analysis_selected_families_text.value = "Selected families: all"
            return

        analysis_selected_families_text.value = (
            "Selected families: " + ", ".join(selected_analysis_families)
        )
    else:
        analysis_selected_families_text.value = "Selected families: none"


def initialize_analysis_view_for_project(
    project: Project,
    analysis_title: ft.Text,
    analysis_csv_path: ft.Text,
    analysis_family_dropdown: ft.Dropdown,
    analysis_selected_families_text: ft.Text,
    analysis_material_dropdown: ft.Dropdown,
    analysis_selected_materials_text: ft.Text,
    analysis_method_group: ft.RadioGroup,
    analysis_group_1_dropdown: ft.Dropdown,
    analysis_group_2_dropdown: ft.Dropdown,
    analysis_group_1_text: ft.Text,
    analysis_group_2_text: ft.Text,
    pca_components_dropdown: ft.Dropdown,
    analysis_status_text: ft.Text,
    analysis_error_text: ft.Text,
    pca_plot_image: ft.Image,
    pca_loadings_plot_image: ft.Image,
) -> tuple[list[str], list[str], list[str], list[str], list[str]]:
    selected_analysis_families: list[str] = []
    selected_analysis_materials: list[str] = []
    analysis_group_1: list[str] = []
    analysis_group_2: list[str] = []

    analysis_title.value = project.title
    analysis_csv_path.value = f"CSV source: {project.csv_file_path}"

    families = get_project_lipid_families(project)
    analysis_family_dropdown.options = [
        ft.dropdown.Option(family) for family in families
    ]
    analysis_family_dropdown.value = families[0] if families else None

    materials = get_project_biological_materials(project)
    analysis_material_dropdown.options = [
        ft.dropdown.Option(material) for material in materials
    ]
    analysis_material_dropdown.value = materials[0] if materials else None

    experimental_groups = get_project_experimental_groups(project)
    analysis_group_1_dropdown.options = [
        ft.dropdown.Option(group) for group in experimental_groups
    ]
    analysis_group_2_dropdown.options = [
        ft.dropdown.Option(group) for group in experimental_groups
    ]
    analysis_group_1_dropdown.value = experimental_groups[0] if experimental_groups else None
    analysis_group_2_dropdown.value = experimental_groups[0] if experimental_groups else None

    analysis_selected_families_text.value = "Selected families: none"
    analysis_selected_materials_text.value = "Selected biological materials: none"
    analysis_group_1_text.value = "Analysis group 1: none"
    analysis_group_2_text.value = "Analysis group 2: none"
    analysis_method_group.value = "pca"
    pca_components_dropdown.value = "2"
    analysis_status_text.value = ""
    analysis_error_text.value = ""
    pca_plot_image.visible = False
    pca_loadings_plot_image.visible = False

    return (
        selected_analysis_families,
        families,
        selected_analysis_materials,
        analysis_group_1,
        analysis_group_2,
    )


def _refresh_selected_materials_text(
    selected_analysis_materials: list[str],
    available_materials: list[str],
    analysis_selected_materials_text: ft.Text,
) -> None:
    if selected_analysis_materials:
        if len(selected_analysis_materials) == len(available_materials):
            analysis_selected_materials_text.value = "Selected biological materials: all"
            return
        analysis_selected_materials_text.value = (
            "Selected biological materials: " + ", ".join(selected_analysis_materials)
        )
    else:
        analysis_selected_materials_text.value = "Selected biological materials: none"


def _refresh_analysis_group_text(
    title: str,
    selected_groups: list[str],
    target_text: ft.Text,
) -> None:
    if selected_groups:
        target_text.value = title + ": " + ", ".join(selected_groups)
    else:
        target_text.value = title + ": none"


def _refresh_analysis_group_dropdown_options(
    available_groups: list[str],
    excluded_groups: list[str],
    target_dropdown: ft.Dropdown,
) -> None:
    allowed_groups = [group for group in available_groups if group not in excluded_groups]
    target_dropdown.options = [ft.dropdown.Option(group) for group in allowed_groups]
    if target_dropdown.value not in allowed_groups:
        target_dropdown.value = allowed_groups[0] if allowed_groups else None


def add_selected_family_handler(
    selected_analysis_families: list[str],
    available_families: list[str],
    analysis_family_dropdown: ft.Dropdown,
    analysis_selected_families_text: ft.Text,
) -> bool:
    family = analysis_family_dropdown.value
    if not family:
        return False

    if family in selected_analysis_families:
        return False

    selected_analysis_families.append(family)
    _refresh_selected_families_text(
        selected_analysis_families,
        available_families,
        analysis_selected_families_text,
    )
    return True


def select_all_families_handler(
    available_families: list[str],
    analysis_selected_families_text: ft.Text,
) -> list[str]:
    selected_analysis_families = list(available_families)
    _refresh_selected_families_text(
        selected_analysis_families,
        available_families,
        analysis_selected_families_text,
    )
    return selected_analysis_families


def clear_selected_families_handler(
    available_families: list[str],
    analysis_selected_families_text: ft.Text,
) -> list[str]:
    selected_analysis_families: list[str] = []
    _refresh_selected_families_text(
        selected_analysis_families,
        available_families,
        analysis_selected_families_text,
    )
    return selected_analysis_families


def add_selected_material_handler(
    selected_analysis_materials: list[str],
    available_materials: list[str],
    analysis_material_dropdown: ft.Dropdown,
    analysis_selected_materials_text: ft.Text,
) -> bool:
    material = analysis_material_dropdown.value
    if not material or material in selected_analysis_materials:
        return False

    selected_analysis_materials.append(material)
    _refresh_selected_materials_text(
        selected_analysis_materials,
        available_materials,
        analysis_selected_materials_text,
    )
    return True


def select_all_materials_handler(
    available_materials: list[str],
    analysis_selected_materials_text: ft.Text,
) -> list[str]:
    selected_analysis_materials = list(available_materials)
    _refresh_selected_materials_text(
        selected_analysis_materials,
        available_materials,
        analysis_selected_materials_text,
    )
    return selected_analysis_materials


def clear_selected_materials_handler(
    available_materials: list[str],
    analysis_selected_materials_text: ft.Text,
) -> list[str]:
    selected_analysis_materials: list[str] = []
    _refresh_selected_materials_text(
        selected_analysis_materials,
        available_materials,
        analysis_selected_materials_text,
    )
    return selected_analysis_materials


def add_analysis_group_handler(
    selected_groups: list[str],
    other_selected_groups: list[str],
    available_groups: list[str],
    source_dropdown: ft.Dropdown,
    other_dropdown: ft.Dropdown,
    target_text: ft.Text,
    title: str,
) -> bool:
    selected_group = source_dropdown.value
    if not selected_group:
        return False
    if selected_group in other_selected_groups or selected_group in selected_groups:
        return False

    selected_groups.append(selected_group)
    _refresh_analysis_group_text(title, selected_groups, target_text)
    _refresh_analysis_group_dropdown_options(
        available_groups,
        selected_groups,
        other_dropdown,
    )
    return True


def clear_analysis_group_handler(
    available_groups: list[str],
    other_selected_groups: list[str],
    target_dropdown: ft.Dropdown,
    title: str,
    target_text: ft.Text,
) -> list[str]:
    selected_groups: list[str] = []
    _refresh_analysis_group_text(title, selected_groups, target_text)
    _refresh_analysis_group_dropdown_options(
        available_groups,
        other_selected_groups,
        target_dropdown,
    )
    return selected_groups


async def run_pca_analysis_handler(
    page: ft.Page,
    current_project: Project | None,
    analysis_method: str,
    selected_analysis_families: list[str],
    selected_analysis_materials: list[str],
    analysis_group_1: list[str],
    analysis_group_2: list[str],
    pca_components_dropdown: ft.Dropdown,
    analysis_status_text: ft.Text,
    analysis_error_text: ft.Text,
    pca_plot_image: ft.Image,
    pca_loadings_plot_image: ft.Image,
) -> None:
    if not current_project:
        analysis_error_text.value = "No project selected."
        page.update()
        return

    analysis_error_text.value = ""
    analysis_status_text.value = "Running analysis..."
    pca_plot_image.visible = False
    pca_loadings_plot_image.visible = False
    page.update()

    try:
        if analysis_method == "pls_da":
            score_image_base64, loadings_image_base64, message = await asyncio.to_thread(
                run_project_pls_da,
                current_project,
                selected_analysis_families,
                selected_analysis_materials,
                analysis_group_1,
                analysis_group_2,
            )
        else:
            n_components = int(pca_components_dropdown.value or "2")
            score_image_base64, loadings_image_base64, message = await asyncio.to_thread(
                run_project_pca,
                current_project,
                selected_analysis_families,
                selected_analysis_materials,
                n_components,
            )
        pca_plot_image.src = score_image_base64
        pca_plot_image.visible = True
        pca_loadings_plot_image.src = loadings_image_base64
        pca_loadings_plot_image.visible = True
        analysis_status_text.value = message
        analysis_error_text.value = ""
    except Exception as ex:
        pca_plot_image.visible = False
        pca_loadings_plot_image.visible = False
        analysis_status_text.value = ""
        analysis_error_text.value = f"Analysis failed: {str(ex)}"

    page.update()
