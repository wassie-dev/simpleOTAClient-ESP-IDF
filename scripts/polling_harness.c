// Runs the polling example's app_main() on a simulated device that boots into a
// trial. Build with -DEXAMPLE="path/to/main.c" and run with "offer" or "idle",
// what the server answers. Exits 1 with a message when the app would lose a
// healthy update, keep one that never checked in, or not install the next one.

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <simpleota.h>

#define ESP_ERR_NVS_NO_FREE_PAGES 1
#define ESP_ERR_NVS_NEW_VERSION_FOUND 2
#define ESP_ERROR_CHECK(x) require((x) == ESP_OK, #x)
#define ESP_ERROR_CHECK_WITHOUT_ABORT(x) ((void)(x))
#define ESP_LOGI(tag, ...) ((void)(tag))
#define ESP_LOGW(tag, ...) ((void)(tag))
#define ESP_LOGE(tag, ...) ((void)(tag))
#define pdMS_TO_TICKS(ms) (ms)
#define CONFIG_EXAMPLE_SIMPLEOTA_TOKEN "soto_reg_test"

enum { DEFAULT_CONFIRM_TIMEOUT_S = 300, FAILED_CHECKS = 2, CHECKS = 10, REPORT_LIMIT_MS = 60000 };

static bool offering;
static uint64_t confirm_timeout_ms;
static uint64_t now_ms;
static bool trial = true;
static int checks;
static int applies;
static bool last_check_ok;
static uint64_t confirmed_at_ms;
static uint64_t reported_at_ms;

static void require(bool ok, const char *what) {
    if (ok) return;
    printf("FAIL: %s\n", what);
    exit(1);
}

static esp_err_t nvs_flash_init(void) { return ESP_OK; }
static esp_err_t nvs_flash_erase(void) { return ESP_OK; }
static esp_err_t example_wifi_connect(void) { return ESP_OK; }
static bool example_wifi_is_connected(void) { return true; }

esp_err_t simpleota_init(const simpleota_config_t *config) {
    uint32_t timeout_s = config->confirm_timeout_s;
    confirm_timeout_ms = (timeout_s ? timeout_s : DEFAULT_CONFIRM_TIMEOUT_S) * 1000ull;
    return ESP_OK;
}

esp_err_t simpleota_check(bool *update) {
    last_check_ok = ++checks > FAILED_CHECKS;
    *update = last_check_ok && offering;
    if (last_check_ok && !trial && !reported_at_ms) reported_at_ms = now_ms;
    return last_check_ok ? ESP_OK : ESP_FAIL;
}

esp_err_t simpleota_confirm(void) {
    if (!trial) return ESP_OK;
    require(last_check_ok, "the trial was confirmed without a successful check-in");
    trial = false;
    confirmed_at_ms = now_ms;
    return ESP_OK;
}

simpleota_result_t simpleota_apply(void) {
    require(!trial, "an update was applied during the trial");
    ++applies;
    return SIMPLEOTA_FLASH_FAIL;
}

bool simpleota_is_trial_boot(void) { return trial; }
uint32_t simpleota_current_build(void) { return 1; }
const char *simpleota_last_offered_version(void) { return ""; }

static void finish(void) {
    require(!trial, "the trial was never confirmed");
    require(!offering || applies > 0, "an offer was never applied after the trial");
    require(reported_at_ms - confirmed_at_ms < REPORT_LIMIT_MS,
            "the confirmed report waited a minute or more");
    exit(0);
}

static void vTaskDelay(uint32_t ms) {
    now_ms += ms;
    require(!trial || now_ms < confirm_timeout_ms, "a healthy trial missed the confirm timeout");
    if (checks >= CHECKS) finish();
}

#include EXAMPLE

int main(int argc, char **argv) {
    require(argc == 2, "usage: offer|idle");
    offering = strcmp(argv[1], "offer") == 0;
    app_main();
    return 1;
}
