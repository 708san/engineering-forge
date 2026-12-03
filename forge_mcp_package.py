"""Minimal package-only MCP entrypoint; no Git, update or project access tools."""
import argparse
from forge_catalog import PackageCatalog
from forge_mcp import make_server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--sha256", required=True)
    a = parser.parse_args()
    catalog = PackageCatalog(a.package, a.commit, a.sha256)
    make_server(catalog, checks_available=False).run(transport="stdio")


if __name__ == "__main__":
    main()
