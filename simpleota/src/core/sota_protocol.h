/**
 * @file
 * @brief The SimpleOTA HTTP API's request bodies and the check and
 * register responses.
 *
 *   POST /api/v1/ota/register/  a registration token for a device token
 *   POST /api/v1/ota/check/     check-in; the response may offer an update
 *   POST /api/v1/ota/status/    one lifecycle event of a deployment
 *
 * Request bodies are written into a caller's buffer, with every string
 * value escaped, so a value from the server or the integrator can never
 * break the JSON the server parses. Nothing here allocates.
 */

#ifndef SOTA_PROTOCOL_H
#define SOTA_PROTOCOL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "sota_state.h"

#ifdef __cplusplus
extern "C" {
#endif

#define SOTA_PATH_CHECK "/api/v1/ota/check/"   /**< Check-in path, after the base URL. */
#define SOTA_PATH_STATUS "/api/v1/ota/status/" /**< Status-event path, after the base URL. */

#define SOTA_PATH_REGISTER "/api/v1/ota/register/" /**< Registration path, after the base URL. */

/** What the device says about itself on every check-in, and in part when it
 *  registers (sota_protocol_register_body()). NULL members are left out of
 *  the body; device_id, framework and chip_family are required. */
typedef struct {
    const char *device_id;          /**< Stable per-unit identifier. */
    const char *framework;          /**< "arduino" or "esp_idf" */
    const char *chip_family;        /**< "esp32", "esp32s3", ... */
    const char *board_id;           /**< Board model. */
    const char *hardware_revision;  /**< Board revision. */
    const char *partition_profile;  /**< Partition layout name. */
    const char *channel;            /**< Release channel. */
    const char *security_mode;      /**< "basic" or "signed", or NULL to report none. */
    const char *labels_json;        /**< A JSON object, embedded verbatim. */
    bool require_manifest;          /**< Only offers with a signed manifest are
                                         usable (sota_manifest.h); says so on
                                         check-ins. */
    uint8_t nvs_schema_version;     /**< On-device data schema the firmware expects. */
} sota_device_info_t;

/** The longest signing key id: the server and CLI allow 1 to 64 ASCII characters. */
#define SOTA_KEY_ID_MAX 64u

/** An update the server offered. */
typedef struct {
    char *url;                      /**< Caller's buffer: pre-signed URLs run to 1.5 KB. */
    size_t url_cap;                 /**< Size of the url buffer. */
    char checksum[SOTA_HASH_HEX_LEN + 1]; /**< sha256 hex, lowercased */
    char deployment[64];            /**< Empty when the server sent none. */
    char version[SOTA_VERSION_MAX + 1];   /**< Empty when absent or too long. */
    char key_id[SOTA_KEY_ID_MAX + 1]; /**< signing_key_id, empty when absent or empty. */
    uint32_t build;                 /**< The build number SimpleOTA assigned. */
    uint32_t size;                  /**< 0 when the server sent none. */
    bool signed_offer;              /**< security_mode is "signed". */
    bool has_signature;             /**< signature decoded to 64 ed25519 bytes. */
    uint8_t signature[64];          /**< The raw signature, when has_signature. */
    bool has_manifest;              /**< manifest_signature decoded, and its
                                         version is one this client checks. */
    uint8_t manifest_sig[64];       /**< The raw signature, when has_manifest. */
} sota_offer_t;

/** What a check response says. */
typedef enum {
    SOTA_CHECK_NO_UPDATE,   /**< update_available is false or missing. */
    SOTA_CHECK_OFFER,       /**< *offer holds an update. */
    SOTA_CHECK_MALFORMED,   /**< Offered, but url, checksum or build is unusable. */
} sota_check_result_t;

/** What a register response says. */
typedef enum {
    SOTA_REGISTER_TOKEN,   /**< device_token holds the device's new token. */
    SOTA_REGISTER_KEEP,    /**< The token whose hash was sent is still good. */
    SOTA_REGISTER_WAITING, /**< No token until the owner allows it ("approval_required"). */
    SOTA_REGISTER_REFUSED, /**< No token for another reason; status says why. */
} sota_register_result_t;

/** A 2xx register response. */
typedef struct {
    char status[32]; /**< "approval_required", "over_limit", ..., or empty. */
    char device_token[SOTA_DEVICE_TOKEN_MAX + 1]; /**< Set for SOTA_REGISTER_TOKEN. */
} sota_registration_t;

/**
 * The check-in body. version_label is the label to report (the configured
 * one, else the stored one), NULL or empty to leave it out. in_trial says
 * so only when true: a new token counts as in use once a check-in outside
 * a trial has used it. Returns false when the body does not fit in cap
 * bytes.
 */
bool sota_protocol_check_body(const sota_device_info_t *dev, const sota_identity_t *live,
                              const char *version_label, bool in_trial, char *out, size_t cap);

/**
 * The register body: the device ID and hardware, in_trial as on check-ins,
 * and the sha256 hex of the token the device holds, empty when it has
 * none. False when it does not fit.
 */
bool sota_protocol_register_body(const sota_device_info_t *dev, bool in_trial,
                                 const char *token_hash, char *out, size_t cap);

/** Read a 2xx register response. A token too long to store is refused. */
sota_register_result_t sota_protocol_parse_register(const char *resp, sota_registration_t *out);

/** The check response says that the device token it was sent with belongs
 *  to this device. False when absent, as from an older server. */
bool sota_protocol_device_token_confirmed(const char *resp);

/** The replacement for the device token in a check response, when the
 *  owner rotated it. False when there is none or it does not fit. */
bool sota_protocol_replacement_token(const char *resp, char *out, size_t cap);

/** One status event's body. reason NULL leaves it out. False when it does
 *  not fit. */
bool sota_protocol_status_body(const char *device_id, const char *deployment,
                               const char *event, uint32_t build, const char *reason,
                               char *out, size_t cap);

/**
 * Read a 2xx check response. offer->url and url_cap must be set; every
 * other member is overwritten. A signature that is not base64 of 64 bytes,
 * or names an algorithm other than ed25519, leaves has_signature false, so
 * the signed-firmware gate fails closed when keys are pinned. The same goes
 * for a manifest signature, and for a manifest_version other than 1.
 */
sota_check_result_t sota_protocol_parse_check(const char *resp, sota_offer_t *offer);

/** The server's "status" when no update is offered ("up_to_date", ...);
 *  false when absent. */
bool sota_protocol_check_status(const char *resp, char *out, size_t cap);

#ifdef __cplusplus
}
#endif

#endif /* SOTA_PROTOCOL_H */
