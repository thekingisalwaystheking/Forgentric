# Forgentric changelog

All notable Forgentric milestones are listed here. Dates refer to the **original source development commits**, not the date a GitHub Release was subsequently published. Older versions are retrospective archives of actual repository commits and verified builds. Version 1.0.0 is a retrospective name for the original unversioned project.

**Recommended download:** [v3.0.1 — Forgentric rebrand](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v3.0.1). Earlier builds are historical snapshots, not supported downgrade paths. Back up your database before changing versions; older releases may not understand newer data schemas.

| Version | Source milestone | Main changes | Distribution |
| --- | --- | --- | --- |
| [3.0.1](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v3.0.1) | 23 Dec 2026 | New product identity; existing data remains compatible | Windows x64 build workflow |
| [3.0.0](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v3.0.0) | 22 Dec 2026 | Organization and staff workspaces | Windows x64 + SHA-256 |
| [2.1.0](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v2.1.0) | 22 Dec 2026 | Themes, calendar, developer studio | Archived Windows x64 + SHA-256 |
| [2.0.1](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v2.0.1) | 22 Dec 2026 | Mobile layout and scroll interaction improvements | Archived Windows x64 + SHA-256 |
| [2.0.0](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v2.0.0) | 22 Dec 2026 | Interactive redesign, team permissions, desktop packaging | Archived Windows x64 + SHA-256 |
| [1.0.0](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v1.0.0) | 14 Dec 2026 | Original CS50 personal project planner | Source-only archive |

## 3.0.1 — Forgentric rebrand

- Renamed the product formerly known as DevQuest, retaining source history and archives.
- Updated user interface, icon, documentation and Windows packaging.
- Preserved legacy data and deployment configuration compatibility.

## 3.0.0 — Organization Workspace

**Source:** [69e0d7d](https://github.com/thekingisalwaystheking/Forgentric/commit/69e0d7dee0af640aea422a3bfc4f1021ea89ebd4) · [Release](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v3.0.0) · 22 Dec 2026

### Added
- Personal and team workspace switcher, staff dashboards, departments, custom staff titles and availability.
- Delegated hub manager permissions; staff assignment workload counts and individual workspaces.
- Organization announcements, team discussion, work submissions and manager review approvals.
- Manual time logs with access checks, team wiki and revision history.
- Workspace update detection every 15 seconds with safe refresh prompt.
- Visual README with five screenshots from the running application and permanent versioned executable release.

### Verified
- 35 automated regression tests passed on Windows and Linux.
- Windows executable was packaged and smoke-tested in CI.
- Existing 2.1 features and original project data model retained.
- No full live synchronization, MFA, private GitHub OAuth or independent security audit yet.

## 2.1.0 — Developer Workspace

**Source:** [db8e692](https://github.com/thekingisalwaystheking/Forgentric/commit/db8e6920e3e7041c81ba509f4fc42414b6019df9) · [Release](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v2.1.0) · 22 Dec 2026

### Added
- Emerald, Light, Midnight, Obsidian and System appearance choices.
- Accent presets, layout density and reduced-motion preference; saved per account.
- Calendar, roadmap timeline, in-app reminders and project activity.
- Developer Studio for game assets, bugs, levels, playtesting, mechanics, documents and release planning.
- Task comments, authorized file attachments, public GitHub snapshots and issue links.
- Project templates, keyboard shortcuts, SQLite backup/restore and team membership history.

### Verified
- 31 tests passed on Windows and Linux; packaged Windows smoke test passed.
- Public GitHub snapshot integration is manual and read-only; no private OAuth or write-back.

## 2.0.1 — Mobile experience patch

**Source:** [f2dc8ee](https://github.com/thekingisalwaystheking/Forgentric/commit/f2dc8eea72f7a106aff5f1ea823bf8df827cd174) · [Release](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v2.0.1) · 22 Dec 2026

### Changed
- Improved narrow-screen homepage layout, sticky scroll story and viewport sizing.
- Adjusted typography and touch controls for phones.
- Preserved the desktop design and account-backed application.

### Verified
- Successful cross-platform CI and Windows package build. Real-device visual review remained pending.

## 2.0.0 — Interactive redesign and collaborative teams

**Source:** [92fbdc5](https://github.com/thekingisalwaystheking/Forgentric/commit/92fbdc5a0ccdb90775f1715594b441d14387f9a8) · [Release](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v2.0.0) · 22 Dec 2026

### Added
- Interactive scroll-driven landing and About experience; redesigned signup/login and dashboard.
- Shared team workspaces, accepted invitations, editor/viewer permissions, assignment controls and membership revocation.
- Game design plans, analytics, grid/list layouts and password settings.
- MIT license, documentation and PyInstaller/Waitress desktop packaging.

### Fixed and verified
- Windows test database connection cleanup.
- 24 tests passed on Windows and Linux; packaged executable smoke-tested.

## 1.0.0 — Original CS50 project (retrospective source archive)

**Source:** [1a1e4e6](https://github.com/thekingisalwaystheking/Forgentric/commit/1a1e4e61308b3643284ea072621d11efd87a540c) · [Release](https://github.com/thekingisalwaystheking/Forgentric/releases/tag/v1.0.0) · 14 Dec 2026

The original uploaded source was an unversioned personal game-development planner built with Flask, SQLite, HTML, CSS and JavaScript. The version label was assigned retrospectively when documenting the release history.

### Included
- Registration/login, password hashing and account-level access checks.
- Personal dashboard, project management and archiving, milestones and task priorities/deadlines.
- Kanban drag-and-drop and accessible status menus, task search/filters, CSV export and CSRF protection.
- The original README reported 14 passing tests.

There was no verified Windows executable at this milestone; the historical release contains GitHub-generated source archives only. Teams, staff roles, themes and the formal MIT license were added in later versions.
