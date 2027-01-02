set(SOURCES config.cpp device.cpp feeds.cpp history.cpp mail.cpp main.cpp names.cpp panel.cpp senses.cpp stage.cpp wall_clock.cpp web.cpp)
if(CONFIG_DRIFT_QEMU)
  list(APPEND SOURCES link_qemu.cpp selftest.cpp)
else()
  list(APPEND SOURCES wifi.cpp)
endif()

idf_component_register(
  SRCS ${SOURCES}
  INCLUDE_DIRS "."
  PRIV_REQUIRES drift ESP32-HUB75-MatrixPanel-DMA app_update bootloader_support driver esp-tls esp_adc esp_app_format esp_eth
    esp_event esp_http_client esp_http_server esp_lcd esp_netif esp_timer esp_wifi lwip mbedtls nvs_flash)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Wno-missing-field-initializers)

# The settings page travels compressed.
set(PAGE "${CMAKE_CURRENT_BINARY_DIR}/index.html.gz")
add_custom_command(
  OUTPUT "${PAGE}"
  COMMAND ${PYTHON} -c "import gzip,sys; open(sys.argv[2],'wb').write(gzip.compress(open(sys.argv[1],'rb').read(),9,mtime=0))"
          "${CMAKE_CURRENT_LIST_DIR}/web/index.html" "${PAGE}"
  DEPENDS "${CMAKE_CURRENT_LIST_DIR}/web/index.html"
  VERBATIM)
target_add_binary_data(${COMPONENT_LIB} "${PAGE}" BINARY)
