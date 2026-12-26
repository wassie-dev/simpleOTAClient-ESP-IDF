# Changelog

## 1.3.0 (unreleased)

Registration tokens, by moving to [SimpleOTAClient-core](https://github.com/wassie-dev/simpleOTAClient-core) 1.3.0 (tag `v1.3.0`, commit `d6b86ae`). `SIMPLEOTA_API_VERSION` is 1.3. Additions only: an app written for 1.2.0 builds unchanged, and compiled-in project and device tokens keep working for check-ins.

### Added

- **Registration tokens.** `simpleota_config_t::token` takes the project's registration token (`soto_reg_...`), the same for every device. A device registers with it on its first check, stores the device token the server answers with in NVS, and uses that for check-ins and status reports. No device token is compiled into the firmware. See *Tokens* in the README.
- The stored token survives every OTA update and rollback. A serial flash of an image with a different token drops it, and erasing NVS loses it: the device then asks to register again, and waits for your permission on the dashboard if the project already has it.
- A compiled-in device token is stored once the server confirms that it belongs to the device. From then on the device uses the stored token, also after the server rotates it.
- In managed mode without `manual_confirm`, a registration answered with `approval_required` confirms a trial as a successful check-in does. The device stays on the new image and keeps asking to register until you allow it. No other answer without a token confirms a trial.

### Changed

- **Examples:** all three take a registration token in menuconfig. [examples/polling](examples/polling) confirms a new image only after it has checked in, and checks every 10 seconds during a trial, because a loop that waits an hour after a failed check misses the confirm timeout. If your polling loop is based on an earlier version, change it the same way before you move devices to a registration token: an image that is confirmed without a check-in stays, even when it cannot register.
- `simpleota_init()` accepts a missing token when the device has one stored.
- Three new NVS keys, `sota_dev_tok`, `sota_tok_src` and `sota_upd_image`, which earlier releases ignore. The existing keys and the order they are written in do not change.
- A `confirmed` or `rolled_back` report that the server answers with 401 for the stored device token stays queued until the server accepts the device's token. In 1.2.0 any HTTP response counted as delivered.
- On a device with a stored token, an update that cannot be noted in NVS fails with `update_end_failed`.
- [examples/basic](examples/basic) is 3,872 bytes larger than with 1.2.0 on the ESP32 and 4,400 bytes on the ESP32-C6, with ESP-IDF 5.5.5.

### Upgrading

- To move devices in the field, see *Moving devices to a registration token* in the README. A device that the project already has and that moves from 1.2.0 or older waits for your permission on the dashboard. Nothing has to move: firmware with a project or device token keeps updating.
- Flash 1.3.0 or newer when you move a device with a stored token to another project over serial. Earlier releases ignore the stored token and leave it in place, so a later update to 1.3.0 would find the token of the old project.

## 1.2.0

Moves to [SimpleOTAClient-core](https://github.com/wassie-dev/simpleOTAClient-core) 1.2.0 (tag `v1.2.0`, commit `1fff3e4`), which includes core 1.1.0. `SIMPLEOTA_API_VERSION` is 1.2. Additions only: an app written for 1.0.1 builds unchanged, every new setting is off when left at zero, and nothing stored in NVS changes. TLS trust is unchanged: without `cert_pem` the component verifies against the ESP-IDF certificate bundle.

### Added

- **Strict signing.** `SIMPLEOTA_SECURITY_STRICT` and `simpleota_config_t::project_id`. The image signature covers the firmware bytes only and the server assigns the build number, so a server that was taken over could offer an old signed image under a higher build number, or another project's image when projects share a key. The SimpleOTA CLI now makes a second, strict signature with the same key over the project id, key id, build number and image SHA-256, and the device checks it before it downloads anything. In strict mode an update without a strict signature that verifies is refused with `signature_invalid`. Strict mode needs a signing key and `project_id`, and `simpleota_init()` fails without either. On check-ins it reports `security_mode` `signed` and `"require_manifest": true`. See *Strict signing* in the README.
- `project_id` with a pinned key in any other mode checks a strict signature whenever an offer carries one and refuses a wrong one, so a fleet can prove its strict signatures before it moves to strict mode. Outside strict mode a server can leave the strict signature out. `project_id` must be the project's UUID, lowercase with hyphens: `simpleota_init()` fails for any other non-empty value.
- `simpleota_config_t::can_update`: in managed mode the application can put an offered update off, for example on low battery. Nothing is downloaded, and the next check, or `simpleota_check_now()`, asks again. See *Putting an update off* in the README.
- `CONFIG_SIMPLEOTA_DISABLE_SIGNED_UPDATES` (off by default) builds the component without the Ed25519 verifier, for devices that never take a signed update. `simpleota_init()` then refuses signing keys, `SIMPLEOTA_SECURITY_SIGNED` and `SIMPLEOTA_SECURITY_STRICT`, and a signed offer is handled as on a device with no key pinned.
- [examples/signed](examples/signed) has a Security mode choice in menuconfig, "Signed" (the default, as before) or "Strict signing", and a project id.

### Changed

- A download whose first bytes are not a firmware image for this chip fails with the new reason `image_mismatch` on its first chunk, before anything is written. Before, a download that was not a firmware image at all also failed on its first chunk, because `esp_ota_write()` refuses it, but was reported as `update_write_failed`: if you filter on that reason, add `image_mismatch`. An image built for another chip used to download in full and fail with `update_end_failed`.
- In managed mode a check-in answered with 429 or 503 and a `Retry-After` in seconds can lengthen the wait before the next check: when the Retry-After, capped at a day, is longer than the wait the device would take anyway (the 30 s, 2 min and 10 min retries, or `check_interval_s`), it waits that long plus up to a tenth. A shorter Retry-After changes nothing. A trial keeps its quick checks.
- The strict signature check adds about 1 KB of flash to every build that keeps signed updates in. In an update that checks one, a second verifier takes about 700 bytes of heap, freed before the download starts.

### Fixed

- Signing key ids of up to 64 characters, as the platform and the CLI allow, can be pinned and are read from offers. Before, a 64-character id failed `simpleota_init()`, and in an offer it was dropped. An offer whose key id is longer than 64 characters, or not a string, has no usable signature.

## 1.0.1

Fixes from a security and robustness review, by moving to [SimpleOTAClient-core](https://github.com/wassie-dev/simpleOTAClient-core) 1.0.1 (tag `v1.0.1`, commit `5841c1c`). No API change, no Kconfig option changes, and nothing stored in NVS changes. TLS trust is unchanged: without `cert_pem` the component verifies against the ESP-IDF certificate bundle, as in 1.0.0. Core 1.0.1's new default trust is for the Arduino library only and is not built here.

### Changed

- **A dropped connection no longer costs a whole check interval.** In managed mode, a check-in that got no answer (or a 5xx, 408 or 429) and a download that broke are tried again after 30 s, 2 min and 10 min, then at `check_interval_s`. A check-in that ran out of memory, and a download that could not allocate its redirect buffer (reported as `https_begin_failed`), are retried the same way. Each failed download still reports `failed`.
- **Check-ins are spread.** Every wait of a minute or more moves by up to about a tenth either way, so devices that power up together do not check in together from then on.
- `simpleota_init()` warns when signing keys are pinned without `SIMPLEOTA_SECURITY_SIGNED`: in any other mode an update the server marks unsigned is installed on its checksum. The README's *Signed firmware* section says so too.
- A check that offers nothing no longer allocates the 2 KB URL buffer.
- The README's *TLS* section covers what the component cannot do: certificate expiry needs `CONFIG_MBEDTLS_HAVE_TIME_DATE` and a set clock, and the token is readable from flash.

### Fixed

- A check response cut off inside a value, such as one longer than the 4 KB buffer, could be read as a complete, shorter value. It is now an unusable offer.
- `\uXXXX` escapes in a check response are decoded, a surrogate pair as one character. A server or proxy that writes `&` as `\u0026` no longer breaks the pre-signed download URL.
- **The download is held to the offer's `size`**, which comes with its checksum, instead of the download's Content-Length. Until now a host that sent more or fewer bytes than `size`, with a Content-Length to match, had all of them written to flash, and the update failed only on its checksum. Now a Content-Length that differs from `size` fails with `short_read` before the update slot is opened, and a stream that runs past `size` stops before the excess is written. A download longer than `size` waits for the next regular check; a shorter one is retried early. An offer without a `size` falls back to the Content-Length, as before.

## 1.0.0

The client is now [SimpleOTAClient-core](https://github.com/wassie-dev/simpleOTAClient-core), copied into `simpleota/src/core` and `simpleota/include`. The Arduino library 1.0.0 ships the same code with this same `simpleota.h` API, so both have the same features, defaults and behaviour, and code that uses SimpleOTA moves between them unchanged.

### Upgrading

- **The repository moved to [wassie-dev/simpleOTAClient-ESP-IDF](https://github.com/wassie-dev/simpleOTAClient-ESP-IDF).** GitHub redirects the old URL.
- **The registry component is now `wassie-dev/simpleota`.** Change the dependency in your `idf_component.yml` (or run `idf.py add-dependency "wassie-dev/simpleota"`). `xanderwasserman/simpleota` keeps its 0.x releases and gets no further ones.
- **Devices update from 0.2.x over the air**, mid-trial too. The NVS keys and their meanings are unchanged, and a trial that fails returns to the old release, which reads the rollback as it always has. 1.0.0 adds one key, `sota_image`, which older releases ignore.
- **Existing code compiles unchanged**, unless it uses `SIMPLEOTA_SECURITY_TOKEN` or sets `security_mode` to a string. Every 0.2.x function and config field is still there.
- **`security_mode` is an enum**, `simpleota_security_t`; `SIMPLEOTA_SECURITY_BASIC` and `SIMPLEOTA_SECURITY_SIGNED` keep their names. **`SIMPLEOTA_SECURITY_TOKEN` is gone**. The platform never used a reported "token", and it kept such a device from matching basic and signed builds. The platform no longer stores a reported "token" and has cleared the values it kept, so devices that reported it match basic builds again.
- **`SIMPLEOTA_SECURITY_SIGNED` needs a signing key.** Without one `simpleota_init()` returns `ESP_ERR_INVALID_ARG`: 0.2.x applied the signed builds such a device was offered with only a checksum check.
- **Older builds are refused**: an offer whose build is not above the running one fails with `downgrade_refused`. To go back, release the old code under a new, higher build number.
- **An image flashed over USB reports build 0**, so the server offers it its current release. Firmware that is flashed over USB as a release can declare its build in `image_build`; see the README for when to. Before, it kept reporting the build SimpleOTA last installed.
- **Without `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE`, new images run as trials** and roll back on any reset before they are confirmed. Confirm before restarting on purpose, or turn `CONFIG_SIMPLEOTA_SOFTWARE_ROLLBACK` off to accept a new image on its first boot, as 0.2.x did.
- A `base_url` that is not `https://` fails `simpleota_init()` with `ESP_ERR_INVALID_ARG`.
- `manual_confirm` applies to managed mode only. Without `simpleota_start()`, call `simpleota_confirm()` yourself.
- `simpleota_confirm()` returns `ESP_FAIL`, not the bootloader's error code, when the image cannot be recorded as good.
- **Going back to 0.2.x over USB:** 0.2.x does not know `sota_image`, so it keeps reporting the build 1.0.0 stored, the last one SimpleOTA installed, and is offered nothing until a higher build ships. Erase NVS when you flash it, or release the build you want as a new, higher one.

### Added

- Polling mode: `simpleota_check(&update)` and `simpleota_apply()`, for apps that run the checks from their own task. `simpleota_check()` returns `ESP_FAIL` when the server did not answer, so a failed check is not mistaken for no update. [examples/polling](examples/polling) shows it.
- `SIMPLEOTA_API_VERSION`, to test at compile time for something added in a later 1.x release. `simpleota.h` states what every 1.x release keeps: a config field left at zero gets its default, nothing is changed or removed, and the `reason` tokens it lists stay.
- `simpleota_set_server_url()` and `simpleota_last_offered_version()`, as on Arduino.
- Anti-rollback: an offer whose build number is not above the running build is refused (`downgrade_refused`; `SIMPLEOTA_DOWNGRADE` in polling mode). An old image's signature still verifies, so this stops an old, vulnerable build being pushed.
- `image_build`: the build an image reports when it was flashed some other way than SimpleOTA, such as over USB. The running image's ELF SHA-256 is stored as `sota_image` to tell those images apart, so a device reused for another project no longer reports, and refuses offers below, the old project's build.
- `CONFIG_SIMPLEOTA_SOFTWARE_ROLLBACK` (on by default): without `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE`, the component rolls a trial back itself, as the bootloader would: on a confirm timeout, or on any reset before confirming (a crash, a watchdog, a brownout, a power loss, `esp_restart()` or deep sleep). Bootloader rollback is still recommended: it also catches an image that crashes before `simpleota_init()` on every boot. Configuring such a project prints a CMake warning, and a software-supervised trial logs one warning when it starts.

### Changed

- `simpleota_check()` and `simpleota_apply()` run on a short-lived task with `CONFIG_SIMPLEOTA_TASK_STACK_SIZE` while the caller waits, so they work from `app_main()` and its default 3584-byte stack.
- A rollback cut short by a power loss is finished on the next boot, instead of leaving the failed image running.
- The trial watchdog runs without bootloader rollback too.
- A trial that boots after a panic or watchdog reset is rolled back.
- A download redirect is followed only to another `https://` URL (`redirect_not_https` otherwise).
- Without `simpleota_start()`, the confirm timeout rolls back from a short-lived task. Before, nothing acted on it until the next reset.
- `simpleota_deinit()` from `event_cb` returns `ESP_ERR_INVALID_STATE`, and `simpleota_deinit()` returns `ESP_ERR_TIMEOUT` and releases nothing when the task does not stop, instead of freeing what a running download uses.
- Tokens of any length work; one over about 180 characters used to fail every request.
- The update slot is erased as the download is written, not all at once before it, and an image larger than the slot is refused before the download.
- Server responses are read from their top-level fields only, and numbers too large for 32 bits are refused.
- Labels that are not one JSON object are left out of the check-in with a warning, instead of making every check-in invalid.
- Every check logs its result at info level, also during a trial: `check: no update (<status>)`, `check: offer build=N` or `check: failed (HTTP N)`.
- A refused downgrade is reported to the server once per boot, not on every check.
- About 1 KB less flash and 100 bytes less static RAM on the ESP32.

## 0.2.1

The component's code is unchanged; this release updates the examples, the
documentation and CI.

### Upgrading

- Existing projects and devices are not affected: a device keeps the
  partition table it was flashed with. To move a project to the new table,
  see "Changing the layout" in the README.

### Changed

- The examples use a partition table with two 1700 KB OTA slots and no
  factory partition (`partitions.csv`), the table that
  `CONFIG_PARTITION_TABLE_TWO_OTA_LARGE` selects on ESP-IDF 5.4 and later.
  With the 1 MB slots of `CONFIG_PARTITION_TABLE_TWO_OTA`, the ESP32-C6
  examples left less than 5% of a slot free; with this table they leave more
  than 40%.
- The README recommends this table, explains how to change a device's layout
  safely, and lists the component's flash and RAM footprint.
- The README quick start and `simpleota.h` say to wait for an IP before
  `simpleota_start()`, or to set `.is_connected` until there is one.
- The hardware-testing guide erases the flash before switching partition
  layouts, and describes what `idf.py flash` writes.
- CI fails when an example leaves less than 20% of its app slot free, and
  builds the signed example on the ESP32-C6.

## 0.2.0

### Upgrading

- Updates from 0.1.0 are protected by the new trial handling: the trial record
  keeps the NVS key layout of 0.1.0, and a rollback to 0.1.0 behaves as it did
  before.
- On a trial boot, `simpleota_init()` starts the chip watchdog. Call it as soon
  as NVS is ready, and confirm within the confirm timeout.
- `simpleota_confirm()` can now return an error; check it when you call it.
- Devices that deep-sleep must confirm before the first sleep after an update;
  waking from deep sleep before that rolls back.

### Added

- A hang during a trial is reset by the chip's RTC or LP watchdog, started by
  `simpleota_init()` for the confirm timeout plus a margin, and the bootloader
  returns to the previous build; the report says `watchdog`. Confirming and
  `simpleota_deinit()` stop it, and so does deep sleep. A confirm timeout past
  the watchdog's limit (about 8 h) logs a warning.
  `CONFIG_SIMPLEOTA_DISABLE_TRIAL_WATCHDOG` leaves it out.
- `rolled_back` reports carry the reset that ended the trial (`panic`,
  `watchdog`, `brownout`, and so on) instead of `boot_failed`, or
  `confirm_timeout` when the component's own timer rolled back.
- An unconfirmed trial image that wakes from deep sleep rolls back and reports
  `deep_sleep`. With `CONFIG_BOOTLOADER_SKIP_VALIDATE_IN_DEEP_SLEEP` the
  bootloader resumes the image on a wake, so without this an image that
  sleeps before confirming would get a new confirm timeout on every wake and
  never roll back.

### Changed

- `confirmed` and `rolled_back` reports go to an outbox in NVS (two slots,
  oldest dropped first) once the boot has worked them out, and the trial keys
  are cleared. A pending report never holds up an update.
- Reports count as delivered on any HTTP response; the device does not act on
  the response body. A report with no response is retried three times at 10 s,
  then at the normal check interval, instead of polling every 10 s
  indefinitely.
- `simpleota_confirm()` marks the image valid first and returns the error, with
  the trial still running, if the bootloader cannot record it.
- No update is downloaded while a trial is running, so the previous image stays
  in the other slot.
- During a trial each request is sent once and queued reports wait until the
  trial ends, and the watchdog margin covers one request at the configured
  HTTP timeout. A confirm timeout during a network outage therefore rolls
  back through the component and reports `confirm_timeout`, not `watchdog`.

### Fixed

- While `is_connected()` returns false, it is polled every second and the check
  runs as soon as it returns true. A check skipped at boot no longer waits a
  whole check interval.
- Calling `simpleota_init()` again in the boot that flashed a deferred update
  keeps the update waiting. It reported a false `rolled_back` and could
  download another build over the waiting one.
- `simpleota_reboot_for_update()` posts its status from a task with the
  component's stack size, after stopping the background task. It posted from
  the caller's task, and the TLS handshake overflowed the default 3584-byte
  main task stack.
- String values in check-in and status requests are JSON-escaped. A release
  version label containing a quote or backslash made every later check-in
  invalid JSON, so the device never got another offer.
- The trial record, including the new build's identity, is saved before the
  boot slot switches. A power cut during an update no longer leaves the new
  image running without a trial.
- Check intervals and the initial delay are converted to FreeRTOS ticks in
  64 bits. Long durations no longer wrap to a much shorter wait.
- With `disable_auto_reboot`, the component does not download another update
  while a flashed one waits for `simpleota_reboot_for_update()`. A second
  download would have overwritten the waiting update.
- A deep-sleep wake that resumes the old image while a flashed update waits for
  its reboot keeps the update waiting instead of reporting it as rolled back.

## 0.1.0 (2026-07-24)

Initial release.

- Managed OTA task: periodic check against the SimpleOTA `/api/v1/ota/check/`
  endpoint, streaming download and flash via `esp_ota_*` with on-the-fly
  SHA-256 checksum and Ed25519 signature verification (Monocypher 3.1.3).
- Full lifecycle status reporting (`download_started` through `confirmed` /
  `failed` / `rolled_back`) matching the SimpleOTA device API contract.
- Bootloader-rollback-aware trial installs when
  `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE` is set; graceful degradation when
  it is not. Rollback reports carry the detected cause (`confirm_timeout`
  vs `boot_failed`).
- Signed-firmware enforcement with up to two pinned public keys (rotation),
  fail-closed semantics identical to SimpleOTAClient-Arduino v0.4.0.
- TLS via the ESP-IDF certificate bundle by default; `cert_pem` override.

### Pre-release review fixes (before first publication)

- Deferred-reboot mode (`disable_auto_reboot`) no longer re-downloads and
  re-flashes the same build every check interval: the in-RAM state now
  mirrors the armed NVS state, so the next check reports the new build and
  the manual reboot event carries the right deployment context.
- `cert_pem` is now copied at init, matching the documented "all strings
  are copied" contract (was stored by reference: use-after-free hazard).
- The component moved into the `simpleota/` subdirectory so the examples'
  local override resolves from any clone directory name (the component
  manager matches local dependencies by directory basename).
- An overdue confirm-timeout no longer waits out `initial_delay_ms`, and
  the header documents that `simpleota_start()` must follow promptly on
  trial boots.
- The deferred `rolled_back` report is posted independently of `/check/`
  success (Arduino ordering), so a degraded check endpoint cannot delay
  the rollback signal.
- Non-HTTPS URLs are rejected as `insecure_url` before the signed gate
  runs (Arduino ordering).
- `DOWNLOAD_PROGRESS` events are rate-limited to whole-percent steps
  (or 64 KB steps when the size is unknown).
- `labels_json` is documented as reserved (transmitted but not yet
  consumed by the platform).
- Examples include `<inttypes.h>` explicitly; assorted dead code removed.
