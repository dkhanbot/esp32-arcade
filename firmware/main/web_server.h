#pragma once
#include <stdbool.h>
#include "cJSON.h"
#include "esp_http_server.h"

/* Serves the web games from the /www LittleFS mount plus the small Wi-Fi setup API. */
void web_server_start(void);

/* Streams a file from flash. `path` (the requested name) picks the Content-Type. */
esp_err_t web_send_file(httpd_req_t *req, const char *file, const char *path, bool gzipped);

/* Sends `json` and frees it. */
esp_err_t web_send_json(httpd_req_t *req, cJSON *json);
