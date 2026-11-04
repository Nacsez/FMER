# Install and manage FMER 736

FMER Companion 736 revision 2 runs locally on Windows 10 or 11 with an Intel/AMD
64-bit processor. Download the portable ZIP from the FMER GitHub release and
extract the whole folder. Launch **FMER Companion.exe**. Python, a cloud account
and a hosted website are not required. The application is unsigned; compare the
download with the release's SHA256SUMS file before running it.

## Install FMER

1. Connect one powered FM-1 with a USB data cable. Close other applications using
   its MIDI ports. Keep the remaining units disconnected during installation.
2. Open **FM-1** and choose **Check connection**. Check the displayed unit and firmware. A saved
   instrument name is a personal label, not a hardware identity check.
3. Save a backup where the connected firmware supports it. FMER instruments,
   projects and working state are different from a complete ROM backup.
4. Open **Firmware**, select the included FMER package and review the inspection.
   Choose Bank A and Bank B profiles if you want to populate the instrument banks;
   either bank accepts a 64-instrument profile. Review which saved data will change.
5. Start the operation and follow its progress. Keep the unit connected and the
   controls untouched until Companion reports completion or gives a recovery step.
6. Confirm that the unit starts FMER. Choose **Check connection** again before managing its banks or
   projects. Keep the operation record and backup until you have checked your data.

Companion checks the starting firmware, updater, package and memory layout. It
does not offer a force-install switch. If inspection fails, no application upload
should begin. A cable change cannot make an incompatible memory layout safe.

## Starting firmware and recovery

| Starting state | What Companion can do |
|---|---|
| Supported FMER build | Inspect, back up supported musical data, update with a compatible package and verify the result. |
| Reviewed original V15 layout | Use the guarded stock-to-FMER installation path. Stock musical backup capabilities differ from FMER's. |
| Original V16 | Use the separate guided full-ROM backup and migration review below. The ordinary updater remains blocked. Installation requires the package's qualified source/layout profile; V16 native projects are archived, not converted. |
| Other firmware | Inspect compatible files and supported protocols. Recognition alone does not qualify installation or recovery. Unsupported layouts stop with an explanation. |
| Recognized FMER updater after an interrupted operation | Resume only when Companion can verify the updater and protected layout. Keep the original backup and operation record. |
| No normal MIDI device or no functioning boot path | Inspect USB recovery state reads Windows metadata without device commands. A detected ROM interface is not permission to write; recovery from an unknown or damaged state remains separately qualified. |

Original V16's storage layout overlaps the record used by the old 935 staging
path. That installer must not be sent to V16. The new workflow uses the included
source-built MIT RAM reader and a source-bound migration plan instead.

## Original V16 workflow

The included workflow supports the reviewed V16 source/layout and exact FMER
release target. It first archives the complete original ROM, then requires an
explicit review and confirmation before initializing FMER storage. Unknown code
or layouts remain blocked, even when the screen says V16.

Qualification combines a physical V16 migration and readback, subsequent normal
FMER updates, exact final-image writer simulation, and final runtime/cold-start
checks. A direct physical V16-to-this-final-image ROM transaction was not exercised.
The [qualification record](QUALIFICATION_736_R2.md) preserves that boundary;
interrupted power-loss recovery is not a supported general guarantee.

1. Open **Firmware**, inspect the included FMER736 revision2 package, then use
   **Identify V16 unit**. Connect only the intended unit, directly to this PC.
2. Confirm **Enter recovery & back up** and approve Windows administrator access.
   Keep power and USB connected. Two complete 1MiB ROM reads must match before
   migration can be reviewed. Download the original, verification copy and report.
3. If Windows interrupts a read after the verified reader started, use the explicit
   **Recheck backup** action while the unit remains powered and connected. It
   repeats reads; it never retries firmware writing. If the reader did not start,
   follow the restart instruction and identify the unit again.
4. **Review migration** checks the saved image offline. The exact supported V16
   boot/application fingerprint is required, while saved data can differ. Boot,
   identity and calibration stay protected. V16 data is archived in the ROM;
   FMER initializes new instrument/project storage rather than converting it.
5. **Install reviewed FMER** is offered only when this package has qualified the
   migration. Confirm the new storage explicitly. The complete live preimage,
   each changed sector and final ROM are verified; no automatic write retry runs.
6. When asked, turn the unit off, unplug USB for five seconds, power on and
   reconnect to the same port. Use **Verify FMER after restart**. This checks
   the736 identity, valid instrument state, ready storage, audio initialization
   and the admitted startup clock. A missing or unqualified startup response
   does not turn the verified ROM write into a failed flash. Companion keeps
   the original backup and offers **Check startup again**, a read-only check;
   it does not automatically reinstall firmware. Export the operation record
   for support if the check remains incomplete. This is a startup check, not
   an audible-output or performance test.
7. Choose Bank A/B loadouts using the existing Instrument loadouts controls.
   Their backup, readiness and readback checks happen after startup verification
   passes.

A partial installation retains the original backup and diagnostic records.
**Check interrupted installation**, when available, is read-only and requires
the same RAM reader to remain running. It does not resume writes or establish
power-loss recovery. An unsupported layout still permits downloading a completed
backup. A damaged bootloader is not repaired by this workflow.

Saved operations remain available after reopening Companion. While an elevated
worker runs, new device operations and Quit are blocked. If Companion closed
while Windows approval was pending, cancel that old prompt and use the explicit
pending-approval cancellation before starting again. Do not terminate a writer
through Task Manager. Original ROM downloads contain private unit identity and
musical data: retain them securely rather than attaching them to public issues.

## Restore original firmware

**Backups & recovery** includes the reviewed original-V15 restoration path when
you supply a compatible image or the appropriate backup from that unit. Read the
inspection and scope before confirming. An application restoration is not a
promise to reset every factory setting or reconstruct missing calibration data.
Never restore another unit's complete ROM: identity, calibration and personal
data can be specific to one instrument. Original firmware executables and private
ROM dumps are not bundled with FMER.

On a V16-origin unit, a V15 application restore can retain V16 boot code and tail
settings. Full factory behavior is not qualified for that combination; stale
settings may affect mode or voice behavior. Companion does not erase those areas
speculatively. A verified original ROM is a recovery reference, not a promise of
one-click full factory restoration.

If an operation stops, preserve its backup and diagnostic record. Follow the
specific instruction shown by Companion instead of repeatedly retrying or
resetting the instrument. Share the readable error, build numbers and optional
exported diagnostics through **Feedback & support**. Review the export before
posting it publicly; an instrument backup may contain your own musical work.

## Updating Companion and using several instruments

Use the GitHub link to download a newer published package. Extract it into a new
folder, close the old Companion with **Quit**, then launch the new executable.
Companion keeps its writable library and logs in your Windows user-data folder;
do not delete that folder to update the application. The package includes its
runtime dependencies, Help and libraries.

Create separate named entries in **My instruments** and retain each unit's
backups and Bank A/B choices. Connect one unit at a time for managed operations.
Recheck its identity after reconnecting; Windows port ordering can change.
Library import, rename and loadout organization work locally. Device writes
always require an explicit operation and a connected supported instrument.

## Known boundaries

Bluetooth carries MIDI, not audio. Two FMER units can pair from **GLO → BLUETOOTH
MIDI**. Computer Bluetooth stacks, groups of three or more and other firmware
are not covered by that two-unit workflow. USB audio carries the main mix, not
four independent stems. TRS MIDI is input-only. Read the
[release notes](RELEASE_NOTES_736.md) for the current qualification limits.
