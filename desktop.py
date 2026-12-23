"""Run Forgentric locally with a bundled WSGI server and default-browser UI.

The Windows build uses this entry point. It does not expose a network service,
download dependencies at runtime, or store user data in the executable.
"""
import argparse
import os
import tempfile
import webbrowser
from pathlib import Path

from waitress import create_server
from app import create_app


def app_data_dir():
    if os.name == "nt":
        parent = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        parent = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    current = parent / "Forgentric"
    legacy = parent / "DevQuest"
    # Keep existing accounts and files in place. New installs use Forgentric.
    return legacy if legacy.exists() and not (current / "forgentric.sqlite").exists() and not (current / "devquest.sqlite").exists() else current


def self_test():
    with tempfile.TemporaryDirectory() as directory:
        os.environ["FORGENTRIC_DATA_DIR"] = directory
        app = create_app({"TESTING": True, "SECRET_KEY": "desktop-self-test-only"})
        with app.test_client() as client:
            for route in ("/", "/about", "/login", "/register", "/static/public.css", "/static/app.js", "/static/appearance.css"):
                response = client.get(route)
                if response.status_code != 200:
                    raise RuntimeError(f"Packaged resource failed: {route} ({response.status_code})")
        print("Forgentric packaged resources and database passed smoke test.")


def main():
    parser = argparse.ArgumentParser(description="Forgentric local desktop launcher")
    parser.add_argument("--self-test", action="store_true", help="Verify packaged resources without opening the browser")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser automatically")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--backup", metavar="DESTINATION", help="Create a full private database backup at a new file")
    mode.add_argument("--restore", nargs=2, metavar=("SOURCE","DESTINATION"), help="Validate backup and restore to a new file")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    os.environ.setdefault("FORGENTRIC_DATA_DIR", os.environ.get("DEVQUEST_DATA_DIR") or str(app_data_dir()))
    # Loopback only. Reject requests presented with untrusted Host headers.
    os.environ["FORGENTRIC_TRUSTED_HOSTS"] = "127.0.0.1,localhost"
    os.environ.pop("FORGENTRIC_HTTPS", None)
    os.environ.pop("DEVQUEST_HTTPS", None)
    app = create_app()
    if args.backup or args.restore:
        import click
        command = ["backup-db", args.backup] if args.backup else ["restore-db", *args.restore]
        try:
            with app.app_context():
                app.cli.main(args=command, standalone_mode=False)
        except click.ClickException as error:
            error.show()
            raise SystemExit(error.exit_code) from error
        return
    server = create_server(app, host="127.0.0.1", port=0, threads=4)
    endpoint = f"http://127.0.0.1:{server.effective_port}"
    print(f"Forgentric is ready at {endpoint}", flush=True)
    print(f"Data folder: {app.instance_path}", flush=True)
    print("Close this window (or press Ctrl+C) to stop Forgentric.", flush=True)
    if not args.no_browser:
        try:
            webbrowser.open(endpoint)
        except Exception:
            print("Open the displayed address in your browser.")
    try:
        server.run()
    except KeyboardInterrupt:
        pass
    finally:
        server.close()


if __name__ == "__main__":
    main()
