#include "user_games.h"

#include <ctype.h>
#include <dirent.h>
#include <stdio.h>
#include <string.h>
#include <strings.h>
#include <sys/param.h>
#include <sys/stat.h>
#include <unistd.h>

#include "cJSON.h"
#include "esp_littlefs.h"
#include "esp_log.h"
#include "web_server.h"

static const char *TAG = "games";

#define GAMES_ROOT "/games"
#define GAMES_LABEL "games"
#define URL_PREFIX "/user-games/"
#define MAX_GAME_BYTES (1024 * 1024)
#define RESERVE_BYTES (32 * 1024) // LittleFS needs some free blocks to keep working
#define MAX_NAME 56               // LittleFS allows 64; leave room for ".part"
#define CHUNK 4096

static const struct {
    const char *system;
    const char *exts[3];
} k_systems[] = {
    {"nes", {".nes", ".zip", NULL}},
    {"atari2600", {".a26", ".bin", ".zip"}},
};
#define NUM_SYSTEMS (sizeof(k_systems) / sizeof(k_systems[0]))

static bool s_mounted;

static int system_index(const char *name)
{
    for (int i = 0; i < NUM_SYSTEMS; i++) {
        if (strcmp(name, k_systems[i].system) == 0) {
            return i;
        }
    }
    return -1;
}

/* The web page turns names into [A-Za-z0-9._-] before sending, so anything else is rejected. */
static bool valid_file_name(int sys, const char *name)
{
    size_t len = strlen(name);
    if (len == 0 || len > MAX_NAME || name[0] == '.') {
        return false;
    }
    for (const char *p = name; *p; p++) {
        if (!isalnum((unsigned char)*p) && *p != '.' && *p != '_' && *p != '-') {
            return false;
        }
    }
    const char *dot = strrchr(name, '.');
    for (int i = 0; dot && i < 3 && k_systems[sys].exts[i]; i++) {
        if (strcasecmp(dot, k_systems[sys].exts[i]) == 0) {
            return true;
        }
    }
    return false;
}

static esp_err_t reply(httpd_req_t *req, bool ok, const char *error)
{
    cJSON *j = cJSON_CreateObject();
    cJSON_AddBoolToObject(j, "ok", ok);
    if (error) {
        cJSON_AddStringToObject(j, "error", error);
    }
    return web_send_json(req, j);
}

/* Reads ?system=..&file=.. and checks both. Returns the system index, or -1. */
static int parse_target(httpd_req_t *req, char *file, size_t file_size)
{
    char query[160], system[16];
    if (httpd_req_get_url_query_str(req, query, sizeof(query)) != ESP_OK ||
        httpd_query_key_value(query, "system", system, sizeof(system)) != ESP_OK ||
        httpd_query_key_value(query, "file", file, file_size) != ESP_OK) {
        return -1;
    }
    int sys = system_index(system);
    return (sys >= 0 && valid_file_name(sys, file)) ? sys : -1;
}

void user_games_mount(void)
{
    esp_vfs_littlefs_conf_t conf = {
        .base_path = GAMES_ROOT,
        .partition_label = GAMES_LABEL,
        .format_if_mount_failed = true, // first boot after the partition was added
    };
    if (esp_vfs_littlefs_register(&conf) != ESP_OK) {
        ESP_LOGE(TAG, "Game storage unavailable");
        return;
    }
    for (int i = 0; i < NUM_SYSTEMS; i++) {
        char dir[32];
        snprintf(dir, sizeof(dir), GAMES_ROOT "/%s", k_systems[i].system);
        mkdir(dir, 0775); // fine if it already exists
    }
    s_mounted = true;
    size_t total = 0, used = 0;
    esp_littlefs_info(GAMES_LABEL, &total, &used);
    ESP_LOGI(TAG, "Added games: %u KB used of %u KB", (unsigned)(used / 1024), (unsigned)(total / 1024));
}

static esp_err_t list_handler(httpd_req_t *req)
{
    cJSON *j = cJSON_CreateObject();
    cJSON *games = cJSON_AddArrayToObject(j, "games");
    size_t total = 0, used = 0;
    if (s_mounted) {
        for (int i = 0; i < NUM_SYSTEMS; i++) {
            char dir[32];
            snprintf(dir, sizeof(dir), GAMES_ROOT "/%s", k_systems[i].system);
            DIR *d = opendir(dir);
            if (!d) {
                continue;
            }
            struct dirent *e;
            while ((e = readdir(d)) != NULL) {
                if (!valid_file_name(i, e->d_name)) {
                    continue; // also skips unfinished *.part uploads
                }
                char path[300]; // d_name can be 255 chars as far as the compiler knows
                struct stat st;
                snprintf(path, sizeof(path), "%s/%s", dir, e->d_name);
                cJSON *g = cJSON_CreateObject();
                cJSON_AddStringToObject(g, "system", k_systems[i].system);
                cJSON_AddStringToObject(g, "file", e->d_name);
                cJSON_AddNumberToObject(g, "size", stat(path, &st) == 0 ? st.st_size : 0);
                cJSON_AddItemToArray(games, g);
            }
            closedir(d);
        }
        esp_littlefs_info(GAMES_LABEL, &total, &used);
    }
    cJSON_AddNumberToObject(j, "total", total);
    cJSON_AddNumberToObject(j, "used", used);
    cJSON_AddNumberToObject(j, "maxBytes", MAX_GAME_BYTES);
    return web_send_json(req, j);
}

static esp_err_t upload_handler(httpd_req_t *req)
{
    char file[MAX_NAME + 8];
    int sys = parse_target(req, file, sizeof(file));
    if (!s_mounted) {
        return reply(req, false, "Game storage isn't available on this board");
    }
    if (sys < 0) {
        return reply(req, false, "That file name or type isn't supported");
    }
    if (req->content_len <= 0 || req->content_len > MAX_GAME_BYTES) {
        return reply(req, false, "Games can be up to 1 MB");
    }
    size_t total = 0, used = 0;
    esp_littlefs_info(GAMES_LABEL, &total, &used);
    if (used + req->content_len + RESERVE_BYTES > total) {
        return reply(req, false, "The board is full. Remove a game first");
    }

    char path[100], tmp[106];
    snprintf(path, sizeof(path), GAMES_ROOT "/%s/%s", k_systems[sys].system, file);
    snprintf(tmp, sizeof(tmp), "%s.part", path);
    FILE *f = fopen(tmp, "wb");
    char *buf = malloc(CHUNK);
    if (!f || !buf) {
        if (f) {
            fclose(f);
        }
        free(buf);
        return reply(req, false, "Couldn't save the game");
    }
    int remaining = req->content_len, timeouts = 0;
    bool ok = true;
    while (remaining > 0) {
        int r = httpd_req_recv(req, buf, MIN(remaining, CHUNK));
        if (r == HTTPD_SOCK_ERR_TIMEOUT && ++timeouts < 3) {
            continue;
        }
        if (r <= 0 || fwrite(buf, 1, r, f) != (size_t)r) {
            ok = false;
            break;
        }
        remaining -= r;
    }
    free(buf);
    fclose(f);
    if (!ok) {
        unlink(tmp);
        ESP_LOGW(TAG, "Upload of %s failed", file);
        return ESP_FAIL; // connection is gone, nobody to reply to
    }
    unlink(path); // replacing a game with the same name
    if (rename(tmp, path) != 0) {
        unlink(tmp);
        return reply(req, false, "Couldn't save the game");
    }
    ESP_LOGI(TAG, "Added %s/%s (%d bytes)", k_systems[sys].system, file, req->content_len);
    return reply(req, true, NULL);
}

static esp_err_t delete_handler(httpd_req_t *req)
{
    char file[MAX_NAME + 8];
    int sys = parse_target(req, file, sizeof(file));
    if (!s_mounted || sys < 0) {
        return reply(req, false, "No such game");
    }
    char path[100];
    snprintf(path, sizeof(path), GAMES_ROOT "/%s/%s", k_systems[sys].system, file);
    if (unlink(path) != 0) {
        return reply(req, false, "No such game");
    }
    ESP_LOGI(TAG, "Removed %s/%s", k_systems[sys].system, file);
    return reply(req, true, NULL);
}

static esp_err_t file_handler(httpd_req_t *req)
{
    // /user-games/<system>/<file>[?query]
    char rest[100];
    strlcpy(rest, req->uri + strlen(URL_PREFIX), sizeof(rest));
    char *q = strpbrk(rest, "?#");
    if (q) {
        *q = '\0';
    }
    char *slash = strchr(rest, '/');
    if (slash) {
        *slash = '\0';
        int sys = system_index(rest);
        const char *file = slash + 1;
        if (s_mounted && sys >= 0 && valid_file_name(sys, file)) {
            char path[100];
            struct stat st;
            snprintf(path, sizeof(path), GAMES_ROOT "/%s/%s", k_systems[sys].system, file);
            if (stat(path, &st) == 0) {
                return web_send_file(req, path, path, false);
            }
        }
    }
    return httpd_resp_send_err(req, HTTPD_404_NOT_FOUND, "Not found");
}

void user_games_register(httpd_handle_t server)
{
    const httpd_uri_t routes[] = {
        {.uri = "/api/games", .method = HTTP_GET, .handler = list_handler},
        {.uri = "/api/games/upload", .method = HTTP_POST, .handler = upload_handler},
        {.uri = "/api/games/delete", .method = HTTP_POST, .handler = delete_handler},
        {.uri = URL_PREFIX "*", .method = HTTP_GET, .handler = file_handler},
    };
    for (size_t i = 0; i < sizeof(routes) / sizeof(routes[0]); i++) {
        httpd_register_uri_handler(server, &routes[i]);
    }
}
