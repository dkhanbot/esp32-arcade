#include "esp_event.h"
#include "esp_littlefs.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "nvs_flash.h"

#include "dns_server.h"
#include "user_games.h"
#include "web_server.h"
#include "wifi_mgr.h"

static const char *TAG = "arcade";

static void mount_web_files(void)
{
    esp_vfs_littlefs_conf_t conf = {
        .base_path = "/www",
        .partition_label = "www",
        .format_if_mount_failed = false,
    };
    esp_err_t err = esp_vfs_littlefs_register(&conf);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Web files missing (%s). Flash with `idf.py flash`.", esp_err_to_name(err));
        return;
    }
    size_t total = 0, used = 0;
    esp_littlefs_info("www", &total, &used);
    ESP_LOGI(TAG, "Web files: %u KB used of %u KB", (unsigned)(used / 1024), (unsigned)(total / 1024));
}

void app_main(void)
{
    // Captive-portal redirects produce many malformed requests; keep the log readable.
    esp_log_level_set("httpd_uri", ESP_LOG_ERROR);
    esp_log_level_set("httpd_txrx", ESP_LOG_ERROR);
    esp_log_level_set("httpd_parse", ESP_LOG_ERROR);

    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        err = nvs_flash_init();
    }
    ESP_ERROR_CHECK(err);
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());

    mount_web_files();
    user_games_mount();
    wifi_mgr_start();
    web_server_start();

    // Answer every DNS lookup from hotspot clients with the board's IP, so phones show the
    // "sign in to network" page and any address typed on the hotspot reaches the games.
    dns_server_config_t dns = DNS_SERVER_CONFIG_SINGLE("*", "WIFI_AP_DEF");
    start_dns_server(&dns);
}
