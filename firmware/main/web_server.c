#include "web_server.h"

#include <stdio.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>

#include "cJSON.h"
#include "esp_http_server.h"
#include "esp_log.h"
#include "lwip/sockets.h"
#include "user_games.h"
#include "wifi_mgr.h"

static const char *TAG = "web";

#define WWW_ROOT "/www"
#define CHUNK_SIZE 4096

static const struct {
    const char *ext;
    const char *type;
} k_types[] = {
    {".html", "text/html; charset=utf-8"},
    {".js", "text/javascript"},
    {".css", "text/css"},
    {".json", "application/json"},
    {".webmanifest", "application/manifest+json"},
    {".svg", "image/svg+xml"},
    {".png", "image/png"},
    {".jpg", "image/jpeg"},
    {".gif", "image/gif"},
    {".ico", "image/x-icon"},
    {".wasm", "application/wasm"},
    {".mp3", "audio/mpeg"},
    {".ogg", "audio/ogg"},
    {".wav", "audio/wav"},
    {".txt", "text/plain; charset=utf-8"},
};

static const char *content_type(const char *path)
{
    const char *dot = strrchr(path, '.');
    if (dot) {
        for (size_t i = 0; i < sizeof(k_types) / sizeof(k_types[0]); i++) {
            if (strcasecmp(dot, k_types[i].ext) == 0) {
                return k_types[i].type;
            }
        }
    }
    return "application/octet-stream"; // game ROMs (.a26, .bin) and anything else
}

static esp_err_t redirect(httpd_req_t *req, const char *location)
{
    httpd_resp_set_status(req, "302 Found");
    httpd_resp_set_hdr(req, "Location", location);
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    // iOS only treats this as a captive portal if the redirect has a body.
    return httpd_resp_sendstr(req, "Redirecting to the arcade");
}

/* Requests for other sites (phones probing for internet) get sent to the arcade's home page. */
static bool is_foreign_host(httpd_req_t *req)
{
    char host[64];
    if (httpd_req_get_hdr_value_str(req, "Host", host, sizeof(host)) != ESP_OK) {
        return false;
    }
    char *colon = strchr(host, ':');
    if (colon) {
        *colon = '\0';
    }
    return !wifi_mgr_is_own_host(host);
}

/* `file` is what's on flash; `path` is the name the browser asked for (no .gz). */
esp_err_t web_send_file(httpd_req_t *req, const char *file, const char *path, bool gzipped)
{
    FILE *f = fopen(file, "rb");
    if (!f) {
        return httpd_resp_send_500(req);
    }
    httpd_resp_set_type(req, content_type(path));
    if (gzipped) {
        httpd_resp_set_hdr(req, "Content-Encoding", "gzip");
    }
    bool is_html = strstr(path, ".html") != NULL;
    httpd_resp_set_hdr(req, "Cache-Control", is_html ? "no-cache" : "max-age=600");

    char *buf = malloc(CHUNK_SIZE);
    if (!buf) {
        fclose(f);
        return httpd_resp_send_500(req);
    }
    esp_err_t err = ESP_OK;
    size_t n;
    while ((n = fread(buf, 1, CHUNK_SIZE, f)) > 0) {
        if ((err = httpd_resp_send_chunk(req, buf, n)) != ESP_OK) {
            break; // browser went away
        }
    }
    free(buf);
    fclose(f);
    if (err == ESP_OK) {
        err = httpd_resp_send_chunk(req, NULL, 0);
    }
    return err;
}

/* Phones and computers check for internet right after joining. Before a phone has seen the
 * "Connected" page, those checks are redirected to it, which opens the sign-in pop-up as a "you're
 * on the arcade's Wi-Fi" confirmation. After that, answer them the way the real servers do: the
 * pop-up's button becomes Done, and the phone stops re-opening the pop-up from Wi-Fi settings and
 * Safari. Returns false for anything that isn't such a check. */
static bool answer_connectivity_check(httpd_req_t *req, esp_err_t *err)
{
    char host[64] = "";
    httpd_req_get_hdr_value_str(req, "Host", host, sizeof(host));
    const char *uri = req->uri;
    if (strstr(uri, "generate_204") || strstr(uri, "gen_204")) {          // Android, Chrome
        httpd_resp_set_status(req, "204 No Content");
        *err = httpd_resp_send(req, NULL, 0);
    } else if (strcasestr(host, "apple")) {                                  // iPhone, iPad, Mac
        *err = httpd_resp_sendstr(req, "<HTML><HEAD><TITLE>Success</TITLE></HEAD><BODY>Success</BODY></HTML>");
    } else if (strstr(uri, "connecttest.txt")) {                             // Windows
        *err = httpd_resp_sendstr(req, "Microsoft Connect Test");
    } else if (strstr(uri, "ncsi.txt")) {                                    // older Windows
        *err = httpd_resp_sendstr(req, "Microsoft NCSI");
    } else if (strcasestr(host, "detectportal.firefox.com")) {               // Firefox
        *err = httpd_resp_sendstr(req, "success\n");
    } else {
        return false;
    }
    return true;
}

/* The requesting device's IPv4 address (network byte order), or 0. */
static uint32_t client_ip(httpd_req_t *req)
{
    struct sockaddr_storage a;
    socklen_t n = sizeof(a);
    if (getpeername(httpd_req_to_sockfd(req), (struct sockaddr *)&a, &n) != 0) {
        return 0;
    }
    if (a.ss_family == AF_INET) {
        return ((struct sockaddr_in *)&a)->sin_addr.s_addr;
    }
    if (a.ss_family == AF_INET6) { // IPv4-mapped address
        return ((struct sockaddr_in6 *)&a)->sin6_addr.un.u32_addr[3];
    }
    return 0;
}

static esp_err_t file_get_handler(httpd_req_t *req)
{
    if (is_foreign_host(req)) {
        if (!wifi_mgr_is_signed_in(client_ip(req))) {
            char loc[64];
            snprintf(loc, sizeof(loc), "%sconnected.html", wifi_mgr_portal_url());
            return redirect(req, loc);
        }
        esp_err_t err;
        if (answer_connectivity_check(req, &err)) {
            return err;
        }
        return redirect(req, wifi_mgr_portal_url()); // any other site typed in a browser: the arcade
    }
    if (strcmp(req->uri, "/connected.html") == 0) {
        // Only a real page view counts (iOS also fetches it in the background, without "Mozilla/").
        char ua[16] = "";
        httpd_req_get_hdr_value_str(req, "User-Agent", ua, sizeof(ua));
        if (strncmp(ua, "Mozilla/", 8) == 0) {
            wifi_mgr_mark_signed_in(client_ip(req));
        }
    }

    char uri[200];
    strlcpy(uri, req->uri, sizeof(uri));
    char *query = strpbrk(uri, "?#");
    if (query) {
        *query = '\0';
    }
    if (strstr(uri, "..")) {
        return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "Bad path");
    }

    char path[256];
    size_t len = strlen(uri);
    snprintf(path, sizeof(path), WWW_ROOT "%s%s", uri, uri[len - 1] == '/' ? "index.html" : "");

    // Text files are stored pre-gzipped (see tools/pack_web.py); every browser accepts gzip.
    char gz[260];
    snprintf(gz, sizeof(gz), "%s.gz", path);
    struct stat st;
    if (stat(gz, &st) == 0) {
        return web_send_file(req, gz, path, true);
    }
    if (stat(path, &st) == 0) {
        if (S_ISDIR(st.st_mode)) {
            char loc[210];
            snprintf(loc, sizeof(loc), "%s/", uri);
            return redirect(req, loc);
        }
        return web_send_file(req, path, path, false);
    }
    // A real 404 (not a redirect) so scripts like EmulatorJS can tell a file is missing.
    ESP_LOGD(TAG, "404 %s", uri);
    return httpd_resp_send_err(req, HTTPD_404_NOT_FOUND, "Not found");
}

esp_err_t web_send_json(httpd_req_t *req, cJSON *json)
{
    char *text = cJSON_PrintUnformatted(json);
    cJSON_Delete(json);
    if (!text) {
        return httpd_resp_send_500(req);
    }
    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    esp_err_t err = httpd_resp_sendstr(req, text);
    free(text);
    return err;
}

static esp_err_t send_ok(httpd_req_t *req, bool ok, const char *error)
{
    cJSON *j = cJSON_CreateObject();
    cJSON_AddBoolToObject(j, "ok", ok);
    if (error) {
        cJSON_AddStringToObject(j, "error", error);
    }
    return web_send_json(req, j);
}

static esp_err_t status_handler(httpd_req_t *req)
{
    return web_send_json(req, wifi_mgr_status_json());
}

static esp_err_t scan_handler(httpd_req_t *req)
{
    return web_send_json(req, wifi_mgr_scan_json());
}

/* Reads a small JSON request body. Returns NULL (and replies) if it's missing or too big. */
static cJSON *read_json(httpd_req_t *req)
{
    char body[256];
    if (req->content_len <= 0 || req->content_len >= sizeof(body)) {
        send_ok(req, false, "Bad request");
        return NULL;
    }
    int got = 0;
    while (got < req->content_len) {
        int r = httpd_req_recv(req, body + got, req->content_len - got);
        if (r <= 0) {
            send_ok(req, false, "Bad request");
            return NULL;
        }
        got += r;
    }
    body[got] = '\0';
    cJSON *j = cJSON_Parse(body);
    if (!j) {
        send_ok(req, false, "Bad request");
    }
    return j;
}

static esp_err_t set_hotspot_handler(httpd_req_t *req)
{
    cJSON *j = read_json(req);
    if (!j) {
        return ESP_OK;
    }
    const char *name = cJSON_GetStringValue(cJSON_GetObjectItem(j, "name"));
    esp_err_t err = name ? wifi_mgr_set_hotspot_name(name) : ESP_ERR_INVALID_ARG;
    cJSON_Delete(j);
    if (err == ESP_ERR_INVALID_ARG) {
        return send_ok(req, false, "Names can be up to 32 characters (emoji count as 4)");
    }
    return send_ok(req, err == ESP_OK, err == ESP_OK ? NULL : esp_err_to_name(err));
}

static esp_err_t set_wifi_handler(httpd_req_t *req)
{
    cJSON *j = read_json(req);
    if (!j) {
        return ESP_OK;
    }
    const char *ssid = cJSON_GetStringValue(cJSON_GetObjectItem(j, "ssid"));
    const char *pass = cJSON_GetStringValue(cJSON_GetObjectItem(j, "password"));
    esp_err_t err = ssid ? wifi_mgr_set_home(ssid, pass ? pass : "") : ESP_ERR_INVALID_ARG;
    cJSON_Delete(j);
    if (err == ESP_ERR_INVALID_ARG) {
        return send_ok(req, false, "Check the network name, and use a password of 8+ characters");
    }
    return send_ok(req, err == ESP_OK, err == ESP_OK ? NULL : esp_err_to_name(err));
}

static esp_err_t forget_wifi_handler(httpd_req_t *req)
{
    wifi_mgr_forget_home();
    return send_ok(req, true, NULL);
}

void web_server_start(void)
{
    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.uri_match_fn = httpd_uri_match_wildcard;
    config.max_open_sockets = 13; // LWIP_MAX_SOCKETS (16) minus 3 used internally
    config.lru_purge_enable = true;
    config.stack_size = 8192;
    config.max_uri_handlers = 16;

    httpd_handle_t server = NULL;
    if (httpd_start(&server, &config) != ESP_OK) {
        ESP_LOGE(TAG, "Web server failed to start");
        return;
    }
    const httpd_uri_t routes[] = {
        {.uri = "/api/status", .method = HTTP_GET, .handler = status_handler},
        {.uri = "/api/scan", .method = HTTP_GET, .handler = scan_handler},
        {.uri = "/api/wifi", .method = HTTP_POST, .handler = set_wifi_handler},
        {.uri = "/api/forget", .method = HTTP_POST, .handler = forget_wifi_handler},
        {.uri = "/api/hotspot", .method = HTTP_POST, .handler = set_hotspot_handler},
        {.uri = "/*", .method = HTTP_GET, .handler = file_get_handler}, // must be last
    };
    for (size_t i = 0; i < sizeof(routes) / sizeof(routes[0]) - 1; i++) {
        httpd_register_uri_handler(server, &routes[i]);
    }
    user_games_register(server);
    httpd_register_uri_handler(server, &routes[sizeof(routes) / sizeof(routes[0]) - 1]); // "/*" last
    ESP_LOGI(TAG, "Web server running");
}
