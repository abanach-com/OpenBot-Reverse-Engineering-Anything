# Check the architecture variant in a Debian release

Aster uses this [OpenBot](https://github.com/nightly-labs/openbot) check when a project specifies how its Debian packages declare CPU variants. For example, GoReleaser changed its baseline amd64 build to omit `Architecture-Variant` while keeping the field for optimized builds. The baseline filename already omitted the variant in both versions. Use the project's approved plan for the specific artifact. [GoReleaser fix](https://github.com/goreleaser/goreleaser/commit/2a0393dc951468dff3cf37603b9a92d3fb268d09).

## Read the approved package

Obtain the local, sanitized `.deb`, its approved SHA-256, the expected package identity, and the variant rule from Orion. The helper requires Python 3 and a local `dpkg-deb`. Allow temporary disk space for one package copy. It hashes the copy and reads only the selected control fields from those same bytes. It does not install the package or execute its contents.

Set `package` to the approved file path and `approved_sha256` to the digest from the handoff. Run the command that corresponds to the release plan.

```sh
python imported/check_deb_variant.py "$package" --sha256 "$approved_sha256" --expect-absent
```

```sh
python imported/check_deb_variant.py "$package" --sha256 "$approved_sha256" --expect amd64v3
```

The JSON receipt contains the archive digest, expected rule, observed control fields and verdict. Check `Package`, `Version` and `Architecture` against the handoff before applying the verdict. A successful read with no variant gives `control["Architecture-Variant"] = null`. A failed read gives `control = null`.

| Approved rule | Field in the package | Variant verdict | Exit |
| --- | --- | --- | --- |
| Omit | Absent | match | 0 |
| Omit | amd64v1 | mismatch | 1 |
| amd64v3 | amd64v3 | match | 0 |
| amd64v3 | Absent or a different value | mismatch | 1 |
| Unspecified | Any | unverified | 2 |

Omit both policy options if the plan is silent. The helper can still record the observed fields. An unavailable reader, a digest discrepancy, or an unreadable control record leaves the verdict unverified. Keep processor requirements and runtime compatibility open until separate evidence covers them.

## Repeat the check

Themis takes the original path, approved digest and rule directly from Orion. Before consulting Aster's receipt, hash the staged file and check the digest. Then read the named fields and compare their values with the approved rule.

```sh
sha256sum -- "$package"
dpkg-deb --field "$package" Package Version Architecture Architecture-Variant
```

A successful field read can omit the requested variant. Check the returned field names and the three identity fields. Sable records a packaging discrepancy on a mismatch and leaves the decision pending when a required check is unverified. [Debian field reader](https://manpages.debian.org/bookworm/dpkg/dpkg-deb.1.en.html).

From the source checkout, build the import ZIP and run `python -B scripts/test_deb_variant.py`. The test generates text-only packages in temporary directories, using the same filename and payload for all five policy comparisons. It exercises the helper extracted from Aster's packaged workspace.
