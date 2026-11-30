idf_component_register(SRCS "app_main.c" "wifi_mgr.c" "web_server.c" "user_games.c"
                       INCLUDE_DIRS "."
                       REQUIRES esp_wifi esp_netif esp_event esp_http_server esp_timer
                                nvs_flash json dns_server)

# The web games (../../web) are gzipped into build/www and flashed as the "www" LittleFS
# partition by `idf.py flash`.
idf_build_get_property(python PYTHON)
set(web_src "${PROJECT_DIR}/../web")
set(web_out "${CMAKE_BINARY_DIR}/www")
set(web_stamp "${CMAKE_BINARY_DIR}/www.stamp")
set(pack_script "${PROJECT_DIR}/../tools/pack_web.py")
file(GLOB_RECURSE web_files CONFIGURE_DEPENDS "${web_src}/*")
add_custom_command(OUTPUT ${web_stamp}
                   COMMAND ${python} ${pack_script} ${web_src} ${web_out} ${web_stamp}
                   DEPENDS ${web_files} ${pack_script}
                   COMMENT "Packing web files")
add_custom_target(web_pack DEPENDS ${web_stamp})
littlefs_create_partition_image(www ${web_out} FLASH_IN_PROJECT DEPENDS web_pack)
