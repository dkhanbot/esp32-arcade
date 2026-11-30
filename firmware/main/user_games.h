#pragma once
#include "esp_http_server.h"

/* Mounts the "games" partition at /games (formatting it the first time). Games people add from
 * their phones live there, so firmware updates don't erase them. */
void user_games_mount(void);

/* API:  GET  /api/games                                  -> {games:[{system,file,size}], total, used, maxBytes}
 *       POST /api/games/upload?system=nes&file=x.nes     (raw file as the body)
 *       POST /api/games/delete?system=nes&file=x.nes
 * Files: GET  /user-games/<system>/<file>
 * Register before the catch-all file handler. */
void user_games_register(httpd_handle_t server);
