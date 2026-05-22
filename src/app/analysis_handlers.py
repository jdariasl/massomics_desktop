import asyncio

import flet as ft

from app.multivariate import (
    get_project_group_color_map,
    get_project_lipid_families,
    run_project_pca,
)
from database import Project


def _refresh_group_legend_table(
    project: Project,
    analysis_group_legend_rows: ft.Column,
) -> None:
    rows: list[ft.Control] = [
        ft.Row(
            spacing=20,
            controls=[
                ft.Text("Color", weight=ft.FontWeight.BOLD, width=70),
                ft.Text("Experimental group", weight=ft.FontWeight.BOLD, width=260),
            ],
        )
    ]

    for group, color in get_project_group_color_map(project):
        rows.append(
            ft.Row(
                spacing=20,
                controls=[
                    ft.Container(
                        width=26,
                        height=18,
                        bgcolor=color,
                        border_radius=4,
                        border=ft.Border.all(1, ft.Colors.GREY_500),
                    ),
                    ft.Text(group, width=260),
                ],
            )
        )

    analysis_group_legend_rows.controls = rows


def _refresh_selected_families_text(
    selected_analysis_families: list[str],
    analysis_selected_families_text: ft.Text,
) -> None:
    if selected_analysis_families:
        analysis_selected_families_text.value = (
            "Selected families: " + ", ".join(selected_analysis_families)
        )
    else:
        analysis_selected_families_text.value = "Selected families: all"


def initialize_analysis_view_for_project(
    project: Project,
    analysis_title: ft.Text,
    analysis_csv_path: ft.Text,
    analysis_family_dropdown: ft.Dropdown,
    analysis_selected_families_text: ft.Text,
    pca_components_dropdown: ft.Dropdown,
    analysis_status_text: ft.Text,
    analysis_error_text: ft.Text,
    pca_plot_image: ft.Image,
    pca_loadings_plot_image: ft.Image,
    analysis_group_legend_rows: ft.Column,
) -> list[str]:
    selected_analysis_families: list[str] = []

    analysis_title.value = project.title
    analysis_csv_path.value = f"CSV source: {project.csv_file_path}"

    families = get_project_lipid_families(project)
    analysis_family_dropdown.options = [
        ft.dropdown.Option(family) for family in families
    ]
    analysis_family_dropdown.value = families[0] if families else None

    analysis_selected_families_text.value = "Selected families: all"
    pca_components_dropdown.value = "2"
    analysis_status_text.value = ""
    analysis_error_text.value = ""
    pca_plot_image.visible = False
    pca_loadings_plot_image.visible = False

    _refresh_group_legend_table(project, analysis_group_legend_rows)
    return selected_analysis_families


def add_selected_family_handler(
    selected_analysis_families: list[str],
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
        analysis_selected_families_text,
    )
    return True


def clear_selected_families_handler(
    analysis_selected_families_text: ft.Text,
) -> list[str]:
    selected_analysis_families: list[str] = []
    _refresh_selected_families_text(
        selected_analysis_families,
        analysis_selected_families_text,
    )
    return selected_analysis_families


async def run_pca_analysis_handler(
    page: ft.Page,
    current_project: Project | None,
    selected_analysis_families: list[str],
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
    analysis_status_text.value = "Running PCA..."
    pca_plot_image.visible = False
    pca_loadings_plot_image.visible = False
    page.update()

    try:
        n_components = int(pca_components_dropdown.value or "2")
        score_image_base64, loadings_image_base64, message = await asyncio.to_thread(
            run_project_pca,
            current_project,
            selected_analysis_families,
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
        analysis_error_text.value = f"PCA failed: {str(ex)}"

    page.update()
