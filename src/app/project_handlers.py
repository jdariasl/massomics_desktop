import asyncio

import flet as ft

from app.utils import get_metadata_from_file
from database import ProjectRepository


async def save_project_title_handler(
    page: ft.Page,
    repository: ProjectRepository,
    get_user_identity,
    load_projects,
    dashboard_error: ft.Text,
    project_id: int,
    title: str,
) -> None:
    clean_title = title.strip()
    if not clean_title:
        dashboard_error.value = "Project title cannot be empty."
        dashboard_error.visible = True
        page.update()
        return

    try:
        external_id, email, display_name = get_user_identity()
        await asyncio.to_thread(
            repository.update_project_title,
            external_id,
            email,
            display_name,
            project_id,
            clean_title,
        )
        dashboard_error.value = ""
        dashboard_error.visible = False
        await load_projects()
    except Exception as ex:
        dashboard_error.value = f"Could not update project title: {str(ex)}"
        dashboard_error.visible = True
        page.update()


async def create_project_handler(
    page: ft.Page,
    repository: ProjectRepository,
    get_user_identity,
    create_title_field: ft.TextField,
    create_csv_path_field: ft.TextField,
    create_error_text: ft.Text,
) -> bool:
    title = create_title_field.value.strip()
    csv_path = create_csv_path_field.value.strip()

    if not title:
        create_error_text.value = "Project title is required."
        page.update()
        return False

    if not csv_path:
        create_error_text.value = "Select a CSV file before creating the project."
        page.update()
        return False

    try:
        (
            encoded_lipid_fams,
            encoded_biolog_materials,
            encoded_sample_names,
            encoded_exp_groups,
            encoded_boundaries,
            encoded_data_matrix,
        ) = await asyncio.to_thread(get_metadata_from_file, csv_path)
    except Exception as ex:
        create_error_text.value = f"Could not parse CSV metadata: {str(ex)}"
        page.update()
        return False

    try:
        external_id, email, display_name = get_user_identity()
        await asyncio.to_thread(
            repository.create_project,
            external_id,
            email,
            display_name,
            title,
            csv_path,
            encoded_lipid_fams,
            encoded_biolog_materials,
            encoded_sample_names,
            encoded_exp_groups,
            encoded_boundaries,
            encoded_data_matrix,
        )
        create_error_text.value = ""
        return True
    except Exception as ex:
        create_error_text.value = f"Could not persist project in database: {str(ex)}"
        page.update()
        return False


async def delete_project_handler(
    page: ft.Page,
    repository: ProjectRepository,
    get_user_identity,
    load_projects,
    dashboard_error: ft.Text,
    project_id: int,
) -> None:
    try:
        external_id, email, display_name = get_user_identity()
        await asyncio.to_thread(
            repository.delete_project,
            external_id,
            email,
            display_name,
            project_id,
        )
        await load_projects()
    except Exception as ex:
        dashboard_error.value = f"Could not delete project: {str(ex)}"
        dashboard_error.visible = True
        page.update()


async def browse_csv_handler(
    page: ft.Page,
    pick_csv_file_path,
    create_csv_path_field: ft.TextField,
    create_error_text: ft.Text,
) -> None:
    if page.web:
        create_error_text.value = (
            "CSV browsing is only available in the desktop app right now."
        )
        page.update()
        return

    try:
        selected_path = await asyncio.to_thread(pick_csv_file_path)
    except Exception as ex:
        create_error_text.value = f"Could not open file browser: {str(ex)}"
        page.update()
        return

    if selected_path:
        create_csv_path_field.value = selected_path
        create_error_text.value = ""
        page.update()
