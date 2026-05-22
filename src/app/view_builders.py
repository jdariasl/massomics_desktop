import flet as ft


def build_login_screen(
    status: ft.Text,
    profile: ft.Column,
    sign_in_button: ft.FilledButton,
    auth_error: ft.Text,
) -> ft.Container:
    return ft.Container(
        expand=True,
        alignment=ft.Alignment.CENTER,
        content=ft.SafeArea(
            expand=True,
            content=ft.Container(
                width=440,
                padding=24,
                border_radius=18,
                bgcolor=ft.Colors.WHITE,
                border=ft.Border.all(1, ft.Colors.BLUE_GREY_100),
                content=ft.Column(
                    tight=True,
                    spacing=12,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Image(
                            src="logo_in2lab.png",
                            width=220,
                            fit=ft.BoxFit.CONTAIN,
                        ),
                        ft.Icon(ft.Icons.LOCK_OUTLINE, size=36, color=ft.Colors.BLUE_600),
                        ft.Text("Authentication", size=28, weight=ft.FontWeight.BOLD),
                        ft.Text(
                            "Sign in with your Google account to access your mass-omics projects.",
                            text_align=ft.TextAlign.CENTER,
                            color=ft.Colors.GREY_700,
                        ),
                        ft.Divider(height=8, color=ft.Colors.TRANSPARENT),
                        status,
                        profile,
                        sign_in_button,
                        auth_error,
                    ],
                ),
            ),
        ),
    )


def build_dashboard_view(
    dashboard_status_text: ft.Text,
    dashboard_error: ft.Text,
    empty_projects_text: ft.Text,
    project_cards: ft.Column,
    open_create_screen,
) -> ft.Container:
    return ft.Container(
        expand=True,
        content=ft.Column(
            expand=True,
            spacing=18,
            controls=[
                dashboard_status_text,
                dashboard_error,
                ft.Row(
                    controls=[
                        ft.FilledButton(
                            content="Create new project",
                            icon=ft.Icons.ADD,
                            on_click=open_create_screen,
                        )
                    ]
                ),
                empty_projects_text,
                project_cards,
            ],
        ),
    )


def build_create_project_view(
    create_title_field: ft.TextField,
    create_csv_path_field: ft.TextField,
    create_error_text: ft.Text,
    browse_csv,
    create_project,
) -> ft.Container:
    return ft.Container(
        expand=True,
        content=ft.Column(
            spacing=16,
            controls=[
                ft.Text(
                    "Set a title, choose the input CSV, and validate the file structure before analysis.",
                    color=ft.Colors.GREY_700,
                ),
                create_title_field,
                create_csv_path_field,
                ft.Row(
                    controls=[
                        ft.OutlinedButton(
                            content="Browse CSV",
                            icon=ft.Icons.FOLDER_OPEN,
                            on_click=browse_csv,
                        ),
                    ]
                ),
                create_error_text,
                ft.Row(
                    controls=[
                        ft.FilledButton(
                            content="Create project",
                            icon=ft.Icons.SAVE,
                            on_click=create_project,
                        )
                    ]
                ),
            ],
        ),
    )


def build_analysis_view(
    analysis_title: ft.Text,
    analysis_csv_path: ft.Text,
    analysis_method_group: ft.RadioGroup,
    analysis_family_dropdown: ft.Dropdown,
    add_selected_family,
    select_all_families,
    clear_selected_families,
    analysis_selected_families_text: ft.Text,
    analysis_material_dropdown: ft.Dropdown,
    add_selected_material,
    select_all_materials,
    clear_selected_materials,
    analysis_selected_materials_text: ft.Text,
    analysis_group_1_dropdown: ft.Dropdown,
    add_analysis_group_1,
    clear_analysis_group_1,
    analysis_group_1_text: ft.Text,
    analysis_group_2_dropdown: ft.Dropdown,
    add_analysis_group_2,
    clear_analysis_group_2,
    analysis_group_2_text: ft.Text,
    pca_components_dropdown: ft.Dropdown,
    run_pca_analysis,
    analysis_status_text: ft.Text,
    analysis_error_text: ft.Text,
    pca_plot_image: ft.Image,
    pca_loadings_plot_image: ft.Image,
) -> ft.Container:
    return ft.Container(
        expand=True,
        content=ft.Column(
            expand=True,
            spacing=16,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                analysis_title,
                analysis_csv_path,
                analysis_method_group,
                ft.Row(
                    controls=[
                        analysis_family_dropdown,
                        ft.OutlinedButton(
                            content="Add family",
                            icon=ft.Icons.ADD,
                            on_click=add_selected_family,
                        ),
                        ft.OutlinedButton(
                            content="Select all families",
                            icon=ft.Icons.DONE_ALL,
                            on_click=select_all_families,
                        ),
                        ft.TextButton(
                            content="Clear families",
                            on_click=clear_selected_families,
                        ),
                    ]
                ),
                analysis_selected_families_text,
                ft.Row(
                    controls=[
                        analysis_material_dropdown,
                        ft.OutlinedButton(
                            content="Add material",
                            icon=ft.Icons.ADD,
                            on_click=add_selected_material,
                        ),
                        ft.OutlinedButton(
                            content="Select all materials",
                            icon=ft.Icons.DONE_ALL,
                            on_click=select_all_materials,
                        ),
                        ft.TextButton(
                            content="Clear materials",
                            on_click=clear_selected_materials,
                        ),
                    ]
                ),
                analysis_selected_materials_text,
                ft.Text("Analysis groups for supervised methods", weight=ft.FontWeight.BOLD),
                ft.Row(
                    controls=[
                        analysis_group_1_dropdown,
                        ft.OutlinedButton(
                            content="Add to group 1",
                            icon=ft.Icons.GROUP_ADD,
                            on_click=add_analysis_group_1,
                        ),
                        ft.TextButton(
                            content="Clear group 1",
                            on_click=clear_analysis_group_1,
                        ),
                    ]
                ),
                analysis_group_1_text,
                ft.Row(
                    controls=[
                        analysis_group_2_dropdown,
                        ft.OutlinedButton(
                            content="Add to group 2",
                            icon=ft.Icons.GROUP_ADD,
                            on_click=add_analysis_group_2,
                        ),
                        ft.TextButton(
                            content="Clear group 2",
                            on_click=clear_analysis_group_2,
                        ),
                    ]
                ),
                analysis_group_2_text,
                ft.Row(
                    controls=[
                        pca_components_dropdown,
                        ft.FilledButton(
                            content="Run analysis",
                            icon=ft.Icons.PLAY_ARROW,
                            on_click=run_pca_analysis,
                        ),
                    ]
                ),
                analysis_status_text,
                analysis_error_text,
                pca_plot_image,
                ft.Text("Family loadings by principal component", weight=ft.FontWeight.BOLD),
                pca_loadings_plot_image,
            ],
        ),
    )


def build_app_shell(
    back_button: ft.TextButton,
    app_header_title: ft.Text,
    logout_button: ft.OutlinedButton,
    app_body: ft.Container,
) -> ft.Container:
    return ft.Container(
        expand=True,
        visible=False,
        content=ft.SafeArea(
            expand=True,
            content=ft.Container(
                expand=True,
                padding=24,
                content=ft.Column(
                    expand=True,
                    spacing=24,
                    controls=[
                        ft.Row(
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                back_button,
                                app_header_title,
                                ft.Container(expand=True),
                                logout_button,
                            ],
                        ),
                        app_body,
                    ],
                ),
            ),
        ),
    )
