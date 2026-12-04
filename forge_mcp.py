"""Optional local, read-only MCP (Model Context Protocol) server."""
import argparse
from pathlib import Path
from forge_catalog import Catalog, PackageCatalog

ROOT = Path(__file__).resolve().parent


def make_server(catalog, checks_available=False, *, transport='stdio', port=8765):
    if transport not in ('stdio', 'streamable-http') or (transport != 'stdio' and checks_available):
        raise ValueError('HTTP is reference-only')
    from mcp.server.fastmcp import FastMCP
    options = {} if transport == 'stdio' else {
        "host": "127.0.0.1", "port": port, "stateless_http": True, "json_response": True}
    server = FastMCP("engineering-forge", **options, instructions=(
        "Call get_version then get_start; pin that source_commit for all reads. "
        "Use list_resources and read the required core documents, including bootstrap/operational-cycle.md. "
        "This is a pinned snapshot, not verified current. "
        "Use Forge only when requested; no tool grants project authority."))

    @server.tool()
    def get_version() -> dict:
        """Identify the fixed Forge source commit, not the latest remote version."""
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
    def compare_skills_manifest(source_commit: str, manifest_json: str) -> dict:
        """Compare supplied SOURCE.json with pinned expected hashes; not actual installed bytes."""
        from forge_json import bounded_loads
        return catalog.compare_package(source_commit, bounded_loads(manifest_json))

    @server.tool()
    def get_capabilities() -> dict:
        """Report actual server features, not host permissions or approval."""
        return {"source_commit": catalog.commit, "transport": transport,
                "read_references": True, "literal_search": True,
                "project_read": False, "project_write": False, "network": False,
                "outbound_network_tools": False, "inbound_http": transport != "stdio",
                "validation_tools": checks_available, "remote_current_verified": False,
                "host_authority_verified": False}

    if checks_available:
        from forge_local_checks import blueprint, progress, handoff, change_impact

        @server.tool()
        def validate_blueprint(source_commit: str, candidate_json: str, mode: str,
                               baseline_json: str = "") -> dict:
            """Structural check of supplied JSON only. Local use; no project file reads or approval."""
            return blueprint(catalog, source_commit, candidate_json, mode,
                             baseline_json if baseline_json != "" else None)

        @server.tool()
        def get_progress(source_commit: str, ledger_json: str, revision: str) -> dict:
            """Inspect supplied task ledger; claimed revision is not independently observed."""
            return progress(catalog, source_commit, ledger_json, revision)

        @server.tool()
        def verify_handoff(source_commit: str, manifest_json: str, observed_json: str) -> dict:
            """Compare caller-supplied file hashes only; does not access or observe project files."""
            return handoff(catalog, source_commit, manifest_json, observed_json)

        @server.tool()
        def check_change_impact(source_commit: str, manifest_json: str, observed_json: str, graph_json: str) -> dict:
            """Trace declared dependency links using caller-supplied hashes. No project reads."""
            return change_impact(catalog, source_commit, manifest_json, observed_json, graph_json)

    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--ref", help="trusted local committed revision, e.g. HEAD or current")
    source.add_argument("--package", help="trusted Skills ZIP; no source checkout necessary at runtime")
    parser.add_argument("--commit", help="independently retained package source commit")
    parser.add_argument("--sha256", help="independently retained package SHA-256")
    args = parser.parse_args()
    if args.package:
        if not args.commit or not args.sha256:
            parser.error("--package requires --commit and --sha256")
        catalog = PackageCatalog(args.package, args.commit, args.sha256)
        make_server(catalog, checks_available=False).run(transport="stdio")
    else:
        if args.commit or args.sha256:
            parser.error("--commit/--sha256 are for --package only")
        from forge_local_checks import runtime_matches
        catalog = Catalog(ROOT, args.ref)
        make_server(catalog, checks_available=runtime_matches(ROOT, catalog.commit)).run(transport="stdio")


if __name__ == "__main__":
    main()
