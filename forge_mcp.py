"""Optional local, read-only MCP (Model Context Protocol) server."""
import argparse
from pathlib import Path
from forge_catalog import Catalog

ROOT = Path(__file__).resolve().parent


def make_server(catalog):
    from mcp.server.fastmcp import FastMCP
    server = FastMCP("engineering-forge", instructions=(
        "Call get_version then get_start; pin that source_commit for all reads. "
        "Read the required core documents. This is a local snapshot, not verified current. "
        "Use Forge only when requested; no tool grants project authority."))

    @server.tool()
    def get_version() -> dict:
        """Identify the fixed local Forge source commit, not the latest remote version."""
        return catalog.version()

    @server.tool()
    def get_start(source_commit: str) -> dict:
        """Read START.md at the exact commit returned by get_version."""
        return catalog.read(source_commit, "START.md")

    @server.tool()
    def list_resources(source_commit: str) -> dict:
        """List only the curated Forge reference documents, with hashes."""
        return catalog.list(source_commit)

    @server.tool()
    def read_resource(source_commit: str, path: str) -> dict:
        """Read an exact allowlisted Forge document. Never accepts project files."""
        return catalog.read(source_commit, path)

    @server.tool()
    def search_knowledge(source_commit: str, query: str, limit: int = 10) -> dict:
        """Search literal text in the pinned references; not semantic relevance."""
        return catalog.search(source_commit, query, limit)

    @server.tool()
    def get_capabilities() -> dict:
        """Report actual server features, not host permissions or approval."""
        return {"source_commit": catalog.commit, "transport": "stdio",
                "read_references": True, "literal_search": True,
                "project_read": False, "project_write": False, "network": False,
                "validation_tools": False, "remote_current_verified": False,
                "host_authority_verified": False}

    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", required=True, help="trusted local committed revision, e.g. HEAD or current")
    args = parser.parse_args()
    make_server(Catalog(ROOT, args.ref)).run(transport="stdio")


if __name__ == "__main__":
    main()
