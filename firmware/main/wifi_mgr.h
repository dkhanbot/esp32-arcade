#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"
#include "cJSON.h"

/* Starts the board's own hotspot, and also joins home Wi-Fi if credentials were saved. */
void wifi_mgr_start(void);

/* Saves home Wi-Fi credentials (kept across reboots) and starts connecting. */
esp_err_t wifi_mgr_set_home(const char *ssid, const char *password);

/* Renames the hotspot (saved across reboots); "" restores the default name. Devices on the
 * hotspot are dropped about a second later and must join the new name. */
esp_err_t wifi_mgr_set_hotspot_name(const char *name);

/* Forgets the home Wi-Fi network. The hotspot stays on. */
void wifi_mgr_forget_home(void);

/* Status as JSON: hotspot name, hostname, home Wi-Fi state and IP. Caller frees. */
cJSON *wifi_mgr_status_json(void);

/* Blocking scan for nearby networks (2-3 s). Caller frees. */
cJSON *wifi_mgr_scan_json(void);

/* True if `host` (from an HTTP Host header, port stripped) names this board. */
bool wifi_mgr_is_own_host(const char *host);

/* "http://192.168.4.1/", the hotspot's own address. */
const char *wifi_mgr_portal_url(void);

/* Sign-in pop-up bookkeeping, by client IPv4 address (network byte order). A phone counts as
 * signed in once its pop-up has shown the "Connected" page; leaving the hotspot clears that. */
void wifi_mgr_mark_signed_in(uint32_t ip);
bool wifi_mgr_is_signed_in(uint32_t ip);
