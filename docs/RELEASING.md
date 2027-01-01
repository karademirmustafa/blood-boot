# Rehearse a release

Run the Release rehearsal workflow on main with draft disabled. This checks version.txt against the release manifest, builds a source archive from tracked files, verifies SHA-256 and uploads a workflow artifact. Version 0.0.0 is a bootstrap sentinel. It cannot produce a release draft.

The generated Release Please workflow updates a release PR when RELEASE_PR_ENABLED is true. Review the version, changelog, migration and benchmark evidence. Remove the initial release-as override after the first release candidate is prepared. Verify required checks on the exact head. Never auto-merge a release PR.

For a real candidate verify the license and third-party notices, use the reviewed workflow with draft enabled and inspect the GitHub draft. Check clean installation, SBOM, provenance and platform support before approval. The archive is source only. Publish manually after authorization. Never move an existing tag.
