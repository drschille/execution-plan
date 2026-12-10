"""Command-line entry point for the local Execution Plan board."""

import argparse
import errno
from pathlib import Path
import shlex
import sys
import webbrowser

from dependency_plan import PlanError
from initialize import initialize_repository, prepare_project, update_board_assets
from serve import graph_server


VERSION = "0.6.1"


def run_server(directory, port, *, open_browser=True):
    try:
        server = graph_server(directory.resolve(), port)
    except OSError as error:
        if error.errno == errno.EADDRINUSE:
            raise PlanError(f"Port {port} is already in use. Choose another with --port.") from error
        raise
    with server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Open {url}", flush=True)
        try:
            if open_browser:
                try:
                    webbrowser.open(url)
                except (OSError, webbrowser.Error):
                    pass  # The printed URL can still be opened manually.
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def server_options(command):
    command.add_argument("--port", type=int, default=8765, help="loopback port")
    browser = command.add_mutually_exclusive_group()
    browser.add_argument("--open", dest="open_browser", action="store_true",
                         help="open the URL in your default browser (default)")
    browser.add_argument("--no-open", dest="open_browser", action="store_false",
                         help="start the server without opening a browser")
    command.set_defaults(open_browser=True)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="execution-plan", description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="initialize a repository plan")
    init.add_argument("directory", nargs="?", type=Path, default=Path.cwd())
    init.add_argument("--outline", type=Path, help="approved JSON outline")
    init.add_argument("--no-serve", action="store_true", help="prepare the plan and exit")
    server_options(init)
    serve = commands.add_parser("serve", help="serve a saved plan locally")
    serve.add_argument("directory", nargs="?", type=Path, default=Path.cwd())
    server_options(serve)
    update = commands.add_parser("update", help="update board files in an existing plan")
    update.add_argument("directory", nargs="?", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    try:
        if args.command == "update":
            print(f"Updated board assets in {update_board_assets(args.directory)}")
            return 0
        if args.command == "init":
            if args.outline is None:
                prepare_project(args.directory, VERSION)
            else:
                print(initialize_repository(args.outline, args.directory, skill_release=VERSION))
            if args.no_serve:
                path = shlex.quote(str(args.directory.resolve()))
                print("If the setup page is already open, return to it to see the board.")
                print(f"Otherwise, start the board with execution-plan serve {path} --port {args.port}")
                return 0
        run_server(args.directory, args.port, open_browser=args.open_browser)
    except (OSError, PlanError, OverflowError) as error:
        parser.exit(1, f"execution-plan: {error}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
