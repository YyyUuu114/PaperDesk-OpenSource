# Recovery and failure handling

PaperDesk 1.4 adds persistent recovery alongside explicit PDF saving. A completed
save writes and validates a temporary file, flushes it, then replaces the target.
Failures before replacement leave the original file intact. Recovery never
automatically overwrites an original PDF.

## Recovery records

- Installed applications store recovery under the installation's `recovery`
  directory (the default installation is on D:). PDF chunks, metadata and drafts
  are encrypted with Windows DPAPI for the current Windows user. PDF passwords
  and API credentials are excluded. A PDF password may be requested again.
- Modified document snapshots are checkpointed when a new revision is prepared.
  The GUI samples editing drafts once per second; encryption/writing happens on
  a background thread. The status bar shows the last completed checkpoint, or a
  visible error. One second is the sampling interval, not a guaranteed maximum
  data-loss window. Large files and slow/full/unavailable storage increase it.
- Recovery retains two complete generations and skips sessions still owned by
  another running process. A damaged newest generation can fall back to the
  previous valid generation. The default recovery PDF limit is 512 MiB.
- On restart, select a recovery record, review the new unsaved document and use
  Save As. Unapplied text/formula drafts are shown separately; copy them back to
  the appropriate editor or save them as text. They are not silently applied to
  original formulas. Existing recovery records remain until explicitly deleted.
- Saving a PDF does not apply a sidebar draft. Drafts are preserved separately.
  If their recovery write fails, ordinary document switching/closing is stopped
  so the only remaining in-memory draft is not silently discarded.

## Windows restart and power events

Session-ending and suspend notifications request a bounded recovery flush, with
no modal save prompt and no automatic submission of editing drafts. Periodic
checkpoints provide the primary protection because Windows may forcibly end an
application without giving it enough time to finish. Recent incomplete work,
hardware power loss and storage failure remain possible sources of data loss.
This is not a substitute for manual saves and separate backups.

Tests use directed messages to test-owned Windows windows and real termination
of owned child processes. They do not reboot/suspend the user's computer, force
Windows Update, exhaust system RAM/disk, or change antivirus configuration.

## Missing components

The fixed launcher checks core files before starting the versioned application.
The application checks feature resources before OCR/formula/renderer use. The
Software ribbon's installation check verifies all manifest files with SHA-256.
Optional component failure leaves ordinary PDF saving/recovery available where
the already-loaded core is still operational. No application can guarantee
continued execution when its active runtime or the recovery storage itself is
removed. Watchdogs keep failed subprocess launches/jobs from waiting forever.

Restore quarantined files only from a trusted installer, or roll back to an
intact version. PaperDesk does not change antivirus settings or download files
automatically. Upgrade pre-1.4 installations with the new Setup's existing-install
option so the root launcher is also migrated. The old launcher is backed up;
historical application versions remain available.

## AI requests

AI page preparation and network calls run in a separate, owned process. They do
not share the live PDF document or block the GUI thread. Preparation has a
45-second limit; the network phase has a 120-second limit within a 150-second
overall deadline. A slow stream does not restart those deadlines. Closing or
cancelling stops the owned process without automatically retrying the request.

The worker prepares a page image before receiving permission to access the API.
Cancellation before that permission makes no API request. After permission,
cancellation or timeout can leave the provider's charge unknown; the local
budget records that uncertainty instead of assuming the request was free.
API credentials are loaded in the worker only when sending, and never travel
through command-line arguments, logs, temporary files, or parent-child messages.

Clean source PDFs are checked against the fingerprint recorded when opened;
modified documents use the existing immutable preview snapshot. The worker
copies the source, releases its file handle before the network wait, and cleans
its temporary copy. Changes to the document or reading session invalidate the
old request; ordinary page navigation can continue while an explanation waits.

AI fault checks use synthetic/local services and owned processes, including
slow responses, cancellation, abrupt worker exit and malformed output. They do
not require a real API key or make paid requests. Deadlines depend on Windows
and the GUI event loop being able to run; they are not a hard real-time guarantee
during an operating-system or hardware failure.
