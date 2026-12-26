/**
 * sota_kv_nvs.c - sota_kv.h on ESP32 NVS, namespace "simpleota".
 *
 * Uses only the NVS API that ESP-IDF 4.4 to 6 and Arduino-ESP32 2.x and 3.x
 * all have. NVS must be initialised (nvs_flash_init()) before the first call.
 * Every call opens and closes its own handle, so nothing is held between
 * calls and a call from any task is safe.
 */

#include "sota_kv.h"

#include "nvs.h"

#define SOTA_KV_NAMESPACE "simpleota"

static bool open_to_write(nvs_handle_t *h)
{
    return nvs_open(SOTA_KV_NAMESPACE, NVS_READWRITE, h) == ESP_OK;
}

/* Close after a write; true when the write and its commit both succeeded. */
static bool finish_write(nvs_handle_t h, esp_err_t err)
{
    if (err == ESP_OK) err = nvs_commit(h);
    nvs_close(h);
    return err == ESP_OK;
}

static sota_kv_read_t read_result(esp_err_t err)
{
    if (err == ESP_OK) return SOTA_KV_FOUND;
    return err == ESP_ERR_NVS_NOT_FOUND || err == ESP_ERR_NVS_TYPE_MISMATCH ? SOTA_KV_MISSING
                                                                            : SOTA_KV_UNREADABLE;
}

sota_kv_read_t sota_kv_get_u8(const char *key, uint8_t *out)
{
    nvs_handle_t h;
    esp_err_t err = nvs_open(SOTA_KV_NAMESPACE, NVS_READONLY, &h);
    if (err != ESP_OK) return read_result(err);
    uint8_t v = 0;
    err = nvs_get_u8(h, key, &v);
    nvs_close(h);
    if (err == ESP_OK) *out = v;
    return read_result(err);
}

sota_kv_read_t sota_kv_get_u32(const char *key, uint32_t *out)
{
    nvs_handle_t h;
    esp_err_t err = nvs_open(SOTA_KV_NAMESPACE, NVS_READONLY, &h);
    if (err != ESP_OK) return read_result(err);
    uint32_t v = 0;
    err = nvs_get_u32(h, key, &v);
    nvs_close(h);
    if (err == ESP_OK) *out = v;
    return read_result(err);
}

sota_kv_read_t sota_kv_get_str(const char *key, char *out, size_t cap)
{
    nvs_handle_t h;
    esp_err_t err = nvs_open(SOTA_KV_NAMESPACE, NVS_READONLY, &h);
    if (err != ESP_OK) return read_result(err);
    size_t len = 0;
    err = nvs_get_str(h, key, NULL, &len);
    bool fits = len <= cap;
    if (err == ESP_OK && fits) err = nvs_get_str(h, key, out, &len);
    nvs_close(h);
    return fits ? read_result(err) : SOTA_KV_MISSING;
}

sota_kv_read_t sota_kv_get_blob(const char *key, void *out, size_t len)
{
    nvs_handle_t h;
    esp_err_t err = nvs_open(SOTA_KV_NAMESPACE, NVS_READONLY, &h);
    if (err != ESP_OK) return read_result(err);
    size_t stored = 0;
    err = nvs_get_blob(h, key, NULL, &stored);
    bool fits = err != ESP_OK || stored == len;
    if (err == ESP_OK && fits) err = nvs_get_blob(h, key, out, &stored);
    nvs_close(h);
    return fits ? read_result(err) : SOTA_KV_MISSING;
}

bool sota_kv_set_u8(const char *key, uint8_t value)
{
    nvs_handle_t h;
    return open_to_write(&h) && finish_write(h, nvs_set_u8(h, key, value));
}

bool sota_kv_set_u32(const char *key, uint32_t value)
{
    nvs_handle_t h;
    return open_to_write(&h) && finish_write(h, nvs_set_u32(h, key, value));
}

bool sota_kv_set_str(const char *key, const char *value)
{
    nvs_handle_t h;
    return open_to_write(&h) && finish_write(h, nvs_set_str(h, key, value));
}

bool sota_kv_set_blob(const char *key, const void *value, size_t len)
{
    nvs_handle_t h;
    return open_to_write(&h) && finish_write(h, nvs_set_blob(h, key, value, len));
}

bool sota_kv_erase(const char *key)
{
    nvs_handle_t h;
    if (!open_to_write(&h)) return false;
    esp_err_t err = nvs_erase_key(h, key);
    return finish_write(h, err == ESP_ERR_NVS_NOT_FOUND ? ESP_OK : err);
}
