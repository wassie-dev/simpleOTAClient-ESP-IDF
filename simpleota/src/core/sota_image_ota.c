/**
 * sota_image_ota.c - sota_image.h on esp_ota_*.
 */

#include "sota_image.h"

#include <stdio.h>

#include "esp_ota_ops.h"
#include "sdkconfig.h"

static esp_ota_handle_t s_handle;
static const esp_partition_t *s_slot;

bool sota_image_begin(size_t expected, uint32_t *slot, uint32_t *running)
{
    const esp_partition_t *run = esp_ota_get_running_partition();
    const esp_partition_t *next = esp_ota_get_next_update_partition(NULL);
    if (!run || !next || expected > next->size) return false;
    /* Erase as the write goes. A size here would erase that much up front,
     * stalling the open download for seconds. */
    if (esp_ota_begin(next, OTA_WITH_SEQUENTIAL_WRITES, &s_handle) != ESP_OK) return false;
    s_slot = next;
    *slot = next->address;
    *running = run->address;
    return true;
}

/* esp_image_header_t, by its documented layout, which no ESP-IDF version
 * changes: the magic byte first, and the chip the image was built for in
 * bytes 12 and 13. esp_ota_end() checks both too, after the whole download. */
bool sota_image_accepts(const uint8_t *head, size_t len)
{
    if (len < 14) return true;
    return head[0] == 0xe9u &&
           (uint16_t)(head[12] | (uint16_t)head[13] << 8) == (uint16_t)CONFIG_IDF_FIRMWARE_CHIP_ID;
}

bool sota_image_write(const uint8_t *buf, size_t len)
{
    return esp_ota_write(s_handle, buf, len) == ESP_OK;
}

void sota_image_abort(void)
{
    esp_ota_abort(s_handle);
}

bool sota_image_close(char id[SOTA_IMAGE_ID_LEN + 1])
{
    id[0] = '\0';
    if (esp_ota_end(s_handle) != ESP_OK) return false;
    esp_app_desc_t desc;
    if (esp_ota_get_partition_description(s_slot, &desc) == ESP_OK) {
        for (size_t i = 0; i < SOTA_IMAGE_ID_LEN / 2; ++i) {
            snprintf(id + 2 * i, 3, "%02x", desc.app_elf_sha256[i]);
        }
    }
    return true;
}
