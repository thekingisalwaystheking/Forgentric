# DevQuest

**From a spark to ship.** A self-hostable game-development planner for solo developers and indie teams.

DevQuest helps turn a game idea into a design plan, milestones, actionable tasks and release progress. It began as Manan Yadav's CS50 final project and has been extended into a collaborative project workspace. It retains the original Python/Flask, SQLite and JavaScript architecture; no paid AI service or cloud subscription is required.

## What you can do

- Create an account, sign in and maintain private project workspaces.
- Create projects for Roblox, Unreal, Unity, web or other engines.
- Write game vision, core gameplay loop, platforms, technical plan and release acceptance criteria.
- Build a Kanban board with priorities, deadlines, milestones and drag-and-drop task movement (or the accessible Move menu).
- Create teams and invite existing accounts by username. Invitees accept or decline before receiving access. Share a project with a selected team and assign tasks to editors.
- See completion, overdue work, assignments and project analytics. Switch between grid and list layouts in the dashboard.
- Search, filter, archive and export accessible tasks as CSV.
- Explore DevQuest in a cinematic, scroll-based public website with an interactive example board. The example is clearly marked and does not write to a user's account.
- Change account password inside Settings.

## Quick start

Requirements: Python 3.12 recommended.

```sh
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
flask --app app run
```

Open the local address displayed in your terminal (typically http://127.0.0.1:5000).
In GitHub Codespaces, open the forwarded port in the Ports tab. Keep it private for development.

Register an account to get started. For a **local-only demonstration**, seed a separate demo account with `flask --app app seed-demo`. Do not create the known-password demo account in a public deployment. Refer to `START_HERE.md`.

## Collaboration model

Projects are private by default. A project owner controls its metadata, sharing and deletion.

| Role | Permissions |
| --- | --- |
| Project owner | Read and edit the project; choose sharing; delete; manage tasks, design plans and milestones |
| Team owner | Invite or remove members; dissolve team; edit shared project content |
| Team editor | Create and edit tasks, milestones and design plans in shared projects |
| Team viewer | Read accessible project boards and design plans; export accessible tasks |

A team member does not receive access to another person's private projects. Tasks cannot be moved across different sharing audiences. Changing the project workspace clears assignments. When a member leaves or is removed, their own shared projects become private and related assignments are cleared. A dissolved team leaves project owners' work intact.

All teammates must use accounts on the **same DevQuest server and database**. A local Windows executable runs an isolated server on the user's computer; it does not synchronise separate computers or provide an internet collaboration service. Refresh the board to see the latest saved changes.

## Windows desktop build

Source users can launch a desktop-style experience from the terminal:

```sh
python desktop.py
```

The launcher runs a Waitress server bound to loopback and opens the default browser. Windows data persists in `%LOCALAPPDATA%\DevQuest`, separately from the executable; close the launcher to stop the server.

On Windows, run `./build_windows.ps1` in PowerShell after installing Python. The build runs tests and packages `DevQuest.exe` into `dist/` using PyInstaller. The Windows CI workflow can also build the binary and a SHA-256 checksum on demand; tagging a version creates a draft GitHub release after successful build validation. A Windows build must actually pass CI before being distributed. An unsigned build may trigger a Windows reputation warning; users should verify the source and checksum instead of disabling security protections.

## System architecture

- `app.py`: Flask application factory, validation, account and team authorisation, query logic and CSV export.
- `schema.sql`: SQLite schema and collaboration/design-plan tables. Additive startup migrations preserve existing projects and tasks.
- `templates/`: Jinja templates for public pages, account forms and private workspace.
- `static/`: Responsive CSS, original JavaScript interactions and scroll-driven product story.
- `desktop.py`: Loopback-only local launcher (Waitress).
- `tests/`: Automated application, security, role and migration tests.
- `.github/workflows/`: Cross-platform tests and Windows application packaging.

The application uses session cookies, salted password hashes, CSRF tokens on POST requests, parameterised SQL, HTML escaping, account/team access checks, and formula-prefix neutralisation in CSV output. This is not a completed external security audit.

## Deploying for a team

Use a persistent writable data directory and a strong private secret, terminate HTTPS at a trusted reverse proxy, set `DEVQUEST_HTTPS=1` and `DEVQUEST_TRUSTED_HOSTS` to your hostname, and start a production WSGI server such as Waitress:

```sh
waitress-serve --host 127.0.0.1 --port 8080 --call app:create_app
```

Set `DEVQUEST_DATA_DIR` to an absolute persistent directory and `SECRET_KEY` as an environment secret. Back up the SQLite file before upgrading and never publish it, private keys or `.env` files. Do not enable debug mode or create the demo account on production. Restrict the server to trusted users until rate limiting, password reset, email verification, external security review and operational backup/restore are implemented. DevQuest is an early-stage self-hostable project, not a managed SaaS service.

## Tests

```sh
python -m unittest discover -s tests -v
python desktop.py --self-test
```

Coverage includes registration/login, ownership, CSRF, cross-account access prevention, shared projects, team invitation acceptance, editor/viewer roles, revocation, assignment validation, schema migration, project/task CRUD, milestone relationships, search, export and account settings.

## Roadmap and contributing

See [ROADMAP.md](ROADMAP.md) and [CONTRIBUTING.md](CONTRIBUTING.md). Report security issues privately (see [SECURITY.md](SECURITY.md)).

## License

MIT — see [LICENSE](LICENSE). Original project by Manan Yadav. AI-assisted development was used for the upgrade and testing.

## DevQuest 2.1 — Developer workspace

- **Settings → Appearance:** Emerald (original), Light, Midnight, Obsidian and system themes; accent presets, comfortable/compact density, reduced motion, and deadline reminder window. Preferences persist per account.
- **Calendar:** month view and chronological development roadmap based on project, task, milestone and studio due dates.
- **Activity:** in-app reminders, pending invites and accessible project history. Activity is recorded for new changes; earlier events are not reconstructed. No email or background push service is included.
- **Developer studio:** editable records for assets, bugs, levels, playtests, mechanics, documents and releases, including details, due dates and status. This is a planning tracker, not a game engine, binary asset editor or automated release publisher.
- **Discussion:** task comments with existing editor/viewer permissions, and explicit links to GitHub issues.
- **Attachments:** workspace-authorized downloads, limited file extensions, 5 MB per file and 50 MB per project. Files are stored in SQLite and forced to download; they are not scanned for malware. Treat files from other users as untrusted.
- **GitHub:** link an owner/repository public repository from Studio; refresh to retrieve a small read-only snapshot of recent commits, open issues, PRs, contributors and releases. No access token, private repository access, write-back or automatic synchronization. Requires outbound HTTPS and is subject to GitHub's public API limits. Failed refreshes preserve the prior snapshot; refreshes are throttled to five minutes. See [GitHub REST API](https://docs.github.com/en/rest).
- **Templates:** blank, game, web app and software project templates seed editable milestones.
- **Shortcuts:** Alt+O overview, Alt+C calendar, Alt+N activity, Alt+S settings (browser/OS shortcuts may take precedence).

### Full database backup and recovery

Only a trusted server operator may access a full SQLite backup (it contains all users, password hashes, attachments and project data). Store these files outside the repository and never share or upload them publicly. Source commands:

```sh
flask --app app backup-db /path/to/backup.sqlite
flask --app app restore-db /path/to/backup.sqlite /path/to/restored.sqlite
```

Windows desktop (PowerShell): `./DevQuest.exe --backup backup.sqlite` and `./DevQuest.exe --restore backup.sqlite restored.sqlite`. The restore validates SQLite integrity and creates a new file; it never overwrites the live database. Stop the application, keep a copy of the live database and its local secret, then replace the live database with the validated restored file before restarting. Test recovery with a disposable instance first. SQLite's online backup API creates a consistent copy while the source is running.
