import asyncio
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tkinter import filedialog
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse
from urllib.request import Request, urlopen

import flet as ft
from flet.auth.providers import GoogleOAuthProvider

from database import Project, ProjectRepository
from app.auth_handlers import (
    login_click_handler,
    logout_click_handler,
    on_login_handler,
    on_logout_handler,
    sync_authenticated_state_handler,
)
from app.analysis_handlers import (
    add_selected_family_handler,
    add_selected_material_handler,
    add_analysis_group_handler,
    clear_selected_families_handler,
    clear_selected_materials_handler,
    clear_analysis_group_handler,
    initialize_analysis_view_for_project,
    run_pca_analysis_handler,
    select_all_materials_handler,
    select_all_families_handler,
)
from app.project_handlers import (
    browse_csv_handler,
    create_project_handler,
    delete_project_handler,
    save_project_title_handler,
)
from app.view_builders import (
    build_analysis_view,
    build_app_shell,
    build_create_project_view,
    build_dashboard_view,
    build_login_screen,
)


def _pick_free_port(host: str) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return s.getsockname()[1]


def _desktop_google_sign_in(provider: GoogleOAuthProvider) -> dict:
    parsed_redirect = urlparse(provider.redirect_url)
    host = parsed_redirect.hostname or "localhost"
    configured_path = parsed_redirect.path
    callback_path = configured_path if configured_path else "/"
    scheme = parsed_redirect.scheme or "http"

    if host not in ("localhost", "127.0.0.1"):
        raise ValueError(
            "Desktop OAuth requires loopback redirect URL host "
            "(localhost or 127.0.0.1)."
        )

    if scheme != "http":
        raise ValueError("Desktop OAuth redirect URL must use http.")

    port = parsed_redirect.port or _pick_free_port(host)
    netloc = f"{host}:{port}"
    runtime_redirect_url = urlunparse((scheme, netloc, configured_path, "", "", ""))

    state = secrets.token_urlsafe(24)
    auth_params = {
        "client_id": provider.client_id,
        "redirect_uri": runtime_redirect_url,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
    }
    auth_endpoint = "https://accounts.google.com/o/oauth2/v2/auth"
    auth_url = f"{auth_endpoint}?{urlencode(auth_params)}"

    callback_result: dict = {}
    callback_ready = threading.Event()

    class OAuthCallbackHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path not in (callback_path, "/"):
                self.send_response(404)
                self.end_headers()
                return

            query = parse_qs(parsed.query)
            callback_result["state"] = query.get("state", [""])[0]
            callback_result["code"] = query.get("code", [""])[0]
            callback_result["error"] = query.get("error", [""])[0]
            callback_result["error_description"] = query.get(
                "error_description", [""]
            )[0]

            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(
                b"<html><body><h3>Authentication completed.</h3>"
                b"<p>You can close this tab and return to the desktop app.</p>"
                b"</body></html>"
            )
            callback_ready.set()

    server = ThreadingHTTPServer((host, port), OAuthCallbackHandler)
    server.timeout = 185

    server_thread = threading.Thread(target=server.handle_request, daemon=True)
    server_thread.start()

    if not webbrowser.open(auth_url):
        server.server_close()
        raise RuntimeError("Could not open system browser for Google sign-in.")

    if not callback_ready.wait(180):
        server.server_close()
        raise TimeoutError(
            "Timed out waiting for Google sign-in callback on localhost."
        )

    server.server_close()

    if callback_result.get("state") != state:
        raise RuntimeError("OAuth state mismatch.")

    if callback_result.get("error"):
        detail = callback_result.get("error_description") or callback_result["error"]
        raise RuntimeError(f"Google authorization failed: {detail}")

    code = callback_result.get("code")
    if not code:
        raise RuntimeError("Authorization code missing in callback.")

    token_payload = urlencode(
        {
            "code": code,
            "client_id": provider.client_id,
            "client_secret": provider.client_secret,
            "redirect_uri": runtime_redirect_url,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")

    token_request = Request(
        provider.token_endpoint,
        data=token_payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )

    try:
        with urlopen(token_request, timeout=30) as token_response:
            token_data = json.loads(token_response.read().decode("utf-8"))
    except HTTPError as ex:
        detail = ex.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Token exchange failed: {detail}") from ex
    except URLError as ex:
        raise RuntimeError(f"Token exchange failed: {ex.reason}") from ex

    access_token = token_data.get("access_token")
    if not access_token:
        raise RuntimeError("Google token response missing access_token.")

    user_request = Request(
        "https://www.googleapis.com/oauth2/v3/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
        method="GET",
    )

    try:
        with urlopen(user_request, timeout=30) as user_response:
            user_data = json.loads(user_response.read().decode("utf-8"))
    except HTTPError as ex:
        detail = ex.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Failed to fetch user profile: {detail}") from ex
    except URLError as ex:
        raise RuntimeError(f"Failed to fetch user profile: {ex.reason}") from ex

    return user_data


def _load_env_from_credentials_files() -> None:
    project_root = Path(__file__).resolve().parent.parent

    client_secrets_path = Path(
        os.getenv("GOOGLE_CLIENT_SECRETS_FILE", project_root / "client_secrets.json")
    )
    firebase_service_account_path = Path(
        os.getenv(
            "FIREBASE_SERVICE_ACCOUNT_FILE",
            project_root / "firebase_service_account.json",
        )
    )

    if client_secrets_path.exists():
        with client_secrets_path.open("r", encoding="utf-8") as f:
            client_payload = json.load(f)

        oauth_config = (
            client_payload.get("installed")
            or client_payload.get("web")
            or client_payload
        )
        os.environ.setdefault("GOOGLE_CLIENT_ID", oauth_config.get("client_id", ""))
        os.environ.setdefault(
            "GOOGLE_CLIENT_SECRET", oauth_config.get("client_secret", "")
        )

        redirect_uris = oauth_config.get("redirect_uris", [])
        if isinstance(redirect_uris, list) and redirect_uris:
            os.environ.setdefault("GOOGLE_OAUTH_REDIRECT_URL", redirect_uris[0])

    if firebase_service_account_path.exists():
        with firebase_service_account_path.open("r", encoding="utf-8") as f:
            firebase_payload = json.load(f)

        os.environ.setdefault("FIREBASE_PROJECT_ID", firebase_payload.get("project_id", ""))
        os.environ.setdefault(
            "FIREBASE_CLIENT_EMAIL", firebase_payload.get("client_email", "")
        )
        os.environ.setdefault(
            "FIREBASE_PRIVATE_KEY",
            firebase_payload.get("private_key", "").replace("\\n", "\n"),
        )


def _build_google_provider() -> tuple[GoogleOAuthProvider | None, str | None]:
    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
    redirect_url = os.getenv("GOOGLE_OAUTH_REDIRECT_URL")

    if not client_id or not client_secret or not redirect_url:
        return None, (
            "Missing Google OAuth configuration. Set GOOGLE_CLIENT_ID, "
            "GOOGLE_CLIENT_SECRET, and GOOGLE_OAUTH_REDIRECT_URL."
        )

    return GoogleOAuthProvider(client_id, client_secret, redirect_url), None


def validate_csv_structure(csv_file_path: str) -> tuple[bool, str]:
    csv_path = Path(csv_file_path)

    if not csv_path.exists():
        return False, "Selected CSV file does not exist."
    if csv_path.suffix.lower() != ".csv":
        return False, "Selected file must have a .csv extension."

    return True, "Validation placeholder: implement the mass-omics CSV schema checks."


def _pick_csv_file_path() -> str:
    if sys.platform == "darwin":
        script = (
            'set chosenFile to choose file with prompt "Choose mass-omics CSV file" '
            'of type {"public.comma-separated-values-text", "csv"}\n'
            "POSIX path of chosenFile"
        )
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            stderr = (result.stderr or "").strip()
            if "User canceled" in stderr or "(-128)" in stderr:
                return ""
            raise RuntimeError(stderr or "Could not open native file chooser.")
        return (result.stdout or "").strip()

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        selected_path = filedialog.askopenfilename(
            title="Choose mass-omics CSV file",
            filetypes=[("CSV files", "*.csv")],
        )
    finally:
        root.destroy()

    return selected_path


def main(page: ft.Page):
    _load_env_from_credentials_files()

    page.title = "Massomics"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.vertical_alignment = ft.MainAxisAlignment.START
    page.padding = 0

    provider, config_error = _build_google_provider()
    repository = ProjectRepository()
    desktop_user: dict | None = None
    projects: list[Project] = []
    current_screen = "login"
    current_project: Project | None = None
    database_error = ""
    selected_analysis_families: list[str] = []
    analysis_available_families: list[str] = []
    selected_analysis_materials: list[str] = []
    analysis_available_materials: list[str] = []
    analysis_group_1: list[str] = []
    analysis_group_2: list[str] = []
    analysis_available_experimental_groups: list[str] = []

    status = ft.Text(value="Not signed in", color=ft.Colors.GREY_700)
    name_text = ft.Text(value="", size=18, weight=ft.FontWeight.W_600)
    email_text = ft.Text(value="", color=ft.Colors.GREY_700)
    avatar = ft.CircleAvatar(content=ft.Icon(ft.Icons.PERSON), radius=28)

    auth_error = ft.Text(value=config_error or "", color=ft.Colors.RED_600)
    dashboard_error = ft.Text(value="", color=ft.Colors.RED_600, visible=False)
    create_error_text = ft.Text(value="", color=ft.Colors.RED_600)
    dashboard_status_text = ft.Text(
        value="Your mass-omics projects live here.", color=ft.Colors.GREY_700
    )

    profile = ft.Column(
        visible=False,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=6,
        controls=[avatar, name_text, email_text],
    )

    project_cards = ft.Column(spacing=12)
    empty_projects_text = ft.Text(
        value="No projects yet. Create your first mass-omics analysis project.",
        color=ft.Colors.GREY_700,
    )

    create_title_field = ft.TextField(label="Project title")
    create_csv_path_field = ft.TextField(label="CSV file path", read_only=True)

    analysis_title = ft.Text(value="", size=30, weight=ft.FontWeight.BOLD)
    analysis_csv_path = ft.Text(value="", color=ft.Colors.GREY_700)
    analysis_method_group = ft.RadioGroup(
        value="pca",
        content=ft.Row(
            controls=[
                ft.Radio(value="pca", label="PCA"),
                ft.Radio(value="pls_da", label="PLS-DA"),
            ]
        ),
    )
    analysis_family_dropdown = ft.Dropdown(label="Lipid family", width=320)
    analysis_selected_families_text = ft.Text(value="Selected families: none")
    analysis_material_dropdown = ft.Dropdown(label="Biological material", width=240)
    analysis_selected_materials_text = ft.Text(value="Selected biological materials: none")
    analysis_group_1_dropdown = ft.Dropdown(label="Experimental group for class 1", width=320)
    analysis_group_1_text = ft.Text(value="Analysis group 1: none")
    analysis_group_2_dropdown = ft.Dropdown(label="Experimental group for class 2", width=320)
    analysis_group_2_text = ft.Text(value="Analysis group 2: none")
    pca_components_dropdown = ft.Dropdown(
        label="PCA components",
        width=200,
        value="2",
        options=[ft.dropdown.Option("2"), ft.dropdown.Option("3")],
    )
    analysis_status_text = ft.Text(value="", color=ft.Colors.GREY_700)
    analysis_error_text = ft.Text(value="", color=ft.Colors.RED_600)
    pca_plot_image = ft.Image(
        src="",
        visible=False,
        fit=ft.BoxFit.CONTAIN,
        border_radius=8,
        width=980,
    )
    pca_loadings_plot_image = ft.Image(
        src="",
        visible=False,
        fit=ft.BoxFit.CONTAIN,
        border_radius=8,
        width=980,
    )

    app_header_title = ft.Text(value="Projects", size=28, weight=ft.FontWeight.BOLD)
    back_button = ft.TextButton(content="Back to projects", visible=False)
    logout_button = ft.OutlinedButton(content="Log out", icon=ft.Icons.LOGOUT)
    app_body = ft.Container(expand=True)

    def get_active_user() -> dict | None:
        if page.auth and page.auth.user:
            return page.auth.user
        return desktop_user

    def get_user_identity() -> tuple[str, str, str]:
        user = get_active_user()
        if not user:
            raise RuntimeError("No authenticated user available.")

        external_id = user.get("sub") or user.get("id") or user.get("email")
        email = user.get("email", "")
        display_name = user.get("name", "")
        if not external_id:
            raise RuntimeError("Authenticated user is missing a stable identifier.")
        return str(external_id), email, display_name

    def set_current_screen(value: str) -> None:
        nonlocal current_screen
        current_screen = value

    def set_desktop_user(value: dict | None) -> None:
        nonlocal desktop_user
        desktop_user = value

    def set_current_project(value: Project | None) -> None:
        nonlocal current_project
        current_project = value

    def set_projects(value: list[Project]) -> None:
        nonlocal projects
        projects = value

    def set_database_error(value: str) -> None:
        nonlocal database_error
        database_error = value

    def build_project_cards() -> None:
        cards: list[ft.Control] = []

        for project in projects:
            title_field = ft.TextField(value=project.title, expand=True)

            def save_click(_: ft.ControlEvent, project_id: int = project.id, field=title_field):
                page.run_task(save_project_title, project_id, field.value)

            def open_click(_: ft.ControlEvent, item: Project = project):
                open_analysis_screen(item)

            def delete_click(_: ft.ControlEvent, item: Project = project):
                open_delete_dialog(item)

            cards.append(
                ft.Container(
                    padding=16,
                    border=ft.Border.all(1, ft.Colors.BLUE_GREY_100),
                    border_radius=16,
                    bgcolor=ft.Colors.WHITE,
                    content=ft.Column(
                        spacing=10,
                        controls=[
                            ft.Row(
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    title_field,
                                    ft.OutlinedButton(
                                        content="Save title",
                                        icon=ft.Icons.EDIT,
                                        on_click=save_click,
                                    ),
                                    ft.FilledButton(
                                        content="Open analysis",
                                        icon=ft.Icons.ARROW_FORWARD,
                                        on_click=open_click,
                                    ),
                                    ft.TextButton(
                                        content="Delete",
                                        icon=ft.Icons.DELETE_OUTLINE,
                                        on_click=delete_click,
                                    ),
                                ],
                            ),
                            ft.Text(project.csv_file_path, color=ft.Colors.GREY_700),
                        ],
                    ),
                )
            )

        project_cards.controls = cards

    def render_screen() -> None:
        nonlocal current_screen

        user = get_active_user()
        authenticated = user is not None

        if not authenticated:
            current_screen = "login"

        login_screen.visible = not authenticated
        app_screen.visible = authenticated

        if authenticated:
            logout_button.visible = True
            dashboard_error.value = database_error
            dashboard_error.visible = bool(database_error)
            empty_projects_text.visible = not database_error and not projects

            if current_screen == "create":
                app_header_title.value = "Create project"
                back_button.visible = True
                app_body.content = create_project_view
            elif current_screen == "analysis":
                app_header_title.value = current_project.title if current_project else "Analysis"
                back_button.visible = True
                app_body.content = analysis_view
            else:
                current_screen = "dashboard"
                app_header_title.value = "Projects"
                back_button.visible = False
                app_body.content = dashboard_view
        else:
            logout_button.visible = False
            app_body.content = None

        page.update()

    async def load_projects() -> None:
        nonlocal projects, database_error

        try:
            external_id, email, display_name = get_user_identity()
            projects = await asyncio.to_thread(
                repository.list_projects, external_id, email, display_name
            )
            database_error = ""
        except Exception as ex:
            projects = []
            database_error = str(ex)

        build_project_cards()
        render_screen()

    def reset_create_form() -> None:
        create_title_field.value = ""
        create_csv_path_field.value = ""
        create_error_text.value = ""

    def open_create_screen(_: ft.ControlEvent | None = None) -> None:
        nonlocal current_screen
        reset_create_form()
        current_screen = "create"
        render_screen()

    def open_analysis_screen(project: Project) -> None:
        nonlocal current_screen, current_project, selected_analysis_families, analysis_available_families, selected_analysis_materials, analysis_group_1, analysis_group_2, analysis_available_materials, analysis_available_experimental_groups

        current_project = project
        (
            selected_analysis_families,
            analysis_available_families,
            selected_analysis_materials,
            analysis_group_1,
            analysis_group_2,
        ) = initialize_analysis_view_for_project(
            project=project,
            analysis_title=analysis_title,
            analysis_csv_path=analysis_csv_path,
            analysis_family_dropdown=analysis_family_dropdown,
            analysis_selected_families_text=analysis_selected_families_text,
            analysis_material_dropdown=analysis_material_dropdown,
            analysis_selected_materials_text=analysis_selected_materials_text,
            analysis_method_group=analysis_method_group,
            analysis_group_1_dropdown=analysis_group_1_dropdown,
            analysis_group_2_dropdown=analysis_group_2_dropdown,
            analysis_group_1_text=analysis_group_1_text,
            analysis_group_2_text=analysis_group_2_text,
            pca_components_dropdown=pca_components_dropdown,
            analysis_status_text=analysis_status_text,
            analysis_error_text=analysis_error_text,
            pca_plot_image=pca_plot_image,
            pca_loadings_plot_image=pca_loadings_plot_image,
        )
        analysis_available_materials = [
            option.key if option.key is not None else option.text
            for option in analysis_material_dropdown.options
        ]
        analysis_available_experimental_groups = [
            option.key if option.key is not None else option.text
            for option in analysis_group_1_dropdown.options
        ]
        current_screen = "analysis"
        render_screen()

    def add_selected_family(_: ft.ControlEvent) -> None:
        if add_selected_family_handler(
            selected_analysis_families=selected_analysis_families,
            available_families=analysis_available_families,
            analysis_family_dropdown=analysis_family_dropdown,
            analysis_selected_families_text=analysis_selected_families_text,
        ):
            page.update()

    def select_all_families(_: ft.ControlEvent) -> None:
        nonlocal selected_analysis_families

        selected_analysis_families = select_all_families_handler(
            available_families=analysis_available_families,
            analysis_selected_families_text=analysis_selected_families_text,
        )
        page.update()

    def add_selected_material(_: ft.ControlEvent) -> None:
        if add_selected_material_handler(
            selected_analysis_materials=selected_analysis_materials,
            available_materials=analysis_available_materials,
            analysis_material_dropdown=analysis_material_dropdown,
            analysis_selected_materials_text=analysis_selected_materials_text,
        ):
            page.update()

    def select_all_materials(_: ft.ControlEvent) -> None:
        nonlocal selected_analysis_materials

        selected_analysis_materials = select_all_materials_handler(
            available_materials=analysis_available_materials,
            analysis_selected_materials_text=analysis_selected_materials_text,
        )
        page.update()

    def clear_selected_materials(_: ft.ControlEvent) -> None:
        nonlocal selected_analysis_materials

        selected_analysis_materials = clear_selected_materials_handler(
            available_materials=analysis_available_materials,
            analysis_selected_materials_text=analysis_selected_materials_text,
        )
        page.update()

    def add_analysis_group_1(_: ft.ControlEvent) -> None:
        if add_analysis_group_handler(
            selected_groups=analysis_group_1,
            other_selected_groups=analysis_group_2,
            available_groups=analysis_available_experimental_groups,
            source_dropdown=analysis_group_1_dropdown,
            other_dropdown=analysis_group_2_dropdown,
            target_text=analysis_group_1_text,
            title="Analysis group 1",
        ):
            page.update()

    def clear_analysis_group_1(_: ft.ControlEvent) -> None:
        nonlocal analysis_group_1

        analysis_group_1 = clear_analysis_group_handler(
            available_groups=analysis_available_experimental_groups,
            other_selected_groups=analysis_group_2,
            target_dropdown=analysis_group_2_dropdown,
            title="Analysis group 1",
            target_text=analysis_group_1_text,
        )
        page.update()

    def add_analysis_group_2(_: ft.ControlEvent) -> None:
        if add_analysis_group_handler(
            selected_groups=analysis_group_2,
            other_selected_groups=analysis_group_1,
            available_groups=analysis_available_experimental_groups,
            source_dropdown=analysis_group_2_dropdown,
            other_dropdown=analysis_group_1_dropdown,
            target_text=analysis_group_2_text,
            title="Analysis group 2",
        ):
            page.update()

    def clear_analysis_group_2(_: ft.ControlEvent) -> None:
        nonlocal analysis_group_2

        analysis_group_2 = clear_analysis_group_handler(
            available_groups=analysis_available_experimental_groups,
            other_selected_groups=analysis_group_1,
            target_dropdown=analysis_group_1_dropdown,
            title="Analysis group 2",
            target_text=analysis_group_2_text,
        )
        page.update()

    def clear_selected_families(_: ft.ControlEvent) -> None:
        nonlocal selected_analysis_families

        selected_analysis_families = clear_selected_families_handler(
            available_families=analysis_available_families,
            analysis_selected_families_text=analysis_selected_families_text,
        )
        page.update()

    async def run_pca_analysis(_: ft.ControlEvent) -> None:
        await run_pca_analysis_handler(
            page=page,
            current_project=current_project,
            analysis_method=analysis_method_group.value or "pca",
            selected_analysis_families=selected_analysis_families,
            selected_analysis_materials=selected_analysis_materials,
            analysis_group_1=analysis_group_1,
            analysis_group_2=analysis_group_2,
            pca_components_dropdown=pca_components_dropdown,
            analysis_status_text=analysis_status_text,
            analysis_error_text=analysis_error_text,
            pca_plot_image=pca_plot_image,
            pca_loadings_plot_image=pca_loadings_plot_image,
        )

    def go_to_dashboard(_: ft.ControlEvent | None = None) -> None:
        nonlocal current_screen, current_project

        current_project = None
        current_screen = "dashboard"
        render_screen()

    async def save_project_title(project_id: int, title: str) -> None:
        await save_project_title_handler(
            page=page,
            repository=repository,
            get_user_identity=get_user_identity,
            load_projects=load_projects,
            dashboard_error=dashboard_error,
            project_id=project_id,
            title=title,
        )

    async def create_project(_: ft.ControlEvent) -> None:
        nonlocal current_screen

        success = await create_project_handler(
            page=page,
            repository=repository,
            get_user_identity=get_user_identity,
            create_title_field=create_title_field,
            create_csv_path_field=create_csv_path_field,
            create_error_text=create_error_text,
        )
        if success:
            current_screen = "dashboard"
            await load_projects()

    async def delete_project(project_id: int) -> None:
        await delete_project_handler(
            page=page,
            repository=repository,
            get_user_identity=get_user_identity,
            load_projects=load_projects,
            dashboard_error=dashboard_error,
            project_id=project_id,
        )

    def open_delete_dialog(project: Project) -> None:
        def cancel_delete(_: ft.ControlEvent) -> None:
            page.pop_dialog()

        def confirm_delete(_: ft.ControlEvent) -> None:
            page.pop_dialog()
            page.run_task(delete_project, project.id)

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Delete project"),
            content=ft.Text(
                f"Delete '{project.title}'? This action cannot be undone."
            ),
            actions=[
                ft.TextButton(content="Cancel", on_click=cancel_delete),
                ft.FilledButton(content="Delete", on_click=confirm_delete),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.show_dialog(dialog)

    async def browse_csv(_: ft.ControlEvent) -> None:
        await browse_csv_handler(
            page=page,
            pick_csv_file_path=_pick_csv_file_path,
            create_csv_path_field=create_csv_path_field,
            create_error_text=create_error_text,
        )

    async def sync_authenticated_state() -> None:
        await sync_authenticated_state_handler(
            get_active_user=get_active_user,
            set_current_screen=set_current_screen,
            load_projects=load_projects,
            render_screen=render_screen,
        )

    async def login_click(_: ft.ControlEvent) -> None:
        await login_click_handler(
            page=page,
            provider=provider,
            desktop_google_sign_in=_desktop_google_sign_in,
            set_desktop_user=set_desktop_user,
            status=status,
            auth_error=auth_error,
            name_text=name_text,
            email_text=email_text,
            avatar=avatar,
            profile=profile,
            sync_authenticated_state=sync_authenticated_state,
        )

    def logout_click(_: ft.ControlEvent) -> None:
        logout_click_handler(
            page=page,
            build_project_cards=build_project_cards,
            reset_create_form=reset_create_form,
            status=status,
            name_text=name_text,
            email_text=email_text,
            avatar=avatar,
            profile=profile,
            set_desktop_user=set_desktop_user,
            set_current_project=set_current_project,
            set_current_screen=set_current_screen,
            set_projects=set_projects,
            set_database_error=set_database_error,
            render_screen=render_screen,
        )

    async def on_login(e: ft.LoginEvent) -> None:
        await on_login_handler(
            page=page,
            e=e,
            auth_error=auth_error,
            name_text=name_text,
            email_text=email_text,
            avatar=avatar,
            status=status,
            profile=profile,
            sync_authenticated_state=sync_authenticated_state,
        )

    async def on_logout(_: ft.ControlEvent) -> None:
        await on_logout_handler(
            auth_error=auth_error,
            render_screen=render_screen,
        )

    sign_in_button = ft.FilledButton(
        content="Continue with Google",
        icon=ft.Icons.LOGIN,
        on_click=login_click,
        disabled=provider is None,
        width=260,
    )

    logout_button.on_click = logout_click
    back_button.on_click = go_to_dashboard

    login_screen = build_login_screen(
        status=status,
        profile=profile,
        sign_in_button=sign_in_button,
        auth_error=auth_error,
    )

    dashboard_view = build_dashboard_view(
        dashboard_status_text=dashboard_status_text,
        dashboard_error=dashboard_error,
        empty_projects_text=empty_projects_text,
        project_cards=project_cards,
        open_create_screen=open_create_screen,
    )

    create_project_view = build_create_project_view(
        create_title_field=create_title_field,
        create_csv_path_field=create_csv_path_field,
        create_error_text=create_error_text,
        browse_csv=browse_csv,
        create_project=create_project,
    )

    analysis_view = build_analysis_view(
        analysis_title=analysis_title,
        analysis_csv_path=analysis_csv_path,
        analysis_method_group=analysis_method_group,
        analysis_family_dropdown=analysis_family_dropdown,
        add_selected_family=add_selected_family,
        select_all_families=select_all_families,
        clear_selected_families=clear_selected_families,
        analysis_selected_families_text=analysis_selected_families_text,
        analysis_material_dropdown=analysis_material_dropdown,
        add_selected_material=add_selected_material,
        select_all_materials=select_all_materials,
        clear_selected_materials=clear_selected_materials,
        analysis_selected_materials_text=analysis_selected_materials_text,
        analysis_group_1_dropdown=analysis_group_1_dropdown,
        add_analysis_group_1=add_analysis_group_1,
        clear_analysis_group_1=clear_analysis_group_1,
        analysis_group_1_text=analysis_group_1_text,
        analysis_group_2_dropdown=analysis_group_2_dropdown,
        add_analysis_group_2=add_analysis_group_2,
        clear_analysis_group_2=clear_analysis_group_2,
        analysis_group_2_text=analysis_group_2_text,
        pca_components_dropdown=pca_components_dropdown,
        run_pca_analysis=run_pca_analysis,
        analysis_status_text=analysis_status_text,
        analysis_error_text=analysis_error_text,
        pca_plot_image=pca_plot_image,
        pca_loadings_plot_image=pca_loadings_plot_image,
    )

    app_screen = build_app_shell(
        back_button=back_button,
        app_header_title=app_header_title,
        logout_button=logout_button,
        app_body=app_body,
    )

    page.on_login = on_login
    page.on_logout = on_logout

    page.add(login_screen, app_screen)

    render_screen()


ft.run(main)
