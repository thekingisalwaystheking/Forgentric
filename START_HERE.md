# Start here

1. Read README.md and install Python dependencies.
2. Run `flask --app app run` or `python desktop.py` for the local desktop launcher.
3. Visit the address printed by the terminal. Create an account.
4. Create a project and open its Game design plan. Add a milestone and tasks, then drag a task or use Move.
5. To test collaboration, register a second account in a separate browser session against the SAME server. Create a team, invite the second username, accept from its Teams page, and share your project through Edit / share project. Test an editor and viewer.
6. Use Analytics and CSV export to verify results. In Settings, change your password if needed.
7. Run `python -m unittest discover -s tests -v`.

For local demonstration only, `flask --app app seed-demo` creates username `demo` with password `ForgentricDemo!2026`. Never seed this account on public servers.

Windows builds: run `./build_windows.ps1` on Windows or dispatch the Build Windows executable workflow. Download the resulting verified executable artifact when CI passes.
