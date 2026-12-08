#include "wifi_mgr.h"

#include <stdio.h>
#include <string.h>
#include <strings.h>

#include "esp_event.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "lwip/inet.h"
#include "mdns.h"
#include <ctype.h>
#include "nvs.h"

static const char *TAG = "wifi";

#define QUICK_RETRIES 3
#define SLOW_RETRY_US (60 * 1000 * 1000LL) // keep scanning rare: it makes hotspot clients stutter

static esp_netif_t *s_ap_netif;
static esp_netif_t *s_sta_netif;
static esp_timer_handle_t s_retry_timer;
static char s_ap_ssid[33];
static char s_default_ssid[33];
static esp_timer_handle_t s_rename_timer;
static char s_hostname[32];
static char s_ap_ip[16] = "192.168.4.1";
static char s_portal_url[40];
static char s_sta_ip[16];
static volatile bool s_home_configured;
static volatile bool s_home_connected;
static volatile int s_retries;
static volatile int s_last_reason;

static void try_connect(void)
{
    if (s_home_configured && !s_home_connected) {
        esp_wifi_connect();
    }
}

static void retry_timer_cb(void *arg)
{
    try_connect();
}

static void on_wifi_event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    switch (id) {
    case WIFI_EVENT_STA_START:
        try_connect();
        break;
    case WIFI_EVENT_STA_DISCONNECTED: {
        wifi_event_sta_disconnected_t *ev = data;
        s_home_connected = false;
        s_sta_ip[0] = '\0';
        s_last_reason = ev->reason;
        if (!s_home_configured) {
            break;
        }
        if (++s_retries <= QUICK_RETRIES) {
            ESP_LOGW(TAG, "Home Wi-Fi lost (reason %d), retry %d", ev->reason, s_retries);
            try_connect();
        } else {
            ESP_LOGW(TAG, "Home Wi-Fi unreachable (reason %d), retrying every minute", ev->reason);
            esp_timer_stop(s_retry_timer);
            esp_timer_start_once(s_retry_timer, SLOW_RETRY_US);
        }
        break;
    }
    case WIFI_EVENT_AP_STACONNECTED: {
        wifi_event_ap_staconnected_t *ev = data;
        ESP_LOGI(TAG, "Device " MACSTR " joined the hotspot", MAC2STR(ev->mac));
        break;
    }
    case WIFI_EVENT_AP_STADISCONNECTED: {
        wifi_event_ap_stadisconnected_t *ev = data;
        ESP_LOGI(TAG, "Device " MACSTR " left the hotspot", MAC2STR(ev->mac));
        break;
    }
    }
}

static void on_ip_event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *ev = data;
        snprintf(s_sta_ip, sizeof(s_sta_ip), IPSTR, IP2STR(&ev->ip_info.ip));
        s_home_connected = true;
        s_retries = 0;
        s_last_reason = 0;
        ESP_LOGI(TAG, "Joined home Wi-Fi: http://%s/ or http://%s.local/", s_sta_ip, s_hostname);
    }
}

static void start_mdns(void)
{
    if (mdns_init() != ESP_OK) {
        ESP_LOGW(TAG, "mDNS failed to start");
        return;
    }
    mdns_hostname_set(s_hostname);
    mdns_instance_name_set(s_ap_ssid);
    mdns_service_add(NULL, "_http", "_tcp", 80, NULL, 0);
}

#define NVS_NS "arcade"
#define NVS_KEY_AP_NAME "ap_name"

/* Hotspot name: a custom one saved from the settings page, else the build default. */
static void load_ap_name(const uint8_t *mac)
{
#if CONFIG_ARCADE_AP_SSID_SUFFIX
    snprintf(s_default_ssid, sizeof(s_default_ssid), "%.27s-%02X%02X", CONFIG_ARCADE_AP_SSID, mac[4], mac[5]);
#else
    strlcpy(s_default_ssid, CONFIG_ARCADE_AP_SSID, sizeof(s_default_ssid));
#endif
    strlcpy(s_ap_ssid, s_default_ssid, sizeof(s_ap_ssid));
    nvs_handle_t h;
    if (nvs_open(NVS_NS, NVS_READONLY, &h) == ESP_OK) {
        size_t len = sizeof(s_ap_ssid);
        if (nvs_get_str(h, NVS_KEY_AP_NAME, s_ap_ssid, &len) != ESP_OK || !s_ap_ssid[0]) {
            strlcpy(s_ap_ssid, s_default_ssid, sizeof(s_ap_ssid));
        }
        nvs_close(h);
    }
}

/* The .local name: the hotspot name made web-safe ("Dkhan's Arcade" -> dkhans-arcade), or
   arcade-xxxx (from the chip ID) while the board still has its default name. */
static void make_hostname(void)
{
    uint8_t mac[6];
    esp_read_mac(mac, ESP_MAC_WIFI_SOFTAP);
    char out[sizeof(s_hostname)];
    size_t n = 0;
    bool dash = false;
    if (strcmp(s_ap_ssid, s_default_ssid) != 0) {
        for (const unsigned char *p = (const unsigned char *)s_ap_ssid; *p && n < sizeof(out) - 1; p++) {
            if (*p == '\'') {
                continue; // Dkhan's -> dkhans
            }
            if (p[0] == 0xE2 && p[1] == 0x80 && p[2] == 0x99) {
                p += 2; // the curly apostrophe iPhones type
                continue;
            }
            if (isalnum(*p) && *p < 0x80) {
                if (dash && n) {
                    out[n++] = '-';
                    if (n == sizeof(out) - 1) {
                        break;
                    }
                }
                out[n++] = tolower(*p);
                dash = false;
            } else {
                dash = true; // spaces, punctuation, emoji: one dash between words
            }
        }
    }
    out[n] = '\0';
    if (n) {
        strlcpy(s_hostname, out, sizeof(s_hostname));
    } else {
        snprintf(s_hostname, sizeof(s_hostname), "arcade-%02x%02x", mac[4], mac[5]);
    }
}

static void apply_ap_name(void *arg)
{
    wifi_config_t ap = {0};
    esp_wifi_get_config(WIFI_IF_AP, &ap); // keep channel, password, client limit
    memset(ap.ap.ssid, 0, sizeof(ap.ap.ssid));
    ap.ap.ssid_len = strlen(s_ap_ssid);
    memcpy(ap.ap.ssid, s_ap_ssid, ap.ap.ssid_len);
    esp_wifi_set_config(WIFI_IF_AP, &ap);
    mdns_instance_name_set(s_ap_ssid);
    make_hostname();
    esp_netif_set_hostname(s_sta_netif, s_hostname); // router's device list: from the next join
    mdns_hostname_set(s_hostname);
    ESP_LOGI(TAG, "Hotspot renamed to \"%s\", home Wi-Fi name %s.local", s_ap_ssid, s_hostname);
}

esp_err_t wifi_mgr_set_hotspot_name(const char *name)
{
    size_t len = strlen(name);
    if (len > 32) {
        return ESP_ERR_INVALID_ARG;
    }
    nvs_handle_t h;
    esp_err_t err = nvs_open(NVS_NS, NVS_READWRITE, &h);
    if (err != ESP_OK) {
        return err;
    }
    err = len ? nvs_set_str(h, NVS_KEY_AP_NAME, name) : nvs_erase_key(h, NVS_KEY_AP_NAME);
    if (err == ESP_ERR_NVS_NOT_FOUND) {
        err = ESP_OK; // resetting a name that was never set
    }
    if (err == ESP_OK) {
        err = nvs_commit(h);
    }
    nvs_close(h);
    if (err != ESP_OK) {
        return err;
    }
    strlcpy(s_ap_ssid, len ? name : s_default_ssid, sizeof(s_ap_ssid));
    // Renaming drops every device off the hotspot, so let the HTTP reply get out first.
    esp_timer_stop(s_rename_timer);
    return esp_timer_start_once(s_rename_timer, 1000 * 1000);
}

void wifi_mgr_start(void)
{
    s_ap_netif = esp_netif_create_default_wifi_ap();
    s_sta_netif = esp_netif_create_default_wifi_sta();

    uint8_t mac[6];
    esp_read_mac(mac, ESP_MAC_WIFI_SOFTAP);
    load_ap_name(mac);
    make_hostname();
    esp_netif_set_hostname(s_sta_netif, s_hostname);

    esp_netif_ip_info_t ap_ip;
    if (esp_netif_get_ip_info(s_ap_netif, &ap_ip) == ESP_OK) {
        snprintf(s_ap_ip, sizeof(s_ap_ip), IPSTR, IP2STR(&ap_ip.ip));
    }
    snprintf(s_portal_url, sizeof(s_portal_url), "http://%s/", s_ap_ip);

    const esp_timer_create_args_t timer_args = {.callback = retry_timer_cb, .name = "wifi_retry"};
    ESP_ERROR_CHECK(esp_timer_create(&timer_args, &s_retry_timer));
    const esp_timer_create_args_t rename_args = {.callback = apply_ap_name, .name = "ap_rename"};
    ESP_ERROR_CHECK(esp_timer_create(&rename_args, &s_rename_timer));

    wifi_init_config_t init = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&init));
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_wifi_event, NULL));
    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_ip_event, NULL));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_APSTA));

    wifi_config_t ap = {
        .ap = {
            .ssid_len = strlen(s_ap_ssid),
            .channel = 1,
            .max_connection = CONFIG_ARCADE_AP_MAX_CLIENTS,
            .authmode = WIFI_AUTH_OPEN,
        },
    };
    memcpy(ap.ap.ssid, s_ap_ssid, ap.ap.ssid_len);
    if (strlen(CONFIG_ARCADE_AP_PASSWORD) >= 8) {
        strlcpy((char *)ap.ap.password, CONFIG_ARCADE_AP_PASSWORD, sizeof(ap.ap.password));
        ap.ap.authmode = WIFI_AUTH_WPA2_PSK;
    }
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_AP, &ap));

    // Home Wi-Fi credentials persist in the Wi-Fi driver's own NVS storage.
    wifi_config_t sta = {0};
    esp_wifi_get_config(WIFI_IF_STA, &sta);
    s_home_configured = sta.sta.ssid[0] != '\0';

    ESP_ERROR_CHECK(esp_wifi_start());
    start_mdns();

    ESP_LOGI(TAG, "Hotspot \"%s\" up: %s", s_ap_ssid, s_portal_url);
    if (s_home_configured) {
        ESP_LOGI(TAG, "Joining home Wi-Fi \"%s\"", (char *)sta.sta.ssid);
    }
}

esp_err_t wifi_mgr_set_home(const char *ssid, const char *password)
{
    size_t ssid_len = strlen(ssid), pass_len = strlen(password);
    if (ssid_len == 0 || ssid_len > 32 || pass_len > 63 || (pass_len > 0 && pass_len < 8)) {
        return ESP_ERR_INVALID_ARG;
    }
    wifi_config_t sta = {0};
    memcpy(sta.sta.ssid, ssid, ssid_len);
    memcpy(sta.sta.password, password, pass_len);
    sta.sta.threshold.authmode = pass_len ? WIFI_AUTH_WPA_PSK : WIFI_AUTH_OPEN;

    esp_timer_stop(s_retry_timer);
    s_home_configured = false; // so the disconnect below doesn't trigger a retry on the old network
    esp_wifi_disconnect();
    esp_err_t err = esp_wifi_set_config(WIFI_IF_STA, &sta);
    if (err != ESP_OK) {
        return err;
    }
    s_retries = 0;
    s_last_reason = 0;
    s_home_configured = true;
    s_home_connected = false;
    ESP_LOGI(TAG, "Joining home Wi-Fi \"%s\"", ssid);
    return esp_wifi_connect();
}

void wifi_mgr_forget_home(void)
{
    esp_timer_stop(s_retry_timer);
    s_home_configured = false;
    esp_wifi_disconnect();
    wifi_config_t empty = {0};
    esp_wifi_set_config(WIFI_IF_STA, &empty);
    ESP_LOGI(TAG, "Forgot home Wi-Fi");
}

static const char *reason_text(int reason)
{
    switch (reason) {
    case 0:
        return "";
    case WIFI_REASON_NO_AP_FOUND:
        return "Network not found";
    case WIFI_REASON_AUTH_FAIL:
    case WIFI_REASON_4WAY_HANDSHAKE_TIMEOUT:
    case WIFI_REASON_HANDSHAKE_TIMEOUT:
        return "Wrong password?";
    default:
        return "Could not connect";
    }
}

cJSON *wifi_mgr_status_json(void)
{
    wifi_config_t sta = {0};
    esp_wifi_get_config(WIFI_IF_STA, &sta);
    char ssid[33] = {0};
    memcpy(ssid, sta.sta.ssid, 32);

    cJSON *j = cJSON_CreateObject();
    cJSON_AddStringToObject(j, "hotspot", s_ap_ssid);
    cJSON_AddStringToObject(j, "hotspotDefault", s_default_ssid);
    cJSON_AddStringToObject(j, "hotspotUrl", s_portal_url);
    cJSON_AddStringToObject(j, "hostname", s_hostname);
    cJSON_AddStringToObject(j, "homeSsid", s_home_configured ? ssid : "");
    cJSON_AddBoolToObject(j, "homeConnected", s_home_connected);
    cJSON_AddStringToObject(j, "homeIp", s_home_connected ? s_sta_ip : "");
    cJSON_AddStringToObject(j, "homeError", s_home_connected ? "" : reason_text(s_last_reason));
    return j;
}

cJSON *wifi_mgr_scan_json(void)
{
    cJSON *list = cJSON_CreateArray();
    if (esp_wifi_scan_start(NULL, true) != ESP_OK) {
        return list;
    }
    uint16_t n = 20;
    wifi_ap_record_t *recs = calloc(n, sizeof(*recs));
    if (!recs) {
        esp_wifi_clear_ap_list();
        return list;
    }
    esp_wifi_scan_get_ap_records(&n, recs);
    for (int i = 0; i < n; i++) {
        const char *name = (const char *)recs[i].ssid;
        if (!name[0] || strcmp(name, s_ap_ssid) == 0) {
            continue;
        }
        bool dup = false; // routers often broadcast the same name on several radios
        for (int k = 0; k < i && !dup; k++) {
            dup = strcmp(name, (const char *)recs[k].ssid) == 0;
        }
        if (dup) {
            continue;
        }
        cJSON *ap = cJSON_CreateObject();
        cJSON_AddStringToObject(ap, "ssid", name);
        cJSON_AddNumberToObject(ap, "rssi", recs[i].rssi);
        cJSON_AddBoolToObject(ap, "secure", recs[i].authmode != WIFI_AUTH_OPEN);
        cJSON_AddItemToArray(list, ap);
    }
    free(recs);
    return list;
}

bool wifi_mgr_is_own_host(const char *host)
{
    char local[40];
    snprintf(local, sizeof(local), "%s.local", s_hostname);
    return strcasecmp(host, s_ap_ip) == 0 || strcasecmp(host, s_hostname) == 0 ||
           strcasecmp(host, local) == 0 || (s_sta_ip[0] && strcmp(host, s_sta_ip) == 0);
}

const char *wifi_mgr_portal_url(void)
{
    return s_portal_url;
}
