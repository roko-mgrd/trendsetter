import sys

if len(sys.argv) > 1 and sys.argv[1] == "dashboard":
    # strip 'dashboard' before argparse
    sys.argv = [sys.argv[0]] + sys.argv[2:]
    from trendsetter.engine.reports.dashboard import main
else:
    from trendsetter.engine.reports.cli_report import main

if __name__ == "__main__":
    main()
