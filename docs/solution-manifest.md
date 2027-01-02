# Solution manifest v1

A design review artifact covers one tenant and a finite set of read-only tools.
The [support example](../examples/schemas/valid/solution-manifest-v1.json)
uses synthetic releases and a fictional review link. It permits no runtime
activity. The tool IDs match the PDF reader and SQL query templates. The
example does not provide a database role, credentials, or permission to send
a ticket. The versioned standards pack and OS wire schemas stay separate.

## Review and handoff

1. Save a draft as `solutions/<name>.solution-v1.json` with `approval: null`.
   Use the pinned combined pack digest. Pair every tool with at least one
   acceptance case. The declared scopes must equal the union of tool scopes.
2. Run `python tools/validate_schemas.py` and `python tools/verify_pack.py`.
   Use `tools.solution_manifest.load_solution(path)` to check the same rules
   outside the registry. A JSON Schema check alone misses cross-references.
3. Present the complete document and `revision(document)` to the reviewer.
   The revision covers every field except the top-level approval link. Use
   UTF-8 compact JSON, sorted object keys, no ASCII escaping, array order
   preserved, SHA-256 with a `sha256:` prefix. V1 contains no numeric fields.
4. Only after independent review attach the reference and revision. Before
   export, retrieve the current review record through the trusted review
   system. Call `require_review(document, trusted_review=record)`. Supply
   exactly `solution_id`, `ref`, `revision` and `decision` from that record.
   A stale, absent or withdrawn approval fails. Never construct this record
   from the document or treat possession of a reference as consent.
5. The returned tool scopes and acceptance IDs have stable sorting for
   comparisons across designer, builder and generator. Read the actual tool
   keys, release digests, data boundary, paths and rollback owner from the
   very same reviewed manifest. Check runtime permissions and tenant
   isolation separately. An export must still constrain file writes to its
   own directory and reject symlinks.

The draft registry accepts the previous artifact formats. Remove the two
new mapping entries and consumer imports to retire v1. Publication and pack
rebuilds follow the existing release process.
