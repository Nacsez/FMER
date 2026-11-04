# Public repository transition

The owner supplied `https://github.com/Nacsez/FMER.git` on 19 October 2026 and
authorized a **private** upload plus a **draft** release. Public visibility and
release publication were withheld until the owner published build-734-r5 on21 October2026. The repository is now public. Keep published tags/assets immutable and preserve the separate source-only mirror workflow for future updates. The local checkout in `FMER GitHub/` is the
remote's source mirror; the original development repository retains private
history separately. Do not push its historical branches or tags to GitHub.

Keep the existing development workspace and its local history intact. It contains
historical references, evidence and material that should not become public.
Adding a remote to this repository and pushing its history is **not** the release
procedure. `.gitignore` does not remove previously tracked material or history.

## Prepared source export

Run `python tools/prepare_public_source.py --out "FMER Public Source 736" --firmware 736` with a
new output directory. The tool reuses the Companion corresponding-source allowlist,
adds public README/AGENTS and issue metadata, then writes a file-hash manifest and
ZIP. It never initializes git or contacts a remote. Its output is for review until
the distribution gates in RELEASE_READINESS.md are resolved.

Included: implementation, portable core, target adapter/loader, host UI, build and
test tools, original default recipes, offline Help and its editable figure sources,
release documentation, notices and the incorporated Felucca platform subset with
its pinned metadata. Compiler/normal headers are separate build prerequisites; the selected runtime
sources and public configuration-data recipe are now included.

Excluded: `.git` history, research corpus, private logs and AppData, device dumps,
saved user libraries, personal recordings, build directories, ZIPs, executables,
stock firmware executables, private banks and firmware release binaries.
The explicitly licensed public OEM V15 voice data and its notices are included;
see COMPANION_R4.md for provenance and conversion limits. The prepared source manifest
records exactly what is present. Dependency evidence is an explicit small list;
there is no general export of `evidence/`.

The public ignore rules keep the incorporated Felucca source trackable. Its
attributes preserve source bytes across checkout, because generated Help and
dependency records hash their inputs. The private workspace's broad acquisition
ignore and evidence export-ignore rules must not be copied into the public tree.

The allowlisted Felucca subset lives under `third_party/acquired/...` because the
builder's pinned-path verifier expects that layout. This is the sole acquisition
subtree exported. Do not copy the rest of `third_party/acquired` to make a build
work; supply the compiler and headers through documented command-line paths.

## Before updating the private draft

1. Rebuild host tests from the extracted source and check target link from the
   same tree with separately acquired, pinned toolchain inputs.
2. Retain the approved splash source/notice and retain the734-r2 source-runtime and public-resource notices.
3. Review the source manifest and archive contents for private data.
4. Match firmware, Companion source, runtime notices and release hashes.
5. Record a local annotated milestone tag without changing wire/build identity.

## Once publication is authorized

1. Regenerate the reviewed source tree from the approved local milestone.
2. Update the existing `FMER GitHub/` source-only checkout from that reviewed
   export, preserving its public history and `.git` directory. Remove only
   previously tracked files deliberately absent from the allowlist; preserve
   unrelated untracked files and stop on collisions. Review the resulting diff
   before committing. The separate initial repository was created in October;
   do not reinitialize it, push private history or force-update public refs.
3. Configure the feedback destination in documentation and Companion only when
   the actual public URL exists. Test the resulting links.
4. Publish the source commit plus the exact qualified firmware and portable ZIP
   as release assets, with SHA-256 checksums, limitations and source correspondence.
5. Verify a download/extract/launch/install/help/feedback roundtrip on a second PC.

For this private staging step, carry out the source push and upload assets with
the release's `draft` flag true. Verify repository visibility, release state,
local/remote commit equality and each uploaded asset hash after transfer. The
maintainer owns the final Publish action. Never enable automated publication.

## Keeping release files current

For736, `tools/stage_release_736.py` creates a fresh local asset set; the older
`tools/stage_github_release.py` remains for historical734 packages. Staging verifies that
the standalone firmware exactly matches the firmware inside Companion and its
catalog, checks the portable manifest, and requires passing deployment evidence
for that exact Companion ZIP. It packages original media and corresponding source,
then generates checksums and a release manifest. It performs no network writes.

Attach only that verified set to the matching draft. Recheck the remote hashes
and remove obsolete draft assets when deliberately superseded. Once a release
has been published, preserve its tag and bytes; create a new build/package tag
for a later stable set. Updating a draft is not authority to publish it or mark
an untested development build as stable. Keep the700-series firmware identity.

Public tests use the same 700-series build system. The repository can describe
the project as pre-1.0; no beta branch or alternate firmware identity is needed.
A future 0.7xx.xx naming scheme is a separate versioning decision. Do not retag
the same name onto changed binaries: package hashes distinguish documentation
refreshes that retain firmware 734.

The owner maintains direction and release authority. Issues accept feedback on
Companion, installation, firmware navigation, sounds, effects, arp, sequencer,
voice modes, MIDI and other observations. Categories are optional. Outside PRs
require prior approval, without limiting the legal rights granted by GPLv3.

Build736 adds one-peer Bluetooth MIDI, subject to the exact release qualification
record. Bluetooth audio, three-or-more-unit groups, universal PC compatibility,
precise musical-jitter and battery-runtime claims remain outside that scope.
Keep successful two-unit tests distinct from those unqualified capabilities.
