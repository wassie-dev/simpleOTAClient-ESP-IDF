/**
 * sota_token.c - see header.
 */

#include "sota_token.h"

#include <stdlib.h>
#include <string.h>

#include "sota_engine_priv.h"
#include "sota_protocol.h"
#include "sota_sha256.h"
#include "sota_sys.h"

#define REGISTER_BODY_CAP 1024u

bool sota_token_ok(const char *token)
{
    if (!token || !token[0]) return false;
    for (; *token; ++token) {
        unsigned char c = (unsigned char)*token;
        if (c < 0x20u || c == 0x7fu) return false;
    }
    return true;
}

static bool has_prefix(const char *token, const char *prefix)
{
    return strncmp(token, prefix, strlen(prefix)) == 0;
}

static bool registers(const sota_engine_t *e)
{
    return has_prefix(e->cfg.token, SOTA_REGISTRATION_TOKEN_PREFIX);
}

static void hash_token(const char *token, char out[SOTA_HASH_HEX_LEN + 1])
{
    static const char digits[] = "0123456789abcdef";
    uint8_t digest[32];
    sota_sha256_ctx ctx;
    sota_sha256_init(&ctx);
    sota_sha256_update(&ctx, (const uint8_t *)token, strlen(token));
    sota_sha256_final(&ctx, digest);
    for (size_t i = 0; i < sizeof(digest); ++i) {
        out[2 * i] = digits[digest[i] >> 4];
        out[2 * i + 1] = digits[digest[i] & 0x0fu];
    }
    out[SOTA_HASH_HEX_LEN] = '\0';
}

static bool compiled_token_changed(const sota_engine_t *e)
{
    char compiled[SOTA_HASH_HEX_LEN + 1];
    hash_token(e->cfg.token, compiled);
    return strcmp(compiled, e->tokens.source) != 0;
}

bool sota_token_stored(const sota_engine_t *e)
{
    return e->tokens.device[0] != '\0';
}

const char *sota_token_bearer(const sota_engine_t *e)
{
    if (sota_token_stored(e)) return e->tokens.device;
    return e->cfg.token[0] && !registers(e) ? e->cfg.token : NULL;
}

static void set_source(sota_engine_t *e, const char *source)
{
    if (sota_state_set_token_source(source)) {
        memmove(e->tokens.source, source, strlen(source) + 1);
    } else {
        SOTA_LOGW("token source not saved");
    }
}

/* A token that did not reach storage is not used: the server would count
 * it as taken, and the next boot would have none. */
static bool store_token(sota_engine_t *e, const char *token, const char *source)
{
    if (!sota_state_save_device_token(token)) {
        SOTA_LOGE("device token not saved");
        return false;
    }
    sota_copy_field(e->tokens.device, sizeof(e->tokens.device), token);
    e->token_undropped = false;
    e->token_rejected = false;
    set_source(e, source);
    return true;
}

static void set_source_to_compiled(sota_engine_t *e)
{
    char source[SOTA_HASH_HEX_LEN + 1];
    hash_token(e->cfg.token, source);
    set_source(e, source);
}

/* The token came with the compiled-in one. */
static bool store_from_compiled(sota_engine_t *e, const char *token)
{
    char source[SOTA_HASH_HEX_LEN + 1];
    hash_token(e->cfg.token, source);
    return store_token(e, token, source);
}

void sota_token_load(sota_engine_t *e, const char *image_id)
{
    sota_state_load_tokens(&e->tokens);
    bool new_image = image_id[0] && strcmp(image_id, e->st.image_id) != 0;
    e->token_unsettled = e->tokens.unreadable ||
                         (sota_token_stored(e) && new_image && e->st.origin_unreadable);
    if (!e->token_unsettled) return;
    SOTA_LOGW("storage cannot be read; not using a stored token");
    memset(&e->tokens, 0, sizeof(e->tokens));
}

bool sota_token_image_flashed(sota_engine_t *e)
{
    /* An image without a token names no project to move to. */
    if (!sota_token_stored(e) || !e->cfg.token[0] || !compiled_token_changed(e)) return true;
    SOTA_LOGW("flashed with another token; dropping the stored one");
    memset(&e->tokens, 0, sizeof(e->tokens));
    e->token_undropped = true;
    return sota_token_finish_drop(e);
}

bool sota_token_finish_drop(sota_engine_t *e)
{
    if (e->token_undropped) e->token_undropped = !sota_state_drop_device_token();
    return !e->token_undropped;
}

bool sota_register_allowed(const sota_engine_t *e)
{
    return registers(e) && !e->token_unsettled &&
           !(e->register_held &&
             sota_sys_now_ms() - e->register_answered_ms < SOTA_REGISTER_HOLD_MS);
}

bool sota_register_due(const sota_engine_t *e)
{
    if (!sota_register_allowed(e)) return false;
    return !sota_token_stored(e) || (!e->in_trial && compiled_token_changed(e));
}

/* True when a new token is stored. */
static bool take_answer(sota_engine_t *e, const char *resp)
{
    sota_registration_t answer;
    switch (sota_protocol_parse_register(resp, &answer)) {
    case SOTA_REGISTER_TOKEN:
        if (!sota_token_ok(answer.device_token) || !store_from_compiled(e, answer.device_token)) {
            return false;
        }
        SOTA_LOGI("registered");
        return true;
    case SOTA_REGISTER_KEEP:
        if (sota_token_stored(e)) {
            set_source_to_compiled(e);
            SOTA_LOGI("registered; the stored token stays");
        }
        return false;
    case SOTA_REGISTER_WAITING:
        e->approval_pending = true;
        SOTA_LOGW("not registered (%s)", answer.status);
        return false;
    case SOTA_REGISTER_REFUSED:
        SOTA_LOGW("not registered (%s)", answer.status[0] ? answer.status : "no status");
        return false;
    }
    return false;
}

int sota_register(sota_engine_t *e, char *resp, size_t cap, uint32_t *retry_after_s)
{
    char current[SOTA_HASH_HEX_LEN + 1] = "";
    if (sota_token_stored(e)) hash_token(e->tokens.device, current);

    char *body = (char *)malloc(REGISTER_BODY_CAP);
    int status = -1;
    if (body && sota_protocol_register_body(&e->cfg.device, e->in_trial, current, body,
                                            REGISTER_BODY_CAP)) {
        status = sota_engine_post(e, e->cfg.token, SOTA_PATH_REGISTER, body, resp, cap,
                                  retry_after_s);
    }
    bool ok = status >= 200 && status < 300;
    if (!ok) SOTA_LOGW("registration failed (HTTP %d)", status);
    e->approval_pending = false;
    bool got_token = ok && take_answer(e, resp);
    e->register_held = !got_token && !sota_http_transient(status);
    e->register_answered_ms = sota_sys_now_ms();
    free(body);
    return status;
}

/* The stored token has no source it can be told by: none was saved with
 * it, or it is the compiled-in one itself. A registration token gets its
 * source from registering. */
static bool source_missing(const sota_engine_t *e)
{
    if (!sota_token_stored(e) || !e->cfg.token[0] || registers(e)) return false;
    return !e->tokens.source[0] ||
           (strcmp(e->tokens.device, e->cfg.token) == 0 && compiled_token_changed(e));
}

void sota_token_check_answered(sota_engine_t *e, const char *resp)
{
    bool compiled = !sota_token_stored(e) && has_prefix(e->cfg.token, SOTA_DEVICE_TOKEN_PREFIX);
    /* A trial may still roll back to an image with another token. */
    if (e->in_trial || e->token_unsettled || (!compiled && !sota_token_stored(e))) return;
    if (source_missing(e)) set_source_to_compiled(e);

    char next[SOTA_DEVICE_TOKEN_MAX + 1];
    if (sota_protocol_replacement_token(resp, next, sizeof(next)) && sota_token_ok(next)) {
        /* The server repeats it until a check-in uses it. */
        if (strcmp(next, e->tokens.device) == 0) return;
        if (compiled ? store_from_compiled(e, next) : store_token(e, next, e->tokens.source)) {
            SOTA_LOGI("device token replaced");
        }
    } else if (compiled && sota_protocol_device_token_confirmed(resp) &&
               store_from_compiled(e, e->cfg.token)) {
        SOTA_LOGI("the compiled-in device token is stored");
    }
}
