<div align="center">

# Forgentric

**From a spark to ship.**

An open-source, self-hostable workspace for game developers, software teams, and independent creators.

[![MIT License](https://img.shields.io/badge/license-MIT-78eed2)](LICENSE)
[![Windows release](https://img.shields.io/github/v/release/thekingisalwaystheking/Forgentric?label=Windows%20release)](https://github.com/thekingisalwaystheking/Forgentric/releases)
[![Tests](https://github.com/thekingisalwaystheking/Forgentric/actions/workflows/ci.yml/badge.svg)](https://github.com/thekingisalwaystheking/Forgentric/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.12-blue)](https://www.python.org/)

[Official website](https://thekingisalwaystheking.github.io/Forgentric/) · [Download Windows](https://github.com/thekingisalwaystheking/Forgentric/releases/latest) · [Version history](CHANGELOG.md) · [Features](#what-you-can-build) · [Quick start](#quick-start) · [Roadmap](ROADMAP.md)

</div>

**[Explore the interactive Forgentric homepage](https://thekingisalwaystheking.github.io/Forgentric/)** — follow the scroll-driven journey from Origin to Ship and try the interactive sample workflow. The Windows application and self-hosted dashboard are unchanged.

[Previous homepage screenshot](docs/screenshots/homepage.png) (historical design).

Forgentric, originally named DevQuest, began as Manan Yadav's CS50 final project. It grew into a collaborative developer workspace that combines project planning, game design, team management, and release preparation in one application. It retains the original Python, Flask, SQLite and JavaScript architecture and does not require a paid subscription.

## Release history

Forgentric grew from a CS50 personal planner into a collaborative developer workspace. See the [complete changelog](CHANGELOG.md) for changes by version and links to the actual historical source commits.

| Version | Milestone |
| --- | --- |
| [3.0.1 — current](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v3.0.1) | Forgentric rebrand and compatibility |
| [3.0.0](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v3.0.0) | Organization and staff management |
| [2.1.0](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v2.1.0) | Themes, calendar, developer studio |
| [2.0.1](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v2.0.1) | Mobile responsiveness |
| [2.0.0](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v2.0.0) | Interactive redesign and collaborative teams |
| [1.0.0](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v1.0.0) | Original CS50 source (retrospective label) |

Earlier releases are preserved as historical snapshots; **use the latest version** for normal use. Version 1.0.0 is source-only, while versions 2.x and 3.x include verified Windows x64 builds.

## What you can build

| Plan | Build | Collaborate |
| --- | --- | --- |
| Game design documents | Kanban tasks and milestones | Teams with invitations & roles |
| Project templates | Developer Studio (assets, bugs, mechanics, levels, releases) | Staff departments and custom titles |
| Calendar and roadmap | Public GitHub snapshots and issue links | Announcements, feedback and discussions |
| Personal appearance | Attachments and task comments | Review approvals and wiki history |
| Deadline reminders | Source backups and CSV export | Manual time logs and workload |

![Dashboard with example development projects](docs/screenshots/dashboard.png)

## One workspace for a whole studio

Use the sidebar workspace switcher to open personal projects or any accepted staff workspace. Create a team and invite registered users. Team members see shared projects, but never receive access to unrelated private projects. Inside **Teams → Open staff workspace**, members can manage their own assignments and availability; view organization-wide announcements and team discussion; read the wiki; and submit assigned work for review. Managers see workload counts and manual time logs, organize departments and review submissions. Team owners can grant hub management to editors without changing the underlying project-sharing permissions.

![Organization staff dashboard](docs/screenshots/staff.png)

| Role | Access |
| --- | --- |
| Project owner | Project metadata, deletion, sharing and project content |
| Team owner | Invitations, membership, projects they can access, and staff management |
| Hub manager | Delegated editor: staff profiles, departments, announcements, reviews |
| Editor | Edit shared project content and wiki, log own assigned work, submit reviews |
| Viewer | Read shared project content and wiki; participate in team conversation and set own availability |

The hub checks current team membership on every request. Removing a member revokes access. New workspace changes are detected by periodic polling; the page prompts users to refresh instead of overwriting unsaved work. This is not a WebSocket-based collaboration service.

## Make it yours

Emerald (original), Light, Midnight, Obsidian and System themes; accent presets, compact or comfortable density, reduced-motion preference, and deadline reminder windows. Preferences are saved per account.

![Light appearance](docs/screenshots/light-theme.png)

<details>
<summary>Mobile homepage</summary>

<img src="docs/screenshots/mobile.png" width="350" alt="Forgentric homepage on a narrow phone viewport">

</details>

Screenshots are captured from the actual application with a disposable fictional demo database by [the screenshot script](scripts/capture_readme.py); no production information is included.

## Public website

Visit the [interactive Forgentric homepage](https://thekingisalwaystheking.github.io/Forgentric/) for a product tour, example board and download links. The site is built from the same homepage templates as the application. GitHub Pages serves only the public static site; accounts, projects and team workspaces run in the desktop application or a separately hosted Flask server.

## Quick start

### Windows desktop

1. Go to [Releases](https://github.com/thekingisalwaystheking/Forgentric/releases) and download the versioned Windows x64 executable and SHA256SUMS.txt.
2. Verify the file checksum with PowerShell: `Get-FileHash .\Forgentric-3.0.1-Windows-x64.exe -Algorithm SHA256`.
3. Run the executable, which starts a loopback-only server and opens Forgentric in your browser.
4. Create your account. New installs store data under `%LOCALAPPDATA%\Forgentric`; existing installations continue using their original data folder.

The executable is unsigned and may trigger a Windows reputation warning. Verify the source and checksum rather than disabling security protections. Closing the terminal stops the server.

### Run from source

Python 3.12 recommended.

```sh
git clone https://github.com/thekingisalwaystheking/Forgentric.git forgentric
cd forgentric
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
flask --app app run
```

Open the address printed in the terminal, normally http://127.0.0.1:5000. In Codespaces open the forwarded port from **Ports**; keep it private for development.

For a local demonstration only, run `flask --app app seed-demo`. Never seed the known-password demonstration account on a public server. Refer to [START_HERE.md](START_HERE.md).

## Architecture

```text
Browser UI (Jinja templates, CSS, JavaScript)
                  |
           Flask application
    +-------------+-------------+
    | Projects    | Staff hub   |
    | Studio      | Permissions |
    | Calendar    | Discussions |
    +-------------+-------------+
                  |
           SQLite database
```

- [app.py](app.py): application factory, auth, access checks, projects and teams.
- [advanced.py](advanced.py): appearance, studio, calendar, attachments, GitHub, backups.
- [staff.py](staff.py): staff profiles, team communications, approvals, wiki and time entries.
- [schema.sql](schema.sql): additive SQLite schema.
- [desktop.py](desktop.py): local Waitress launcher; [build_windows.ps1](build_windows.ps1) packages it with PyInstaller.
- [tests](tests/): cross-platform regression tests.

## Deployment and data safety

All teammates must use accounts on the **same server and database**. Separate local executables do not sync over the internet. A shared deployment requires persistent storage, HTTPS, strong server secrets, trusted hosts and restricted access. See [SECURITY.md](SECURITY.md). Example production WSGI command behind an HTTPS reverse proxy:

```sh
waitress-serve --host 127.0.0.1 --port 8080 --call app:create_app
```

Existing DEVQUEST_* deployment variables remain supported. Set FORGENTRIC_DATA_DIR to an absolute persistent directory, SECRET_KEY as a secret, FORGENTRIC_HTTPS=1 and FORGENTRIC_TRUSTED_HOSTS to the allowed hostname. Do not use debug mode, publish databases or seed demo credentials on public deployments. This software is an early-stage self-hosted tool, not a managed or externally audited SaaS service.

### Backup and restoration

Only trusted server operators should handle full database backups (which include users, password hashes and attachments). Keep files private and outside the repository. Commands never overwrite an existing destination.

```sh
flask --app app backup-db /path/to/backup.sqlite
flask --app app restore-db /path/to/restored-source.sqlite /path/to/restored.sqlite
```

Desktop: `Forgentric.exe --backup backup.sqlite`, `Forgentric.exe --restore backup.sqlite restored.sqlite`. Stop the application before replacing the live database with a validated restored copy and retain its original database and secret.

## Scope and limitations

Public GitHub integration provides manual, read-only snapshots and issue links. It does not provide private repository OAuth, write-back or webhook sync. Reminders are in-app, not email/push. Attachments are forced downloads, limited to allowed extensions, 5 MB per file and 50 MB per project; they are not malware-scanned. Staff time logs are manual entries, not surveillance. Wiki revisions can be viewed and restored by saving copied content as a new revision. Approval decisions do not automatically change task status. MFA, public internet deployment, and external security review remain future work.

## Testing & contributing

```sh
python -m unittest discover -s tests -v
python desktop.py --self-test
```

GitHub Actions tests on Windows and Linux, builds the versioned Windows executable, captures actual product screenshots, and publishes a release once per requested version after the build passes. New builds do not overwrite old releases.

See [CONTRIBUTING.md](CONTRIBUTING.md), [ROADMAP.md](ROADMAP.md), [SECURITY.md](SECURITY.md) and [RELEASE_NOTES.md](RELEASE_NOTES.md).

## License

MIT — [LICENSE](LICENSE). Original project by **Manan Yadav**.
