# Locate an embedded NuGet README

For [OpenBot](https://github.com/nightly-labs/openbot) TASK-05, Aster checks a small, approved local `.nupkg` when the release plan calls for a README inside the package. NuGet's manifest names the document relative to the package root. Its packer looks for a matching path and reports NU5039 when that lookup fails. [Manifest reference](https://learn.microsoft.com/en-us/nuget/reference/nuspec#readme) · [NuGet.Client v10.0.200 packaging rule](https://github.com/NuGet/NuGet.Client/blob/bf048eb714eb6b1912ba868edca4c7cfec454841/src/NuGet.Core/NuGet.Packaging/PackageCreation/Authoring/PackageBuilder.cs#L865-L915).

## Run the offline exercise

Orion generates three synthetic packages in a fresh directory using Python 3.10 or later. Give Aster the paths and the printed SHA-256 values through the release handoff.

```sh
python imported/make_release_pair.py --nuget-readme task05-nuget
```

In Aster's workspace, set `package` and `approved_sha256` from the handoff. Run once per package. The reader hashes a snapshot, reads the manifest and inventories the final ZIP. It reads the selected document in memory without installing the package.

```sh
python -IBS imported/check_nuget_readme.py "$package" --sha256 "$approved_sha256"
```

| Package | Manifest declaration | Archive member | Expected receipt |
| --- | --- | --- | --- |
| baseline.nupkg | docs/README.md | docs/README.md | present, 13 bytes |
| moved.nupkg | docs/README.md | README.md | missing-file |
| undeclared.nupkg | absent | docs/README.md | undeclared |

Exit 0 confirms a readable, nonempty file at the declared path. Exit 1 reports a missing file, an empty file or an absent declaration. Sable applies the release plan to that observation. Exit 2 leaves the check unverified.

## Independent check

Themis verifies the three original digests and reads each root manifest before reviewing Aster's receipt. In the synthetic examples the first two manifests are byte-identical. Use a full member listing to see where the file moved. Read the file at its observed location and compare its bytes across all three cases. On a host with Info-ZIP, these commands show the inventory and declaration.

```sh
unzip -Z1 "$package"
unzip -p "$package" Demo.Notes.nuspec
```

## Coverage

The reader supports a single root UTF-8 manifest with the NuGet 2013/05 namespace or no namespace, plain ASCII relative member names and forward slashes. It compares exact path spelling. Ambiguous names, case-only differences for the selected file, unsupported paths or a failed read return unverified. The local limits are 16 MiB per archive, 4,096 entries, 256 KiB for the manifest and 1 MiB for the README. The selected files must be ordinary stored or deflated members. The result covers the declared path and document bytes. NuGet pack validation, Markdown rendering and gallery publication require their own checks.
