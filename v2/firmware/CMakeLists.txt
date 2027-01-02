cmake_minimum_required(VERSION 3.16)

# One build folder for each board:
#   idf.py -B build/waveshare build
#   idf.py -B build/matrixportal -D BOARD=matrixportal build
set(BOARD waveshare CACHE STRING "waveshare, matrixportal or qemu")
set(SDKCONFIG "${CMAKE_BINARY_DIR}/sdkconfig")
set(SDKCONFIG_DEFAULTS "${CMAKE_SOURCE_DIR}/sdkconfig.defaults;${CMAKE_SOURCE_DIR}/sdkconfig.${BOARD}")

# The panel library is not part of ESP-IDF. README.md says how to fetch it.
set(PANEL_LIBRARY ESP32-HUB75-MatrixPanel-DMA)
if(NOT EXISTS "${CMAKE_SOURCE_DIR}/components/${PANEL_LIBRARY}")
  if(DEFINED ENV{DRIFT_COMPONENTS})
    set(EXTRA_COMPONENT_DIRS "$ENV{DRIFT_COMPONENTS}/${PANEL_LIBRARY}")
  else()
    message(FATAL_ERROR "The panel library is missing. Fetch it with:\n"
      "  git clone --depth 1 --branch 3.1.3 https://github.com/mrcodetastic/${PANEL_LIBRARY} components/${PANEL_LIBRARY}\n"
      "or set DRIFT_COMPONENTS to a folder that already holds it.")
  endif()
endif()

set(COMPONENTS main)
file(STRINGS "${CMAKE_SOURCE_DIR}/version.txt" PROJECT_VER LIMIT_COUNT 1)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(driftmatrix)
