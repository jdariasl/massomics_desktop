# MassomicsDesktop app

## Run the app

Before running, configure Google OAuth credentials:

```bash
export GOOGLE_CLIENT_ID="your-google-client-id"
export GOOGLE_CLIENT_SECRET="your-google-client-secret"
export GOOGLE_OAUTH_REDIRECT_URL="your-registered-redirect-url"
```

Use the same redirect URL value in your Google Cloud OAuth client settings.

Alternatively, place these files in the project root and the app will load values automatically at startup:

- `client_secrets.json`
- `firebase_service_account.json`

You can also point to custom paths:

```bash
export GOOGLE_CLIENT_SECRETS_FILE="/absolute/path/to/client_secrets.json"
export FIREBASE_SERVICE_ACCOUNT_FILE="/absolute/path/to/firebase_service_account.json"
```

Start PostgreSQL for project storage:

```bash
docker compose up -d
```

The app uses this default connection string:

```bash
postgresql://massomics:massomics@localhost:5432/massomics_desktop
```

Override it with:

```bash
export DATABASE_URL="postgresql://user:password@host:5432/database"
```

After login, the desktop app now:

- lists the authenticated user's projects
- lets you update project titles
- lets you create a project from a CSV file path
- includes a placeholder CSV validation action
- lets you delete a project with confirmation
- opens a separate analysis placeholder screen for each project

### uv

Run as a desktop app:

```bash
uv run flet run
```

Run as a web app:

```bash
uv run flet run --web
```

For more details on running the app, refer to the [Getting Started Guide](https://flet.dev/docs/).

## Build the app

### Android

```bash
flet build apk -v
```

For more details on building and signing `.apk` or `.aab`, refer to the [Android Packaging Guide](https://flet.dev/docs/publish/android/).

### iOS

```bash
flet build ipa -v
```

For more details on building and signing `.ipa`, refer to the [iOS Packaging Guide](https://flet.dev/docs/publish/ios/).

### macOS

```bash
flet build macos -v
```

For more details on building macOS package, refer to the [macOS Packaging Guide](https://flet.dev/docs/publish/macos/).

### Linux

```bash
flet build linux -v
```

For more details on building Linux package, refer to the [Linux Packaging Guide](https://flet.dev/docs/publish/linux/).

### Windows

```bash
flet build windows -v
```

For more details on building Windows package, refer to the [Windows Packaging Guide](https://flet.dev/docs/publish/windows/).

### Web

```bash
flet build web -v
```

For more details on building Web app, refer to the [Web Packaging Guide](https://flet.dev/docs/publish/web/).
