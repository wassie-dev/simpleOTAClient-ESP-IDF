/**
 * @file
 * @brief The token the device authenticates with, and registration, which
 * gets it one. Shared by the engine's files; not for the API layer.
 *
 * Firmware carries one compiled-in token (sota_config_t::token). A
 * registration token only registers: the server answers with a token of
 * the device's own, which is stored and used for every other request. Any
 * other kind is used directly, unless a device token is stored.
 *
 * The stored token outlives every update. Only an image that arrived
 * another way (a USB flash) with a different compiled-in token drops it.
 */

#ifndef SOTA_TOKEN_H
#define SOTA_TOKEN_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "sota_engine.h"

#ifdef __cplusplus
extern "C" {
#endif

/** Prefix of a registration token. */
#define SOTA_REGISTRATION_TOKEN_PREFIX "soto_reg_"
/** Prefix of a device token. */
#define SOTA_DEVICE_TOKEN_PREFIX "soto_dev_"
/** The shortest time from a registration that stored no new token to the
 *  next one, however often the application checks. One that failed with a
 *  result worth trying again soon (sota_http_transient()) starts no wait. */
#define SOTA_REGISTER_HOLD_MS 60000u

/** True for a token that can go into a header: not empty, and without
 *  control characters. */
bool sota_token_ok(const char *token);

/** The token for check-ins and status posts: the stored one, else a
 *  compiled-in one of a kind that may check in, else NULL. */
const char *sota_token_bearer(const sota_engine_t *e);

/** The device token is stored, rather than only compiled in. */
bool sota_token_stored(const sota_engine_t *e);

/** Load the stored token for the running image. Unless storage can say that
 *  it is this image's, it is withheld (token_unsettled). */
void sota_token_load(sota_engine_t *e, const char *image_id);

/** The running image arrived another way than an update: drop the stored
 *  token when the compiled-in one is not the one it came from. False when
 *  that did not reach storage; the token is not used in this boot either
 *  way. */
bool sota_token_image_flashed(sota_engine_t *e);

/** Drop from storage what sota_token_image_flashed() could not. False when
 *  the token is still there: another image would then load it. */
bool sota_token_finish_drop(sota_engine_t *e);

/** Registration should come before the next check-in: there is no token to
 *  check in with, or the compiled-in one changed. A trial whose stored
 *  token may still work does not spend a request on it. */
bool sota_register_due(const sota_engine_t *e);

/** The server may be asked now: the compiled-in token registers, the
 *  stored one is settled, and no SOTA_REGISTER_HOLD_MS wait is running. */
bool sota_register_allowed(const sota_engine_t *e);

/** Register, and store the token the server answers with. Any other answer
 *  leaves the stored token as it is. Sets approval_pending when the answer
 *  is "approval_required", and clears it on any other result. resp is
 *  scratch space for the response. Returns the HTTP status, or -1. */
int sota_register(sota_engine_t *e, char *resp, size_t cap, uint32_t *retry_after_s);

/** Take what a check response says about the token it was sent with: store
 *  a compiled-in device token that the server confirms is this device's,
 *  or the replacement for a rotated one. */
void sota_token_check_answered(sota_engine_t *e, const char *resp);

#ifdef __cplusplus
}
#endif

#endif /* SOTA_TOKEN_H */
