import asyncio
from collections.abc import Callable

import flet as ft
from flet.auth.providers import GoogleOAuthProvider


async def sync_authenticated_state_handler(
    get_active_user: Callable[[], dict | None],
    set_current_screen: Callable[[str], None],
    load_projects,
    render_screen,
) -> None:
    user = get_active_user()
    if user:
        set_current_screen("dashboard")
        await load_projects()
    else:
        set_current_screen("login")
        render_screen()


async def login_click_handler(
    page: ft.Page,
    provider: GoogleOAuthProvider | None,
    desktop_google_sign_in,
    set_desktop_user,
    status: ft.Text,
    auth_error: ft.Text,
    name_text: ft.Text,
    email_text: ft.Text,
    avatar: ft.CircleAvatar,
    profile: ft.Column,
    sync_authenticated_state,
) -> None:
    if not provider:
        auth_error.value = (
            "Google OAuth credentials are missing. Configure environment "
            "variables and restart the app."
        )
        page.update()
        return

    auth_error.value = ""
    status.value = "Waiting for Google sign-in..."
    page.update()

    if page.web:
        try:
            await page.login(provider=provider)
            return
        except NotImplementedError:
            pass

    try:
        desktop_user = await asyncio.to_thread(desktop_google_sign_in, provider)
        set_desktop_user(desktop_user)
        auth_error.value = ""
        status.value = "Signed in"
        name_text.value = desktop_user.get("name", "Google user")
        email_text.value = desktop_user.get("email", "")
        avatar.foreground_image_src = desktop_user.get("picture")
        profile.visible = True
        await sync_authenticated_state()
    except Exception as ex:
        status.value = "Not signed in"
        auth_error.value = f"Login failed: {str(ex)}"
        page.update()


def logout_click_handler(
    page: ft.Page,
    build_project_cards,
    reset_create_form,
    status: ft.Text,
    name_text: ft.Text,
    email_text: ft.Text,
    avatar: ft.CircleAvatar,
    profile: ft.Column,
    set_desktop_user,
    set_current_project,
    set_current_screen,
    set_projects,
    set_database_error,
    render_screen,
) -> None:
    set_desktop_user(None)
    set_current_project(None)
    set_current_screen("login")
    set_projects([])
    set_database_error("")
    build_project_cards()
    reset_create_form()
    status.value = "Not signed in"
    name_text.value = ""
    email_text.value = ""
    avatar.foreground_image_src = None
    profile.visible = False

    if page.auth:
        page.logout()
    else:
        render_screen()


async def on_login_handler(
    page: ft.Page,
    e: ft.LoginEvent,
    auth_error: ft.Text,
    name_text: ft.Text,
    email_text: ft.Text,
    avatar: ft.CircleAvatar,
    status: ft.Text,
    profile: ft.Column,
    sync_authenticated_state,
) -> None:
    if e.error:
        auth_error.value = f"Login failed: {e.error_description or e.error}"
        page.update()
        return

    auth_error.value = ""
    if page.auth and page.auth.user:
        name_text.value = page.auth.user.get("name", "Google user")
        email_text.value = page.auth.user.get("email", "")
        avatar.foreground_image_src = page.auth.user.get("picture")
        status.value = "Signed in"
        profile.visible = True
        await sync_authenticated_state()


async def on_logout_handler(
    auth_error: ft.Text,
    render_screen,
) -> None:
    auth_error.value = ""
    render_screen()
