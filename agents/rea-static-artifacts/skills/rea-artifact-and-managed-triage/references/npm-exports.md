# Check a declaration in a packed npm release

Aster uses this [OpenBot](https://github.com/nightly-labs/openbot) check when a package promises TypeScript declarations for both ES module imports and CommonJS consumers. Start with the two approved `.tgz` files. A source tree can contain a declaration that npm omitted when packing the release.

## Inspect the delivered files

Use a local installation of [publint 0.3.25](https://github.com/publint/publint/blob/publint%400.3.25/packages/publint/src/shared/core.js#L567-L573). Point it directly at each archive. The commands below assume the executable is on PATH. The archive and manifest reads work offline.

```sh
sha256sum baseline.tgz candidate.tgz
publint --strict baseline.tgz
publint --strict candidate.tgz
tar -xOzf candidate.tgz package/package.json
tar -tvzf candidate.tgz
```

Record the archive digest, exact manifest condition, declared target and matching regular member. For example, `exports["."].import.types` with value `./dist/index.d.mts` names `package/dist/index.d.mts` in the tarball. Check `require.types` and both JavaScript defaults separately. Read the actual diagnostic because strict lint can fail for several reasons. This literal-path check applies to the explicit branches shown here. Record different condition layouts, wildcards or fallback resolution as unverified until separately checked. [Node conditional exports](https://github.com/nodejs/node/blob/v22.23.5/doc/api/packages.md#conditional-exports).

## Repeat the Notes control

Orion generates two original practice packages from the imported workspace with Node.js and npm available. Use a new destination. npm runs offline with lifecycle scripts disabled.

```sh
python imported/make_release_pair.py --npm-exports notes-exports
```

Run the archive checks above inside `notes-exports`. The two manifests have identical bytes. The baseline contains five regular files. In the candidate only `package/dist/index.d.mts` is missing.

| Check on the original Notes fixtures | Baseline | Candidate |
| --- | --- | --- |
| publint in strict mode | Exit 0 | Exit 1, missing `exports["."].import.types` target |
| Node resolves the import and require paths to files | `index.mjs` and `index.cjs` | Same two files |
| Strict TypeScript ES module consumer (`.mts`) | Pass | TS7016, declaration missing |
| Strict TypeScript CommonJS consumer (`.cts`) | Pass | Pass |

Themis can repeat all four checks from a repository checkout. Prepare Node.js 22, npm, Python 3.10+ and the two pinned commands once, then run the test offline. The test reads the fixture generator from the built ZIP, compares all archive members, resolves JavaScript paths without loading the modules and compiles each consumer separately with `NodeNext` and `noEmit`. The compiler verdict applies to these fixtures and settings. [TypeScript 5.9.3](https://github.com/microsoft/TypeScript/releases/tag/v5.9.3).

```sh
npm install --prefix ../notes-tools --ignore-scripts --no-audit --no-fund publint@0.3.25 typescript@5.9.3
python scripts/build_openbot_zip.py
PATH="$PWD/../notes-tools/node_modules/.bin:$PATH" python -B scripts/test_npm_exports.py
```
