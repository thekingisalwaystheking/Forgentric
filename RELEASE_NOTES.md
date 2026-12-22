# DevQuest 3.0.0 — Organization Workspace

First permanent versioned Windows release. This release builds on the original Flask, SQLite and JavaScript project.

- Interactive homepage, five appearance modes, dashboards, project boards and collaboration.
- Staff workspaces with departments, custom titles, delegated hub managers, availability and assignment workload.
- Team announcements and discussion, submission review workflows, wiki revision history and manual time logs.
- Calendar, reminders, Developer Studio, attachments and public GitHub snapshots.
- Local data persistence and documented backup/restore.

Download the Windows x64 executable and checksum. No separate Python installation is required. The executable is unsigned and runs a local-only server in your browser. Collaborating across computers requires a separately hosted, shared server. Do not expose the development server publicly. Verify the checksum before running the download.

Known limitations: read-only public GitHub API; no private-repository OAuth, email/push, full real-time synchronization or MFA. Manual time logs are not employee monitoring. This early-stage release has CI coverage but no third-party security audit.
